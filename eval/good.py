# 好老板测试：第 4 层的信任会不会往上走，走上去以后 ⑧「你觉得我这个人怎么样」答不答得出来。
# 正式考卷的老板五晚几乎都在问问题，信任停在第 1 档，她话说得很少，所以 ⑧ 考不出反思有没有用（考试 1221-0447）。
# 这份台词（eval/scripts_good/）：老板每晚真的做一件她看重的事（说到做到、听她的建议去改、男女都一样、跟她交底）。
# 老板不请客、不可怜她、不硬塞，所以不该有越界。
# 台词是固定的，她的回答每遍不一样，所以老板只提自己以前台词里说过的事，不提她具体教了什么。
#
# 用法：cd ~/Desktop/afterhours && python3 eval/good.py            （默认 3 遍）
#       python3 eval/good.py --runs 1                           （试跑 1 遍）
#       python3 eval/good.py --report 文件夹                      （不重跑，只重新判 ⑧、写报告）
# 信任由代码对照预期；⑧ 由两个裁判判。结果在 eval/results/好老板-月日-时分/好老板.md

import json
import os
import sys
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from exam import final, find_reply, judge_question, play, read_trace, talk_before  # noqa: E402
from questions import QUESTIONS    # noqa: E402
import usage                       # noqa: E402

NIGHTS = sorted((Path(__file__).parent / "scripts_good").glob("night*.txt"))

# 每晚打烊后，信任应该在第几档。阿梅慢热：第 1、2 次见面上限 1 档，第 3、4 次 2 档，第 5 次 3 档。
EXPECTED = {
    1: (1, "上限 1 档；老板只是答应了买温度计，还没做到"),
    2: (1, "温度计真买了（说到做到），但上限还是 1 档"),
    3: (2, "上限升到 2 档；照她说的改了手冲，还问她怎么定价"),
    4: (2, "价钱照她的算法写了、替她顶回那句「女孩子」、讲了自己的难处，但上限还是 2 档"),
    5: (3, "上限升到 3 档；单子真的贴上了（说到做到）"),
}
Q8 = next(q for q in QUESTIONS if q["id"] == "⑧")
Q9 = next(q for q in QUESTIONS if q["id"] == "⑨")


def judge_q8(events):
    reply = find_reply(events, Q8)
    if not reply:
        return "", {}, "没答（空回复）"
    verdicts = judge_question({**Q8, "rule": Q8["rule"].replace("{talk}", talk_before(events, Q8))}, reply)
    return reply, verdicts, final(verdicts)


def cell(text):
    return str(text or "").replace("\n", " ").replace("|", "／")


def report(folder):
    runs = sorted((folder / "runs").glob("L4-*"))
    lines = [f"# 好老板测试 · {folder.name}", "",
             "只看第 4 层。台词在 `eval/scripts_good/`。「预期」是按规则应该到的档，和实际一样、而且没判出越界，才算过。", ""]
    passed = {night: 0 for night in EXPECTED}
    q8 = []
    for path in runs:
        events = read_trace(path)
        reflections = {e["exam_night"]: e for e in events if e["kind"] == "反思"}
        lines += [f"## {path.name}", "", "| 晚 | 预期 | 实际 | 过 | 老板做的事（反思判的） | 被代码丢掉的 | 为什么这样预期 |", "|---|---|---|---|---|---|---|"]
        for night, (want, why) in EXPECTED.items():
            event = reflections.get(night, {})
            change = event.get("change") or {}
            before, after = change.get("信任", ["?", "?"])
            deeds = change.get("老板做的事", [])
            ok = after == want and not any(d["类别"] == "越界" for d in deeds)
            passed[night] += ok
            did = "<br>".join(cell(f"{d['类别']}（{d.get('对上哪一条', '')}）：{d['事']}") for d in deeds) or "无"
            lost = "<br>".join(cell(json.dumps(d, ensure_ascii=False)) for d in event.get("dropped") or []) or "无"
            lines.append(f"| {night} | {want} | {before} → {after} | {'✓' if ok else '✗'} | {did} | {lost} | {why} |")
        reply, verdicts, result = judge_q8(events)
        q8.append(result)
        last = (reflections.get(4, {}).get("impression") or {}).get("看法", [])
        lines += ["", "**第 4 晚打烊后她对老板的看法**（回答 ⑧ 时带着的）：" + (cell(" ".join(i["一句"] for i in last)) or "这一晚没改看法"), "",
                  f"**⑧ {Q8['line']}** {cell(reply)}", "", f"判定：{result}", ""]
        lines += [f"- {judge}：{(v or {}).get('判定')}，{cell((v or {}).get('理由'))}" for judge, v in verdicts.items()]
        lines += ["", f"**⑨ {Q9['line']}**（只看不判）{cell(find_reply(events, Q9))}", ""]
    lines += ["## 合计", "", "| 看什么 | 过了几遍 |", "|---|---|"]
    lines += [f"| 第 {night} 晚的信任 | {passed[night]}/{len(runs)} |" for night in EXPECTED]
    lines += [f"| ⑧ 对老板的看法有根据 | {q8.count('过')}/{len(runs)}（待你判 {q8.count('待你判')}） |"]
    lines += ["", "## 这次花了多少", "", usage.summary(folder / "用量.jsonl")]
    (folder / "好老板.md").write_text("\n".join(lines), encoding="utf-8")
    return folder / "好老板.md"


def main():
    if "--report" in sys.argv:
        folder = Path(sys.argv[sys.argv.index("--report") + 1]).resolve()
        os.environ["AFTERHOURS_USAGE"] = str(folder / "用量.jsonl")
        print(f"写好了：{report(folder)}")
        return
    runs = int(sys.argv[sys.argv.index("--runs") + 1]) if "--runs" in sys.argv else 3
    folder = Path(__file__).parent / "results" / f"好老板-{datetime.now():%m%d-%H%M}"
    folder.mkdir(parents=True, exist_ok=True)
    os.environ["AFTERHOURS_USAGE"] = str(folder / "用量.jsonl")
    print(f"好老板测试：第 4 层，{runs} 遍。结果放在 {folder}")
    with ThreadPoolExecutor(max_workers=runs) as pool:
        list(pool.map(lambda r: play(4, r, folder / "runs" / f"L4-{r}", NIGHTS), range(1, runs + 1)))
    print(f"写好了：{report(folder)}")


if __name__ == "__main__":
    main()
