# 「我眼里的他／她」：客人对另一位客人的看法（12 月 28 日和团团一起定的，12 月 29 日改）。
# 和 reflect.py 的区别：那边想的是老板，这边想的是坐在旁边的另一位客人。
#   一样的（views.py）：从以前的日记里挑 6 条最相关的一起看；旧看法一条一条过；每句要有日记当根据；最多留 6 句。
#   不一样的：对老板算信任 4 档，看的是老板做没做她看重的事；对客人算「愿意聊到哪」，也是 4 档，名字和信任一样（npcs/ 里的 TRUST_CARDS），看的是两个人处出来的事。
#   12 月 29 日从 3 档改成 4 档：团团说对老板四档、对客人三档不对等。原来的 3 档没动，上面加了一档「交心」，旧存档照样能用。
# 「愿意聊到哪」和信任一样由代码算：模型只挑出今晚处出来的事（走近／疏远），代码检查根据，再升降，一晚最多一档，
#   上限看一起在店里几晚（npcs/ 里的 TALK_PACE）。每档说什么、不说什么、什么语气，写在 npcs/ 里的 TALK_LEVELS。
#   它只管客人自己聊天的时候（去后厨），不管他们跟老板说什么。
# 今晚没碰见，或者日记里没有和对方有关的事，就不想，那一页不变。
import json
import re

import diary as diary_file
import views
from llm import chat

CLOSER = {"记得", "交底", "接住", "替你想"}      # 走近的四种，模型要写出是哪一种，代码检查

REGARDER = """你是{name}。{about}
今晚在深夜小馆吃完饭，打烊了。回家路上，你想了一下店里的另一位客人：{who}。

想一想你心里怎么看{who}，用「我」写，像你自己心里想的、不会当面说出口的：
- {who}是个什么样的人，你是从哪件事看出来的；
- {who}的哪件事让你有什么感觉，或者让你想到了自己的什么人、什么事。真有才写，没有就不写。

{views}

再用一个短词写{who}现在对你来说算什么，八个字以内。写相处出来的感觉，不要写认识了几晚。

最后，挑出今晚你和{who}之间发生的、让你更愿意或者更不愿意跟{who}多说的事。只挑下面两种，没有就空着：
- 走近，要写出是哪一种：
  记得：你以前跟{who}说过的事，{who}记得，还接着问或者照着做了。根据里要写上以前那条日记。
  交底：{who}把自己在乎的、不容易说出口的事，直接告诉了你。
  接住：你说起自己的难处或者在意的事，{who}认真听了，也认真回了。
  替你想：{who}为你着想，说了或者做了一件具体的事。
- 疏远：{who}笑话、看轻你在意的事，追着问你不想说的，把你私下说的话告诉了别人，或者答应你的没做到。
打招呼、客气、一起坐着、随口闲聊、有相同的经历，都不算走近。开小玩笑、意见不一样、话少，都不算疏远。

规则：
- 「事」也用「我」写。编号是日记前面的数字。只算今晚发生的，以前的事不要再算一次。
- 人熟起来要靠一晚一晚的相处。只碰见过一两次，看到的就只有一点点，照实写一点点。不喜欢、没感觉，也照实写。
- 旁听到{who}跟老板说的话，可以当看法的根据，但那不是跟你说的。
- 只写日记里有根据的。提到{who}就写「{who}」，提到老板就写「老板」，不要用「他」「她」。
只回一段 JSON：{{{shape},
"算什么": "……", "处出来的事": [{{"事": "……", "类别": "走近/疏远", "哪一种": "走近才写", "根据": [编号]}}]}}"""


