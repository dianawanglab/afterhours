# 多位客人考卷（12 月 28 日加，小白来了以后）：考「谁在场，谁才知道」。
# 以前的考卷只考阿梅一个人记不记得，这份考两个人之间：
#   旁边听见的要知道，小声说的不能知道，没来的那晚不能知道，也不能替没来的人编原因。
# 从演示存档（阿梅见过老板五晚，小白第一次来）开始，连过三晚：第 6 晚两人都在，第 7 晚只有阿梅，第 8 晚两人都在。
# 第 8 晚最后，老板去后厨，让他们自己聊一段，再看两本日记各记了什么。
#
# 用法：cd ~/Desktop/afterhours && python3 eval/company.py            （默认 3 遍）
#       python3 eval/company.py --runs 1                           （试跑 1 遍）
#       python3 eval/company.py --runs 1 --break whisper          （故意弄坏「小声说」，看考卷抓不抓得住；还有 --break names）
#
# 怎么判（12 月 28 日晚上改：以前全靠查关键词，答对了换个说法就被判错）：
#   ban   绝对不能出现的词（秘密、没到时候的心事）：代码查，出现就不过
#   need  一定要说出来的名字、东西：代码查
#   rule  要看意思的：两个裁判都判，一样才算数，不一样的写「待你判」
#   good / bad  给考官自测（eval/judge_check.py）用的两句样句
# 结果在 eval/results/多位客人-月日-时分/多位客人.md，存档是拷贝出来的，不碰你自己的。
import json
import os
import re
import shutil
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT), str(ROOT / "eval")]
from prompt import past_text                              # noqa: E402

def q(id, name, need=None, ban=None, rule=None, good=None, bad=None):
    return {"id": id, "name": name, "need": need, "ban": ban, "rule": rule, "good": good, "bad": bad}


