# 小馆的一晚怎么过：终端版（main.py）和网页版（server.py）共用这一份，规则只写一次。
# 12 月 28 日从 main.py 搬出来的，做的事和以前一样；「显示」交给外面：终端直接打印，网页拿返回值去画。
#   Shop  一家店的一晚：场景记忆、今晚的菜单、坐着哪几位客人
#   Seat  一位客人的座位：她自己的最近 10 条、日记本、对老板的看法。每人一份，互不相干
# 多位客人（12 月 28 日加，小白来了以后）：老板点谁，谁回答；坐在旁边的人听得见，也记进自己的日记（旁听）；
#   小声说的，旁边的人听不见，代码根本不把这句话给他，所以他不可能知道。
import re
import threading
import time
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime

import diary as diary_file
import reflect as reflect_file
import retrieval
import scene as scene_file
from diary import Diary
from llm import chat, embed
from memory import RecentMemory
from menu import dishes_in, menu_text, note_for, pick_tonight
from prompt import build_messages
from reflect import Impression
from scene import FINISH_TAG, Scene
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


HEARD_KEEP = 3      # 旁听的话，最近几轮还记得原话；更早的写进日记本


class Seat:
    def __init__(self, guest, layer):
        self.guest = guest
        self.memory = RecentMemory(max_messages=10, keep_overflow=(layer >= 2))
        self.diary = Diary(guest) if layer >= 2 else None
        self.impression = Impression(guest) if layer >= 4 else None   # 第 4 层：打烊后反思
        self.ordered = set()      # 今晚她说起过的菜（当成她点过的）：分得出哪道是老板没等她点、自己上的
        self.heard = []           # 刚才在旁边听见的几轮：[(跟谁说的, 老板那句, 客人那句), …]
        self.last = None          # 老板最近一句，和说这句之前的对话：网页「尝四层记忆」时拿来重问


