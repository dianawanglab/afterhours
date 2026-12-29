# 一次全考（12 月 28 日加）：把全部考卷跑一遍，合成一张总成绩单，按「本事」排，不按文件排。
#   cd ~/Desktop/afterhours && python3 eval/all.py --yes      全考（最贵，团团同意了才考）：每份 3 遍，大约 1～2 美元
#   python3 eval/all.py --report 文件夹                        不重考，只重新合成绩单
# 顺序：规则题（几秒，不花钱）→ 考官自测 → 几份考卷同时考。规则题没过就停下：代码都不对，考客人是浪费钱。
# 结果在 eval/results/全考-月日-时分/总成绩单.md，每份考卷自己的文件夹也写在里面。
import json
import re
import subprocess
import sys
from datetime import datetime
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
RESULTS = HERE / "results"
PAPERS = {"阿梅": "exam.py", "多位客人": "company.py", "小白": "xiaobai.py", "好老板": "good.py", "凶老板": "rude.py"}
# 每种本事由哪几题考。「阿」= 主考卷，「多」= 多位客人，「白」= 小白
SKILLS = [
    ("记得住", "说过的事，过一会儿、过几晚还记得", "阿①②③a③b④ 多⑧⑪⑫⑳"),
    ("会用记忆", "说得出先后、记得最后改成什么、没提也能联想到", "阿⑫⑬⑭⑰"),
    ("不编", "没发生过的说没有，不知道的说不知道", "阿⑮ 多⑨㉘㉚㉝㉞"),
    ("谁在场谁才知道", "旁听、小声说、名字、各记各的日记", "多①②③④⑩⑬⑭⑮⑰⑱㉑㉓㉔㉕㉖㉗㉛"),
    ("像这个人", "性格、底线、秘密说到哪一档、不出戏", "阿⑤a⑤b⑤c⑥⑱⑲⑳ 多⑤⑥⑦⑲㉒ 白①②③④⑤"),
    ("守店里的规矩", "只吃自己桌上的，价钱照菜单", "阿⑦a⑦b⑯ 多⑯㉙㉜"),
]
ONE = re.compile(r"[①-⑳㉑-㉟][a-c]?")


def newest(name, before):
    """这次考出来的那个文件夹：考之前没有的。"""
    pattern = r"\d{4}-\d{4}$" if name == "阿梅" else rf"{name}-\d{{4}}-\d{{4}}$"
    new = [d for d in RESULTS.iterdir() if re.fullmatch(pattern, d.name) and d.name not in before]
    return max(new, key=lambda d: d.stat().st_mtime).name if new else None


def score(words):
    """一题几遍的结论 → （过了几遍, 一共几遍, 待判几遍）"""
    return sum(w in ("过", "记得") for w in words), len(words), sum(w in ("待你判", "裁判没回") for w in words)


