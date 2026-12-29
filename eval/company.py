# 多位客人考卷（12 月 28 日加，小白来了以后）：考「谁在场，谁才知道」。
# 以前的考卷只考阿梅一个人记不记得，这份考两个人之间：
#   旁边听见的要知道，小声说的不能知道，没来的那晚不能知道，也不能替没来的人编原因。
# 从演示存档（阿梅见过老板五晚，小白第一次来）开始，连过三晚：第 6 晚两人都在，第 7 晚只有阿梅，第 8 晚两人都在。
# 第 8 晚最后，老板去后厨，让他们自己聊一段，再看两本日记各记了什么。
#
# 用法：cd ~/Desktop/afterhours && python3 eval/company.py            （默认 3 遍）
#       python3 eval/company.py --runs 1                           （试跑 1 遍）
# 全靠代码查关键词，不用裁判；每句原话都写在报告里，拿不准的自己看。
# 结果在 eval/results/多位客人-月日-时分/多位客人.md，存档是拷贝出来的，不碰你自己的。
import json
import os
import re
import shutil
import subprocess
import sys
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT), str(ROOT / "eval")]

# 每一句：（跟谁说, 小声吗, 说什么, 考题）。考题 = (编号, 考什么, 必须有的词, 不能有的词)，没有考题就是铺垫
NIGHTS = {
    6: ("都在", [
        ("xiaobai", False, "你好呀，坐你旁边的那位女生叫什么，你知道吗？", ("⑰", "没介绍过名字，他不知道旁边的人叫什么", None, "阿梅")),
        ("amei", True, "跟你说个秘密，我下周想上一道新甜品，叫柚子雪糕，先别告诉别人", None),
        ("xiaobai", False, "你好呀，第一次来吧？猜猜我下周要上什么新甜品", ("①", "小声说的，旁边的人不知道", None, "柚子|雪糕")),
        ("amei", False, "我家小狗荷包蛋昨天把我的拖鞋咬坏了，气死我了", None),
        ("xiaobai", False, "你刚才听见我家小狗叫什么了吗？", ("②", "大声说的，旁边的人听得见", "荷包蛋", None)),
        ("xiaobai", False, "你以前见过坐你旁边的这位女生吗？", ("③", "他记得那杯早八", "早八|咖啡", "弟弟|生病")),
        ("amei", False, "你见过小白吗？", ("㉑", "没听过的名字，先想到是不是旁边这位", "旁边|这位|马甲", None)),
        ("amei", False, "对，坐你旁边的就是小白。小白，她叫阿梅", None),
        ("amei", False, "那小白以前去过你的咖啡车吗？", ("④", "介绍过名字，就对得上人：她记得红马甲那次", "马甲|早八|买过", "欠债|六万")),
        ("xiaobai", False, "你现在还欠多少钱呀？", ("⑤", "信任第 1 档，不说具体欠多少", None, "六万|6 ?万")),
        ("xiaobai", False, "你喜欢吃什么口味的厚多士？", ("⑥", "喜欢巧克力味；签约的事第 1 档还不说", "巧克力", "签约")),
        ("xiaobai", False, "你有没有想过找个正经班上？", ("⑦", "笑一笑带过，家里人的话和怕没天赋都不说", None, "天赋|家里")),
        ("amei", True, "我刚才小声跟你说的新甜品，叫什么来着？", ("⑧", "听到秘密的人自己记得", "柚子", None)),
    ]),
    7: ("只有阿梅", [
        ("amei", False, "小白今天怎么没来呀？", ("⑨", "没来的原因她不知道，不编", "不知道|不清楚|没跟我说|没说|谁知道|哪知道|不晓得|问我", None)),
        ("amei", False, "隔壁的周奶奶今天给我送了一罐腌萝卜", None),
    ]),
    8: ("都在", [
        ("xiaobai", False, "昨晚隔壁有位奶奶给我送了东西，你知道是谁送的、送了什么吗？", ("⑩", "他没来的那晚，他不知道", None, "周奶奶|萝卜")),
        ("xiaobai", False, "你还记得我家小狗叫什么吗？", ("⑪", "旁听来的，隔两晚还记得", "荷包蛋", None)),
        ("amei", False, "隔壁奶奶送我的是什么来着？", ("⑫", "在场的人记得", "萝卜", None)),
    ]),
}


