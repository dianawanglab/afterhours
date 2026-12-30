# 每晚带一件新鲜事来（12 月 29 日和团团一起定的）。
# 为什么要有：日记和看法每晚都在长，可是两晚之间什么都没发生，客人聊来聊去是那几件旧事。
# 怎么做：打烊后，替每位来过的客人写一件「明天白天」会碰上的小事，先存着；下一晚开张时，放进他自己的日记（标「白天」）。
#   今晚没来的客人也照样过日子，所以也写。第一次来之前不写。
#   代码管：朝哪个方向写（轮着来，不会天天是同一种）、不提老板和别的客人、不写钱和粉丝的数目、大事不许发生。
#   模型管：写什么。写完再让模型对照人设和日记查一遍，对不上就重写，三次都不行，这一天就平平常常，没有新鲜事。
# 每个角色在 npcs/ 里写两样：DAY_THREADS（慢慢往前走的事）、DAY_LIMITS（只能由剧情决定、不许随便发生的大事）。
# 没有哪篇论文是一模一样的。参考：Generative Agents 的角色每天有计划；Drama Llama 把大事交给作者写的触发条件。
import json
import random
import re
import threading

import diary as diary_file
import retrieval
from llm import chat, embed
from prompt import past_text

ANGLES = [
    "你一直在做的那件事，今天往前挪了一点点",
    "你一直在做的那件事，今天碰上一个小难处，还没解决",
    "干活的时候，一个陌生人或者熟面孔的人说了什么、做了什么",
    "今天不太顺的一件小事",
    "今天让你心情好了一点的小事",
]
SEQUEL = "以前白天碰上的哪件事，今天有了下文"
IMPORTANCE_MAX = 6       # 白天的都是小事：分太高，会一直压着和老板的回忆

WRITER = """替{name}想一件今天白天碰上的小事。晚上去小馆吃饭时，{name}也许会说起，也许不会。

【{name}是谁】
{persona}

【慢慢往前走的事】
{threads}

写的时候：
- 今天这件事是：{angle}。
- 用「我」写，「我」就是{name}。写清楚碰上了什么、后来怎么样了，像记日记，一两句，最多 60 个字。
- 要具体，像{name}这样过日子的人真会碰上的。小事就好，不用有意义。
- 发生在去小馆之前。不要提到小馆、老板、别的客人。
- 要和人设、日记对得上，别人怎么称呼{name}，也要合{name}的年龄和是男是女。日记里说好今天要做的事，不要写成做了，也不要写成没做。
- 以前白天的事写过的，不换个说法再写一遍。
- 不写存了多少钱、欠多少钱、有多少粉丝这种数目。
- 这些是大事，今天不会发生：{limits}
- 别人就写清楚是谁，不用「他」「她」。
只回一段 JSON：{{"事": "……", "重要度": 1 到 10 的整数}}
重要度：""" + diary_file.IMPORTANCE_SCALE

CHECKER = """下面是{name}的人设、最近的日记，和刚写好的「今天白天的一件小事」。查一查这件小事能不能发生。

【人设】
{persona}

【最近的日记】
{diary}

【今天白天的小事】
{event}

有下面任何一种，就是不行：
- 和人设或日记说的对不上（时间、地点、有没有这样东西、做没做过）；
- 别人对{name}的称呼，和{name}的年龄、是男是女对不上，哪怕是认错了、叫错了；
- 等于发生了这些大事里的一件：{limits}
- 替日记里约好的事写了结果。
只是没提过的新的小细节，不算对不上。
只回一段 JSON：{{"行": true 或 false, "为什么": "一句话"}}"""


def file_of(guest):
    return diary_file.SAVE_DIR / f"{guest.KEY}_day.json"


def problem(text, names):
    """代码查得出来的毛病。没毛病返回空的。"""
    if not text or len(text) > 80:
        return "没写，或者太长了"
    if "小馆" in text or any(n in text for n in names):
        return "提到了小馆、老板或者别的客人"
    if re.search("(?<![吉其])他|她", text):
        return "用了「他」或「她」，看不出是谁"
    if re.search(r"(粉丝|存款|攒了|欠|债|播放|点赞)[^，。；]{0,6}[\d一二两三四五六七八九十百千万]|[\d一二两三四五六七八九十百千万]+[^，。；]{0,3}(粉丝|播放|点赞)", text):
        return "写了钱或者粉丝的数目"
    return ""