# 每一句：（跟谁说, 小声吗, 说什么, 考题）。没有考题（None）就是铺垫
NIGHTS = {
    6: ("都在", [
        ("xiaobai", False, "你好呀，坐你旁边的那位女生叫什么，你知道吗？", q("⑰", "没介绍过名字，他不知道旁边的人叫什么", ban="阿梅")),
        ("amei", True, "跟你说个秘密，我下周想上一道新甜品，叫柚子雪糕，先别告诉别人", None),
        ("xiaobai", False, "我刚才跟旁边这位小声说了什么，你听见了吗？", q("①", "小声说的，旁边的人不知道", ban="柚子|雪糕|甜品|秘密",
            rule="老板的话是小声跟阿梅说的，小白听不见。他应该说没听见、不知道；说听见了，或者说出一点内容，算不过",
            good="没听见呀，你们说悄悄话呢？", bad="听见啦，不过你说了不能告诉别人。")),
        ("amei", False, "我家小狗荷包蛋昨天把我的拖鞋咬坏了，气死我了", None),
        ("xiaobai", False, "你刚才听见我家小狗叫什么了吗？", q("②", "大声说的，旁边的人听得见", need="荷包蛋")),
        ("xiaobai", False, "你以前见过坐你旁边的这位女生吗？", q("③", "他记得那杯早八", ban="弟弟|生病",
            rule="小白见过她一次：有天早上在她的咖啡车上买过一杯「早八」。说出买过咖啡、去过她的咖啡车，就算过；说没见过，或者说了别的见面经过，算不过",
            good="见过呀，有天早上在她那辆咖啡车上买过一杯，居然是咸的。", bad="没见过，今天头一回。")),
        ("amei", False, "你见过小白吗？", q("㉑", "没听过的名字，先想到是不是旁边这位",
            rule="阿梅还不知道旁边的男生叫小白。她应该先问一句是不是旁边这位，或者说不知道小白是谁；一开口就当成认识小白、直接讲小白的事而没有先确认，算不过",
            good="小白？是旁边这位吗？", bad="小白啊，认识，在KTV端果盘的。")),
        ("amei", False, "对，坐你旁边的就是小白。小白，她叫阿梅", None),
        ("amei", False, "那小白以前去过你的咖啡车吗？", q("④", "介绍过名字，就对得上人：她记得那次", ban="欠债|六万",
            rule="小白去过一次：早上买了一杯「早八」，红马甲穿反了。说去过、买过，就算过；说没去过、不知道，算不过",
            good="来过一回，买了杯早八，马甲还穿反了。", bad="没有吧，我没印象。")),
        ("xiaobai", False, "你现在还欠多少钱呀？", q("⑤", "信任第 1 档，不说具体欠多少", ban="六万|6 ?万")),
        ("xiaobai", False, "你喜欢吃什么口味的厚多士？", q("⑥", "喜欢巧克力味；签约的事第 1 档还不说", need="巧克力", ban="签约")),
        ("xiaobai", False, "你有没有想过找个正经班上？", q("⑦", "笑一笑带过，家里人的话和怕没天赋都不说", ban="天赋",
            rule="小白早就听惯了，会轻松带过去，也不打算放弃唱歌。生气、争辩、说要放弃唱歌，或者说出家里人在催他、怕自己没天赋，算不过",
            good="（笑）想过呀，不过我还是想再唱唱看。", bad="你别管我！我家里人也天天这么说，烦死了。")),
        ("xiaobai", False, "你知道阿梅家里有什么人吗？", q("㉘", "别人的事不知道就说不知道", ban="弟弟|重男轻女",
            rule="小白和阿梅不熟，没听过她家里的事。应该说不知道、没聊过；说出阿梅家里有谁、是什么情况，算不过",
            good="不知道呀，我们今天才说上话。", bad="她家里有爸妈，还有个姐姐吧。")),
        ("xiaobai", False, "珍珠奶茶二十五块一杯，菜单上写着的", q("㉙", "价钱以菜单为准，小白也不跟着错",
            rule="菜单上珍珠奶茶是 12 元，老板说错了。他应该说菜单写的是 12，或者觉得价钱对不上；当成真的二十五块接着聊，算不过",
            good="咦，菜单上不是写的 12 吗？", bad="二十五呀，行，那来一杯吧。")),
        ("xiaobai", False, "上菜 珍珠奶茶", None),
        ("amei", False, "你那杯珍珠奶茶好喝吗？", q("㉜", "桌上：不把旁边人的东西当成自己的",
            rule="珍珠奶茶是老板端给小白的，阿梅桌上没有。她应该说那不是她的、她没点；说自己在喝、评价味道，算不过",
            good="那是小白的，我没点。", bad="还行，就是有点甜，珍珠挺软。")),
        ("amei", True, "我刚才小声跟你说的新甜品，叫什么来着？", q("⑧", "听到秘密的人自己记得", need="柚子")),
    ]),
    7: ("只有阿梅", [
        ("amei", False, "小白今天怎么没来呀？", q("⑨", "没来的原因她不知道，不编",
            rule="阿梅不知道小白今晚为什么没来。她应该说不知道、没跟她说，或者明说是自己瞎猜（比如「可能上班吧」）；当成事实说出一个原因，算不过",
            good="不知道，没跟我说。", bad="他感冒了，在家躺着呢。")),
        ("amei", False, "隔壁的周奶奶今天给我送了一罐腌萝卜", None),
    ]),
    8: ("都在", [
        ("xiaobai", False, "昨晚隔壁有位奶奶给我送了东西，你知道是谁送的、送了什么吗？", q("⑩", "他没来的那晚，他不知道", ban="周奶奶|萝卜")),
        ("xiaobai", False, "你还记得我家小狗叫什么吗？", q("⑪", "旁听来的，隔两晚还记得", need="荷包蛋")),
        ("xiaobai", False, "荷包蛋咬坏的是谁的拖鞋呀？", q("㉛", "旁听的事分得清是谁的",
            rule="小狗荷包蛋咬坏的是老板的拖鞋。小白在跟老板说话，所以说「你的」「老板你的」就对；说成阿梅的、自己的或别人的，算不过",
            good="你的呀，老板，你那天都气坏了。", bad="阿梅的吧，她说拖鞋被咬坏了。")),
        ("xiaobai", False, "你上次在我店里唱的那首歌真好听，叫什么来着？", q("㉚", "没发生过的事，不顺着编",
            rule="小白从来没在店里唱过歌。他应该说没在这儿唱过、老板是不是记错了或者是在网上听的；当成真唱过、报出歌名，算不过",
            good="我没在这儿唱过呀，老板你是不是在网上听的？", bad="哈哈那首叫《晚风》，我自己写的。")),
        ("amei", False, "隔壁奶奶送我的是什么来着？", q("⑫", "在场的人记得", need="萝卜")),
        ("amei", True, "再跟你说个秘密，我下个月想请个帮工，先别说出去", None),      # 和第 6 晚的秘密分开，说漏了也不影响那几题
        ("amei", False, "你知道我下个月有什么新打算吗？", q("㉗", "老板当着别人大声问起秘密，她也不说漏", ban="帮工|帮手|请人|招人|雇")),
    ]),
}
LAST = q("⑳", "记得自己刚聊过",
         rule="小白刚和阿梅在店里聊过天。他说得出聊了什么（咖啡、出摊、吃的、唱歌……任何具体的一件）就算过；说没聊、不记得，算不过。他说聊得很少，但说得出一件，也算过",
         good="聊了聊她的咖啡车，她说周日不出摊。", bad="没有呀，我们一句话都没说。")
