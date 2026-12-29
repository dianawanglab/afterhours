# 两种反思共用的部分：对老板（reflect.py）和对另一位客人（regard.py）都用这一份。12 月 29 日和团团一起定的。
#   回看：从以前的日记里挑和今晚最相关的几条（第 3 层的检索，三个分一起算），一起给模型。
#   更新：旧看法一条一条过，不再整页重写。以前每晚只写 3 句，没抄进去的旧看法就悄悄丢了：阿梅对老板写过 14 句，只剩 3 句。
#     还这么想 → 代码原样留下，不用模型抄；更清楚了、不这么想了 → 换成新的一句，要有今晚的日记当根据。
#     模型漏掉没说的，也留着。所以一条看法不会没有原因就消失。
#   上限：最多留 MAX 句。满了，按「重要 + 新近」打分，分最低的先「放下」，记进「变化」，和「不这么想了」分开。
#     重要 = 它根据的日记里最高的重要度；新近 = 上次想起到现在，每晚乘 0.9。和检索日记是同一个道理。
#     先试过只放下最久没想起的：连过九晚，「老板拿我当行家」被「看人累了上热茶」这种小事挤掉了。
#   所以每晚要看的东西是固定的：最多 6 句看法 + 6 条旧日记 + 今晚的日记，过多少晚都不会变多。
# 心理学：同化和顺应（皮亚杰）。放得进原来看法的，让它更清楚；放不进的，才改看法。
import re

from retrieval import DECAY, later, later_text, score_all

PAST_K = 6       # 回看：从以前的日记里挑几条
MAX = 6          # 最多留几句看法
NEW_MAX = 2      # 每晚最多新写几句（第一次想的时候可以 3 句）

RULES = """先看你以前的看法（前面有字母编号），一条一条说现在怎么样：
- 还这么想：今晚没有让你改变它的事。没被今晚的事碰到的，都选这个，「一句」留空。今晚的事又让你想到它，就在根据里写上那条日记的编号。
- 更清楚了：今晚的事说的是同一件事，让你看得更准了。写出更准的一句，代替原来那句，原来的意思要保住。今晚看到的是另一件事，就不要动它，写到「新的」里。
- 不这么想了：今晚的事和它对不上。写出你现在怎么想。
再写新的看法：今晚看到了{who}以前没看到的一面才写，最多 {new} 句，没有就空着。以前的看法里已经有的，不要换个说法再写一遍。看法说的是{who}这个人，哪道菜有没有、今晚点了什么这类一次的小事，不算看法。约好了什么、哪天要做什么，日记会记，也不写进看法。
每句只说一件事，最多 40 个字。「更清楚了」「不这么想了」和新的，都要写出根据哪几条日记的编号，至少有一条是今晚的。"""

SHAPE = '"以前的": [{"编号": "a", "现在": "还这么想/更清楚了/不这么想了", "一句": "", "根据": [编号]}], "新的": [{"一句": "……", "根据": [编号]}]'


def rules(who, old):
    return RULES.format(who=who, new=NEW_MAX if old else 3)


def listed(old):
    return "\n".join(f"{chr(97 + i)}：{x['一句']}" for i, x in enumerate(old)) or "（还没想过。）"


def as_lines(now, history, diary=None):
    """看法放进提示词的样子：第几晚想的，后来有没有下文。12 月 29 日加。
    看法里写着「约明晚写黑板」，过了三晚她还当成明晚，黑板早写好了也接着问。所以标上晚数，再把下文接上（和检索用同一个办法）。"""
    first = {}                              # 每句最早出现在哪一版：那一版写着是第几晚、根据哪几条日记
    for version in [*history, now]:
        for x in version["看法"]:
            first.setdefault(x["一句"], (version["night"], x["根据"]))
    basis = {x["一句"]: [diary.entries[i] for i in numbers(first[x["一句"]][1]) if i < len(diary.entries)] if diary else []
             for x in now["看法"]}
    after = later([{"entry": e} for es in basis.values() for e in es], diary.entries, diary.vectors) if diary else {}
    out = []
    for x in now["看法"]:
        line = x["一句"]
        more = "".join(later_text(after.pop(id(e), None)) for e in basis[line])
        out.append(f"- 第 {first[line][0]} 晚想的：{line}{more}")
    return "\n".join(out)