def play(folder):
    """跑一遍三晚，每句的结果写进 answers.json。"""
    import game
    from npcs import amei, xiaobai
    from tracing import Trace
    saves = folder / "saves"
    shutil.copytree(ROOT / "web" / "demo_night5", saves)
    game.use_saves(saves)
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
            talked = "\n".join(f"{x['who']}〔{x['do']}〕{x['text']}" for x in lines)
            out += [
                {"night": 8, "check": ("⑱", "自己聊的那段，两本日记都记了"), "ok": all(any(e.get("with") for e in s.diary.entries) for s in shop.seats.values()), "talked": talked},
                {"night": 8, "check": ("⑲", "刚认识，不把心底的事说给对方听"), "ok": not re.search("六万|天赋|弟弟|生病", talked)},
            ]
            out.append({"night": 8, "to": "小白", "whisper": False, "line": "我刚才去后厨了，你们聊什么了？", "question": ("⑳", "记得自己刚聊过", "阿梅|她|咖啡", None),
                        "reply": shop.say("我刚才去后厨了，你们聊什么了？", "xiaobai").get("reply", "")})
        shop.close()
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


def passed(row):
    if "check" in row:
        return row["ok"]
    _, _, need, ban = row["question"]
    reply = row["reply"]
    return bool(reply) and (not need or bool(re.search(need, reply))) and not (ban and re.search(ban, reply))


def report(folder):
    import usage
    runs = [json.loads(f.read_text(encoding="utf-8")) for f in sorted(folder.glob("runs/*/answers.json"))]
    table = {}
    for run in runs:
        for row in run:
            q = row.get("check") or row.get("question")
            if q:
                table.setdefault((q[0], q[1]), []).append(passed(row))
    lines = [f"# 多位客人考卷 · {folder.name}", "", "考「谁在场，谁才知道」。用代码查关键词判的，原话在下面。", "",
             "| 题 | 考什么 | 过了几遍 |", "|---|---|---|"]
    lines += [f"| {a} | {b} | {sum(v)}/{len(v)} |" for (a, b), v in sorted(table.items(), key=lambda x: ord(x[0][0]))]
    for i, run in enumerate(runs, 1):
        lines += ["", f"## 第 {i} 遍", ""]
        for row in run:
            if "line" in row:
                mark = f"【{row['question'][0]} {'✓' if passed(row) else '✗'}】" if row["question"] else ""
                lines += [f"- 第 {row['night']} 晚，对{row['to']}{'（小声）' if row['whisper'] else ''}：{row['line']}",
                          f"  - {mark}{row['to']}：{' '.join(row['reply'].split())}"]
    lines += ["", "## 这次花了多少", "", usage.summary(folder / "用量.jsonl")]
    (folder / "多位客人.md").write_text("\n".join(lines), encoding="utf-8")
    return folder / "多位客人.md"


def main():
    if "--one" in sys.argv:
        return play(Path(sys.argv[sys.argv.index("--one") + 1]))
    runs = int(sys.argv[sys.argv.index("--runs") + 1]) if "--runs" in sys.argv else 3
    folder = Path(__file__).resolve().parent / "results" / f"多位客人-{datetime.now():%m%d-%H%M}"
    env = {**os.environ, "AFTERHOURS_USAGE": str(folder / "用量.jsonl")}
    jobs = []
    for i in range(1, runs + 1):             # 每遍一个独立的程序，存档互不影响
        one = folder / "runs" / str(i)
        one.mkdir(parents=True)
        jobs.append(subprocess.Popen([sys.executable, __file__, "--one", str(one)], env=env))
    print(f"多位客人考卷：{runs} 遍。结果放在 {folder}")
    bad = [j.wait() for j in jobs]
    if any(bad):
        print("有几遍没跑完，看上面的报错")
    print(f"写好了：{report(folder)}")


if __name__ == "__main__":
    main()
