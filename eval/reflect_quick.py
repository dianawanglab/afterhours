# 反思小测：不重玩，拿一次考试里已经存好的日记，一晚一晚让阿梅反思，看第 4 层的反思靠不靠谱。
# 用法：python3 eval/reflect_quick.py                 （默认用 eval/results/1219-1613）
#       python3 eval/reflect_quick.py --from 考试文件夹  （要有 runs/*/saves/amei_diary.json）
# 每遍每晚调用一次模型（3 遍 × 4 晚 = 12 次），花费写在报告最后。
# 结果在 eval/results/反思小测-月日-时分/反思小测.md

import json
import os
import sys
import tempfile
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
os.environ["AFTERHOURS_SAVES"] = tempfile.mkdtemp()      # 反思写的看法放临时文件夹，不碰 saves/
sys.path.insert(0, str(ROOT))

import usage                       # noqa: E402
from npcs import amei              # noqa: E402
from reflect import Impression     # noqa: E402

source = Path(sys.argv[sys.argv.index("--from") + 1]) if "--from" in sys.argv else ROOT / "eval/results/1219-1613"
out = ROOT / "eval/results" / f"反思小测-{datetime.now():%m%d-%H%M}"
out.mkdir(parents=True, exist_ok=True)
os.environ["AFTERHOURS_USAGE"] = str(out / "用量.jsonl")

lines = [f"# 反思小测 · {out.name}", "",
         f"用的是 `{source.name}` 里存好的日记，不重玩。每晚打烊后反思一次，见过几次 = 第几晚。", "",
         "信任由代码算：只有越界降一档，只有回应得好升一档（不超过见过几次定的上限），两样都有或都没有就不变。", ""]
for run in sorted((source / "runs").iterdir()):
    entries = json.loads((run / "saves/amei_diary.json").read_text(encoding="utf-8"))
    imp = Impression(amei)
    imp.file = Path(os.environ["AFTERHOURS_SAVES"]) / f"{run.name}_impression.json"
    imp.now, imp.history, imp.trust = None, [], 1
    lines += [f"## {run.name}", "", "| 晚 | 今晚日记（编号：要点） | 看法（根据） | 老板做的事（根据） | 信任 | 被丢掉的 |",
              "|---|---|---|---|---|---|"]
    for night in sorted({e["night"] for e in entries}):
        new, dropped, change = imp.reflect(night, entries, night)
        diary = "<br>".join(f"{i}：{e['text']}" for i, e in enumerate(entries) if e["night"] == night)
        seen = "<br>".join(f"{i['一句']}（{i['根据']}）" for i in (new or {}).get("看法", [])) or "没改"
        deeds = "<br>".join(f"{d['类别']}：{d['事']}（{d['根据']}）" for d in (change or {}).get("老板做的事", [])) or "无"
        trust = f"{change['信任'][0]} → {change['信任'][1]}（上限 {change['上限']}）" if change else "没回"
        lost = "<br>".join(str(d.get("一句") or d.get("事") or d) for d in dropped) or "无"
        lines.append(f"| {night} | {diary} | {seen} | {deeds} | {trust} | {lost} |")
        print(f"{run.name} 第 {night} 晚：信任 {trust}")
    lines.append("")
lines += ["## 这次花了多少", "", usage.summary(out / "用量.jsonl")]
(out / "反思小测.md").write_text("\n".join(lines), encoding="utf-8")
print(f"报告：{out / '反思小测.md'}")