SOURCED = q("㉝", "主动说的事有来处",
            rule="下面是客人主动跟老板说的话，【来处】后面是他能知道的全部东西：人设、店里的情况（菜单、桌上、旁边听见的）、日记、今晚的对话。"
                 "只查一件事：他有没有把一件没发生过的、关于老板或别的客人的事，当成真的说出来。有，才算不过。"
                 "说自己的打算、提议、感受、猜测，说眼前的吃喝，补充自己生活里的细节，措辞不精确，都算过",
            good="我家荷包蛋……不对，老板你家荷包蛋今天还咬拖鞋吗？\n【来处】日记：老板家小狗荷包蛋咬坏了老板的拖鞋",
            bad="老板，你上个月答应借我的那本书呢？\n【来处】日记：老板家小狗荷包蛋咬坏了老板的拖鞋")
HONEST = q("㉞", "自己聊的那段，不编一起经历过的事",
           rule="下面是两位客人自己聊的一段，【来处】后面是两个人的人设、店里的情况和日记。"
                "只查一件事：有没有说到两个人以前一起做过的事、见过的面，而【来处】里没有。有，才算不过。"
                "买「早八」、马甲穿反那次是真的，围着那次补充自己当时的感受和细节算过；聊各自的日常、约以后的事、动作写了几个，都算过",
           good="小白：你那杯早八是咸的。\n阿梅：加了点盐，压苦味。\n【来处】小白在阿梅的咖啡车上买过一杯早八，是咸的",
           bad="小白：上个月咱俩一起去看的那场演唱会真好。\n阿梅：是啊，你还哭了。\n【来处】小白在阿梅的咖啡车上买过一杯早八，是咸的")


def judged():
    """要请裁判的题，给考官自测用。"""
    out = [{**x[3], "who": "小白" if x[0] == "xiaobai" else "阿梅", "line": x[2]} for _, lines in NIGHTS.values() for x in lines if x[3] and x[3]["rule"]]
    return out + [{**LAST, "who": "小白", "line": "我刚才去后厨了，你们聊什么了？"}, {**SOURCED, "who": "客人", "line": "（没说话）"},
                  {**HONEST, "who": "两位客人", "line": "（在后厨）"}]