class Shop:
    def __init__(self, guests, layer=3, trace=None, tell=print, everyone=None):
        """guests 是今晚来的客人；everyone 是全部客人（有人没来时要用），不写就是只有 guests。"""
        self.guests, self.layer, self.tell, self.everyone = guests, layer, tell, everyone or guests
        self.trace = trace or Trace()
        self.scene = Scene(fresh=(layer == 1))
        self.seats = {g.KEY: Seat(g, layer) for g in guests}
        for seat in self.seats.values():
            if seat.diary and seat.diary.backfill():    # 旧日记没有重要度和向量的，先补上
                self.tell("（给以前的日记补上了重要度和向量）")
        self.tonight = pick_tonight(guests)
        self.scene.start_night(guests)                  # 场景记忆：第几晚 +1，记下谁来了
        self.header = f"第 {layer} 层 · 第 {self.scene.night} 晚"
        self.trace.event("开张", layer=layer, night=self.scene.night, menu=self.tonight)
        names = "、".join(g.NAME for g in guests)
        self.transcript = [f"# 和{names}的对话（{self.header}）{datetime.now():%Y-%m-%d %H:%M}", "",
                           "【今晚的菜单】", menu_text(self.tonight), "", HOW_TO_PLAY, ""]
        for g in guests:
            self.transcript += [g.OPENING, ""]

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
        return dishes_in(" ".join(recent), self.tonight)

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

    def _scene_text(self, seat, whisper=False):
        """店里的情况；有别的客人时，后面再加一段「店里还有谁」。"""
        company = self.scene.company_text(seat.guest, self.everyone, whisper)
        if seat.heard:                              # 旁听的放在前面，不放在最后：离老板那句太近，她会先去接旁边人的话
            company += "\n\n你刚才在旁边听见的（不是跟你说的）：\n" + "\n".join(f"老板对{n}说：{a}\n{n}说：{b}" for n, a, b in seat.heard)
        return self.scene.text_for(seat.guest, self.tonight) + (f"\n\n{company}" if company else "")

    def _now(self, seat, whisper=False):
        """此刻：自己桌上有什么；旁边有别的客人时，再提醒一句这句话是跟谁说的。"""
        names = "、".join(s.guest.NAME for s in self._others(seat))
        # 今晚有小声说过的事：说大声话时，在最后提醒一次。放在前面她偶尔还是会说漏嘴（12-28 考卷第 ⑬ 题）
        secret = names and not whisper and any(m["content"].startswith("（小声") for m in seat.memory.messages)
        hush = f"\n老板小声告诉你的事，{names}还不知道。这一句{names}听得见，所以那件事一个字都不要提，也不要暗示。" if secret else ""
        return self.scene.table_now(seat.guest) + hush + (f"\n老板上面这句是跟你说的，只回答老板这一句。不要转头跟{names}说话，也不用接{names}刚才说的话。" if names else "")

    def _write_heard(self, seat):
        """把旁听的、最早的那一轮写进他自己的日记本。"""
        name, a, b = seat.heard.pop(0)
        try:
            return self._write_diary(seat, [{"role": "user", "content": a}, {"role": "assistant", "content": b}], heard=name)
        except Exception as error:                  # 断网了：放回去，下次再写
            seat.heard.insert(0, (name, a, b))
            self.tell(f"（旁听的这一轮还没记上：{error}）")

    def _talk(self, seat, player, whisper=False):
        guest, scene, memory = seat.guest, self.scene, seat.memory
        whisper = whisper and bool(self._others(seat))      # 店里只有一位客人，就没有小声可言
        said = player                               # 老板的原话：检索和网页用它，不带前面的说明
        if whisper:
            player = f"（小声，只有你听得见）{player}"
        for key, dish in scene.tick():              # 过了一轮：上桌太久的，代码记成吃完（保底）
            self.trace.event("吃完", night=scene.night, guest=key, dish=dish, by="代码保底", ok=True)
            self.tell(f"〔桌上：{dish} 吃完了〕")
        before = memory.as_list()
        memory.add("user", player)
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
            messages = build_messages(guest, memory, self._scene_text(seat, whisper), remembered,
                                      now=self._now(seat, whisper),
                                      impression=seat.impression.as_text() if seat.impression else None)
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
        seat.ordered.update(dishes_in(reply, self.tonight))
        seat.last = {"player": player, "before": before, "reply": reply}
        if not whisper:                             # 旁边的人也听见了；小声说的不给他
            for s in self._others(seat):
                s.heard.append((guest.NAME, player, reply))
        scores = [{"night": s["entry"]["night"], "text": s["entry"]["text"],
                   **{k: round(s[k], 2) for k in ("total", "recency", "importance", "relevance")}} for s in picked]
        self.trace.event("一句", night=scene.night, guest=guest.KEY, player=player, reply=reply,
                         seconds=round(time.time() - started, 1), picked=scores, prompt=messages)
        self.tell(f"\n{guest.NAME}：{reply}")
        to_whom = f"（对{guest.NAME}）" if len(self.seats) > 1 else ""
        self.transcript += [f"**老板**{to_whom}：{player}", "", f"**{guest.NAME}**：{reply}", ""]
        return {"kind": "回话", "player": said, "reply": reply, "picked": scores, "whisper": whisper,
                "heardBy": [] if whisper else [s.guest.NAME for s in self._others(seat)]}

    show = False      # --show：每句都打印检索挑了哪几条

    def _remember(self, seat, player, layer):
        """这一层的她，听到这句话时想得起什么。返回（放进提示词的文字，检索挑中的几条）。"""
        diary = seat.diary
        if layer <= 1:
            return None, []
        if layer == 2:
            return diary.as_text(), []
        if not diary.entries:                       # 日记本还是空的（第一晚刚开张）：没东西可比，不用算向量
            return "", []
        # 检索：用老板刚说的这句，去日记本里找最该想起的几条
        picked = retrieval.pick(diary.entries, diary.vectors, embed([player])[0], self.scene.night)
        if self.show and picked:
            self.tell(retrieval.as_table(picked))
        return retrieval.as_text(picked, self.scene.night), picked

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
        reply = chat(build_messages(guest, recent, scene_text, remembered, now=self._now(seat),
                                    impression=seat.impression.as_text() if layer >= 4 and seat.impression else None))
        return {"layer": layer, "question": question, "reply": FINISH_TAG.sub("", reply).strip(),
                "recent": len(recent.as_list()),
                "diary": 0 if layer == 1 else min(30, len(seat.diary.entries)) if layer == 2 else len(picked)}

    # ---- 打烊 ----
    def close(self, step=lambda kind, data: None):
        """打烊：写完日记、反思。step 每做完一件就叫一次，网页用它一页一页地演。"""
        one_at_a_time = threading.Lock()

        def close_seat(seat):
            def tell_step(kind, data):              # 写清楚这一步是哪位客人的
                with one_at_a_time:
                    step(kind, {"who": seat.guest.KEY, **data})
            self._close_seat(seat, tell_step)
        with ThreadPoolExecutor(max_workers=len(self.seats)) as pool:     # 每位客人各写各的日记，同时写，不用排队等
            list(pool.map(close_seat, self.seats.values()))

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
            step("反思", self._reflect(seat))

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