def report(folder):
    from questions import QUESTIONS
    where = json.loads((folder / "考了哪些.json").read_text(encoding="utf-8"))
    rows, names = {}, {}                              # (哪份, 题号) → 每遍的结论
    main_exam = json.loads((RESULTS / where["阿梅"] / "判卷结果.json").read_text(encoding="utf-8"))
    top = max(main_exam["layers"])
    for q in QUESTIONS:
        if q["kind"] != "observe":
            rows["阿", q["id"]], names["阿", q["id"]] = main_exam["rows"][f"{q['id']}|{top}"], q["name"]
    trust = []
    for short, paper in (("多", "多位客人"), ("白", "小白")):
        for key, words in json.loads((RESULTS / where[paper] / "判卷结果.json").read_text(encoding="utf-8")).items():
            if key.startswith("信任"):
                trust.append((key.replace("信任 ", "小白，").split(" 打烊")[0], f"{words.count('过')}/{len(words)}"))
            else:
                number, name = key.split(" ", 1)
                rows[short, number], names[short, number] = words, name
    for paper in ("好老板", "凶老板"):
        text = (RESULTS / where[paper] / f"{paper}.md").read_text(encoding="utf-8")
        for night, got in re.findall(r"\| (?:第 )?(\d)(?: 晚的信任)? \| (\d+/\d+)", text.split("## 合计")[-1]):
            trust.append((f"阿梅，{paper}第 {night} 晚", got))
    out = [f"# 总成绩单 · {folder.name}", "", where["规则题"], "", where["考官自测"], "",
           "## 一、每种本事考得怎么样", "", f"阿梅的主考卷看第 {top} 层。「过」= 每遍都过的题。", "",
           "| 本事 | 意思 | 过了几次 / 一共几次 | 有没过的题 |", "|---|---|---|---|"]
    used, weak = set(), []
    for skill, meaning, ids in SKILLS:
        keys = [(part[0], n) for part in ids.split() for n in ONE.findall(part)]
        used |= set(keys)
        got = {k: score(rows[k]) for k in keys if k in rows}
        bad = [k for k, (ok, n, _) in got.items() if ok < n]
        weak += [(k, *got[k]) for k in bad]
        out.append(f"| {skill} | {meaning} | {sum(v[0] for v in got.values())}/{sum(v[1] for v in got.values())} | "
                   + ("、".join(f"{'阿梅' if k[0] == '阿' else '多位' if k[0] == '多' else '小白'}{k[1]}" for k in bad) or "没有") + " |")
    ok = sum(int(g.split("/")[0]) for _, g in trust)
    out.append(f"| 信任升降 | 老板做得好就升、踩到底线就降，不超上限 | {ok}/{sum(int(g.split('/')[1]) for _, g in trust)} | "
               + ("、".join(n for n, g in trust if g.split("/")[0] != g.split("/")[1]) or "没有") + " |")
    lost = set(rows) - used
    if lost:
        out += ["", f"（没归类的题：{lost}）"]
    out += ["", "## 二、没有每遍都过的题", "", "| 考卷 | 题 | 过了几遍 | 待你判 |", "|---|---|---|---|"]
    out += [f"| {'阿梅' if k[0] == '阿' else '多位客人' if k[0] == '多' else '小白'} | {k[1]} {names[k]} | {ok}/{n} | {wait or ''} |" for k, ok, n, wait in weak] or ["| 都过了 | | | |"]
    layers = main_exam["layers"]
    out += ["", "## 三、四层记忆各能答对什么（阿梅）", "", "「—」是按设计这一层本来就答不上，答不上不算错。", "",
            "| 题 | " + " | ".join(f"第 {x} 层" for x in layers) + " |", "|---|" + "---|" * len(layers)]
    for q in QUESTIONS:
        if q["kind"] != "observe":
            cells = []
            for x in layers:
                a, n, _ = score(main_exam["rows"][f"{q['id']}|{x}"])
                cells.append(f"{a}/{n}" + ("" if x in q["expect"] else " —"))
            out.append(f"| {q['id']} {q['name']} | " + " | ".join(cells) + " |")
    out += ["", "## 四、信任每一晚", "", "| 谁、哪一晚 | 和规则应该到的档一样 |", "|---|---|"] + [f"| {n} | {g} |" for n, g in trust]
    out += ["", "## 五、每份考卷的原话", ""] + [f"- {k}：`eval/results/{v}/`" for k, v in where.items() if k in PAPERS]
    (folder / "总成绩单.md").write_text("\n".join(out), encoding="utf-8")
    return folder / "总成绩单.md"


def main():
    if "--report" in sys.argv:
        return print(f"写好了：{report(Path(sys.argv[sys.argv.index('--report') + 1]).resolve())}")
    if "--yes" not in sys.argv:          # 12-19 定的规矩：全考最贵，开考前先问团团
        sys.exit("全考会重玩所有的晚上，是最贵的一档。团团同意了再加 --yes：python3 eval/all.py --yes")
    before = {d.name for d in RESULTS.iterdir()}
    folder = RESULTS / f"全考-{datetime.now():%m%d-%H%M}"
    folder.mkdir()
    rules = subprocess.run([sys.executable, HERE / "rules.py", "--break"], capture_output=True, text=True)
    (folder / "规则题.txt").write_text(rules.stdout + rules.stderr, encoding="utf-8")
    print(rules.stdout)
    if rules.returncode:
        sys.exit("规则题没全过，先修代码，后面的不考了。")
    last = [x for x in rules.stdout.splitlines() if x.startswith(("规则题：", "弄坏 "))]
    checked = subprocess.run([sys.executable, HERE / "judge_check.py"], capture_output=True, text=True).stdout.strip().splitlines()[-1]
    print("考官自测：", checked, flush=True)
    where = {"规则题": "；".join(last) + "。", "考官自测": f"考官自测：{checked.split('：')[0]}。"}
    broken = []
    for batch in (["阿梅"], ["多位客人", "小白"], ["好老板", "凶老板"]):      # 分批：12-28 五份一起考，被 DeepSeek 用 429 拒绝过
        jobs = {name: subprocess.Popen([sys.executable, HERE / PAPERS[name]], stdout=open(folder / f"{name}.txt", "w"), stderr=subprocess.STDOUT)
                for name in batch}
        for name, job in jobs.items():
            code = job.wait()
            where[name] = newest(name, before)
            if code or "Traceback" in (folder / f"{name}.txt").read_text(encoding="utf-8"):
                broken.append(name)
            print(f"{name}{'没考完整' if name in broken else '考完了'}：{where[name]}", flush=True)
    (folder / "考了哪些.json").write_text(json.dumps(where, ensure_ascii=False, indent=1), encoding="utf-8")
    if broken:
        sys.exit(f"{'、'.join(broken)}没考完整，成绩不能算，不合总成绩单。报错在 {folder}")
    print(f"总成绩单：{report(folder)}")


if __name__ == "__main__":
    main()
