# 小馆的一晚怎么过：终端版（main.py）和网页版（server.py）共用这一份，规则只写一次。
# 12 月 28 日从 main.py 搬出来的，做的事和以前一样；「显示」交给外面：终端直接打印，网页拿返回值去画。
#   Shop  一家店的一晚：场景记忆、今晚的菜单、坐着哪几位客人
#   Seat  一位客人的座位：她自己的最近 10 条、日记本、对老板的看法。每人一份，互不相干
# 多位客人（12 月 28 日加，小白来了以后）：老板点谁，谁回答；坐在旁边的人听得见，也记进自己的日记（旁听）；
#   小声说的，旁边的人听不见，代码根本不把这句话给他，所以他不可能知道。
#   老板去后厨（aside 那几个函数）：两位客人自己聊。一人一次轮流，每次由他自己选：说话、不说话、不想聊了。
#   两个人分开问模型，各看各的人设和日记，所以谁也不会知道不该知道的事。
# 主动开口（speak_ 那几个函数，12 月 28 日加）：代码只挑时机（安静了一阵子，或者刚给旁边那位上了菜），
#   要不要找老板说话、说什么，由客人自己选。
import json
import random
import re
import threading
import time
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime

import daily
import diary as diary_file
import reflect as reflect_file
import retrieval
import scene as scene_file
from diary import Diary
from llm import chat, embed
from memory import RecentMemory
from menu import dishes_in, menu_text, note_for, ordered_in, pick_tonight
from prompt import build_messages
from reflect import Impression
from regard import Regard
from scene import STRAY_TAG, Scene
from tracing import Trace

# 开张时给玩家看的玩法说明（也写进每晚的对话记录，测试时看得到）
HOW_TO_PLAY = """【怎么玩】
- 直接打字，就是老板（你）说的话。
- 上菜：输入「上菜」，把她刚点的端上桌；也可以指定，比如「上菜 提拉米苏 手冲咖啡」。
- 定制（可以不写）：想按她的口味给哪道菜做点改动，在菜名后面加括号，比如「上菜 红烧牛肉面（不加葱）」；
  不写菜名就是她刚点的饭菜都这样改（甜点和饮品不算），比如「上菜（少放盐）」。
  她看得到你改了什么；改对了、改错了，她都会有反应，也会记住。
- 输入「打烊」，结束这一晚。
"""


def use_saves(folder):
    """换一个存档文件夹（网页版有「自己玩」和「演示」两份存档）。要在 Shop 开张之前调用。"""
    diary_file.SAVE_DIR = folder
    reflect_file.SAVE_DIR = folder
    scene_file.SAVE_FILE = folder / "scene.json"


ASIDE_MAX = 20      # 老板去后厨时，客人自己最多聊几轮：只是防止停不下来，什么时候停由他们定
SPEAK_MAX = 1       # 每位客人每晚最多主动开口几次（设计方案定的），免得抢老板的话
QUIET = "（老板在忙，没说话）"      # 客人主动开口的那一轮，老板这一边写这个：一轮还是两条，最近 10 条和记日记都不用改
HEARD_KEEP = 3      # 旁听的话，最近几轮还记得原话；更早的写进日记本


class Seat:
    def __init__(self, guest, layer):
        self.guest = guest
        self.memory = RecentMemory(max_messages=10, keep_overflow=(layer >= 2))
        self.diary = Diary(guest) if layer >= 2 else None
        self.impression = Impression(guest) if layer >= 4 else None   # 第 4 层：打烊后反思
        self.regard = Regard(guest) if layer >= 4 else None           # 第 4 层：怎么看别的客人（「我眼里的他／她」）
        self.ordered = set()      # 今晚她说起过的菜（当成她点过的）：分得出哪道是老板没等她点、自己上的
        self.heard = []           # 刚才在旁边听见的几轮：[(跟谁说的, 老板那句, 客人那句, 今晚第几句), …]
        self.spoke = 0            # 今晚主动开过几次口
        self.last = None          # 老板最近一句，和说这句之前的对话：网页「尝四层记忆」时拿来重问