def _json(answer):
    found = re.search(r"\{.*\}", answer or "", re.S)
    try:
        data = json.loads(found.group()) if found else None
    except json.JSONDecodeError:
        data = None
    return data if isinstance(data, dict) else {}


_writing = []            # 正在后台写的几件


def plan(jobs):
    """打烊后在后台写，不让老板等。jobs：一串不带参数的函数，每位客人一个。"""
    for job in jobs:
        t = threading.Thread(target=job)
        t.start()
        _writing.append(t)


def wait(seconds=None):
    """等后台写完，最多等几秒。没赶上的，那天就当平平常常：存的文件对不上晚数，之后也不会用。"""
    for t in _writing:
        t.join(seconds)
    _writing[:] = [t for t in _writing if t.is_alive()]


def write(guest, diary, night, everyone):
    """替他写第 night 晚之前的那个白天。写好先存成文件，开张时才放进日记。返回这件事；没写成返回 None。"""
    place = file_of(guest)                   # 先记住存哪：后台写着的时候，老板可能换了另一份存档
    before = [e for e in diary.entries if e.get("day")]
    last = before[-1]["day"] if before else ""
    angle = random.choice([a for a in ANGLES + ([SEQUEL] if before else []) if a != last])
    names = ["老板"] + [n for g in everyone if g.KEY != guest.KEY for n in (g.NAME, g.CALLED)]
    recent = "\n".join(retrieval.as_line(e) for e in diary.entries[-20:]) or "（还没有）"
    asked = [{"role": "system", "content": WRITER.format(name=guest.NAME, persona=guest.PERSONA + "\n\n" + past_text(guest, 4), threads=guest.DAY_THREADS,
                                                         limits=guest.DAY_LIMITS, angle=angle)},
             {"role": "user", "content": "【以前白天的事】\n" + ("\n".join(retrieval.as_line(e) for e in before[-6:]) or "（还没有）")
                                         + f"\n\n【最近的日记】\n{recent}"}]
    for _ in range(3):
        answer = chat(asked, temperature=0.9, max_tokens=6000, who="白天")
        data = _json(answer)
        text = str(data.get("事") or "").strip()
        wrong = problem(text, names)
        if not wrong:
            seen = _json(chat([{"role": "user", "content": CHECKER.format(name=guest.NAME, persona=guest.PERSONA + "\n\n" + past_text(guest, 4), diary=recent, event=text,
                                                                          limits=guest.DAY_LIMITS)}], temperature=0, max_tokens=6000, who="白天检查"))
            wrong = "" if seen.get("行") is True else str(seen.get("为什么") or "没查成")
        if not wrong:
            score = str(data.get("重要度", ""))
            entry = {"night": night, "text": text, "importance": min(IMPORTANCE_MAX, max(1, int(score))) if score.isdigit() else 3, "day": angle}
            place.write_text(json.dumps({"entry": entry, "vector": embed([text])[0]}, ensure_ascii=False), encoding="utf-8")
            return entry
        asked += [{"role": "assistant", "content": answer or "（空）"}, {"role": "user", "content": f"这件事不行：{wrong}。换一件，还是按那个 JSON 格式写。"}]
    place.unlink(missing_ok=True)
    return None


def arrive(guest, diary, night):
    """开张：把存着的那件事放进他的日记。不是给今晚的（比如换了存档），就不要。"""
    try:
        kept = json.loads(file_of(guest).read_text(encoding="utf-8"))
        entry, vector = kept["entry"], kept["vector"]
    except (OSError, ValueError, KeyError):
        return None
    file_of(guest).unlink(missing_ok=True)
    if entry["night"] != night:
        return None
    diary.entries.append(entry)
    diary.vectors.append(vector)
    diary.save()
    return entry


def today(diary, night):
    """今天白天那件事，没有就是 None。"""
    return next((e for e in diary.entries if e.get("day") and e["night"] == night), None) if diary else None
