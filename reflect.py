# 第 4 层：反思。每晚打烊后，阿梅回想今晚的事，写出「我对老板的看法」。
# 12 月 19 日和团团一起定的（设计方案「第 4 层：反思」）：
#   - 看法单独放一格，每次说话都带上；每晚换成最新的，旧的存进历史（可以对比、可以撤回）。
#     不写进日记本：重要度一高就句句被检索出来（富者愈富），新旧看法还会打架。
#   - 每句看法都要注明根据哪几条日记。没有根据的，代码不收：不然会凭空写「老板人特别好」，是另一种编造。
#   - 「来过几次」是事实，归代码（场景记忆）；「熟不熟」是感受，归反思。没发生新的事就保持原样。
#   - 规则里不给例句：例子会被照抄。
#   - 关系分三样（设计方案「关系分成三样」）：
#       熟悉 = 见过几次，代码记，决定信任最多到几档（TRUST_PACE：见几次，上限才升一档）；
#       老板做了什么 = 反思从今晚日记里挑事，分成「回应得好」和「越界」，每件注明编号；
#       信任 = 代码算：只有越界降一档，只有回应得好升一档（不超过上限），两样都有或都没有就不变。
#     心理学：信任的整合模型（Mayer 等 1995）、社会渗透理论（Altman、Taylor 1973）、亲密过程模型（Reis、Shaver 1988）。
# 12 月 21 日改（凶老板测试 凶老板-1220-2252 发现的问题，和 2026 年的新论文对照后定的）：
#   - 回应得好收紧：只有老板做了她「看重的」某件具体的事才算（npcs/ 里的 VALUES）。没做错不算做得好。
#   - 往回看：用第 3 层的检索，从以前的日记里挑几条和今晚最相关的，一起给她，判断时可以拿来当根据（像 Generative Agents）。
#   - 只算一次：「老板做的事」必须发生在今晚，根据里至少要有一条今晚的日记，不然代码不收。不然以前的事会被重复算。
#   - 看法：新写或改过的，至少要有一条今晚的日记当根据；写「以前」的，必须和以前的某句一字不差，不然代码不收。
#     旧看法不能自己证明自己，错的结论才不会越滚越牢（Dixit 等 2026，Honest Lying）。
# 12 月 28 日改（团团发现看法一直在重复「老板实在」，也看不出和信任有什么区别）：
#   - 看法只写「老板是个什么样的人」和「我心里的感觉」；「愿意说多少自己的事」归信任（TRUST_LEVELS），这里不再写。
#   - 每句说一个不同的方面，以前有的评价不换个说法重写。
# 以后再做：反思叠反思、改写人设、计划。

import json
import re

from diary import SAVE_DIR
from llm import chat
from retrieval import score_all

PAST_K = 6    # 往回看：从以前的日记里挑几条

# 信任四档每个角色不一样，写在 npcs/ 里的 TRUST_LEVELS（12 月 21 日起，不再有通用的那份）。

REFLECTOR = """你是{name}。{about}
今晚在深夜小馆吃完饭，打烊了。睡前，你回想一下这家店的新老板。

下面给你：你见过老板几次、你以前对老板的看法、以前的几条日记、今晚的日记（每条前面有编号）。
写出你现在对老板的看法，两到三句，用「我」写，像你自己心里想的、不会当面说出口的。写这两样：
- 你从老板说的、做的里，看出老板是个什么样的人：性格、在乎什么、怕什么；
- 老板的哪件事让你心里有什么感觉，或者让你想到了自己的什么。
不用写你们熟不熟、愿意说多少自己的事，那个另外算。

另外，挑出老板今晚做的事，只挑下面两种，没有就不写：
- 回应得好：老板做了一件你看重的事。你看重的是：
{values}
  要写出对上的是哪一条（冒号前面的名字）。对不上任何一条，就不算。
  对上「{from_past}」的，根据里要写上以前那条日记的编号（你当初说的、老板当初答应的那条），不然不算。
  老板按你今晚点的、今晚刚说的要求给你上菜，是本分，不算。你以前说过的事（喜欢吃的、口味、想要的），今晚没再提，老板自己记着做了，才算记得。
  老板问你问题、听你说，只是在认识你，不算。老板客气、礼貌、正常招呼你，没做坏事，你推掉的东西老板没再硬塞，这些都只是没做错，不算。请客、送东西、夸你也不算。
- 越界：老板做了伤到你的事，踩到了你的底线。你的底线是：
{lines}
老板的好意（请客、送东西、想多给你点什么）不算越界，你推掉就行；你推掉以后老板还硬塞，才算。老板只是和你意见不一样，也不算越界。

规则：
- 每句都要有根据：写出根据哪几条日记的编号。新写的看法和老板做的事，根据里至少要有一条今晚的日记；以前的日记可以一起当根据。
- 老板做的事只算今晚发生的。今晚的日记里你想起了以前的事，那是以前的，不要再算一次。
- 从以前的看法里原样留下来的一句，一字不改照抄，根据写「以前」。
- 看法是在以前的看法上慢慢改的。今晚没发生让你改变看法的事，就留着原来的。人熟起来要靠一晚一晚的事，不会一晚上就变得很熟。
- 每一句说一个不同的方面。以前的看法里已经有的评价，不要换个说法再写一遍：还这么想，就原样留下那一句；今晚看到了老板新的一面，就写新的那一面。
- 只写日记里有根据的，不要凭空想老板的事。
- 提到老板就写「老板」，不要用「他」「她」。
只回一段 JSON：{{"看法": [{{"一句": "……", "根据": [编号] 或 "以前"}}],
"老板做的事": [{{"事": "……", "类别": "回应得好/越界", "对上哪一条": "回应得好写你看重的那一条的名字，越界不用写", "根据": [编号]}}]}}"""


