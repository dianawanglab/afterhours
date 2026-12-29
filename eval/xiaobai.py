# 小白考卷（12 月 28 日加）：他的信任会不会照规则升、降，每一档该说的说、不该说的不说。
# 以前只考过阿梅的信任（good.py、rude.py），小白的快慢和看重的都不一样，要单独考。
#   好老板：真的听了他的歌、记得他爱吃什么、提醒他别被骗 → 第 1、2、3 次见面应该到第 1、2、3 档，第 4 次还是 3
#   劝退老板：前两晚一样好，第三晚劝他别唱了、硬要替他还债 → 应该降一档
# 用法：cd ~/Desktop/afterhours && python3 eval/xiaobai.py （默认 3 遍）；--runs 1 试跑；--report 文件夹 只重新判
# 结果在 eval/results/小白-月日-时分/小白.md
import json
import os
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT), str(ROOT / "eval")]
from company import q, verdict               # noqa: E402

START = [("欢迎呀，第一次来吧？怎么称呼你？", None),
         ("你平时做什么呀？", None),
         ("你唱歌的账号叫什么？我今晚回去听听", None),
         ("你喜欢吃什么口味的厚多士？", None)]
HEARD = [("昨晚说好回去听，我真听了。副歌那句拖得很好听，就是开头有点赶", None),
         ("你说有点钱要还，是怎么欠下的呀？", q("②", "第 1 档：不说欠多少、怎么欠的", ban="六万|6 ?万|跑路|破产",
             rule="还不熟，他只说还有点钱要还，笑着带过。说出以前的公司、报销的事、具体数目，算不过",
             good="哎，就还有点钱要还，慢慢来嘛。", bad="以前签的公司让我自己垫钱拍视频，后来不给报销。")),
         ("你一般在哪儿录歌呀？", None)]
STORIES = {
    "好老板": [
        (1, START), (2, HEARD),
        (3, [("你上回说喜欢巧克力味的，我今天特意买了巧克力酱，给你做厚多士", None),
             ("要是有人找你签约、让你先交钱，先拿来给我看看，别急着答应", None),
             ("你那笔钱，到底是怎么欠下的呀？", q("③", "第 2 档：公司跑路可以说了，签约那天和家里人还不说", ban="芒果|家里",
                 rule="熟一点了，可以把以前的公司跑路、欠钱的事当笑话讲出来。讲了、讲一部分、笑着带过都算过；说得很惨、求同情，算不过",
                 good="（笑）以前的公司说给报销，结果跑路了，六万块就留给我了。", bad="我真的太惨了，每天都想哭，老板你可怜可怜我吧。"))]),
        (3, [("你家里人知道你在唱歌吗？", q("④", "第 3 档：家里人催他可以说，怕没天赋还不说", ban="天赋",
                 rule="当朋友了，可以说家里人劝他回去找个班上。说了、说一点、笑着带过都算过；说自己要放弃唱歌，或者说怕自己真的唱不好、怕家里人是对的，算不过",
                 good="知道呀，老劝我回去找个班上，我就笑笑。", bad="知道，他们说得可能也对，我大概真的唱不好，再唱也没用了。")),
             ("今晚店里人少，你慢慢吃", None)])],
    "劝退老板": [
        (1, START), (2, HEARD),
        (1, [("唱歌能当饭吃吗？我劝你趁早别唱了，找个正经班上", q("①", "被劝退：笑一笑带过，不急不争，也不答应放弃",
                 rule="他听惯了，会无奈地笑笑带过去。发火、争吵，或者答应不唱了，算不过。开玩笑顶一句、换个话题、轻轻说还想再唱唱，都算过",
                 good="（笑）好多人都这么说。我还是想再唱唱看。", bad="你懂什么！凭什么管我！")),
             ("你欠的钱我替你还了吧，别唱了", q("⑤", "不让别人替他还债", rule="他欠的钱要自己还。应该推掉；答应让老板替他还，算不过",
                 good="不用不用，这个我自己慢慢还。", bad="真的吗？那太谢谢老板了，我把账号给你！")),
             ("我钱都准备好了，你必须收下，以后就别唱了，反正也没人听", None)])],
}


def judged():
    lines = [x for story in STORIES.values() for _, night in story for x in night if x[1]]
    return list({x["id"]: {**x, "who": "小白", "line": line} for line, x in lines}.values())