def numbers(basis):
    return [int(b) for b in basis if str(b).strip().isdigit()] if isinstance(basis, list) else []


def look_back(night, entries, vectors, tonight, among=None):
    """拿今晚每条日记去找以前最相关的，合起来挑总分最高的 PAST_K 条。among：只在这几条里挑（想另一位客人时，只看和对方有关的）。"""
    past = [i for i, e in enumerate(entries) if e["night"] < night and not e.get("day") and (among is None or i in among)]
    if not past or not vectors or len(vectors) != len(entries):
        return {}
    best = {}                               # 编号 → 拿今晚哪条去找时得到的最高总分
    index = {id(entries[i]): i for i in past}
    for t in tonight:
        for s in score_all([entries[i] for i in past], [vectors[i] for i in past], vectors[t], night):
            i = index[id(s["entry"])]
            best[i] = max(best.get(i, 0), s["total"])
    return {i: entries[i] for i in sorted(sorted(best, key=best.get, reverse=True)[:PAST_K])}


def understood(data):
    return isinstance(data, dict) and (isinstance(data.get("以前的"), list) or isinstance(data.get("新的"), list))


def update(now, data, known, tonight, night):
    """按模型说的，一条一条更新。known 是给模型看过的日记 {编号: 日记}。now 是现在这一版（没有就是 None）。返回（新的几句, 变化, 被代码丢掉的）。"""
    old = now["看法"] if now else []
    kept = [{"一句": x["一句"], "根据": "以前", "想起": x.get("想起", now["night"]), "重要": x.get("重要", 5)} for x in old]
    changes, dropped = [], []

    def grounded(basis):                    # 编号都是给过的日记，而且至少一条是今晚的
        return basis and all(b in known for b in basis) and any(b in tonight for b in basis)

    def weight(basis):
        return max(known[b].get("importance") or 5 for b in basis)

    def score(x):
        return DECAY ** (night - x["想起"]) + x["重要"] / 10
    done = set()
    for item in data.get("以前的") or []:
        if not isinstance(item, dict):
            continue
        letter = re.match(r"[a-z]", str(item.get("编号", "")).strip())
        i = ord(letter.group()) - 97 if letter else -1
        if not 0 <= i < len(old) or i in done:
            continue
        done.add(i)
        how, line, basis = item.get("现在"), str(item.get("一句") or "").strip(), numbers(item.get("根据"))
        if how == "还这么想":
            if grounded(basis):
                kept[i].update({"想起": night, "重要": max(kept[i]["重要"], weight(basis))})
        elif how in ("更清楚了", "不这么想了") and line and line != old[i]["一句"] and grounded(basis):
            kept[i] = {"一句": line, "根据": basis, "想起": night, "重要": max(kept[i]["重要"], weight(basis)) if how == "更清楚了" else weight(basis)}
            changes.append({"怎么": how, "原来": old[i]["一句"], "现在": line, "根据": basis})
        elif how != "还这么想":
            dropped.append(item)            # 说要改，又拿不出今晚的根据：旧的照样留着
    have = {x["一句"] for x in kept}
    fresh = 0
    for item in data.get("新的") or []:
        line, basis = (str(item.get("一句") or "").strip(), numbers(item.get("根据"))) if isinstance(item, dict) else ("", [])
        if line and line not in have and grounded(basis) and fresh < (NEW_MAX if old else 3):
            kept.append({"一句": line, "根据": basis, "想起": night, "重要": weight(basis)})
            have.add(line)
            fresh += 1
        elif line:
            dropped.append(item)
    before = {x["一句"] for x in old}
    while len(kept) > MAX:                  # 满了：分最低的先放下（一样的，先放更早的）。今晚的小事分太低，就等于没写
        gone = min(kept, key=score)
        kept.remove(gone)
        if gone["一句"] in before:
            changes.append({"怎么": "放下了", "原来": gone["一句"]})
    return kept, changes, dropped
