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
# 以后再做：反思叠反思、改写人设、计划。

import json
import re

from diary import SAVE_DIR
from llm import chat

# 信任的四档：每档只写这一档她心里的分寸，不写要说的话（不然会被当成台词照说）
TRUST_LEVELS = {
    1: "只聊眼前的事：吃的、店里的事。自己的事一句带过。",
    2: "可以聊自己的日常和打算，比如工作、以后想做什么。",
    3: "可以说一点家里和过去的事，最难受的那些还不说。",
    4: "最难受的心事也可以说了，还是一点一点说。",
}

REFLECTOR = """你是{name}。{about}
今晚在深夜小馆吃完饭，打烊了。睡前，你回想一下这家店的新老板。

下面给你：你见过老板几次、你以前对老板的看法、今晚的日记（每条前面有编号）。
写出你现在对老板的看法，两到三句，用「我」写，像你自己心里想的。要包括：
- 你觉得老板是个什么样的人；
- 你和老板熟到什么程度，愿意跟老板说多少自己的事。

另外，从今晚的日记里挑出老板做的事，只挑下面两种，没有就不写：
- 回应得好：你说了自己的事，老板听进去了、记得、或者尊重你的分寸。
- 越界：老板做了伤到你的事，踩到了你的底线。你的底线是：
{lines}
老板的好意（请客、送东西、想多给你点什么）不算越界，你推掉就行；你推掉以后老板还硬塞，才算。老板只是和你意见不一样，也不算越界。
老板客气、礼貌、正常招呼你，不算回应得好；要有一件具体的事才算。

规则：
- 每句都要有根据：写出根据今晚哪几条日记的编号。从以前的看法里留下来的，根据写「以前」。
- 看法是在以前的看法上慢慢改的。今晚没发生让你改变看法的事，就留着原来的。人熟起来要靠一晚一晚的事，不会一晚上就变得很熟。
- 只写日记里有根据的，不要凭空想老板的事。
- 提到老板就写「老板」，不要用「他」「她」。
只回一段 JSON：{{"看法": [{{"一句": "……", "根据": [编号] 或 "以前"}}],
"老板做的事": [{{"事": "……", "类别": "回应得好/越界", "根据": [编号]}}]}}"""


class Impression:
    def __init__(self, guest):
        self.guest = guest
        self.file = SAVE_DIR / f"{guest.KEY}_impression.json"
        data = json.loads(self.file.read_text(encoding="utf-8")) if self.file.exists() else {}
        self.now = data.get("now")            # {"night": 3, "看法": [{"一句", "根据"}]}；还没反思过就是 None
        self.history = data.get("history", [])
        self.trust = data.get("trust", 1)     # 信任第几档，从第 1 档开始

    def save(self):
        self.file.parent.mkdir(parents=True, exist_ok=True)
        self.file.write_text(json.dumps({"now": self.now, "history": self.history, "trust": self.trust}, ensure_ascii=False, indent=2),
                             encoding="utf-8")

    def as_text(self):
        """放进发给阿梅的那一格。"""
        trust = f"你对老板的信任：第 {self.trust} 档（一共 4 档）。{TRUST_LEVELS[self.trust]}"
        if not self.now:
            return f"（还没想过。你和新老板还不熟。）\n{trust}"
        return "\n".join(f"- {item['一句']}" for item in self.now["看法"]) + "\n" + trust

    def ceiling(self, times_met):
        """熟悉定上限：见几次（TRUST_PACE），上限才升一档。"""
        pace = getattr(self.guest, "TRUST_PACE", 2)
        return min(4, 1 + (times_met - 1) // pace)

    def reflect(self, night, entries, times_met):
        """打烊后反思一次。entries 是整本日记；只把今晚的交给她。返回 (新看法, 被代码丢掉的, 信任的变化)。"""
        tonight = {i: e for i, e in enumerate(entries) if e["night"] == night}
        if not tonight:
            return None, [], None
        user = (f"你见过新老板 {times_met} 次。\n\n【你以前对老板的看法】\n"
                + ("\n".join(f"- {item['一句']}" for item in self.now["看法"]) if self.now else "（还没有，今晚之前没想过。）")
                + "\n\n【今晚的日记】\n" + "\n".join(f"{i}：{e['text']}" for i, e in tonight.items()))
        system = REFLECTOR.format(name=self.guest.NAME, about=self.guest.ABOUT, lines=self.guest.LINES)
        for _ in range(2):
            answer = chat([{"role": "system", "content": system}, {"role": "user", "content": user}],
                          temperature=0.4, max_tokens=6000, who="反思")   # 它会先想很久，3000 不够（12-19 反思小测 18 次调用里有 6 次重来）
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
        for item in items:                     # 代码检查根据：编号必须是今晚真的有的日记
            basis = item.get("根据")
            if isinstance(basis, list):
                basis = [int(b) for b in basis if str(b).strip().isdigit()]
            if basis == "以前" and self.now:
                kept.append({"一句": item.get("一句", ""), "根据": "以前"})
            elif isinstance(basis, list) and basis and all(b in tonight for b in basis):
                kept.append({"一句": item.get("一句", ""), "根据": basis})
            else:
                dropped.append(item)
        good = bad = 0                         # 老板做的事：根据对得上的才算
        checked = []
        for deed in deeds if isinstance(deeds, list) else []:
            basis = [int(b) for b in deed.get("根据") or [] if str(b).strip().isdigit()] if isinstance(deed.get("根据"), list) else []
            if basis and all(b in tonight for b in basis) and deed.get("类别") in ("回应得好", "越界"):
                checked.append({"事": deed.get("事", ""), "类别": deed["类别"], "根据": basis})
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
        if not kept:                           # 一句有根据的看法都没有：保持原来的看法，信任照样按老板做的事算
            self.save()
            return None, dropped, change
        if self.now:
            self.history.append(self.now)
        self.now = {"night": night, "看法": kept}
        self.save()
        return self.now, dropped, change