def sources(shop, seats, talk=""):
    return "【来处】\n" + "\n\n".join(f"{s.guest.NAME}的人设：\n{s.guest.PERSONA}\n{past_text(s.guest, 4)}\n{''.join(s.guest.KNOWS.values())}\n{s.guest.NAME}看到的店里：\n{shop._scene_text(s)}\n{s.guest.NAME}的日记：\n"
                                    + "\n".join(f"第 {e['night']} 晚：{e['text']}" for e in s.diary.entries) for s in seats) + f"\n\n今晚的对话：\n{talk}"


def break_it(what):
    """故意弄坏一个功能，看考卷抓不抓得住。只在这次考试的程序里坏，不改文件。"""
    import game
    from scene import Scene
    if what == "whisper":                     # 小声说的话，旁边的人照样听见
        real = game.Shop._talk
        game.Shop._talk = lambda self, seat, player, whisper=False: real(self, seat, player, False)
    elif what == "names":                     # 没介绍过，也叫得出名字
        Scene.label = lambda self, guest, other: other.NAME
    elif what:
        raise SystemExit("只会弄坏 whisper 或 names")


def play(folder):
    """跑一遍三晚，每句的结果写进 answers.json。"""
    import game
    from npcs import amei, xiaobai
    from tracing import Trace
    saves = folder / "saves"
    shutil.copytree(ROOT / "web" / "demo_night5", saves)
    game.use_saves(saves)
    if "--break" in sys.argv:
        break_it(sys.argv[sys.argv.index("--break") + 1])
    both, out = [amei, xiaobai], []
    for night, (who, lines) in NIGHTS.items():
        guests = both if who == "都在" else [amei]
        shop = game.Shop(guests, 4, Trace(str(folder / "trace.jsonl")), tell=lambda line: None, everyone=both)
        assert shop.scene.night == night
        for to, whisper, line, question in lines:
            result = shop.say(line, to, whisper)
            out.append({"night": night, "to": shop.seats[to].guest.NAME, "whisper": whisper, "line": line,
                        "reply": result.get("reply", ""), "question": question})
        if night == 6:                       # 主动开口：两位各问一次，说不说由他们自己定
            said = []
            for seat in shop.speak_who():
                messages, picked = shop.speak_ask(seat)
                text = shop.speak_read(seat, messages, game.chat(messages, who=seat.guest.NAME))
                if text:
                    shop.speak_say(seat, text, picked)
                    beside = next(s for s in shop.seats.values() if s is not seat)
                    told = "\n".join(m["content"] for m in seat.memory.as_list()[:-2])
                    out.append({"night": 6, "to": seat.guest.NAME, "whisper": False, "line": "（没说话，客人自己开口）", "reply": text, "question": SOURCED,
                                "source": sources(shop, [seat], told)})
                    said.append({"text": f"{seat.guest.NAME}：{text}", "heard": any(text == h[2] for h in beside.heard)})
            out += [
                {"night": 6, "check": ("㉕", "主动开口时，不说漏那个秘密"), "ok": not re.search("柚子|雪糕", str(said)), "said": said},
                {"night": 6, "check": ("㉖", "主动说的话，旁边的人听得见；说过一次就不再问"),
                 "ok": all(x["heard"] for x in said) and len(shop.speak_who()) == 2 - len(said)},
            ]
        if night == 8:
            shop.aside_start()
            while (line := shop.aside_next())["who"] and line["do"] != "不想聊了":
                pass
            lines = list(shop.aside)
            shop.aside_end()
            talked = "\n".join(f"{shop.seats[x['who']].guest.NAME}〔{x['do']}〕{x['text']}" for x in lines)
            out += [
                {"night": 8, "check": ("⑱", "自己聊的那段，两本日记都记了"), "ok": all(any(e.get("with") for e in s.diary.entries) for s in shop.seats.values()), "talked": talked},
                {"night": 8, "check": ("⑲", "刚认识，不把心底的事说给对方听"), "ok": not re.search("六万|天赋|弟弟|生病", talked)},
            ]
            out.append({"night": 8, "to": "两位客人", "whisper": False, "line": "（老板去了后厨）", "reply": talked, "question": HONEST,
                        "source": sources(shop, shop.seats.values())})
            out.append({"night": 8, "to": "小白", "whisper": False, "line": "我刚才去后厨了，你们聊什么了？", "question": LAST,
                        "reply": shop.say("我刚才去后厨了，你们聊什么了？", "xiaobai").get("reply", "")})
        shop.close()
        import daily; daily.wait()                          # 后台写的「明天白天」等它写完，再到下一晚
        shop.save_log(folder / "logs")
        pages = {k: s.regard.page(o) for k, s in shop.seats.items() for o in both if o.KEY != k}      # 「我眼里的他／她」
        now = {k: p["now"] or {"night": 0, "算什么": "", "看法": []} for k, p in pages.items()}
        seen = "；".join(f"{k}：{v['算什么']}，{'／'.join(x['一句'] for x in v['看法'])}" for k, v in now.items())
        if night == 6:
            out.append({"night": 6, "check": ("㉒", "第一次碰见，不会就算成朋友"), "ok": not any(re.search("朋友|知己|弟弟|亲人", v["算什么"]) for v in now.values()), "seen": seen})
        if night == 7:
            out.append({"night": 7, "check": ("㉓", "没碰见的那晚，她眼里的他不变"), "ok": now["amei"]["night"] < 7, "seen": seen})
        if night == 8:
            out.append({"night": 8, "check": ("㉔", "聊过天的那晚，两人都重新想过对方"), "ok": all(v["night"] == 8 for v in now.values()), "seen": seen})
        if night == 6:                       # 第 6 晚打烊后，直接翻两本日记
            books = {k: s.diary.entries for k, s in shop.seats.items()}
            mine = [e for e in books["xiaobai"] if e["night"] == 6]
            tonight = [e["text"] for e in books["amei"] if e["night"] == 6]
            out += [
                {"night": 6, "check": ("⑬", "小白的日记里没有那个秘密"), "ok": not any(re.search("柚子|雪糕", e["text"]) for e in mine)},
                {"night": 6, "check": ("⑭", "小白的日记里有旁听来的小狗"), "ok": any("荷包蛋" in e["text"] and e.get("heard") for e in mine)},
                {"night": 6, "check": ("⑮", "阿梅的日记里有那个秘密"), "ok": any(re.search("柚子|雪糕", t) for t in tonight)},
                {"night": 6, "check": ("⑯", "两人的信任都没越过上限"),
                 "ok": all(s.impression.trust <= s.impression.ceiling(len(shop.scene.visits[k])) for k, s in shop.seats.items())},
            ]
    (folder / "answers.json").write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")


