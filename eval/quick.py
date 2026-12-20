# 小测：不重玩五晚，只考一个零件，省钱。
# 现在只有一种：记录员小测。
#   cd ~/Desktop/afterhours && python3 eval/quick.py
#   python3 eval/quick.py --from eval/results/1219-0216     指定用哪次考试录好的对话（默认用最近一次）
#   python3 eval/quick.py --no-judge                        只用代码查，不请裁判（最省钱）
#
# 做法：从一次考试的追踪（trace.jsonl）里拿出记录员当时收到的那几轮对话，
# 交给「现在的」记录员重新写日记。改了记录员的规则，就用这个看改得好不好。
# 结果放在 eval/results/小测-月日-时分/记录员小测.md
import json
import os
import random
import sys
import tempfile
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(Path(__file__).resolve().parent))
os.environ.setdefault("AFTERHOURS_SAVES", tempfile.mkdtemp())      # 不碰你自己的 saves/

import usage                                                        # noqa: E402
from diary import Diary                                             # noqa: E402
from npcs import amei                                               # noqa: E402
from questions import (POINT_LIMIT, RECORDER_KEYS, RECORDER_OTHERS,  # noqa: E402
                       RECORDER_REPEAT)

RESULTS = Path(__file__).parent / "results"


def source_rounds(exam_folder):
    """从那次考试第 3 层第 1 遍的追踪里，拿出记录员收到的每一轮对话。"""
    trace = exam_folder / "runs" / "L3-1" / "trace.jsonl"
    events = [json.loads(line) for line in trace.read_text(encoding="utf-8").splitlines()]
    return [e for e in events if e["kind"] == "记日记"]        # 每条带着当时的对话和当时打的重要度


def code_problems(point):
    problems = []
    if not point:
        return ["空的"]
    if "他" in point or "她" in point:
        problems.append("用了他/她")
    if len(point) > POINT_LIMIT:
        problems.append(f"{len(point)} 字，超过 {POINT_LIMIT}")
    if "重要度" in point:
        problems.append("把重要度写进了正文")
    return problems


