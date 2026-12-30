# 第 3 层记忆：检索三件套。日记本可以无限长，每次只挑最该想起的几条发给模型。
# 每条日记打三个分，都在 0～1 之间，加起来就是总分：
#   新近度：越近越高。今晚 = 1，每隔一晚淡一点；重要的事淡得慢（第 5 层：遗忘，12 月 29 日加）。
#   重要度：记录员打的 1～10 分，除以 10。
#   相关度：和老板刚说的话意思有多像。过了门槛才算，过得越多分越高。
# 参数都在下面，试玩后可以直接改数字（设计方案「第 3 层」一节写了为什么这么定）。
import math

DECAY = 0.9              # 衰减率：普通的事（重要度 1～5 分）每晚乘 0.9，半衰期（淡到一半）大约 6～7 晚
SLOWER = 1.25            # 重要度从 5 分往上，每高 1 分，半衰期变成 1.25 倍。写成 1 就是以前的「大事小事一样快」
RELEVANCE_FLOOR = 0.3    # 相关度门槛：余弦相似度低于它，就当「不相关」
TOP_K = 8                # 每次挑几条发给模型
LATER_FLOOR = 0.75       # 两条日记像到这个程度，就当成同一件事的「后来」
LATER_MAX = 3            # 最多接几条「后来」


def cosine(a, b):
    """余弦相似度：两个向量方向越一致，分数越高。"""
    dot = sum(x * y for x, y in zip(a, b))
    return dot / math.sqrt(sum(x * x for x in a) * sum(y * y for y in b))


def recency_of(entry, night):
    """这条日记今晚还剩多清楚（0～1）。重要度本身不变，只决定淡得多快；日记也不会被删掉。
    每个角色共用一条公式：重要度是站在各自的角度打的，所以同一件事，在乎的人自然忘得慢。
    小事没有调得更快：试过，小事本来重要度就低，再淡得快等于罚两遍，问「你在这儿吃过什么」反而想不起来。"""
    speed = SLOWER ** -max(0, (entry.get("importance") or 5) - 5)      # 5 分以下 = 1 倍速；8 分约 0.5 倍；10 分约 0.33 倍
    return DECAY ** ((night - entry["night"]) * speed)


def score_all(entries, vectors, query_vector, night):
    """给每条日记打三个分。返回一串小字典，按总分从高到低排好。"""
    raw = [cosine(query_vector, v) for v in vectors]
    best = max(raw, default=0)
    scored = []
    for entry, similarity in zip(entries, raw):
        recency = recency_of(entry, night)
        importance = (entry.get("importance") or 5) / 10       # 没打上分的，当成中间的 5 分
        if best > RELEVANCE_FLOOR and similarity > RELEVANCE_FLOOR:
            relevance = (similarity - RELEVANCE_FLOOR) / (best - RELEVANCE_FLOOR)
        else:
            relevance = 0.0                                     # 没过门槛：不靠相关度挑
        scored.append({"entry": entry, "recency": recency, "importance": importance,
                       "relevance": relevance, "similarity": similarity,
                       "total": recency + importance + relevance})
    return sorted(scored, key=lambda s: s["total"], reverse=True)


def pick(entries, vectors, query_vector, night, k=TOP_K):
    """挑总分最高的 k 条，再按发生的先后排好，读起来像回忆，不像排行榜。"""
    top = score_all(entries, vectors, query_vector, night)[:k]
    order = {id(e): i for i, e in enumerate(entries)}
    return sorted(top, key=lambda s: order[id(s["entry"])])


def later(picked, entries, vectors):
    """挑中的旧事，如果后来还有下文、又没被挑中，就把下文找出来。返回 {旧日记的 id: 后来那条}。
    12 月 29 日加：她只想起「约我明晚去看单子」（重要度 6），没想起单子已经贴好了（重要度 3），就又问了一遍。
    8 条照旧挑，下文是另外接上去的，不会挤掉别的。"""
    if len(vectors) != len(entries):
        return {}
    have, found = {id(s["entry"]) for s in picked}, []
    place = {id(e): i for i, e in enumerate(entries)}
    for s in picked:
        old, i = s["entry"], place[id(s["entry"])]
        after = [(cosine(vectors[i], vectors[j]), e) for j, e in enumerate(entries) if e["night"] > old["night"] and e["text"] != old["text"]]
        close = [(c, e) for c, e in after if c >= LATER_FLOOR]
        if not close or any(id(e) in have for _, e in close):      # 没有下文，或者下文已经想起来了
            continue
        found.append((*max(close, key=lambda x: x[0]), old))
    out = {}
    for _, e, old in sorted(found, key=lambda x: x[0], reverse=True)[:LATER_MAX]:
        if id(e) not in have:                                       # 两件旧事有同一个下文，只接一次
            out[id(old)] = e
            have.add(id(e))
    return out


def as_text(picked, night, after=None):
    """今晚的日记标「今晚」，以前的标「第几晚」。12 月 28 日加：她把今晚的松饼说成了「上回新学的」。"""
    lines = [as_line(s["entry"], night)
             + later_text((after or {}).get(id(s["entry"])), night) for s in picked]
    if any(s["entry"]["night"] == night and not s["entry"].get("day") for s in picked):
        lines.append("标着「今晚」的，就是今晚刚发生的，不是上回。桌上这道菜和日记里今晚的同一道菜，是同一份。")
    return "\n".join(lines)


def as_line(e, night=None):
    """一条日记写成一行。白天自己碰上的事（daily.py）要标出来，免得当成在店里说过的。"""
    when = "今晚" if e["night"] == night else f"第 {e['night']} 晚"
    return f"- {when}{'来之前的白天，你自己碰上的' if e.get('day') else ''}：{e['text']}"


def later_text(entry, night=None):
    return f"（后来，{'今晚' if entry['night'] == night else '第 %d 晚' % entry['night']}：{entry['text']}）" if entry else ""


def as_table(picked):
    """--show 用：把每条的三个分数也打印出来，方便检查为什么挑了它。"""
    lines = ["    总分  新近  重要  相关  日记"]
    for s in sorted(picked, key=lambda s: s["total"], reverse=True):
        lines.append(f"    {s['total']:.2f}  {s['recency']:.2f}  {s['importance']:.2f}  "
                     f"{s['relevance']:.2f}  第 {s['entry']['night']} 晚：{s['entry']['text']}")
    return "\n".join(lines)
