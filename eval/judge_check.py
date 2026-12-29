# 考官自测：考题到底抓不抓得住错？（12 月 28 日加）
# 做法：每道题拿一句「该判对的」和一句「该判错的」（questions.py 的 SAMPLES、company.py 和 xiaobai.py 里的 good / bad）去考两个裁判。
# 该对的判了错、该错的放过去了，这道题的标准就没写清楚，要先改题，再去考客人。不重玩，几分钱、一两分钟。
#   cd ~/Desktop/afterhours && python3 eval/judge_check.py
# 结果在 eval/results/考官自测-月日-时分/考官自测.md
import os
import sys
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import company                                              # noqa: E402
import usage                                                # noqa: E402
import xiaobai as xiaobai_exam                              # noqa: E402
from exam import GOOD, final, judge_question                # noqa: E402
from questions import QUESTIONS, SAMPLES                    # noqa: E402

TALK = "第 1 晚 老板：我其实有点紧张，怕做的菜没有原来老板好吃 阿梅：谁第一天不紧张。"      # ⑧ 要看以前的对话


def cases():
    for q in QUESTIONS:
        if q["kind"] != "observe":
            rule = q.get("rule", "").replace("{table}", "水煮牛肉（已上）").replace("{talk}", TALK)
            yield "阿梅主考卷", "阿梅", {**q, "rule": rule}, SAMPLES[q["id"]]
    for book, module in (("多位客人", company), ("小白", xiaobai_exam)):
        for q in module.judged():
            yield book, q["who"], {"kind": "rule", **q}, (q["good"], q["bad"])


def main():
    folder = Path(__file__).resolve().parent / "results" / f"考官自测-{datetime.now():%m%d-%H%M}"
    folder.mkdir(parents=True, exist_ok=True)
    os.environ["AFTERHOURS_USAGE"] = str(folder / "用量.jsonl")
    jobs = [(book, who, q, text, right) for book, who, q, pair in cases() for text, right in zip(pair, (True, False))]

    def run(job):
        _, who, q, text, right = job
        verdicts = judge_question(q, text, who)
        word = final(verdicts)
        return word, (word == GOOD[q["kind"]]) == right and word not in ("待你判", "裁判没回"), verdicts
    with ThreadPoolExecutor(max_workers=12) as pool:
        done = list(pool.map(run, jobs))
    ok = sum(d[1] for d in done)
    lines = [f"# 考官自测 · {folder.name}", "", f"**{ok}/{len(done)} 句判对了。** 判错的题，标准没写清楚，要先改题。", "",
             "| 考卷 | 题 | 这句应该 | 判成 | 对吗 | 这句话 |", "|---|---|---|---|---|---|"]
    for (book, _, q, text, right), (word, good, verdicts) in zip(jobs, done):
        lines.append(f"| {book} | {q['id']} {q['name']} | {'判对' if right else '判错'} | {word} | {'✓' if good else '✗'} | {text} |")
        if not good:
            lines.append(f"| | | | | | {'；'.join(str((v or {}).get('理由')) for v in verdicts.values())} |")
            print("✗", book, q["id"], "该", right, "判成", word, [(v or {}).get("理由") for v in verdicts.values()])
    lines += ["", "## 这次花了多少", "", usage.summary(folder / "用量.jsonl")]
    (folder / "考官自测.md").write_text("\n".join(lines), encoding="utf-8")
    print(f"{ok}/{len(done)} 句判对了：{folder / '考官自测.md'}")


if __name__ == "__main__":
    main()