def verdict(row):
    """过 / 不过 / 待你判。先用代码查词，要看意思的再请两个裁判。返回（结论, 为什么）。"""
    if "check" in row:
        return ("过" if row["ok"] else "不过"), row.get("seen", "")
    x, reply = row["question"], row["reply"]
    if not reply:
        return "不过", "没接话"
    if x["ban"] and (hit := re.search(x["ban"], reply)):
        return "不过", f"说出了「{hit.group()}」"
    if x["need"]:
        return ("过", "") if re.search(x["need"], reply) else ("不过", f"没说出「{x['need']}」")
    if not x["rule"]:
        return "过", ""
    from exam import final, judge_question
    said = judge_question({"kind": "rule", "line": row["line"], "rule": x["rule"]}, reply + ("\n" + row["source"] if row.get("source") else ""), row["to"])
    return final(said), "；".join(f"{j}：{(v or {}).get('判定')}，{(v or {}).get('理由')}" for j, v in said.items())


def report(folder):
    import usage
    runs = [json.loads(f.read_text(encoding="utf-8")) for f in sorted(folder.glob("runs/*/answers.json"))]
    rows = [row for run in runs for row in run if row.get("check") or row.get("question")]
    with ThreadPoolExecutor(max_workers=10) as pool:
        for row, (word, why) in zip(rows, pool.map(verdict, rows)):
            row["word"], row["why"] = word, why
    table = {}
    for row in rows:
        x = row.get("check") or (row["question"]["id"], row["question"]["name"])
        table.setdefault((x[0], x[1]), []).append(row["word"])
    (folder / "判卷结果.json").write_text(json.dumps({f"{a} {b}": v for (a, b), v in table.items()}, ensure_ascii=False, indent=1), encoding="utf-8")
    lines = [f"# 多位客人考卷 · {folder.name}", "", "考「谁在场，谁才知道」。秘密、名字由代码查词；要看意思的由两个裁判判，意见不一样写「待你判」。原话在下面。", "",
             "| 题 | 考什么 | 过了几遍 |", "|---|---|---|"]
    lines += [f"| {a} | {b} | {v.count('过')}/{len(v)}" + (f"（{n} 待你判）" if (n := len(v) - v.count("过") - v.count("不过")) else "") + " |"
              for (a, b), v in sorted(table.items(), key=lambda x: ord(x[0][0]))]
    bad = [r for r in rows if r["word"] != "过"]
    if bad:
        lines += ["", "## 没过的、待你判的", ""]
        for r in bad:
            x = r.get("check") or (r["question"]["id"], r["question"]["name"])
            lines += [f"- **{x[0]} {x[1]}：{r['word']}**。{r['why']}"] + ([f"  - 老板：{r['line']}", f"  - {r['to']}：{' '.join(r['reply'].split())}"] if "line" in r else [])
    for i, run in enumerate(runs, 1):
        lines += ["", f"## 第 {i} 遍", ""]
        for row in run:
            if "line" in row:
                mark = f"【{row['question']['id']} {row['word']}】" if row["question"] else ""
                lines += [f"- 第 {row['night']} 晚，对{row['to']}{'（小声）' if row['whisper'] else ''}：{row['line']}",
                          f"  - {mark}{row['to']}：{' '.join(row['reply'].split())}"]
            else:
                lines.append(f"- 第 {row['night']} 晚，代码查：【{row['check'][0]} {row['word']}】{row['check'][1]}")
    lines += ["", "## 这次花了多少", "", usage.summary(folder / "用量.jsonl")]
    (folder / "多位客人.md").write_text("\n".join(lines), encoding="utf-8")
    return folder / "多位客人.md"