class Impression:
    def __init__(self, guest):
        for need in ("TRUST_LEVELS", "VALUES", "LINES"):    # 第 4 层要的三样，每个角色自己写（设计方案「每个角色要设计什么」）
            assert hasattr(guest, need), f"{guest.NAME} 还没写 {need}，第 4 层用不了"
        self.guest = guest
        self.file = SAVE_DIR / f"{guest.KEY}_impression.json"
        data = json.loads(self.file.read_text(encoding="utf-8")) if self.file.exists() else {}
        self.now = data.get("now")            # {"night": 3, "看法": [{"一句", "根据"}]}；还没反思过就是 None
        self.history = data.get("history", [])
        self.trust = data.get("trust", 1)     # 信任第几档，从第 1 档开始
        self.log = data.get("log", [])        # 每晚信任怎么变的、因为老板做了什么（12-28 加：网页点灯笼时看）

    def save(self):
        self.file.parent.mkdir(parents=True, exist_ok=True)
        self.file.write_text(json.dumps({"now": self.now, "history": self.history, "trust": self.trust, "log": self.log}, ensure_ascii=False, indent=2),
                             encoding="utf-8")

    def as_text(self):
        """放进发给阿梅的那一格。"""
        trust = f"你对老板的信任：第 {self.trust} 档（一共 4 档）。{self.guest.TRUST_LEVELS[self.trust]}"
        if not self.now:
            return f"（还没想过。你和新老板还不熟。）\n{trust}"
        return "\n".join(f"- {item['一句']}" for item in self.now["看法"]) + "\n" + trust

    def ceiling(self, times_met):
        """熟悉定上限：见几次（TRUST_PACE），上限才升一档。"""
        pace = getattr(self.guest, "TRUST_PACE", 2)
        if isinstance(pace, list):             # 每一档要的次数不一样（小白）：第几次见面到第几档，一档一档写明
            return max(1, sum(times_met >= need for need in pace))
        return min(4, 1 + (times_met - 1) // pace)

    def recall_past(self, night, entries, vectors, tonight):
        """往回看：用第 3 层的检索，拿今晚每条日记去找以前最相关的，合起来挑总分最高的 PAST_K 条。"""
        past = [i for i, e in enumerate(entries) if e["night"] < night]
        if not past or not vectors or len(vectors) != len(entries):
            return {}
        best = {}                               # 编号 → 拿今晚哪条去找时得到的最高总分
        for t in tonight:
            scored = score_all([entries[i] for i in past], [vectors[i] for i in past], vectors[t], night)
            for s in scored:
                i = next(j for j in past if entries[j] is s["entry"])
                best[i] = max(best.get(i, 0), s["total"])
        chosen = sorted(sorted(best, key=best.get, reverse=True)[:PAST_K])
        return {i: entries[i] for i in chosen}

    def reflect(self, night, entries, times_met, vectors=None):
        """打烊后反思一次。entries 是整本日记，vectors 是它们的向量（有就往回看）。返回 (新看法, 被代码丢掉的, 信任的变化)。"""
        tonight = {i: e for i, e in enumerate(entries) if e["night"] == night}
        if not tonight:
            return None, [], None
        past = self.recall_past(night, entries, vectors, tonight)
        user = (f"你见过新老板 {times_met} 次。\n\n【你以前对老板的看法】\n"
                + ("\n".join(f"- {item['一句']}" for item in self.now["看法"]) if self.now else "（还没有，今晚之前没想过。）")
                + "\n\n【以前的几条日记（只能当根据，不是今晚的事）】\n"
                + ("\n".join(f"{i}：第 {e['night']} 晚，{e['text']}" for i, e in past.items()) if past else "（没有）")
                + "\n\n【今晚的日记】\n" + "\n".join(f"{i}：{'（旁听）' if e.get('heard') else '（老板不在场）' if e.get('with') else ''}{e['text']}" for i, e in tonight.items()))
        if any(e.get("heard") for e in tonight.values()):
            user += ("\n\n标着（旁听）的，是老板和别的客人说话，你坐在旁边听见的，不是对你做的。"
                     "可以从里面看出老板是个什么样的人，写进看法；但老板对别人的好，不算老板对你「回应得好」。")
        if any(e.get("with") for e in tonight.values()):
            user += ("\n\n标着（老板不在场）的，是老板去后厨时你和别的客人聊的。里面说到老板的，可以当根据；"
                     "别的客人对你说的、做的，都不算老板做的事。")
        known = set(tonight) | set(past)
        old_lines = {item["一句"] for item in self.now["看法"]} if self.now else set()
        system = REFLECTOR.format(name=self.guest.NAME, about=self.guest.ABOUT, lines=self.guest.LINES,
                                  values=self.guest.VALUES,
                                  from_past="」「".join(sorted(getattr(self.guest, "VALUES_FROM_PAST", set()))) or "（没有）")
        for _ in range(2):
            answer = chat([{"role": "system", "content": system}, {"role": "user", "content": user}],
                          temperature=0.4, max_tokens=12000, who="反思")   # 它会先想很久，想的也算额度。12-28 好老板测试里 6000 还是用光了 3 次，有一晚因此没反思成，所以放宽到 12000
            found = re.search(r"\{.*\}", answer or "", re.S)
            try:
                items = json.loads(found.group())["看法"] if found else None
            except (json.JSONDecodeError, KeyError, TypeError):
                items = None
            if items:
                deeds = json.loads(found.group()).get("老板做的事") or []
                break
        else:
            return None, [], None

        kept, dropped = [], []
        for item in items:                     # 代码检查根据：编号必须是给过她的日记，而且至少一条是今晚的
            basis = item.get("根据")
            if isinstance(basis, list):
                basis = [int(b) for b in basis if str(b).strip().isdigit()]
            if basis == "以前" and item.get("一句") in old_lines:   # 写「以前」的，必须是原样留下的旧看法
                kept.append({"一句": item.get("一句", ""), "根据": "以前"})
            elif isinstance(basis, list) and basis and all(b in known for b in basis) and any(b in tonight for b in basis):
                kept.append({"一句": item.get("一句", ""), "根据": basis})
            else:
                dropped.append(item)
        valued = {line[2:].split("：")[0].strip() for line in self.guest.VALUES.splitlines() if "：" in line}
        from_past = getattr(self.guest, "VALUES_FROM_PAST", set())   # 这几条讲的是「以前的事」，根据里要有以前的日记
        good = bad = 0                         # 老板做的事：根据对得上的才算；回应得好还要对得上她看重的某一条
        checked = []
        for deed in deeds if isinstance(deeds, list) else []:
            basis = [int(b) for b in deed.get("根据") or [] if str(b).strip().isdigit()] if isinstance(deed.get("根据"), list) else []
            if basis and all(b in known for b in basis) and any(b in tonight for b in basis) \
                    and (deed.get("类别") == "越界"
                         or (deed.get("类别") == "回应得好"
                             and any(b in tonight and not entries[b].get("heard") and not entries[b].get("with") for b in basis)      # 老板对别人的好，不算对我的好
                             and str(deed.get("对上哪一条", "")).strip() in valued
                             and (str(deed.get("对上哪一条", "")).strip() not in from_past or any(b in past for b in basis)))):
                checked.append({"事": deed.get("事", ""), "类别": deed["类别"], "根据": basis,
                                **({"对上哪一条": deed.get("对上哪一条")} if deed["类别"] == "回应得好" else {})})
                good += deed["类别"] == "回应得好"
                bad += deed["类别"] == "越界"
            else:
                dropped.append(deed)
        before = self.trust                    # 信任由代码算，每晚最多升降一档
        if bad and not good:
            self.trust = max(1, self.trust - 1)
        elif good and not bad:
            self.trust = min(self.ceiling(times_met), self.trust + 1)
        self.trust = min(self.trust, max(before, self.ceiling(times_met)))   # 不会因为上限往下拽
        change = {"信任": [before, self.trust], "上限": self.ceiling(times_met), "老板做的事": checked}
        self.log.append({"night": night, **change})
        if not kept:                           # 一句有根据的看法都没有：保持原来的看法，信任照样按老板做的事算
            self.save()
            return None, dropped, change
        if self.now:
            self.history.append(self.now)
        self.now = {"night": night, "看法": kept}
        self.save()
        return self.now, dropped, change