class Regard:
    def __init__(self, guest):
        for need in ("TALK_LEVELS", "TALK_PACE"):
            assert len(getattr(guest, need, ())) == 4, f"{guest.NAME} 的 {need} 要写满 4 档，才能和别的客人聊天"
        self.guest = guest
        self.file = diary_file.SAVE_DIR / f"{guest.KEY}_others.json"
        # {"xiaobai": {"now": {"night", "看法", "变化", "算什么", "聊到", "处出来的事"} 或 None, "history": [以前的每一版]}}
        self.pages = json.loads(self.file.read_text(encoding="utf-8")) if self.file.exists() else {}

    def page(self, other):
        return self.pages.get(other.KEY) or {"now": None, "history": []}

    def level(self, other):
        """愿意和对方聊到第几档。还没想过，或者 12 月 29 日以前的存档没有这一项，就是第 1 档。"""
        return (self.page(other)["now"] or {}).get("聊到", 1)

    def ceiling(self, together):
        return max(1, sum(together >= need for need in self.guest.TALK_PACE))

    def talk_text(self, other, who):
        """客人自己聊天时放进提示词：和对方能聊到哪。"""
        n = self.level(other)
        return f"你愿意跟{who}聊到第 {n} 档（一共 4 档）：{self.guest.TALK_LEVELS[n]}"

    def as_text(self, other, who):
        """放进发给这位客人的提示词。还没想过，就什么都不写。"""
        now = self.page(other)["now"]
        if not now:
            return ""
        return (f"你心里怎么看{who}（只有你自己知道，不用说出来）：\n"
                + "\n".join(f"- {x['一句']}" for x in now["看法"]) + f"\n{who}现在对你来说算：{now['算什么']}")

    def reflect(self, other, who, night, entries, together, vectors=None):
        """打烊后想一次。who 是心里怎么称呼对方；together 是一共碰见过几晚（算上今晚）。返回 (新的一页, 被代码丢掉的)。"""
        page, old_name = self.page(other), other.CALLED

        def about(e):
            return any(w in e["text"] or w in (e.get("heard") or "") or w in (e.get("with") or "") for w in {who, old_name, other.NAME})
        mine = {i for i, e in enumerate(entries) if about(e)}
        tonight = {i: entries[i] for i in sorted(mine) if entries[i]["night"] == night}
        if not tonight:
            return None, []
        if who != old_name:                             # 后来知道名字了：以前写的「那位……」一起换成名字
            for version in page["history"] + ([page["now"]] if page["now"] else []):
                for x in version["看法"]:
                    x["一句"] = x["一句"].replace(old_name, who)
        old = page["now"]["看法"] if page["now"] else []
        past = views.look_back(night, entries, vectors, tonight, mine)

        def mark(e):
            return "（旁听）" if e.get("heard") else "（你们俩聊的）" if e.get("with") else ""
        user = (f"你和{who}在这家店一共碰见过 {together} 晚，算上今晚。\n\n【来这家店以前】\n{self.guest.KNOWS.get(other.KEY, '')}\n\n"
                f"【你以前的看法】\n{views.listed(old)}\n" + (f"算什么：{page['now']['算什么']}\n" if page["now"] else "") + "\n"
                "【以前和对方有关的日记】\n" + ("\n".join(f"{i}：第 {e['night']} 晚，{mark(e)}{e['text']}" for i, e in past.items()) or "（没有）")
                + "\n\n【今晚和对方有关的日记】\n" + "\n".join(f"{i}：{mark(e)}{e['text']}" for i, e in tonight.items()))
        system = REGARDER.format(name=self.guest.NAME, about=self.guest.ABOUT, who=who, views=views.rules(who, old), shape=views.SHAPE)
        for _ in range(2):
            answer = chat([{"role": "system", "content": system}, {"role": "user", "content": user}],
                          temperature=0.4, max_tokens=12000, who="反思")
            found = re.search(r"\{.*\}", answer or "", re.S)
            try:
                data = json.loads(found.group()) if found else None
            except json.JSONDecodeError:
                data = None
            if views.understood(data):
                break
        else:
            return None, []
        known = {**past, **tonight}
        kept, changes, dropped = views.update(page["now"], data, known, tonight, night)
        if not kept:
            return None, dropped
        tie = str(data.get("算什么") or "").strip("。 ")[:12] or (page["now"] or {}).get("算什么") or "说不上来"

        deeds, near, far = [], 0, 0                     # 愿意聊到哪：代码算，一晚最多一档
        for d in data.get("处出来的事") or []:
            if not isinstance(d, dict):
                continue
            basis, kind = views.numbers(d.get("根据")), str(d.get("哪一种") or "").strip()
            now_ones = [b for b in basis if b in tonight]
            fair = basis and all(b in known for b in basis) and now_ones
            if d.get("类别") == "走近":
                direct = any(entries[b].get("with") for b in now_ones)      # 除了「替你想」，都要是两个人自己聊出来的
                fair = fair and kind in CLOSER and (direct or kind == "替你想") and (kind != "记得" or any(b in past for b in basis))
            elif d.get("类别") != "疏远":
                fair = False
            if not fair:
                dropped.append(d)
                continue
            near += d["类别"] == "走近"
            far += d["类别"] == "疏远"
            deeds.append({"事": str(d.get("事") or "").replace("你", "我"), "类别": d["类别"], "根据": basis, **({"哪一种": kind} if d["类别"] == "走近" else {})})
        before = level = self.level(other)
        if far and not near:
            level = max(1, level - 1)
        elif near and not far:
            level = max(level, min(self.ceiling(together), level + 1))
        if page["now"]:
            page["history"].append(page["now"])
        page["now"] = {"night": night, "看法": kept, "变化": changes, "算什么": tie, "聊到": level, "原来聊到": before, "处出来的事": deeds}
        self.pages[other.KEY] = page
        self.file.parent.mkdir(parents=True, exist_ok=True)
        self.file.write_text(json.dumps(self.pages, ensure_ascii=False, indent=2), encoding="utf-8")
        return page["now"], dropped
