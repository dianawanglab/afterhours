# 「我眼里的他／她」：客人对另一位客人的看法（12 月 28 日和团团一起定的）。
# 和 reflect.py 的区别：那边想的是老板，这边想的是坐在旁边的另一位客人。规矩一样：
#   - 每位客人对每位别人各有一页，开头只有那杯咖啡（npcs/ 里的 KNOWS），打烊后根据自己的日记改；
#   - 每句都要写根据哪几条日记，新写的至少有一条今晚的，没有根据的代码不收；
#   - 今晚没碰见，或者日记里没有和对方有关的事，就不想，那一页不变。
# 「算什么关系」由客人自己写一个短词，不打分、不分档：客人之间没有要解锁的东西，熟不熟看相处出来的感觉。
import json
import re

import diary as diary_file
from llm import chat

PAST_K = 8      # 以前和对方有关的日记，最多给最近几条

REGARDER = """你是{name}。{about}
今晚在深夜小馆吃完饭，打烊了。回家路上，你想了一下店里的另一位客人：{who}。

写出你现在心里怎么看{who}，一到三句，用「我」写，像你自己心里想的、不会当面说出口的：
- {who}是个什么样的人，你是从哪件事看出来的；
- {who}的哪件事让你有什么感觉，或者让你想到了自己的什么人、什么事。真有才写，没有就不写。
再用一个短词写{who}现在对你来说算什么，八个字以内。写相处出来的感觉，不要写认识了几晚。

规则：
- 每句都要有根据：写出根据哪几条日记的编号。新写的，根据里至少要有一条今晚的日记。
- 从以前的看法里原样留下来的一句，一字不改照抄，根据写「以前」。还这么想就原样留下，不要换个说法再写一遍。
- 人熟起来要靠一晚一晚的相处。只碰见过一两次，看到的就只有一点点，照实写一点点。不喜欢、没感觉，也照实写。
- 旁听到{who}跟老板说的话，可以当根据，但那不是跟你说的。
- 只写日记里有根据的。提到{who}就写「{who}」，提到老板就写「老板」，不要用「他」「她」。
只回一段 JSON：{{"看法": [{{"一句": "……", "根据": [编号] 或 "以前"}}], "算什么": "……"}}"""


class Regard:
    def __init__(self, guest):
        self.guest = guest
        self.file = diary_file.SAVE_DIR / f"{guest.KEY}_others.json"
        # {"xiaobai": {"now": {"night", "看法", "算什么"} 或 None, "history": [以前的每一版]}}
        self.pages = json.loads(self.file.read_text(encoding="utf-8")) if self.file.exists() else {}

    def page(self, other):
        return self.pages.get(other.KEY) or {"now": None, "history": []}

    def as_text(self, other, who):
        """放进发给这位客人的提示词。还没想过，就什么都不写。"""
        now = self.page(other)["now"]
        if not now:
            return ""
        return (f"你心里怎么看{who}（只有你自己知道，不用说出来）：\n"
                + "\n".join(f"- {x['一句']}" for x in now["看法"]) + f"\n{who}现在对你来说算：{now['算什么']}")

    def reflect(self, other, who, night, entries, together):
        """打烊后想一次。who 是心里怎么称呼对方；together 是一共碰见过几晚（算上今晚）。返回 (新的一页, 被代码丢掉的)。"""
        page, old_name = self.page(other), other.CALLED
        if page["now"] and who != old_name:             # 后来知道名字了：以前写的「那位……」一起换成名字
            for x in page["now"]["看法"]:
                x["一句"] = x["一句"].replace(old_name, who)

        def about(e):
            return any(w in e["text"] or w in (e.get("heard") or "") or w in (e.get("with") or "") for w in {who, old_name, other.NAME})
        mine = {i: e for i, e in enumerate(entries) if about(e)}
        tonight = {i: e for i, e in mine.items() if e["night"] == night}
        if not tonight:
            return None, []
        past = dict([(i, e) for i, e in mine.items() if e["night"] < night][-PAST_K:])
        mark = lambda e: "（旁听）" if e.get("heard") else "（你们俩聊的）" if e.get("with") else ""
        start = self.guest.KNOWS.get(other.KEY, "")
        old = "\n".join(f"- {x['一句']}" for x in page["now"]["看法"]) + f"\n算什么：{page['now']['算什么']}" if page["now"] else "（还没想过。）"
        user = (f"你和{who}在这家店一共碰见过 {together} 晚，算上今晚。\n\n【来这家店以前】\n{start}\n\n【你以前的看法】\n{old}\n\n"
                "【以前和对方有关的日记】\n" + ("\n".join(f"{i}：第 {e['night']} 晚，{mark(e)}{e['text']}" for i, e in past.items()) or "（没有）")
                + "\n\n【今晚和对方有关的日记】\n" + "\n".join(f"{i}：{mark(e)}{e['text']}" for i, e in tonight.items()))
        system = REGARDER.format(name=self.guest.NAME, about=self.guest.ABOUT, who=who)
        old_lines = {x["一句"] for x in page["now"]["看法"]} if page["now"] else set()
        for _ in range(2):
            answer = chat([{"role": "system", "content": system}, {"role": "user", "content": user}],
                          temperature=0.4, max_tokens=8000, who="反思")
            found = re.search(r"\{.*\}", answer or "", re.S)
            try:
                data = json.loads(found.group())
                items, tie = list(data["看法"]), str(data["算什么"]).strip("。 ")
                break
            except (AttributeError, KeyError, TypeError, json.JSONDecodeError):
                continue
        else:
            return None, []
        kept, dropped = [], []
        for x in items:
            line, basis = x.get("一句", ""), x.get("根据")
            if isinstance(basis, list):
                basis = [int(b) for b in basis if str(b).strip().isdigit()]
            if basis == "以前" and line in old_lines:
                kept.append({"一句": line, "根据": "以前"})
            elif isinstance(basis, list) and basis and all(b in mine for b in basis) and any(b in tonight for b in basis):
                kept.append({"一句": line, "根据": basis})
            else:
                dropped.append(x)
        if not kept:
            return None, dropped
        if page["now"]:
            page["history"].append(page["now"])
        page["now"] = {"night": night, "看法": kept, "算什么": tie[:12] or "说不上来"}
        self.pages[other.KEY] = page
        self.file.parent.mkdir(parents=True, exist_ok=True)
        self.file.write_text(json.dumps(self.pages, ensure_ascii=False, indent=2), encoding="utf-8")
        return page["now"], dropped