class Shop:
    def __init__(self, guests, layer=3, trace=None, tell=print, everyone=None, resume=None):
        """guests 是今晚来的客人；everyone 是全部客人（有人没来时要用），不写就是只有 guests。
        resume：snapshot() 存下的「今晚聊到哪了」。给了就接着这一晚，不算新的一晚。"""
        self.guests, self.layer, self.tell, self.everyone = guests, layer, tell, everyone or guests
        self.trace = trace or Trace()
        self.scene = Scene(fresh=(layer == 1))
        self.seats = {g.KEY: Seat(g, layer) for g in guests}
        for seat in self.seats.values():
            if seat.diary and seat.diary.backfill():    # 旧日记没有重要度和向量的，先补上
                self.tell("（给以前的日记补上了重要度和向量）")
        self.turn = 0             # 今晚说到第几句了（两位客人一起数）：日记按它排先后
        self.asides = []          # 今晚老板去后厨时，客人自己聊的几段：[[{"who", "do", "text"}, …], …]
        self.aside = None         # 正在聊的这一段
        self.tonight = resume["tonight"] if resume else pick_tonight(guests)
        if not resume:
            daily.wait(8)                               # 昨晚打烊后在后台写的，最多再等 8 秒
            self.scene.start_night(guests)              # 场景记忆：第几晚 +1，记下谁来了
            for g in self.everyone if layer >= 4 else []:       # 今天白天碰上的事，放进各自的日记；今晚没来的也照样过日子
                entry = daily.arrive(g, self.seats[g.KEY].diary if g.KEY in self.seats else Diary(g), self.scene.night)
                if entry:
                    self.trace.event("白天", night=self.scene.night, guest=g.KEY, text=entry["text"], angle=entry["day"])
        self.header = f"第 {layer} 层 · 第 {self.scene.night} 晚"
        self.trace.event("开张", layer=layer, night=self.scene.night, menu=self.tonight)
        names = "、".join(g.NAME for g in guests)
        self.transcript = [f"# 和{names}的对话（{self.header}）{datetime.now():%Y-%m-%d %H:%M}", "",
                           "【今晚的菜单】", menu_text(self.tonight), "", HOW_TO_PLAY, ""]
        for g in guests:
            self.transcript += [g.OPENING, ""]
        if resume:
            self._restore(resume)

    # ---- 今晚聊到一半，先存下来（12 月 28 日加：以前退回门口再进来，会直接变成新的一晚）----
    def snapshot(self):
        """今晚还没写进存档文件的东西：最近 10 条、刚旁听到的、菜单、后厨聊过的。日记和桌子本来就随时在存。"""
        return {"night": self.scene.night, "guests": list(self.seats), "tonight": self.tonight, "asides": self.asides, "turn": self.turn,
                "transcript": self.transcript,
                "seats": {k: {"messages": list(s.memory.messages), "ordered": sorted(s.ordered), "heard": s.heard, "last": s.last, "spoke": s.spoke}
                          for k, s in self.seats.items()}}

    def _restore(self, data):
        self.asides, self.transcript = data["asides"], data["transcript"]
        self.turn = data.get("turn", 0)             # 12 月 30 日以前存的没有这一项
        for key, kept in data["seats"].items():
            seat = self.seats[key]
            seat.memory.messages.extend(kept["messages"])
            seat.ordered, seat.heard, seat.last = set(kept["ordered"]), [tuple(x) for x in kept["heard"]], kept["last"]
            seat.spoke = kept.get("spoke", 0)       # 12 月 28 日以前存的没有这一项

    def _tick(self):
        self.turn += 1
        return self.turn

    def seat(self, key=None):
        return self.seats[key] if key else next(iter(self.seats.values()))

    # ---- 老板说一句 ----
    def say(self, player, to=None, whisper=False):
        """老板说一句（也可以是「上菜 ……」）。返回这一句发生了什么，网页用；终端看 tell 打出来的就够了。"""
        seat, scene = self.seat(to), self.scene
        said = ""                                   # 「上菜」前面顺口说的话
        if player.endswith("上菜") and not player.startswith("上菜"):     # 比如「盲盒懂不懂 上菜」
            said, player = player[:-2].strip(), "上菜"
        if player == "菜":                          # 中文输入法偶尔吞掉第一个字（12 月 19 日团团玩的时候遇到）
            player = "上菜"
        if not player.startswith("上菜"):
            return self._talk(seat, player, whisper)
        # 上菜是动作，不是说话：代码先改场景记忆，再把这个动作告诉客人
        asked = player[2:].strip(" ：:")
        # 「上菜（少放盐）」：只写了备注、没写菜名，就给这次端上的每道菜都这样改（12-21 加，考卷要用：菜单每晚随机，剧本写不死菜名）
        only_note = re.fullmatch(r"[（(]([^）)]+)[）)]", asked)
        if only_note:
            asked = ""
        dishes = dishes_in(asked, self.tonight) if asked else self.wanted(seat)
        dishes = [d for d in dishes if d not in scene.table_of(seat.guest)]
        if not dishes:
            self.tell("（今晚的菜单上没找到要上的菜，或者已经上过了。可以这样写：上菜 水煮牛肉）")
            # 没上成菜，前面那句话照样说（12-21 修：以前这里会接着「上」一道空的菜）
            return self._talk(seat, said) if said else {"kind": "没上成"}
        notes = {d: n for d in dishes                                   # 菜名后面括号里的定制备注
                 if (n := note_for(asked, d) or (only_note.group(1).strip()      # 没写菜名的备注只给饭菜，不给甜点和饮品
                                                 if only_note and d in self.tonight["饭菜"] else ""))}
        return self.serve(dishes, notes, said, to)

    def wanted(self, seat):
        """没写菜名时上哪几道：从她最近两句里找今晚菜单上的菜（点菜那句后面可能还隔了一句闲话）。"""
        recent = [m["content"] for m in seat.memory.messages if m["role"] == "assistant"][-2:]
        return ordered_in("。".join(recent), self.tonight)

    def serve(self, dishes, notes, said="", to=None):
        """把菜端上桌（dishes 已经确认在今晚的菜单上），再把这个动作告诉客人。"""
        seat, scene = self.seat(to), self.scene
        scene.serve(seat.guest, dishes, notes, seat.ordered)
        self.trace.event("上菜", night=scene.night, guest=seat.guest.KEY, dishes=dishes, notes=notes,
                         table=list(scene.table_of(seat.guest)))
        shown = "、".join(d + (f"（{notes[d]}）" if d in notes else "") for d in dishes)
        self.tell(f"〔桌上 +{shown}〕")
        self.transcript.append(f"> 〔桌上 +{shown}〕\n")
        return self._talk(seat, f"{said}（老板把{shown}端上了桌）")

    def _others(self, seat):
        return [s for s in self.seats.values() if s is not seat]

    def _call(self, seat, other):
        """这位客人心里怎么称呼那一位：没听见过名字，就叫不出名字。"""
        return self.scene.label(seat.guest, other.guest)

    def _scene_text(self, seat, mode="说话"):
        """店里的情况；有别的客人时，后面再加一段「店里还有谁」。"""
        met = [o for o in self.everyone if o.KEY != seat.guest.KEY and self.scene.together(seat.guest, o)]
        chatted = [o.KEY for o in met if seat.diary and any(e.get("with") in (o.NAME, o.CALLED) for e in seat.diary.entries)]
        company = self.scene.company_text(seat.guest, self.everyone, mode, chatted)
        for o in met if seat.regard else []:
            page = seat.regard.as_text(o, self.scene.label(seat.guest, o))
            company += f"\n\n{page}" if page else ""
        if seat.heard:                              # 旁听的放在前面，不放在最后：离老板那句太近，她会先去接旁边人的话
            company += "\n\n你刚才在旁边听见的（不是跟你说的）：\n" + "\n".join(f"{n}主动跟老板说：{b}" if a == QUIET else f"老板对{n}说：{a}\n{n}说：{b}" for n, a, b, *_ in seat.heard)
        if self.asides and mode != "后厨":
            company += ("\n\n今晚老板去后厨的时候，你们自己聊的（老板没听见。跟老板提不提都行）：\n"
                        + self._aside_text(seat, self.asides[-1]))
        day = daily.today(seat.diary, self.scene.night) if self.layer >= 4 else None
        if day:
            company += (f"\n\n【今天白天】\n来店里之前，你自己碰上一件事：{day['text']}\n"
                        "话说到那儿了，或者心里还惦记着，就说；不想说就不提。今晚已经说过的，不用再从头说一遍。")
        return self.scene.text_for(seat.guest, self.tonight) + (f"\n\n{company.strip()}" if company else "")

    def _now(self, seat, whisper=False, said="", remembered=""):
        """此刻：自己桌上有什么；旁边有别的客人时，再提醒一句这句话是跟谁说的。"""
        names = "、".join(self._call(seat, s) for s in self._others(seat))
        # 今晚有小声说过的事：说大声话时，在最后提醒一次。放在前面她偶尔还是会说漏嘴（12-28 考卷第 ⑬ 题）
        secret = names and not whisper and (any(m["content"].startswith("（小声") for m in seat.memory.messages)
                                                or "小声" in (remembered or ""))      # 12-29：隔一晚，从日记里想起来的也要提醒
        hush = (f"\n老板小声告诉你的事，这一句{names}听得见，所以那件事一个字都不要提，也不要暗示，不要让{names}听出你们有事瞒着。"
                "老板问到了，就自然地说点别的。老板自己已经大声说开的，不算。") if secret else ""
        # 老板提到一个她没听过的名字，而旁边正好坐着叫不出名字的人：提醒她先想到这位（12-28 考卷第 ㉑ 题）
        new = "".join(f"\n老板说的「{s.guest.NAME}」，这个名字你没听过。{self._call(seat, s)}就坐在旁边，你不知道{s.guest.TA}叫什么，多半说的就是{s.guest.TA}："
                      f"先问一句「是旁边这位吗」，再说你知道的。" for s in self._others(seat)
                      if s.guest.NAME in said and self._call(seat, s) != s.guest.NAME)
        return self.scene.table_now(seat.guest) + hush + new + (f"\n老板上面这句是跟你说的，只回答老板这一句。不要转头跟{names}说话，也不用接{names}刚才说的话。" if names else "")

    def _hear_names(self, seat, text):
        """这位客人听见了这句话：里面有旁边那位的名字，就从此知道那位叫什么，也记进日记。"""
        for other in self._others(seat):
            called = other.guest.CALLED
            if other.guest.NAME in text and self.scene.hear_name(seat.guest, other.guest) and seat.diary:
                try:
                    seat.diary.add_by_code(self.scene.night, f"知道了{called}叫{other.guest.NAME}。", importance=3, at=self.turn)
                except Exception as error:          # 断网：名字已经记在场景记忆里，日记少一条没关系
                    self.tell(f"（名字这条没写进日记：{error}）")

    def _write_heard(self, seat):
        """把旁听的、最早的那一轮写进他自己的日记本。"""
        kept = seat.heard.pop(0)                    # （跟谁说的, 老板那句, 客人那句, 今晚第几句）；12 月 30 日以前存的没有最后一项
        name, a, b, at = (*kept, None)[:4]
        try:
            return self._write_diary(seat, [{"role": "user", "content": a, "at": at}, {"role": "assistant", "content": b}], heard=name)
        except Exception as error:                  # 断网了：放回去，下次再写
            seat.heard.insert(0, kept)
            self.tell(f"（旁听的这一轮还没记上：{error}）")

    def _talk(self, seat, player, whisper=False):
        guest, scene, memory = seat.guest, self.scene, seat.memory
        self.aside_end()                            # 老板开口了，就是已经从后厨回来了
        whisper = whisper and bool(self._others(seat))      # 店里只有一位客人，就没有小声可言
        said = player                               # 老板的原话：检索和网页用它，不带前面的说明
        if whisper:
            player = f"（小声，只有你听得见）{player}"
        for key, dish in scene.tick():              # 过了一轮：上桌太久的，代码记成吃完（保底）
            self.trace.event("吃完", night=scene.night, guest=key, dish=dish, by="代码保底", ok=True)
            self.tell(f"〔桌上：{dish} 吃完了〕")
        before = memory.as_list()
        at = self._tick()
        memory.add("user", player, at)
        old_round = memory.pop_old_round()          # 第 2 层：这句一进来，最旧的一轮被挤出最近 10 条了吗？
        if old_round:
            self._write_diary(seat, old_round)      # 先写进日记本，再让客人回话，中间不留空档
        started = time.time()
        # 旁边的人手里已经攒满几轮旁听的，趁这位在想，同时把最早的一轮写进日记，不用多等
        full = [] if whisper else [threading.Thread(target=self._write_heard, args=(s,)) for s in self._others(seat)
                                   if s.diary and len(s.heard) >= HEARD_KEEP]
        for t in full:
            t.start()
        try:
            remembered, picked = self._remember(seat, said, self.layer)
            messages = build_messages(guest, memory, self._scene_text(seat, "小声" if whisper else "说话"), remembered,
                                      now=self._now(seat, whisper, said, remembered),
                                      impression=seat.impression.as_text(seat.diary) if seat.impression else None,
                                level=seat.impression.trust if seat.impression else 1)
            reply = chat(messages)
        except Exception as error:
            self.tell(f"\n（连不上模型：{error}）")
            memory.messages.pop()                   # 这句没回上，就当没说过
            return {"kind": "出错", "why": str(error)}
        finally:
            for t in full:
                t.join()
        if not reply:                               # 问了两次都是空的
            self.trace.event("空回复", night=scene.night, player=player)
            self.tell(f"\n（{guest.NAME}没接话。换句话试试？）")
            memory.messages.pop()
            return {"kind": "没接话"}
        reply, finished = scene.take_tags(guest, reply)   # 客人说吃完了：代码检查过才记
        for dish, why_not in finished:
            self.trace.event("吃完", night=scene.night, guest=guest.KEY, dish=dish, by=guest.NAME, ok=why_not is None,
                             why_not=why_not)
            self.tell(f"〔桌上：{dish} 吃完了〕" if why_not is None else f"〔没记上「吃完：{dish}」：{why_not}〕")
        memory.add("assistant", reply)
        seat.ordered.update(ordered_in(reply, self.tonight))
        seat.last = {"player": player, "before": before, "reply": reply}
        self._hear_names(seat, f"{player} {reply}")
        if not whisper:                             # 旁边的人也听见了；小声说的不给他
            for s in self._others(seat):
                self._hear_names(s, f"{player} {reply}")
                s.heard.append((self._call(s, seat), player, reply, at))
        scores = self._scores(picked)
        self.trace.event("一句", night=scene.night, guest=guest.KEY, player=player, reply=reply,
                         seconds=round(time.time() - started, 1), picked=scores, prompt=messages)
        self.tell(f"\n{guest.NAME}：{reply}")
        to_whom = f"（对{guest.NAME}）" if len(self.seats) > 1 else ""
        self.transcript += [f"**老板**{to_whom}：{player}", "", f"**{guest.NAME}**：{reply}", ""]
        return {"kind": "回话", "player": said, "reply": reply, "picked": scores, "whisper": whisper}

    # ---- 主动开口：老板没说话，客人自己决定要不要找老板说点什么 ----
    def speak_who(self, served=None):
        """可以问哪几位。served：刚给谁上了菜，那就只问旁边的人（他本人刚回过话）。"""
        able = [s for k, s in self.seats.items() if k != served and s.spoke < SPEAK_MAX and self.aside is None]
        random.shuffle(able)
        return able

    def speak_ask(self, seat, served=None):
        """拼好要问他的话。返回（要发给模型的，检索挑中的几条）。只看不改，所以他还在想的时候老板先开口了，这一次不算数就行。"""
        guest = seat.guest
        talk = seat.memory.as_list()
        if served:
            other = self.seats[served]
            who = self._call(seat, other)
            dish = self.scene.table_of(other.guest)[-1]
            moment, cue = f"老板刚给{who}端上了{dish}。", f"老板给{who}端上了{dish}"
        else:
            moment = "老板有一阵子没说话了，在柜台后面收拾。店里很安静。"
            cue = talk[-1]["content"] if talk else "今晚又来小馆坐着，老板在忙"
        remembered, picked = self._remember(seat, cue, self.layer)
        system = build_messages(guest, RecentMemory(), self._scene_text(seat, "主动"), remembered,
                                impression=seat.impression.as_text(seat.diary) if seat.impression else None,
                                level=seat.impression.trust if seat.impression else 1)[0]["content"]
        talked = "\n".join(m["content"] if m["content"] == QUIET else f"{'老板' if m['role'] == 'user' else '你'}：{m['content']}" for m in talk)
        met = len(self.scene.visits.get(guest.KEY, []))
        ask = (f"{'【今晚你和老板最近说的】' + chr(10) + talked if talked else '你刚坐下，还没跟老板说过话。'}\n\n"
               f"{self.scene.table_now(guest).split('你把桌上哪样吃完')[0]}\n"
               f"【现在】\n{moment}这是你第 {met} 次来。没人问你话，要不要开口，你自己定。\n\n"
               """两样里选一样，按你的性格、和老板熟到什么程度来定：
- 说话：你心里真有一件想跟老板说的、想问的事。可以是今天白天碰上的事、老板说过的事后来怎么样了、你们说好的事、你惦记着老板的什么、眼前看见的、忽然想起的一段往事（信任到了才说），或者想要点什么。挑你心里分量最重的那件，不挑顺嘴就能问的小事。一两句就够。
- 不说话：没有特别想说的，就安静坐着。一个人安安静静吃饭很平常，不用怕冷场。

注意：
- 只为了找话说，就选不说话。「今天生意怎么样」「怎么不说话」这种谁都能说的话，不算真想说的。
- 说的事要有来处：【你记得的事】里有的，今天白天碰上的，今晚说过的，或者眼前看得见的。不要编没有发生过的事。
- 刚才已经说完的话题，不再说一遍。
- 你是在跟老板说话，不是跟旁边的客人说。老板小声告诉过你的事，不要提，也不要暗示。
只回一段 JSON：{"选": "说话" 或 "不说话", "内容": "说话就写你说的话；不说话就留空"}""")
        return [{"role": "system", "content": system}, {"role": "user", "content": ask}], self._scores(picked)

    def speak_read(self, seat, messages, answer):
        """看懂他选了什么。返回他要说的话；不说话、没按格式写，都返回空的，不替他编。"""
        found, text = re.search(r"\{.*\}", answer or "", re.S), ""
        try:
            data = json.loads(found.group())
            text = STRAY_TAG.sub("", str(data.get("内容") or "")).strip() if data["选"] == "说话" else ""
        except (AttributeError, KeyError, TypeError, json.JSONDecodeError):
            pass
        self.trace.event("主动开口", night=self.scene.night, guest=seat.guest.KEY, do="说话" if text else "不说话", text=text,
                         prompt=messages[0]["content"] + "\n\n" + messages[1]["content"])
        return text

    def speak_say(self, seat, text, picked=()):
        """他真的开口了：进他自己的最近对话，旁边的人也听得见。"""
        guest, memory = seat.guest, seat.memory
        seat.spoke += 1
        at = self._tick()
        memory.add("user", QUIET, at)
        memory.add("assistant", text)
        old_round = memory.pop_old_round()
        if old_round:
            self._write_diary(seat, old_round)
        seat.ordered.update(ordered_in(text, self.tonight))
        for s in self._others(seat):
            self._hear_names(s, text)
            s.heard.append((self._call(s, seat), QUIET, text, at))
            if s.diary and len(s.heard) > HEARD_KEEP:
                self._write_heard(s)
        self.tell(f"\n{guest.NAME}（主动）：{text}")
        self.transcript += [f"**{guest.NAME}**（主动开口）：{text}", ""]
        return {"kind": "主动", "player": "", "reply": text, "picked": list(picked), "whisper": False}

    # ---- 老板去后厨：两位客人自己聊 ----
    def _aside_text(self, seat, lines):
        """这一段聊天，从这位客人的眼里看：自己是「你」，对方叫不出名字就是「那位……」。"""
        out = []
        for line in lines:
            who = "你" if line["who"] == seat.guest.KEY else self._call(seat, self.seats[line["who"]])
            out.append(f"{who}：{line['text']}" if line["do"] == "说话" else f"（{who}没说话，{line['text'] or '安静坐着'}）")
        return "\n".join(out)

    def aside_start(self):
        if len(self.seats) < 2:
            raise ValueError("今晚店里只有一位客人，没有人陪着聊天")
        self.aside_end()
        self.aside = []
        self._tick()                                # 去后厨也算一句：闲聊排在这之前说的话后面
        order = list(self.seats)
        random.shuffle(order)                       # 谁先开口不固定
        self._turns = order

    def aside_next(self):
        """轮到下一位。返回他这一次做了什么：{"who", "do": 说话/不说话/不想聊了/停了, "text"}。"""
        if self.aside is None:
            raise ValueError("老板已经回来了")
        quiet = 0
        for line in reversed(self.aside):
            if line["do"] == "说话":
                break
            quiet += 1
        if len(self.aside) >= ASIDE_MAX or quiet >= 3:      # 到上限了，或者好一会儿没人说话
            return {"who": None, "do": "停了", "text": ""}
        self._hear_aside(self.aside)
        seat = self.seats[self._turns[len(self.aside) % len(self._turns)]]
        line = self._ask_aside(seat)
        self.aside.append(line)
        return line

    def _hear_aside(self, lines):
        """聊天里提到的名字。只算真的演出来的：网页会提前要下一句，老板一回来，那句就不算了。"""
        for text in (x["text"] for x in lines if x["do"] != "不说话"):
            for s in self.seats.values():
                self._hear_names(s, text)

    def _ask_aside(self, seat):
        guest, other = seat.guest, self._others(seat)[0]
        who, ta, said = self._call(seat, other), other.guest.TA, [x for x in self.aside if x["do"] == "说话"]
        cue = said[-1]["text"] if said else f"和{who}坐在一起"
        remembered, _ = self._remember(seat, cue, self.layer)
        system = build_messages(guest, RecentMemory(), self._scene_text(seat, "后厨"), remembered,
                                impression=seat.impression.as_text(seat.diary) if seat.impression else None,
                                level=seat.regard.level(other.guest) if seat.regard else 1)[0]["content"]
        talked = "\n".join(f"{'老板' if m['role'] == 'user' else '你'}：{m['content']}" for m in seat.memory.as_list())
        met = len(self.scene.together(guest, other.guest)) - 1
        depth = seat.regard.talk_text(other.guest, who) if seat.regard else f"你们还不熟，心里最在意的事，对{who}先不说。"
        pace = (f"你们{'以前碰见过 ' + str(met) + ' 次' if met else '是第一次坐在一起'}，这会儿已经说了 {len(said)} 句。"
                "两个客人搭话，说几句就各吃各的，很平常，谁也不会觉得不礼貌。"
                f"{ta}的话接完了、你又没有别的真想说的，就选「不说话」或「不想聊了」。不用每句最后都带一个问题。")
        ask = (f"{'【今晚你和老板最近说的】' + chr(10) + talked + chr(10) * 2 if talked else ''}{self.scene.table_now(guest).split('你把桌上哪样吃完')[0]}\n"
               f"【现在】\n老板去后厨了，听不见。柜台边只有你和{who}。\n"
               f"{'刚才：' + chr(10) + self._aside_text(seat, self.aside) if self.aside else '还没有人开口。'}\n\n"
               f"""你现在想做什么？三样里选一样，按你的性格和你们熟到什么程度来定：
- 说话：真有想说的、想问的，或者想接{ta}的话。一两句就够，像坐在一起的两个客人随口聊。
- 不说话：低头吃东西、看手机，歇一会儿。
- 不想聊了：话说完了，或者接不下去了，就到这儿。

{pace}

注意：
- {depth}
- 这一档说的是你最多愿意说到哪，不是非说不可；没聊到，就不用提。你对老板的信任只管老板，不管{who}。
- 老板小声告诉过你的事，是只跟你说的，要不要说出去你自己掂量。要是和{who}有关的惊喜，别说破。
- 【你记得的事】里你们以前已经聊过的，不从头再聊一遍，要提就接着往下说。
- 不重复已经说过的话，不客套来客套去，不硬找话。话题说完了，换一个真想聊的，或者停下。
- 不要编你们没有一起经历过的事。
只回一段 JSON：{{"选": "说话" 或 "不说话" 或 "不想聊了", "内容": "说话就写你说的话；不说话就写你手上在做什么，十个字以内；不想聊了，可以写一句收尾的话，也可以留空"}}""")
        answer = chat([{"role": "system", "content": system}, {"role": "user", "content": ask}], who=guest.NAME)
        found = re.search(r"\{.*\}", answer or "", re.S)
        try:
            data = json.loads(found.group())
            do, text = data["选"], str(data.get("内容") or "").strip()
        except (AttributeError, KeyError, TypeError, json.JSONDecodeError):
            do, text = "不说话", ""                 # 没按格式写：当成没说话，不替他编
        if do not in ("说话", "不说话", "不想聊了") or (do == "说话" and not text):
            do = "不说话"
        text = STRAY_TAG.sub("", text).strip()
        if do == "不说话":
            text = text.strip("（）()。 ")
        self.trace.event("客人聊天", night=self.scene.night, guest=guest.KEY, do=do, text=text, prompt=system + "\n\n" + ask)
        return {"who": guest.KEY, "do": do, "text": text}

    def aside_end(self, shown=None):
        """老板回来了。shown：网页真的演出来了几句，后面还没演的不算数（老板打断了）。两个人各自记进日记，返回各记了什么。"""
        lines, self.aside = self.aside, None
        if lines is None:
            return None
        lines = lines[:shown] if shown is not None else lines
        spoken = [x for x in lines if x["text"] and x["do"] != "不说话"]
        if not spoken:
            return None
        self._hear_aside(lines)
        self.asides.append(lines)
        number, at = len(self.asides), self.turn
        chunks = [spoken[i:i + 4] for i in range(0, len(spoken), 4)]
        if len(chunks) > 1 and len(chunks[-1]) == 1:        # 最后只剩一句，并到前一段
            tail = chunks.pop()
            chunks[-1] += tail

        def write(seat):
            other = self._call(seat, self._others(seat)[0])
            told = [[(guest_name if x["who"] == seat.guest.KEY else other, x["text"]) for x in chunk]
                    for guest_name in [seat.guest.NAME] for chunk in chunks]
            try:
                return seat.diary.record_aside(self.scene.night, other, told, number, at) if seat.diary else []
            except Exception as error:
                self.tell(f"（聊天没写进{seat.guest.NAME}的日记：{error}）")
                return []
        with ThreadPoolExecutor(max_workers=2) as pool:
            written = dict(zip(self.seats, pool.map(write, self.seats.values())))
        self.transcript += ["> 〔老板去了后厨，两位客人自己聊〕", ""]
        for x in lines:
            name = self.seats[x["who"]].guest.NAME
            self.transcript += [f"**{name}**：{x['text']}" if x["do"] != "不说话" else f"> （{name}：{x['text'] or '没说话'}）", ""]
        return {"number": number, "diaries": written}

    show = False      # --show：每句都打印检索挑了哪几条

    def _remember(self, seat, player, layer):
        """这一层的她，听到这句话时想得起什么。返回（放进提示词的文字，检索挑中的几条）。"""
        diary = seat.diary
        if layer <= 1:
            return None, []
        if layer == 2:
            return diary.as_text(), []
        now = daily.today(diary, self.scene.night)  # 今天白天那件事已经写在「店里的情况」后面，这里不再占一条
        entries = [e for e in diary.entries if e is not now]
        vectors = [v for e, v in zip(diary.entries, diary.vectors) if e is not now]
        if not entries:                             # 日记本还是空的（第一晚刚开张）：没东西可比，不用算向量
            return "", []
        # 检索：用老板刚说的这句，去日记本里找最该想起的几条
        picked = retrieval.pick(entries, vectors, embed([player])[0], self.scene.night)
        if self.show and picked:
            self.tell(retrieval.as_table(picked))
        return retrieval.as_text(picked, self.scene.night, retrieval.later(picked, entries, vectors)), picked

    def _scores(self, picked):
        """检索挑中的几条，整理成网页和流水账要的样子。"""
        return [{"night": s["entry"]["night"], "text": s["entry"]["text"],
                 **{k: round(s[k], 2) for k in ("total", "recency", "importance", "relevance")}} for s in picked]

    def _write_diary(self, seat, old_round, heard=None):
        """记录员动笔：把一轮写成要点，也记进对话记录里，方便检查。"""
        point, importance = seat.diary.record(self.scene.night, old_round, heard)
        self.trace.event("记日记", night=self.scene.night, guest=seat.guest.KEY, heard=heard, round=old_round, point=point, importance=importance)
        whose = f"{seat.guest.NAME}的" if len(self.seats) > 1 else ""
        note = (f"〔{whose}日记本 +1（{'旁听，' if heard else ''}重要度 {importance}）：{point}〕" if point
                else "〔这一轮没什么可记，记录员跳过了〕" if point == ""
                else "〔记录员两次都没写出来，这一轮没记上〕")
        self.tell(f"  {note}")
        self.transcript.append(f"> {note}\n")
        return {"text": point, "importance": importance, "heard": heard} if point else None

    # ---- 尝一尝：同一句话，只给她某一层的记忆，她会怎么答 ----
    def taste(self, layer, question=None, to=None):
        """不算进这一晚：不记日记、不改场景、不进最近 10 条。question 不写，就重问老板刚才那句。
        第 1 层和终端的 --layer 1 一样：没有存档，永远是第一次见。"""
        seat, guest = self.seat(to), self.seat(to).guest
        if question:
            before = seat.memory.as_list()
        elif seat.last:
            question, before = seat.last["player"], seat.last["before"]
        else:
            return None
        if layer == 1:
            blank = Scene(fresh=True)
            blank.night, blank.visits = 1, {guest.KEY: [1]}
            scene_text = blank.text_for(guest, self.tonight)
        else:
            scene_text = self._scene_text(seat)
        remembered, picked = self._remember(seat, question, layer)
        recent = RecentMemory(max_messages=10)
        for m in before + [{"role": "user", "content": question}]:
            recent.add(m["role"], m["content"])
        reply = chat(build_messages(guest, recent, scene_text, remembered, now=self._now(seat, remembered=remembered),
                                    impression=seat.impression.as_text(seat.diary) if layer >= 4 and seat.impression else None,
                                    level=seat.impression.trust if layer >= 4 and seat.impression else 1))
        return {"layer": layer, "question": question, "reply": STRAY_TAG.sub("", reply).strip(),
                "recent": len(recent.as_list()),
                "diary": 0 if layer == 1 else min(30, len(seat.diary.entries)) if layer == 2 else len(picked)}

    # ---- 打烊 ----
    def close(self, step=lambda kind, data: None):
        """打烊：写完日记、反思。step 每做完一件就叫一次，网页用它一页一页地演。"""
        self.aside_end()
        one_at_a_time = threading.Lock()

        def close_seat(seat):
            def tell_step(kind, data):              # 写清楚这一步是哪位客人的
                with one_at_a_time:
                    step(kind, {"who": seat.guest.KEY, **data})
            self._close_seat(seat, tell_step)
        with ThreadPoolExecutor(max_workers=len(self.seats)) as pool:     # 每位客人各写各的日记，同时写，不用排队等
            list(pool.map(close_seat, self.seats.values()))
        if self.layer >= 4:                         # 明天白天会碰上什么：来过的每位客人各写一件，先存着，开张时才进日记
            came = [g for g in self.everyone if self.scene.visits.get(g.KEY)]
            daily.plan([lambda g=g: self._plan_day(g) for g in came])      # 在后台写，不让老板等

    def _plan_day(self, guest):
        try:
            seat = self.seats.get(guest.KEY)
            entry = daily.write(guest, seat.diary if seat else Diary(guest), self.scene.night + 1, self.everyone)
        except Exception as error:                  # 断网：明天就平平常常，不影响别的
            entry = None
            self.tell(f"（{guest.NAME}明天的事没写成：{error}）")
        self.trace.event("写白天", night=self.scene.night + 1, guest=guest.KEY, entry=entry)

    def _close_seat(self, seat, step):
        if seat.diary:                              # 还留在最近 10 条里的几轮，也写进日记本
            memory = seat.memory
            while seat.heard:                       # 先写还没记下的旁听
                before = len(seat.heard)
                written = self._write_heard(seat)
                if written:
                    step("日记", written)
                if len(seat.heard) == before:       # 断网，写不进去：别在这里转圈
                    break
            while memory.messages:
                written = self._write_diary(seat, [memory.messages.popleft(), memory.messages.popleft()])
                if written:
                    step("日记", written)
            for meal, score in self.scene.meal_notes(seat.guest):  # 今晚吃了什么、哪道没点老板自己上的、哪道有定制：代码从桌上抄
                seat.diary.add_by_code(self.scene.night, meal, importance=score)
                self.trace.event("代码记日记", night=self.scene.night, guest=seat.guest.KEY, point=meal, importance=score)   # 单独一种，考试的「日记忠不忠实」不用判它
                self.tell(f"  〔日记本 +1（代码从桌上抄的，重要度 {score}）：{meal}〕")
                self.transcript.append(f"> 〔日记本 +1（代码从桌上抄的，重要度 {score}）：{meal}〕\n")
                step("日记", {"text": meal, "importance": score, "by": "代码"})
        if seat.impression:                         # 第 4 层：打烊后，回想今晚，改写「我对老板的看法」
            step("反思中", {})
            with ThreadPoolExecutor(max_workers=2) as pool:     # 想老板和想旁边那位，两件事互不相干，同时想
                others = pool.submit(self._reflect_others, seat)
                step("反思", self._reflect(seat))
                for page in others.result():
                    step("眼里", page)

    def _reflect_others(self, seat):
        """回想今晚也在店里的别的客人，改写「我眼里的他／她」。"""
        pages = []
        for other in self._others(seat):
            who = self._call(seat, other)
            try:
                new, dropped = seat.regard.reflect(other.guest, who, self.scene.night, seat.diary.entries,
                                                   len(self.scene.together(seat.guest, other.guest)), seat.diary.vectors)
            except Exception as error:                  # 断网：这一页今晚不改，日记和对老板的看法不受影响
                self.tell(f"（{seat.guest.NAME}眼里的{other.guest.NAME}没写成：{error}）")
                continue
            self.trace.event("眼里", night=self.scene.night, guest=seat.guest.KEY, about=other.guest.KEY, page=new, dropped=dropped)
            if new:
                self.tell(f"\n〔{seat.guest.NAME}眼里的{who}：{new['算什么']}〕")
                for x in new["看法"]:
                    self.tell(f"  - {x['一句']}（根据：{x['根据']}）")
            pages.append({"about": other.guest.KEY, "new": new})
        return pages

    def _reflect(self, seat):
        name, night = seat.guest.NAME, self.scene.night
        new, dropped, change = seat.impression.reflect(night, seat.diary.entries,
                                                       len(self.scene.visits.get(seat.guest.KEY, [])), seat.diary.vectors)
        self.trace.event("反思", night=night, guest=seat.guest.KEY, impression=new, dropped=dropped, change=change)
        if new:
            self.tell(f"\n〔反思：{name}对老板的看法〕")
            for item in new["看法"]:
                self.tell(f"  - {item['一句']}（根据：{item['根据']}）")
        else:
            self.tell("\n〔反思：今晚没有改看法〕")
        for item in dropped:
            self.tell(f"  〔没收：{item.get('一句') or item.get('事')}（根据对不上）〕")
        if change:
            for deed in change["老板做的事"]:
                self.tell(f"  〔老板做的事 · {deed['类别']}：{deed['事']}（根据：{deed['根据']}）〕")
            a, b = change["信任"]
            self.tell(f"  〔信任：第 {a} 档 → 第 {b} 档（见过几次定的上限：第 {change['上限']} 档）〕")
        return {"new": new, "change": change}

    def save_log(self, log_dir):
        log_file = log_dir / f"{datetime.now():%m%d-%H%M%S}-L{self.layer}.md"
        log_file.parent.mkdir(parents=True, exist_ok=True)
        log_file.write_text("\n".join(self.transcript), encoding="utf-8")
        return log_file

    def diary_size(self):
        return sum(len(s.diary.entries) for s in self.seats.values() if s.diary)