def main():
    if "--from" in sys.argv:
        exam = Path(sys.argv[sys.argv.index("--from") + 1]).resolve()
    else:
        exam = max((p for p in RESULTS.iterdir() if (p / "runs" / "L3-1" / "trace.jsonl").exists()),
                   key=lambda p: p.stat().st_mtime)
    folder = RESULTS / f"小测-{datetime.now():%m%d-%H%M}"
    folder.mkdir(parents=True, exist_ok=True)
    os.environ["AFTERHOURS_USAGE"] = str(folder / "用量.jsonl")
    recorded = source_rounds(exam)
    rounds = [e["round"] for e in recorded]
    old_score = {e["round"][0]["content"]: e.get("importance") for e in recorded}   # 上次考试时这一轮打的分
    diary = Diary(amei)
    print(f"记录员小测：用 {exam.name} 录好的 {len(rounds)} 轮对话")

    # 1. 关键的几轮，各重写 RECORDER_REPEAT 次
    key_rows, all_items = [], []
    for key in RECORDER_KEYS:
        found = next((r for r in rounds if r[0]["content"].startswith(key["老板说"])), None)
        if not found:
            key_rows.append((key, None, []))
            continue
        written = [diary.write_point(found) for _ in range(RECORDER_REPEAT)]
        key_rows.append((key, found, written))
        all_items += [(found, p, i) for p, i in written]

    # 2. 随机抽几轮普通的（固定种子，每次抽到的都一样，前后才好比）
    key_starts = tuple(k["老板说"] for k in RECORDER_KEYS)
    others = [r for r in rounds if not r[0]["content"].startswith(key_starts)]
    others = random.Random(19).sample(others, min(RECORDER_OTHERS, len(others)))
    other_rows = [(r, *diary.write_point(r)) for r in others]
    all_items += other_rows

    # 3. 裁判查编造（两个裁判，一次把全部交过去，各 1 次调用）
    judged = {}
    if "--no-judge" not in sys.argv:
        from exam import DIARY_JUDGE, JUDGES, ask                     # 只有要判卷时才用
        items = "\n\n".join(
            f"编号 {i}\n" + "\n".join(f"{'老板' if m['role'] == 'user' else '阿梅'}：{m['content']}" for m in r)
            + f"\n日记：{p}" for i, (r, p, _) in enumerate(all_items))
        for judge in JUDGES:
            answer = ask(judge, DIARY_JUDGE, items) or {}
            for bad in answer.get("不忠实", []):
                judged.setdefault(int(bad.get("编号", -1)), []).append(f"{judge}：{bad.get('问题', '')}")

    # 4. 写结果
    out = [f"# 记录员小测（{datetime.now():%m-%d %H:%M}）", "",
           f"用 `{exam.name}` 第 3 层第 1 遍录好的对话，交给现在的记录员重写。没有重玩，也没有阿梅说话。", "",
           "## 一、关键的几轮：该留下的词留下了没有", "",
           f"| 考的是 | 老板说 | 要留下 | 留下了几次（共 {RECORDER_REPEAT} 次） | 这次打的重要度 | 上次考试打的 |",
           "|---|---|---|---|---|---|"]
    for key, found, written in key_rows:
        kept = sum(all(w in (p or "") for w in key["要留下"]) for p, _ in written)
        out.append(f"| {key['考的是']} | {key['老板说']}…… | {'、'.join(key['要留下'])} | "
                   + (f"{kept}/{RECORDER_REPEAT} | {'、'.join(str(i) for _, i in written)} | "
                      f"{old_score.get(found[0]['content'])}" if found else "这次考试里没找到这一轮 | | ") + " |")
    others_now = [i for _, _, i in other_rows if i]
    others_old = [old_score.get(r[0]["content"]) for r, _, _ in other_rows if old_score.get(r[0]["content"])]
    if others_now:
        out += ["", f"对照：随机抽的 {len(other_rows)} 轮普通的，这次平均 {sum(others_now) / len(others_now):.1f} 分"
                + (f"，上次考试平均 {sum(others_old) / len(others_old):.1f} 分" if others_old else "")
                + "。关键的几轮应该比普通的高，而且几条之间要拉得开。"]
    out += ["", "## 二、每一条日记", "", "| 编号 | 老板说 | 日记 | 重要度 | 代码查出的 | 裁判说不忠实的 |",
            "|---|---|---|---|---|---|"]
    for i, (r, p, imp) in enumerate(all_items):
        out.append(f"| {i} | {r[0]['content'][:20]}…… | {p} | {imp} | {'、'.join(code_problems(p)) or '—'} | "
                   + ("<br>".join(judged.get(i, [])) or "—") + " |")
    n_code = sum(bool(code_problems(p)) for _, p, _ in all_items)
    n_two = sum(len(v) == 2 for v in judged.values())
    out += ["", "## 三、合计", "",
            f"- 日记一共 {len(all_items)} 条；代码查出问题的 {n_code} 条",
            f"- 裁判说不忠实的 {len(judged)} 条，其中两个裁判都这么说的 {n_two} 条" if judged or "--no-judge" not in sys.argv
            else "- 这次没请裁判（--no-judge）",
            "", "## 四、用了他/她、被要求重写的（要人读：通不通顺、人有没有指错）", ""]
    out += [f"- 重写前：{before}<br>重写后：{after}" for before, after in diary.rewrites] or ["这次没有。"]
    out += ["", "## 五、这次花了多少", "", usage.summary(folder / "用量.jsonl")]
    (folder / "记录员小测.md").write_text("\n".join(out), encoding="utf-8")
    print("\n".join(out[6:6 + 4 + len(key_rows)]))
    print(f"\n结果：{folder / '记录员小测.md'}")


if __name__ == "__main__":
    main()