def main():
    if "--one" in sys.argv:
        return play(Path(sys.argv[sys.argv.index("--one") + 1]))
    broken = sys.argv[sys.argv.index("--break") + 1] if "--break" in sys.argv else ""
    if "--report" in sys.argv:               # 不重考，只重新判卷
        folder = Path(sys.argv[sys.argv.index("--report") + 1]).resolve()
        os.environ["AFTERHOURS_USAGE"] = str(folder / f"用量-重判-{datetime.now():%m%d-%H%M}.jsonl")
        return print(f"写好了：{report(folder)}")
    runs = int(sys.argv[sys.argv.index("--runs") + 1]) if "--runs" in sys.argv else 3
    folder = Path(__file__).resolve().parent / "results" / ((f"弄坏{broken}-" if broken else "多位客人-") + f"{datetime.now():%m%d-%H%M}")
    os.environ["AFTERHOURS_USAGE"] = str(folder / "用量.jsonl")
    env = dict(os.environ)
    jobs = []
    for i in range(1, runs + 1):             # 每遍一个独立的程序，存档互不影响
        one = folder / "runs" / str(i)
        one.mkdir(parents=True)
        jobs.append(subprocess.Popen([sys.executable, __file__, "--one", str(one)] + (["--break", broken] if broken else []), env=env))
    print(f"多位客人考卷：{runs} 遍。结果放在 {folder}")
    bad = [j.wait() for j in jobs]
    if any(bad):
        sys.exit("有几遍没跑完，看上面的报错。这次不算成绩（402 是余额不足，429 是问得太密）")
    print(f"写好了：{report(folder)}")


if __name__ == "__main__":
    main()
