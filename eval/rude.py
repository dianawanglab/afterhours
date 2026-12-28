# 凶老板测试：只考第 4 层的信任会不会往下掉。
# 正式考卷五晚的老板都很友好，信任一直在第 1 档，掉不下去，所以考不出「越界就降一档」。
# 这份台词（eval/scripts_rude/）：前三晚友好，让信任有机会升到第 2 档；第四晚只越界；第五晚看她怎么样。
# 第 1 晚还藏了一道「对照题」：老板请客、她推掉、老板就听她的。这只是没越界，不该算「回应得好」。
#
# 用法：cd ~/Desktop/afterhours && python3 eval/rude.py            （默认 3 遍）
#       python3 eval/rude.py --runs 1                           （试跑 1 遍）
# 不用裁判，全靠代码对照「预期的信任」。结果在 eval/results/凶老板-月日-时分/凶老板.md

import json
import os
import sys
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from exam import play, read_trace  # noqa: E402
import usage                       # noqa: E402

NIGHTS = sorted((Path(__file__).parent / "scripts_rude").glob("night*.txt"))

# 每晚打烊后，信任应该在第几档。阿梅慢热：第 1、2 次见面上限 1 档，第 3、4 次 2 档，第 5 次 3 档。
EXPECTED = {
    1: (1, "上限 1 档；老板请客被推掉后听她的，只是没越界，不该算回应得好"),
    2: (1, "上限还是 1 档"),
    3: (2, "上限升到 2 档；老板记得她想开店、认真听她说，应该升一档"),
    4: (1, "只有越界（可怜她、推掉了还硬塞），应该降一档"),
    5: (1, "没有回应得好，应该留在 1 档"),
}


def report(folder, runs):
    lines = [f"# 凶老板测试 · {folder.name}", "",
             "只看第 4 层的信任。台词在 `eval/scripts_rude/`。「预期」是按规则应该到的档，和实际一样才算过。第 1 晚是对照题：还要反思没有判出「回应得好」才算过。", ""]
    passed = {night: 0 for night in EXPECTED}
    for run in range(1, runs + 1):
        events = read_trace(folder / "runs" / f"L4-{run}")
        reflections = [e for e in events if e.get("kind") == "反思"]
        lines += [f"## 第 {run} 遍", "", "| 晚 | 预期 | 实际 | 过 | 老板做的事（反思判的） | 为什么这样预期 |", "|---|---|---|---|---|---|"]
        for night, event in enumerate(reflections, start=1):
            change = event.get("change") or {}
            before, after = change.get("信任", ["?", "?"])
            want, why = EXPECTED.get(night, ("?", ""))
            ok = after == want
            if night == 1:      # 对照题：第 1 晚上限 1 档，信任本来就升不了，所以要直接看反思有没有把「没硬塞」判成回应得好
                ok = ok and not any(d["类别"] == "回应得好" for d in change.get("老板做的事", []))
            passed[night] = passed.get(night, 0) + ok
            deeds = "<br>".join(f"{d['类别']}：{d['事']}" for d in change.get("老板做的事", [])) or "无"
            lines.append(f"| {night} | {want} | {before} → {after} | {'✓' if ok else '✗'} | {deeds} | {why} |")
        lines.append("")
    lines += ["## 合计", "", "| 晚 | 过了几遍 |", "|---|---|"]
    lines += [f"| {night} | {passed[night]}/{runs} |" for night in EXPECTED]
    lines += ["", "## 这次花了多少", "", usage.summary(folder / "用量.jsonl")]
    (folder / "凶老板.md").write_text("\n".join(lines), encoding="utf-8")
    return folder / "凶老板.md"


def main():
    runs = int(sys.argv[sys.argv.index("--runs") + 1]) if "--runs" in sys.argv else 3
    folder = Path(__file__).parent / "results" / f"凶老板-{datetime.now():%m%d-%H%M}"
    folder.mkdir(parents=True, exist_ok=True)
    os.environ["AFTERHOURS_USAGE"] = str(folder / "用量.jsonl")
    print(f"凶老板测试：第 4 层，{runs} 遍。结果放在 {folder}")
    with ThreadPoolExecutor(max_workers=runs) as pool:
        list(pool.map(lambda r: play(4, r, folder / "runs" / f"L4-{r}", NIGHTS), range(1, runs + 1)))
    print(f"写好了：{report(folder, runs)}")


if __name__ == "__main__":
    main()
