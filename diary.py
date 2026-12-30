# 第 2 层记忆：每位客人自己的「日记本」（动态经历）。
# 被挤出最近 10 条的那一轮对话，交给「记录员」写成一条要点，存进日记本。
# 日记本存在 saves/ 文件夹里，关掉程序也不会丢，第二晚还能读出来。
# 第 3 层加了两样：记录员写要点时顺手打「重要度」；每条要点再算一个向量，给检索用。
# 12 月 19 日：考试发现记录员常把「紧张」「讨厌」丢掉，所以写明要留下哪几样（像人记要点），
# 再加上「她会留意什么」（每个角色在 npcs/ 里写 NOTICES）：不完美可以有，但要是设计出来的，不能是随机的。
# 同一天小测又发现：规则里举的例子词（「累」）会被照抄成编造，所以心情不再举例，只说「照抄对话里那个词」；
# 40 字是上限不是目标（先留重点，再说短）；用了他/她，代码让它重写一次。
# 12 月 21 日凶老板测试：一轮里只有「上菜」和「喝口汤」，记录员被要求一定写一条，就凭空编了「老板养的狗阿黄去年走了」，
# 重要度也没打出来。先试过让它写「无」（这一轮不进日记本），团团说人脑不会这样：喝了口汤也记得，只是不重要。
# 所以改成：每轮都记，小事照实写、打低分（以后第 5 层的遗忘会让它们先淡掉）；不许补这一轮没有的内容；
# 重要度没打出来（格式乱了，那句也常常不靠谱），就让它按格式再写一次。
import json
import os
import re
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from llm import chat, embed
from retrieval import as_line

# 考试（eval/exam.py）会设 AFTERHOURS_SAVES，把存档放进临时文件夹，不碰你自己的 saves/
SAVE_DIR = Path(os.environ.get("AFTERHOURS_SAVES") or Path(__file__).parent / "saves")

# 打重要度的标准：记录员写日记时打分、给旧日记补分、考试时 OpenAI 交叉检查，都用这一段，保证尺子是同一把。
# 只定尺子的两头（1 分、10 分），中间不写数字范围：写了模型会往那个数字上靠（锚定效应），分数就拉不开了。
# 12 月 19 日团团玩的时候发现：老板讲自己的喜好只打了 2 分，所以加了「认识这个人」那一句。
# 12 月 29 日：团团觉得别人对他们好应该记得深，加了「花了心思」那一句（下雨留伞从 3 分左右到 4～7 分，平常上菜还是 1～2 分）。
IMPORTANCE_SCALE = """站在{name}自己的角度，这件事对她有多重要。
1 分是完全日常的小事（比如付了饭钱），10 分是会记很久的大事（比如有人知道了她最在乎的秘密）。
别人为{name}花了心思（记得她说过的、替她想到了、照她说的去做了），她会记很久，哪怕事情很小；平常的客气、上菜不算。
老板或别的客人讲他们自己的事，是{name}在认识这个人，比日常小事重要。具体多重要，看这件事对他们之间的关系有多大意义。"""

RECORDER = """你是记录员，替{name}记日记。{name}是这样的人：{about}

下面是{name}和小馆老板的一轮对话。请输出两行：
第一行：把这一轮写成{name}日记里的一条要点。
- 用{name}自己的口吻，「我」就是{name}。
- 一句话，最多 40 个字。像人记事一样记要点，原话不用照抄，但对话里有的这几样一定要留下：
  · 谁说了自己有什么心情：照抄对话里那个词，再写为什么。对话里没人说出口的心情，不要写；
  · 关于人的事实：名字、喜欢和讨厌的、家人、宠物、经历；
  · 约定和计划（比如「下次」「明天」）。
- {name}会特别留意：{notices}。这一轮里有这些，要记下来。
- 这一轮还有别的事时，客套话、点菜和上菜的过程可以省掉。不写感想。
- 一定要留下的都留下以后，没别的要紧事，就不用写满 40 个字。
- 对菜的评价（味道、和以前比怎样）值得记。
- 动作里看得出态度、心情或决定的（不吃、推开、拒绝、把钱留下），和话一样要记。
- 这一轮只有点菜、平常吃喝的动作或一句客套，就照实写这件小事。
- 提到老板就写「老板」，不要用「他」「她」。对话里老板说的「我」，指的是老板自己。
- 只写对话里真的有的，不要补充、不要猜。
第二行：重要度：一个 1 到 10 的整数。""" + "\n" + IMPORTANCE_SCALE