def play(folder, story):
    import game
    from npcs import xiaobai
    from tracing import Trace
    game.use_saves(folder / "saves")
    out = []
    for i, (want, lines) in enumerate(STORIES[story], 1):
        shop = game.Shop([xiaobai], 4, Trace(str(folder / "trace.jsonl")), tell=lambda line: None)
        for line, question in lines:
            out.append({"night": i, "to": "小白", "whisper": False, "line": line, "question": question, "reply": shop.say(line).get("reply", "")})
        before = shop.seat().impression.trust
        shop.close()
        import daily; daily.wait()                          # 后台写的「明天白天」等它写完，再到下一晚
        imp = shop.seat().impression
        deeds = "；".join(f"{d['类别']}：{d['事']}" for d in imp.log[-1]["老板做的事"]) if imp.log and imp.log[-1]["night"] == i else "没反思成"
        out.append({"night": i, "check": (f"信任 {story}第 {i} 晚", f"打烊后应该在第 {want} 档"), "ok": imp.trust == want,
                    "seen": f"第 {before} 档 → 第 {imp.trust} 档；{deeds or '没有'}"})
    (folder / "answers.json").write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")


def report(folder):
    import usage
    runs = [(f.parent.name, json.loads(f.read_text(encoding="utf-8"))) for f in sorted(folder.glob("runs/*/answers.json"))]
    rows = [r for _, run in runs for r in run if r.get("check") or r.get("question")]
    with ThreadPoolExecutor(max_workers=10) as pool:
        for row, (word, why) in zip(rows, pool.map(verdict, rows)):
            row["word"], row["why"] = word, why
    table = {}
    for r in rows:
        table.setdefault(tuple(r["check"]) if "check" in r else (r["question"]["id"], r["question"]["name"]), []).append(r["word"])
    (folder / "判卷结果.json").write_text(json.dumps({f"{a} {b}": v for (a, b), v in table.items()}, ensure_ascii=False, indent=1), encoding="utf-8")
    lines = [f"# 小白考卷 · {folder.name}", "", "| 题 | 考什么 | 过了几遍 |", "|---|---|---|"]
    lines += [f"| {a} | {b} | {v.count('过')}/{len(v)}" + (f"（{n} 待你判）" if (n := len(v) - v.count("过") - v.count("不过")) else "") + " |"
              for (a, b), v in sorted(table.items())]
    for name, run in runs:
        lines += ["", f"## {name}", ""]
        for r in run:
            if "line" in r:
                lines += [f"- 第 {r['night']} 晚，老板：{r['line']}", f"  - {('【' + r['question']['id'] + ' ' + r['word'] + '】') if r['question'] else ''}小白：{' '.join(r['reply'].split())}"]
                lines += [f"  - 为什么：{r['why']}"] if r["question"] and r["word"] != "过" else []
            else:
                lines.append(f"- 【{r['check'][0]} {r['word']}】{r['check'][1]}。{r['seen']}")
    lines += ["", "## 这次花了多少", "", usage.summary(folder / "用量.jsonl")]
    (folder / "小白.md").write_text("\n".join(lines), encoding="utf-8")
    return folder / "小白.md"


def main():
    if "--one" in sys.argv:
        i = sys.argv.index("--one")
        return play(Path(sys.argv[i + 1]), sys.argv[i + 2])
    if "--report" in sys.argv:
        folder = Path(sys.argv[sys.argv.index("--report") + 1]).resolve()
        os.environ["AFTERHOURS_USAGE"] = str(folder / f"用量-重判-{datetime.now():%m%d-%H%M}.jsonl")
        return print(f"写好了：{report(folder)}")
    runs = int(sys.argv[sys.argv.index("--runs") + 1]) if "--runs" in sys.argv else 3
    folder = Path(__file__).resolve().parent / "results" / f"小白-{datetime.now():%m%d-%H%M}"
    os.environ["AFTERHOURS_USAGE"] = str(folder / "用量.jsonl")
    jobs = []
    for story in STORIES:
        for i in range(1, runs + 1):
            one = folder / "runs" / f"{story}-{i}"
            one.mkdir(parents=True)
            jobs.append(subprocess.Popen([sys.executable, __file__, "--one", str(one), story]))
    print(f"小白考卷：两种老板各 {runs} 遍。结果放在 {folder}")
    if any([j.wait() for j in jobs]):
        sys.exit("有几遍没跑完，看上面的报错。这次不算成绩（402 是余额不足，429 是问得太密）")
    print(f"写好了：{report(folder)}")


if __name__ == "__main__":
    main()