# 旁听（12 月 28 日加，小白来了以后）：老板和别的客人说话，坐在旁边的人也记一条。
# 和上面用同一份规则，只换开头，再说清楚「我」是谁、这话不是跟我说的。
def recorder_for(heard, whisper, aside=False):
    text = RECORDER
    if aside:        # 老板去后厨时，两位客人自己聊的一段
        text = text.replace("下面是{name}和小馆老板的一轮对话。", "下面是{name}和小馆里另一位客人（{other}）聊的一段话，老板去后厨了，没听见。")
        text = text.replace("最多 40 个字", "最多 80 个字").replace("不用写满 40 个字", "不用写满").replace("这一轮", "这一段")
        text = text.replace("第二行：重要度", "- 写清楚哪句是{name}自己说的、哪句是{other}说的，别记反。一件事是谁告诉谁的，也别弄反。提到{other}就写「{other}」，提到自己写「我」。\n"
                                            "- 话里提到第三个人、东西或地方，写清楚是谁、是什么，不要写「他」「她」「它」「那个人」「那件事」。\n第二行：重要度")
    elif heard:
        text = text.replace("下面是{name}和小馆老板的一轮对话。", "下面是老板和{other}的一轮对话，{name}坐在旁边听见了，自己没有说话。")
        text = text.replace("第二行：重要度", "- 这不是跟{name}说的话。写成「听见老板跟{other}说……」这样，写清楚是谁说的、说的是谁的事：老板，还是{other}。\n"
                                            "- 话里的「我」「你」指的是老板和{other}，都不是{name}。\n"
                                            "- 提到{other}就写「{other}」。话里提到第三个人、东西或地方，也写清楚是谁、是什么，"
                                            "不要写「他」「她」「它」「那个人」「那件事」。话里看不出是谁的，就照话里的叫法写。\n第二行：重要度")
    elif whisper:
        text = text.replace("第二行：重要度", "- 这一轮是老板小声跟{name}说的，别的客人听不见。要点里写明「老板小声跟我说」。\n第二行：重要度")
    return text


# 给旧日记补分数用：一次把很多条送去打分，省得一条调用一次
SCORER = """{name}是这样的人：{about}
下面是{name}日记里的几条要点，每条前面有编号。给每条打一个 1 到 10 的重要度。
""" + IMPORTANCE_SCALE + """
每行输出「编号：分数」，不要输出别的。"""


class Diary:
    def __init__(self, guest):
        self.name = guest.NAME
        self.about = guest.ABOUT
        self.rewrites = []                                         # 用了他/她、被要求重写的：（重写前，重写后）
        self.notices = getattr(guest, "NOTICES", "和自己有关的事")   # 她会留意什么：每个角色不一样
        self.file = SAVE_DIR / f"{guest.KEY}_diary.json"
        self.vec_file = SAVE_DIR / f"{guest.KEY}_vectors.json"   # 向量很长，单独放一个文件
        # 每一条是一个小字典：第几晚、要点、重要度（1～10）
        self.entries = json.loads(self.file.read_text(encoding="utf-8")) if self.file.exists() else []
        # vectors[i] 是 entries[i] 的向量
        self.vectors = json.loads(self.vec_file.read_text()) if self.vec_file.exists() else []

    def _place(self, entry, vector):
        """把一条放回它该在的位置：同一晚里，按事情发生的先后排（at：今晚第几句）。
        12 月 30 日加：旁听的攒 3 轮就写，自己聊的要超过 5 轮才写，后厨聊的当场就写。以前写好了直接接在最后，先后就乱了。
        只在同一晚里往前挪，以前几晚的编号不变，看法的「根据」（记的是第几条）不会对错。"""
        i = len(self.entries)
        while entry.get("at") and i and self.entries[i - 1]["night"] == entry["night"] and (self.entries[i - 1].get("at") or 0) > entry["at"]:
            i -= 1
        self.entries.insert(i, entry)
        self.vectors.insert(i, vector)

    def record(self, night, round_messages, heard=None):
        """记录员：把一轮对话（玩家一句 + 客人一句）写成一条要点，顺手打重要度，存进日记本。"""
        point, importance = self.write_point(round_messages, heard)
        if not point:                          # None：两次都没写出来；""：这一轮没什么可记
            return point, None
        vector = embed([point])[0]             # 先算向量再一起存：中间断网也不会只存一半
        at = round_messages[0].get("at")
        self._place({"night": night, "text": point, "importance": importance, **({"heard": heard} if heard else {}), **({"at": at} if at else {})}, vector)
        self.save()
        return point, importance

    def record_aside(self, night, other, chunks, number, at=None):
        """两位客人自己聊的：几段一起写，写好了再按先后存。chunks 里每段是一串 (说话的人, 说的话)。"""
        def write(chunk):
            lines = [{"role": "aside", "who": who, "content": text} for who, text in chunk]
            return self.write_point(lines, other)
        with ThreadPoolExecutor(max_workers=4) as pool:
            points = [(p, i) for p, i in pool.map(write, chunks) if p]
        if not points:
            return []
        new = [{"night": night, "text": p, "importance": i, "with": other, "aside": number, **({"at": at} if at else {})} for p, i in points]
        vectors = embed([p for p, _ in points])
        for entry, vector in zip(new, vectors):
            self._place(entry, vector)
        self.save()
        return new

    def add_by_code(self, night, text, importance, at=None):
        """不经过记录员，由代码直接记一条（比如打烊时从桌上抄下今晚吃了什么）。代码抄的，不会编。"""
        self._place({"night": night, "text": text, "importance": importance, "by": "代码", **({"at": at} if at else {})}, embed([text])[0])
        self.save()

    def write_point(self, round_messages, heard=None):
        """只让记录员写要点、打分，不存、不算向量。记录员小测（eval/quick.py）直接用这一步。"""
        talk = "\n".join(
            f"{m.get('who') or ('老板' if m['role'] == 'user' else heard or self.name)}：{m['content']}" for m in round_messages)
        rules = recorder_for(heard, any(m["content"].startswith("（小声") for m in round_messages),
                             aside=any(m["role"] == "aside" for m in round_messages))
        messages = [{"role": "system", "content": rules.format(name=self.name, about=self.about, notices=self.notices, other=heard)},
                    {"role": "user", "content": talk}]
        room = 2000      # 记录员动笔前会先想一想，想的也算字数。以前一轮只给 800，偶尔想完就没字数写了，这一轮就没记上（12 月 28 日改）
        point, importance, answer = self._ask_recorder(messages, room)
        if point and (point.strip("。. ") == "无" or importance is None):
            # 写了「无」，或者格式乱了（重要度没打出来，那句也常常不靠谱）：按格式再写一次
            messages += [{"role": "assistant", "content": answer},
                         {"role": "user", "content": "请按两行的格式重新写：第一行是这一轮的要点，只写这一轮里真有的事，"
                                                     "小事也照实写；第二行是重要度。"}]
            point, importance, answer = self._ask_recorder(messages, room)
        if point and re.search("(?<![吉其])他|她", point):      # 「吉他」「其他」不算，12 月 28 日修
            # 规则里写了不用他/她，模型还是会漏。代码管流程：查到了就让它重写一次
            messages += [{"role": "assistant", "content": answer},
                         {"role": "user", "content": "这条用了「他」或「她」，读的人分不清是谁。把这一句重新写一遍："
                                                     f"{self.name}写「我」，老板写「老板」，别的人写名字，让每个人是谁都一看就懂，"
                                                     "读起来要通顺。还是按两行的格式输出。"}]
            fixed, fixed_importance, _ = self._ask_recorder(messages, room)
            self.rewrites.append((point, fixed))       # 记下重写前后，小测要拿出来给人读
            if fixed:
                point, importance = fixed, fixed_importance or importance
        return point, importance

    def _ask_recorder(self, messages, room=2000):
        answer = chat(messages, temperature=0.3, max_tokens=room, who="记录员")
        lines = [line.strip() for line in answer.splitlines() if line.strip()]
        if not lines:
            return None, None, answer
        point = re.sub(r"^(第一行|我|要点)[:：]\s*", "", lines[0])      # 12-21：偶尔会写成「我：……」
        same_line = re.search(r"\s*重要度[:：]?\s*(\d+)\s*$", point)   # 模型偶尔把分数写在同一行
        if same_line:
            point = point[:same_line.start()]
        # 分数在第二行；写在同一行的，就用同一行的（12 月 19 日修：以前这里会变成 None）
        score = re.search(r"\d+", " ".join(lines[1:])) or (same_line and re.search(r"\d+", same_line.group(1)))
        importance = min(10, max(1, int(score.group()))) if score else None
        return point, importance, answer

    def backfill(self):
        """第 3 层之前记的日记没有重要度和向量，这里一次补齐。返回补了几条。"""
        missing = [i for i, e in enumerate(self.entries) if e.get("importance") is None]
        for _ in range(3):                      # 一次送太多条，模型会漏打几条，所以每次 10 条，漏的再补
            todo = [i for i in missing if self.entries[i].get("importance") is None]
            for start in range(0, len(todo), 10):
                batch = todo[start:start + 10]
                numbered = "\n".join(f"{i}：{self.entries[i]['text']}" for i in batch)
                answer = chat([{"role": "system", "content": SCORER.format(name=self.name, about=self.about)},
                               {"role": "user", "content": numbered}], temperature=0.3, max_tokens=2000, who="补分")
                for number, score in re.findall(r"(\d+)\s*[:：]\s*(\d+)", answer):
                    if int(number) in batch:
                        self.entries[int(number)]["importance"] = min(10, max(1, int(score)))
        if len(self.vectors) < len(self.entries):
            self.vectors += embed([e["text"] for e in self.entries[len(self.vectors):]])
        self.save()
        return len(missing)

    def save(self):
        SAVE_DIR.mkdir(parents=True, exist_ok=True)
        self.file.write_text(json.dumps(self.entries, ensure_ascii=False, indent=2), encoding="utf-8")
        self.vec_file.write_text(json.dumps(self.vectors))

    def as_text(self, limit=30):
        # 第 2 层：没有检索，只拿最近 30 条，防止提示词越来越长
        return "\n".join(as_line(e) for e in self.entries[-limit:])
