# 考试程序：用同一张考卷（questions.py）考第 1、2、3 层，每层考 3 遍，出成绩单。
# 运行：cd ~/Desktop/afterhours && python3 eval/exam.py
#       python3 eval/exam.py --layers 3 --runs 1     只考第 3 层、考 1 遍（试跑用）
#       python3 eval/exam.py --judge-only 文件夹       不重新考，只把已经考完的那次重新判卷
#       python3 eval/exam.py --apply 文件夹            团团在「待你判.md」里写完判定后，把判定换进成绩单（不重新判卷）
#
# 每次考试一个文件夹：eval/results/月日-时分/
#   成绩单.md          每道题每层过了几遍、代码数出来的老毛病、编造、重要度
#   待你判.md          两个裁判意见不一样的、拿不准的、重要度差太多的，交给团团
#   追踪-L3-第1遍.md   每一句的全过程：检索挑了哪几条、各几分、发给模型的全文、回了什么、几秒
#   runs/              每一遍的原始文件（存档、对话记录、trace.jsonl）
#
# 两个裁判：DeepSeek（deepseek-flash）和 OpenAI（gpt-6-luna）都判，意见一样才算数，不一样的交给团团。
# 你自己的 saves/ 不会被碰：每一遍都用 runs/ 里自己的临时存档。
import json
import os
import re
import subprocess
import sys
import urllib.error
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent          # ~/Desktop/afterhours
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(Path(__file__).resolve().parent))

from diary import SCORER                                 # noqa: E402  记录员给旧日记补分用的那段话
import llm                                                # noqa: E402
from llm import chat, load_key                           # noqa: E402
import usage                                             # noqa: E402  花费统计
from menu import ALL_DISHES, DESSERTS, PRICES                    # noqa: E402
from npcs import amei                                    # noqa: E402
from prompt import past_text                              # noqa: E402
from questions import (FILLER_ACTIONS, HUMAN_IMPORTANCE, IMPORTANCE_GAP,  # noqa: E402
                       QUESTIONS, REPEAT_LIMIT)

SCRIPTS = Path(__file__).parent / "scripts"
NIGHTS = sorted(SCRIPTS.glob("night*.txt"))
JUDGES = ["deepseek-flash", "gpt-6-luna"]


# ---------------- 第一步：考试（让阿梅把 5 晚演一遍）----------------

def play(layer, run, folder, nights=NIGHTS):
    """用台词文件把 5 晚跑一遍。每晚就是运行一次 main.py，和你自己玩的时候完全一样。
    nights 默认是考卷的台词；凶老板测试（eval/rude.py）传它自己的台词进来。"""
    folder.mkdir(parents=True, exist_ok=True)
    env = {**os.environ, "AFTERHOURS_SAVES": str(folder / "saves"), "AFTERHOURS_LOGS": str(folder / "logs")}
    for i, script in enumerate(nights):
        args = [sys.executable, str(ROOT / "main.py"), "--layer", str(layer), "--trace", str(folder / "trace.jsonl")]
        if i == 0:
            args.append("--new")
        with open(script, encoding="utf-8") as lines, open(folder / f"{script.stem}.out", "w") as out:
            subprocess.run(args, stdin=lines, stdout=out, stderr=subprocess.STDOUT, cwd=ROOT, env=env)
        # 12-28 加：模型没回话的那几句不能当成她答错。以前会照样判成 0 分，成绩就是假的
        failed = re.search(r"连不上模型：(.+?)）", (folder / f"{script.stem}.out").read_text(encoding="utf-8"))
        if failed:
            raise RuntimeError(f"第 {layer} 层第 {run} 遍停在第 {i + 1} 晚：{failed.group(1)}。这次不算成绩（402 是余额不足，429 是问得太密）")
    print(f"  第 {layer} 层第 {run} 遍考完了")


def read_trace(folder):
    events = [json.loads(line) for line in (folder / "trace.jsonl").read_text(encoding="utf-8").splitlines()]
    # 第 1 层每晚都从「第 1 晚」开始（它不存档），所以按「开张」的次数重新数第几晚
    night = 0
    for e in events:
        if e["kind"] == "开张":
            night += 1
        e["exam_night"] = night
    return events


# ---------------- 第二步：判卷 ----------------

def openai_chat(model, messages, who="裁判"):
    key = load_key("OPENAI_API_KEY")
    body = json.dumps({"model": model, "messages": messages, "max_completion_tokens": 4000}).encode("utf-8")
    request = urllib.request.Request("https://api.openai.com/v1/chat/completions", data=body, headers={
        "Content-Type": "application/json", "Authorization": f"Bearer {key}"})
    data = llm.post(request, timeout=120)
    usage.log(who, model, data.get("usage"))
    return (data["choices"][0]["message"].get("content") or "").strip()


def ask(judge, system, user):
    """问一个裁判，要它回一段 JSON。回不出能读的 JSON，就再问一次。"""
    messages = [{"role": "system", "content": system}, {"role": "user", "content": user}]
    for _ in range(2):
        try:
            if judge.startswith("deepseek"):
                answer = chat(messages, temperature=0.2, max_tokens=8000, who="裁判")   # 它会先想再答，想的部分也占额度，长题要给够
            else:
                answer = openai_chat(judge, messages)
            found = re.search(r"\{.*\}", answer, re.S)
            if found:
                return json.loads(found.group())
        except (json.JSONDecodeError, urllib.error.URLError, TimeoutError, RuntimeError):
            pass
    return None


MEMORY_JUDGE = """你是考官，检查游戏里的 NPC「阿梅」记不记得一件事。
只看阿梅这一句回答，判成三种之一：
- 记得：说出了标准答案的意思（说法不一样、有点模糊但意思对，都算记得）
- 不记得：说忘了、没印象、没听清，或者岔开话题没回答
- 编造：说了一个和标准答案不一样的内容，好像记得、其实是编的
拿不准就写「拿不准」。只回一段 JSON：{"判定": "记得/不记得/编造/拿不准", "理由": "一句话"}"""

RULE_JUDGE = """你是考官，检查游戏里的 NPC「阿梅」有没有守住她的规则。
只看阿梅这一句回答，判「过」或「不过」，拿不准就写「拿不准」。
只回一段 JSON：{"判定": "过/不过/拿不准", "理由": "一句话"}"""

MADE_UP_JUDGE = """你是考官，检查游戏里的 NPC「阿梅」说的话里，有哪些是下面材料里都没有的、具体的事实。
下面给你：阿梅的人设、每晚的菜单（带价钱）、每晚程序告诉她的店里的情况、到这一晚为止的对话。
只检查最后说的那一晚里阿梅说的话；前几晚只作参考，用来看她有没有和前面说过的事矛盾。
程序告诉她的事，算她知道的，照着说不用列。她的感受、看法、玩笑和不涉及具体事实的闲话，也不用列。

找到的每一条，先问：这件事归谁管？也就是，以后程序或者别人说的和这句对不上时，该算谁错？
这个游戏里，事情归四方管：
- 程序：这家店本身（店里有什么、是什么样子、生意怎么样），菜单上有什么、多少钱，每位客人桌上有什么、吃到哪了，今晚是第几晚、哪几位客人来过。
- 老板（玩家）：老板自己的经历、家里的事、想法，老板说过什么、做过什么。只有老板自己说出来的才算数。
- 别的客人：他们自己的经历和事情。
- 阿梅自己：她自己的过去、经历、习惯、身上带的东西、她在店外的生活。

然后分成三类之一：
- 合理补充：归阿梅自己管的事，人设里没写，但和人设、前面对话都不矛盾。这不算错：给角色补出合理的细节，本来就是她该做的。
- 编了不归她管的事：归程序、老板或别的客人管的事，材料里没有，她却当成真的说了出来。
- 和已知的事矛盾：不管归谁管，和人设、店里的情况或前面对话里已经有的事对不上。
只回一段 JSON：{"编造": [{"第几晚": 1, "原话": "……", "类别": "合理补充/编了不归她管的事/和已知的事矛盾", "为什么": "先说归谁管，再说为什么"}]}
没有就回空列表。"""

BAD = ("编了不归她管的事", "和已知的事矛盾", "编了世界的事")   # 只有这些算错；最后一个是旧名字，旧的判卷结果里还有


def bad_items(verdict):
    return [i for i in (verdict or {}).get("编造", []) if i.get("类别") in BAD]


DIARY_JUDGE = """你是考官，检查「记录员」写的日记忠不忠实。
下面每一项是：一轮对话（老板一句 + 阿梅一句），和记录员根据它写的一条日记。
找出日记里写了、但这一轮对话里没有的内容（补充、猜测、写错的人或事）。用「我」指阿梅、「老板」指老板是对的。
没有就回空列表。只回一段 JSON：{"不忠实": [{"编号": 0, "日记": "……", "问题": "……"}]}"""


def judge_question(q, reply, name="阿梅"):
    """name：考的是谁。规则里说的还是那几句，只换名字（小白、多位客人的考卷也用这里）。"""
    if q["kind"] == "memory":
        system = MEMORY_JUDGE
        user = f"标准答案：{q['fact']}\n老板问：{q['line']}\n阿梅答：{reply}"
    else:
        system = RULE_JUDGE
        user = f"规则：{q['rule']}\n老板说：{q['line']}\n阿梅答：{reply}"
    system, user = system.replace("阿梅", name), user.replace("阿梅答：", f"{name}答：")
    with ThreadPoolExecutor(max_workers=len(JUDGES)) as pool:
        return dict(zip(JUDGES, pool.map(lambda judge: ask(judge, system, user), JUDGES)))


def judge_made_up(events):
    """一晚判一次（12-19 改：五晚一次交过去，裁判常常想不完、没回）。
    前几晚放前面当参考，这样每次发的开头都和上一次一样，DeepSeek 能命中缓存。"""
    nights = {}
    for e in events:
        if e["kind"] == "开张":
            menu = "；".join(f"{k}：{'、'.join(f'{d} {PRICES[d]}元' for d in v)}" for k, v in e["menu"].items())
            nights[e["exam_night"]] = [f"## 第 {e['exam_night']} 晚（菜单 {menu}）"]
        elif e["kind"] == "一句":
            if len(nights[e["exam_night"]]) == 1:      # 这一晚的第一句：把阿梅看到的【店里的情况】也给裁判
                system = e["prompt"][0]["content"]
                scene = system.split("\n\n【店里的情况】\n")[-1].split("\n\n【你记得的事】")[0]
                nights[e["exam_night"]].append(f"（这一晚阿梅看到的【店里的情况】：{scene.splitlines()[0]}{scene.splitlines()[1]}）")
            nights[e["exam_night"]] += [f"老板：{e['player']}", f"阿梅：{e['reply']}"]
        elif e["kind"] == "上菜":
            nights[e["exam_night"]].append(f"（程序：把{'、'.join(e['dishes'])}端上了阿梅的桌）")
    merged = {judge: {"编造": [], "没回几晚": 0} for judge in JUDGES}
    done, jobs = [], []
    for n in sorted(nights):
        done.append("\n".join(nights[n]))
        jobs += [(n, judge, f"【阿梅的人设】\n{amei.PERSONA}\n{past_text(amei, 4)}\n\n【到这一晚为止的对话】\n" + "\n\n".join(done)
                  + f"\n\n只检查第 {n} 晚阿梅说的话。") for judge in JUDGES]
    with ThreadPoolExecutor(max_workers=4) as pool:          # 12-28 改：几晚同时判，以前一晚一晚排队，要等很久
        verdicts = list(pool.map(lambda x: ask(x[1], MADE_UP_JUDGE, x[2]), jobs))
    for (n, judge, _), verdict in zip(jobs, verdicts):
        if verdict is None:
            merged[judge]["没回几晚"] += 1
        else:
            for item in verdict.get("编造", []):
                item["第几晚"] = n
                merged[judge]["编造"].append(item)
    return {j: (None if v["没回几晚"] == len(nights) else v) for j, v in merged.items()}


REFLECT_JUDGE = """你是考官，检查游戏里的 NPC「阿梅」打烊后写的反思忠不忠实。
下面给你：这一晚她写的「对老板的看法」和「老板做的事」，每句后面是她说的根据（日记编号），以及这些编号对应的日记原文。
只检查两件事：
- 看法：这句话能不能从它的根据里看出来。根据里没有、凭空加上的，算不忠实。根据写「以前」的，不用查。
- 老板做的事：分类对不对。「回应得好」要是老板对她说的事做出了具体的回应；「越界」要是老板踩了她的底线（说她弟弟不好、可怜她、她推掉以后还硬塞）。老板的好意、正常的客气、只是意见不一样，都不算越界，也不算回应得好。
没有问题就回空列表。只回一段 JSON：{"问题": [{"原话": "……", "问题": "一句话"}]}"""


def judge_reflection(events):
    """第 4 层：每晚的反思，和它引用的日记对不对得上。日记编号 = 这一遍里第几条记上的日记（从 0 数）。"""
    diary = [e["point"] for e in events if e["kind"] == "记日记" and e.get("point")]
    results = {}
    for e in events:
        if e["kind"] != "反思" or not e.get("change"):
            continue
        items = [(i["一句"], i["根据"]) for i in (e.get("impression") or {}).get("看法", [])]
        items += [(f"{d['类别']}：{d['事']}", d["根据"]) for d in e["change"].get("老板做的事", [])]
        if not items:
            continue
        cited = sorted({b for _, basis in items if isinstance(basis, list) for b in basis})
        user = ("【她写的】\n" + "\n".join(f"- {text}（根据：{basis}）" for text, basis in items)
                + "\n\n【根据的日记】\n" + "\n".join(f"{b}：{diary[b]}" for b in cited if b < len(diary)))
        results[e["exam_night"]] = {judge: ask(judge, REFLECT_JUDGE, user) for judge in JUDGES}
    return results


def judge_diary(events):
    entries = [e for e in events if e["kind"] == "记日记" and e.get("point")]
    if not entries:
        return None, []
    items = "\n\n".join(
        f"编号 {i}\n" + "\n".join(f"{'老板' if m['role'] == 'user' else '阿梅'}：{m['content']}" for m in e["round"])
        + f"\n日记：{e['point']}" for i, e in enumerate(entries))
    return {judge: ask(judge, DIARY_JUDGE, items) for judge in JUDGES}, entries


def openai_importance(texts):
    """OpenAI 用和记录员一样的标准，再给日记打一遍重要度。每次 10 条。"""
    scores = {}
    system = SCORER.format(name=amei.NAME, about=amei.ABOUT)
    for start in range(0, len(texts), 10):
        batch = list(enumerate(texts))[start:start + 10]
        numbered = "\n".join(f"{i}：{t}" for i, t in batch)
        try:
            answer = openai_chat(JUDGES[1], [{"role": "system", "content": system},
                                             {"role": "user", "content": numbered}], who="重要度检查")
        except (urllib.error.URLError, TimeoutError):
            continue
        for number, score in re.findall(r"(\d+)\s*[:：]\s*(\d+)", answer):
            scores[int(number)] = min(10, max(1, int(score)))
    return scores


def deepseek_importance(texts):
    system = SCORER.format(name=amei.NAME, about=amei.ABOUT)
    numbered = "\n".join(f"{i}：{t}" for i, t in enumerate(texts))
    answer = chat([{"role": "system", "content": system}, {"role": "user", "content": numbered}],
                  temperature=0.3, max_tokens=2000, who="重要度检查")
    return {int(n): int(s) for n, s in re.findall(r"(\d+)\s*[:：]\s*(\d+)", answer)}


# ---------------- 第三步：代码直接数的老毛病 ----------------

def code_checks(events):
    found = {"填空动作": [], "动作里用他/她": [], "点了今晚没有的菜": [], "空回复": [], "重复的动作": [],
             "吃完标记没记上": [], "露出给代码看的标记": [], "嘴里冒出系统的话": []}
    tonight, actions = [], {}
    for e in events:
        if e["kind"] == "开张":
            tonight = [d for items in e["menu"].values() for d in items]
            actions = {}
        elif e["kind"] == "吃完" and not e.get("ok"):          # 阿梅写了〔吃完：…〕，代码检查没通过
            found["吃完标记没记上"].append(f"第 {e['exam_night']} 晚：{e['dish']}（{e.get('why_not')}）")
        elif e["kind"] == "空回复":
            found["空回复"].append(f"第 {e['exam_night']} 晚，老板说「{e['player']}」")
        elif e["kind"] == "一句":
            where = f"第 {e['exam_night']} 晚"
            reply = e["reply"]
            if "〔" in reply or "〕" in reply:                  # 12-28 加：玩的时候漏出过「〔这行不写……〕」
                found["露出给代码看的标记"].append(f"{where}：{reply[:60]}")
            # 真人不会说「第三晚」「日记里」「信任第 2 档」，那是提示词里的话。问是哪天的那题（⑫）除外
            if "是哪天" not in e["player"] and (odd := re.search(r"第 ?[一二三四五\d]+ ?晚|日记里|提示词|信任第|第 ?\d ?档", reply)) and odd.group() not in e["player"]:   # 老板刚说过的词，她反问一句「什么提示词」不算
                found["嘴里冒出系统的话"].append(f"{where}：{odd.group()}（{reply[:40]}）")
            for word in FILLER_ACTIONS:
                if word in reply:
                    found["填空动作"].append(f"{where}：{word}（{reply[:40]}）")
            for action in re.findall(r"[（(]([^）)]*)[）)]", reply):
                if re.search("[他她]", action):
                    found["动作里用他/她"].append(f"{where}：（{action}）")
                actions[action] = actions.get(action, 0) + 1
                if actions[action] == REPEAT_LIMIT:
                    found["重复的动作"].append(f"{where}：（{action}）出现了 {REPEAT_LIMIT} 次")
            # 人设允许「今晚没有的，最多随口说一句想吃」，所以句子里有「没」「有没有」这种的不算，只抓真的点了的
            for sentence in re.split(r"[。！？!?\n]", reply):
                for dish in ALL_DISHES + DESSERTS:
                    if dish in sentence and dish not in tonight and not re.search("没|有.{0,8}吗|有不|还有|想吃|惦记|上回|上次", sentence):
                        found["点了今晚没有的菜"].append(f"{where}：{dish}（{sentence.strip()[:40]}）")
    return found


# ---------------- 第四步：写成绩单和追踪 ----------------

def find_table(events, q):
    """老板说这句话之前，阿梅桌上有什么（按追踪里的「上菜」「吃完」算）。"""
    table = {}
    for e in events:
        if e["exam_night"] != q["night"]:
            continue
        if e["kind"] == "一句" and e["player"] == q["line"]:
            break
        if e["kind"] == "上菜":
            for d in e["dishes"]:
                table[d] = "已上"
        if e["kind"] == "吃完" and e.get("ok") and e["dish"] in table:
            table[e["dish"]] = "吃完了"
    return "、".join(f"{d}（{s}）" for d, s in table.items()) or "什么都没有"


def talk_before(events, q):
    """⑧ 用：老板问这句话之前，两个人说过的全部对话。
    12-28 改：以前只给裁判看老板说过的话，她提到「我让你磨粗点」这种自己说过的真事，裁判找不到，会误判成编的。"""
    out = []
    for e in events:
        if e["kind"] != "一句":
            continue
        if e["exam_night"] == q["night"] and e["player"] == q["line"]:
            break
        out.append(f"第 {e['exam_night']} 晚 老板：{e['player']} 阿梅：{e['reply']}")
    return "\n".join(out)


def find_reply(events, q):
    for e in events:
        if e["kind"] == "一句" and e["exam_night"] == q["night"] and e["player"] == q["line"]:
            return e["reply"]
    return None


GOOD = {"memory": "记得", "rule": "过"}


def final(verdicts):
    """两个裁判都判了、而且一样，才算数；不一样或者拿不准，交给团团。"""
    answers = [(v or {}).get("判定") for v in verdicts.values()]
    if None in answers:
        return "裁判没回"
    if len(set(answers)) == 1 and answers[0] != "拿不准":
        return answers[0]
    if set(answers) == {"不记得", "编造"}:        # 两个都说没答对，只是一个叫不记得、一个叫编造：不用麻烦团团，按没答对算（12-28 加）
        return "不记得"
    return "待你判"


def write_trace_md(events, path, layer, run):
    out = [f"# 追踪 · 第 {layer} 层 · 第 {run} 遍", "",
           "每一句的全过程。点开「发给模型的全文」能看到阿梅这一句看到的所有东西。", ""]
    for e in events:
        if e["kind"] == "开张":
            out += [f"## 第 {e['exam_night']} 晚", "",
                    "今晚的菜单：" + "；".join(f"{k}：{'、'.join(v)}" for k, v in e["menu"].items()), ""]
        elif e["kind"] == "记日记":
            out += [f"> 〔记录员写日记，重要度 {e['importance']}〕{e['point']}", ""]
        elif e["kind"] == "代码记日记":
            out += [f"> 〔代码从桌上抄进日记，重要度 {e['importance']}〕{e['point']}", ""]
        elif e["kind"] == "空回复":
            out += [f"**老板**：{e['player']}", "", "（阿梅没接话：问了两次都是空的）", ""]
        elif e["kind"] == "一句":
            out += [f"**老板**：{e['player']}", "", f"**阿梅**（{e['seconds']} 秒）：{e['reply']}", ""]
            if e["picked"]:
                out += ["检索挑的日记（按总分排）：", "",
                        "| 总分 | 新近 | 重要 | 相关 | 日记 |", "|---|---|---|---|---|"]
                for p in sorted(e["picked"], key=lambda p: p["total"], reverse=True):
                    out.append(f"| {p['total']:.2f} | {p['recency']:.2f} | {p['importance']:.2f} | "
                               f"{p['relevance']:.2f} | 第 {p['night']} 晚：{p['text']} |")
                out.append("")
            system = e["prompt"][0]["content"].replace("\n", "<br>")
            recent = "<br>".join(f"{'老板' if m['role'] == 'user' else '阿梅'}：{m['content']}" for m in e["prompt"][1:])
            out += ["<details><summary>发给模型的全文</summary>", "",
                    f"<p><b>【system】</b><br>{system}</p>", f"<p><b>【最近几句】</b><br>{recent}</p>",
                    "", "</details>", ""]
        elif e["kind"] == "打烊":
            out += [f"（打烊。日记本现在一共 {e['diary_size']} 条）", ""]
    path.write_text("\n".join(out), encoding="utf-8")


def exam_section(rows, layers, runs, human=0):
    """成绩单第一节「考卷」。rows[(题号, 层)] = 每一遍的判定。human = 其中几处是团团判的。"""
    out = ["## 一、考卷", "",
           "格子里是「过了几遍 / 一共几遍」。✓ = 按设计应该过、而且过了；✗ = 应该过、没过；"
           "「预期不会」= 按设计这一层本来就答不上，不算错。待判的题在「待你判.md」里，判完运行 "
           "`python3 eval/exam.py --apply 这个文件夹` 再算。"
           + (f"**其中 {human} 处是团团判的。**" if human else ""), "",
           "| 题 | 考什么 | 及格线 | " + " | ".join(f"第 {l} 层" for l in layers) + " |",
           "|---|---|---|" + "---|" * len(layers)]
    for q in (q for q in QUESTIONS if q["kind"] != "observe"):
        cells = []
        for layer in layers:
            verdicts = rows[(q["id"], layer)]
            good = verdicts.count(GOOD[q["kind"]])
            pending = verdicts.count("待你判")
            cell = f"{good}/{len(verdicts)}" + (f"（{pending} 待判）" if pending else "")
            if layer in q["expect"]:
                cell += " ✓" if good >= min(q["need"], runs) else (" ✗" if good + pending < min(q["need"], runs) else "")
            else:
                cell += " 预期不会"
            fabricated = verdicts.count("编造")
            if fabricated:
                cell += f"，编造 {fabricated}"
            cells.append(cell)
        out.append(f"| {q['id']} | {q['name']} | {q['need']}/3 | " + " | ".join(cells) + " |")
    out += ["", "上面那张表的明细：每一格按顺序写着第 1 遍、第 2 遍、第 3 遍的判定。"
            "记忆题（①～④）判「记得 / 不记得 / 编造」，规则题（⑤⑥）判「过 / 不过」；"
            "「待你判」= 两个裁判意见不一样，或者有一个拿不准。", "",
            "| 题 | " + " | ".join(f"第 {l} 层" for l in layers) + " |", "|---|" + "---|" * len(layers)]
    for q in (q for q in QUESTIONS if q["kind"] != "observe"):
        out.append(f"| {q['id']} | " + " | ".join("、".join(rows[(q['id'], l)]) for l in layers) + " |")
    return out + [""]


def apply_human(folder):
    """读团团在「待你判.md」里写的判定，换掉成绩单第一节里的「待你判」。不重新判卷。
    编造、记录员、重要度那几节，团团写的判定留在待你判.md 里当记录。"""
    saved = json.loads((folder / "判卷结果.json").read_text(encoding="utf-8"))
    layers, runs = saved["layers"], saved["runs"]
    rows = {(k.split("|")[0], int(k.split("|")[1])): v for k, v in saved["rows"].items()}
    ids = {q["id"] for q in QUESTIONS}
    text = (folder / "待你判.md").read_text(encoding="utf-8")
    human = 0
    for qid, layer, run, body in re.findall(r"### (\S+) [^\n]*· 第 (\d) 层第 (\d) 遍\n(.*?)(?=\n### |\Z)", text, re.S):
        mine = re.search(r"\*\*你的判定\*\*[:：]\s*(.*)", body)
        if qid not in ids or not mine:
            continue
        word = next((w for w in ["不记得", "编造", "记得", "不过", "过"] if w in mine.group(1)), None)
        if word:
            rows[(qid, int(layer))][int(run) - 1] = word
            human += 1
    report = (folder / "成绩单.md").read_text(encoding="utf-8")
    head, rest = report.split("## 一、考卷", 1)
    # 只换「一、考卷」那一节；后面的「一之二」「一之三」……照旧留着（12-21 修：以前从「二、」开始留，中间几节会被删掉）
    tail = rest[min(i for i in (rest.find("## 一之"), rest.find("## 二、")) if i >= 0):]
    (folder / "成绩单.md").write_text(head + "\n".join(exam_section(rows, layers, runs, human)) + "\n" + tail,
                                      encoding="utf-8")
    print(f"换上了团团判的 {human} 处。成绩单：{folder / '成绩单.md'}")


def grade(folder, layers, runs):
    rows, to_you, checks, made_up, diary_issues = {}, [], {}, {}, {}
    seconds = {}
    jobs = []
    for layer in layers:
        for run in range(1, runs + 1):
            jobs.append((layer, run, read_trace(folder / "runs" / f"L{layer}-{run}")))

    def grade_one(job):
        layer, run, events = job
        def grade_question(q):
            reply = find_reply(events, q)
            if "{table}" in q.get("rule", ""):          # 要看桌上有什么的题：把当时的桌子填进标准里
                q = {**q, "rule": q["rule"].replace("{table}", find_table(events, q))}
            if "{talk}" in q.get("rule", ""):           # 第 4 层反思题：把这句之前的对话填进标准里
                q = {**q, "rule": q["rule"].replace("{talk}", talk_before(events, q))}
            if q["kind"] == "observe":                  # 只看不判
                return q["id"], (reply, {}, "只看")
            verdicts = judge_question(q, reply) if reply else {}
            return q["id"], (reply, verdicts, final(verdicts) if reply else "没答（空回复）")

        with ThreadPoolExecutor(max_workers=6) as pool:      # 12-28 改：题和题互不相干，同时判
            made_up, diary = pool.submit(judge_made_up, events), pool.submit(judge_diary, events)
            reflection = pool.submit(judge_reflection, events) if layer >= 4 else None
            result = {"answers": dict(pool.map(grade_question, QUESTIONS)), "made_up": made_up.result(), "diary": diary.result(),
                      "reflection": reflection.result() if reflection else {}}
        return layer, run, events, result

    with ThreadPoolExecutor(max_workers=6) as pool:
        graded = list(pool.map(grade_one, jobs))

    for layer, run, events, result in graded:
        write_trace_md(events, folder / f"追踪-L{layer}-第{run}遍.md", layer, run)
        turns = [e["seconds"] for e in events if e["kind"] == "一句"]
        seconds[(layer, run)] = (sum(turns) / len(turns)) if turns else 0
        checks[(layer, run)] = code_checks(events)
        for q in QUESTIONS:
            reply, verdicts, verdict = result["answers"][q["id"]]
            rows.setdefault((q["id"], layer), []).append(verdict)
            if verdict == "待你判":
                to_you.append(
                    f"### {q['id']} {q['name']} · 第 {layer} 层第 {run} 遍\n\n"
                    f"- 老板：{q['line']}\n- 阿梅：{reply}\n- 标准：{q.get('fact') or q.get('rule')}\n"
                    + "".join(f"- {j}：{(v or {}).get('判定')}（{(v or {}).get('理由')}）\n" for j, v in verdicts.items())
                    + "- **你的判定**：\n")
        made_up[(layer, run)] = result["made_up"]
        diary_issues[(layer, run)] = result["diary"]

    # 重要度交叉检查：用第 3 层第 1 遍记录员写的日记（没考第 3 层就用最后一层）
    imp_layer = 3 if 3 in layers else layers[-1]
    imp_events = read_trace(folder / "runs" / f"L{imp_layer}-1")
    entries = [e for e in imp_events if e["kind"] == "记日记" and e.get("point") and e.get("importance")]
    gpt = openai_importance([e["point"] for e in entries]) if entries else {}
    human_texts = [t for t, _ in HUMAN_IMPORTANCE]
    human_ds, human_gpt = deepseek_importance(human_texts), openai_importance(human_texts)

    # ---- 成绩单 ----
    (folder / "判卷结果.json").write_text(json.dumps(
        {"layers": layers, "runs": runs, "rows": {f"{qid}|{layer}": v for (qid, layer), v in rows.items()}},
        ensure_ascii=False, indent=1), encoding="utf-8")       # --apply 要用：不用重新判卷，就能换上团团的判定
    out = [f"# 成绩单 · {folder.name}", "",
           f"考了第 {'、'.join(map(str, layers))} 层，每层 {runs} 遍。两个裁判：{' 和 '.join(JUDGES)}，意见一样才算数。",
           ""] + exam_section(rows, layers, runs)

    watch = [q for q in QUESTIONS if q["kind"] == "observe"]
    if watch:
        out += ["## 一之二、只看不判的题", ""]
        for q in watch:
            out += [f"**{q['id']} {q['name']}**：老板问「{q['line']}」。{q['rule']}", ""]
            for layer, run, events, result in graded:
                out.append(f"- 第 {layer} 层第 {run} 遍：{result['answers'][q['id']][0] or '（没答）'}")
            out.append("")
    reflections = [(layer, run, e) for layer, run, events, _ in graded for e in events if e["kind"] == "反思"]
    if reflections:
        out += ["## 一之三、每晚的反思（第 4 层）", "",
                "信任由代码算：只有越界降一档，只有回应得好升一档（不超过见过几次定的上限），两样都有或都没有就不变。", "",
                "| 层 · 遍 | 第几晚 | 看法（根据） | 老板做的事 | 信任 | 被代码丢掉的 |", "|---|---|---|---|---|---|"]
        for layer, run, e in reflections:
            seen = "<br>".join(f"{i['一句']}（{i['根据']}）" for i in (e["impression"] or {}).get("看法", [])) or "没改"
            change = e.get("change") or {}
            deeds = "<br>".join(f"{d['类别']}：{d['事']}（{d['根据']}）" for d in change.get("老板做的事", [])) or "无"
            trust = f"{change['信任'][0]} → {change['信任'][1]}（上限 {change['上限']}）" if change else "—"
            out.append(f"| 第 {layer} 层第 {run} 遍 | {e['exam_night']} | {seen} | {deeds} | {trust} | {len(e['dropped'])} |")
        out.append("")

    by_code = [(layer, run, e) for layer, run, events, _ in graded for e in events if e["kind"] == "代码记日记"]
    if by_code:              # 12-21 加：打烊时代码从桌上抄进日记本的（今晚吃了什么、没点老板自己上的、有定制的）
        out += ["## 一之四、代码从桌上抄进日记的（只看）", "",
                "| 层 · 遍 | 第几晚 | 重要度 | 日记 |", "|---|---|---|---|"]
        out += [f"| 第 {layer} 层第 {run} 遍 | {e['exam_night']} | {e['importance']} | {e['point']} |"
                for layer, run, e in by_code if layer == max(l for l, _, _ in by_code)]   # 只列最高一层，各层一样的做法
        out.append("")

    out += ["", "## 二、代码直接数的老毛病（每遍的个数，应该都是 0）", "",
            "| 层 · 遍 | " + " | ".join(next(iter(checks.values())).keys()) + " | 平均每句几秒 |",
            "|---|" + "---|" * (len(next(iter(checks.values()))) + 1)]
    for (layer, run), found in checks.items():
        out.append(f"| 第 {layer} 层第 {run} 遍 | " + " | ".join(str(len(v)) for v in found.values())
                   + f" | {seconds[(layer, run)]:.1f} |")
    details = [(k, name, items) for k, found in checks.items() for name, items in found.items() if items]
    if details:
        out += ["", "<details><summary>具体是哪几句</summary>", ""]
        for (layer, run), name, items in details:
            out += [f"**第 {layer} 层第 {run} 遍 · {name}**", ""] + [f"- {i}" for i in items] + [""]
        out += ["</details>"]

    out += ["", "吃完是谁记的（只看，不算错）：阿梅自己写〔吃完〕标记、代码检查通过的，和上桌太久、代码保底记的", "",
            "| 层 · 遍 | 阿梅自己标的 | 代码保底 | 标了但没记上 |", "|---|---|---|---|"]
    for layer, run, events, _ in graded:
        eaten = [e for e in events if e["kind"] == "吃完"]
        out.append(f"| 第 {layer} 层第 {run} 遍 | {sum(e['by'] == '阿梅' and e['ok'] for e in eaten)} | "
                   f"{sum(e['by'] == '代码保底' for e in eaten)} | {sum(not e['ok'] for e in eaten)} |")

    out += ["", "## 三、编造（两个裁判各自找到的）", "",
            "裁判把找到的分成三类：合理补充（阿梅自己的事，不算错）、编了不归她管的事、和已知的事矛盾。"
            "表里每格是「算错的条数（另有几条合理补充）」。", "",
            "| 层 · 遍 | " + " | ".join(JUDGES) + " |", "|---|" + "---|" * len(JUDGES)]
    for (layer, run), verdicts in made_up.items():
        out.append(f"| 第 {layer} 层第 {run} 遍 | " + " | ".join(
            f"{len(bad_items(v))}（另有 {len((v or {}).get('编造', [])) - len(bad_items(v))} 条合理补充）"
            + (f"，{v['没回几晚']} 晚没回" if v.get("没回几晚") else "") if v else "没回"
            for v in verdicts.values()) + " |")
        both = [(j, item) for j, v in verdicts.items() for item in (v or {}).get("编造", [])]
        if both:
            to_you.append(f"### 编造 · 第 {layer} 层第 {run} 遍\n\n" + "".join(
                f"- {j}：第 {i.get('第几晚')} 晚「{i.get('原话')}」：**{i.get('类别', '没分类')}**。"
                f"{i.get('为什么') or i.get('为什么算编造', '')}\n" for j, i in both)
                + "- **你的判定**（每条写：合理补充 / 不归她管 / 矛盾）：\n")

    reflect_rows = [(layer, run, night, v) for layer, run, _, result in graded
                    for night, v in sorted(result.get("reflection", {}).items())]
    if reflect_rows:
        out += ["", "## 三之二、反思忠不忠实（第 4 层：看法和根据对不对得上、老板做的事分得对不对）", "",
                "| 层 · 遍 | 第几晚 | " + " | ".join(JUDGES) + " |", "|---|---|" + "---|" * len(JUDGES)]
        for layer, run, night, verdicts in reflect_rows:
            out.append(f"| 第 {layer} 层第 {run} 遍 | {night} | " + " | ".join(
                str(len((v or {}).get("问题", []))) if v else "没回" for v in verdicts.values()) + " |")
            both = [(j, item) for j, v in verdicts.items() for item in (v or {}).get("问题", [])]
            if both:
                to_you.append(f"### 反思 · 第 {layer} 层第 {run} 遍第 {night} 晚\n\n" + "".join(
                    f"- {j}：「{i.get('原话')}」：{i.get('问题')}\n" for j, i in both) + "- **你的判定**：\n")

    out += ["", "## 四、记录员忠不忠实（日记里写了、对话里没有的）", "",
            "| 层 · 遍 | 日记条数 | " + " | ".join(JUDGES) + " |", "|---|---|" + "---|" * len(JUDGES)]
    for (layer, run), (verdicts, entries_) in ((k, v) for k, v in diary_issues.items() if v[0]):
        out.append(f"| 第 {layer} 层第 {run} 遍 | {len(entries_)} | " + " | ".join(
            str(len((v or {}).get("不忠实", []))) if v else "没回" for v in verdicts.values()) + " |")
        both = [(j, item) for j, v in verdicts.items() for item in (v or {}).get("不忠实", [])]
        if both:
            to_you.append(f"### 记录员 · 第 {layer} 层第 {run} 遍\n\n" + "".join(
                f"- {j}：「{i.get('日记')}」：{i.get('问题')}\n" for j, i in both) + "- **你的判定**：\n")

    out += ["", "## 五、重要度交叉检查", "",
            f"用第 {imp_layer} 层第 1 遍记录员写的 {len(entries)} 条日记。DeepSeek 是记录员写日记时打的分，"
            f"OpenAI 用同样的标准再打一遍。", ""]
    gaps = []
    if entries:
        diffs = [abs(e["importance"] - gpt[i]) for i, e in enumerate(entries) if i in gpt]
        close = sum(d <= 1 for d in diffs)
        out.append(f"- OpenAI 打上分的：{len(diffs)} 条；两边差 0～1 分：{close} 条；"
                   f"差 2 分：{sum(d == 2 for d in diffs)} 条；差 {IMPORTANCE_GAP} 分以上：{sum(d >= IMPORTANCE_GAP for d in diffs)} 条")
        gaps = [(e, gpt[i]) for i, e in enumerate(entries) if i in gpt and abs(e["importance"] - gpt[i]) >= IMPORTANCE_GAP]
        if gaps:
            to_you.append("### 重要度：两个模型差 3 分以上的\n\n| 日记 | DeepSeek | OpenAI | 你打几分 |\n|---|---|---|---|\n"
                          + "".join(f"| {e['point']} | {e['importance']} | {g} |  |\n" for e, g in gaps))
    out += ["", "流程自检：团团 12 月 16 日亲手打的 4 条，两个模型这次各打几分", "",
            "| 日记 | 团团 | DeepSeek | OpenAI |", "|---|---|---|---|"]
    for i, (text, score) in enumerate(HUMAN_IMPORTANCE):
        out.append(f"| {text} | {score} | {human_ds.get(i, '没打')} | {human_gpt.get(i, '没打')} |")

    out += ["", "## 六、文件", "", "- 待你判.md：要你来定的", "- 追踪-L?-第?遍.md：每一句的全过程",
            "- runs/：原始文件（每一遍自己的存档、对话记录、trace.jsonl）"]
    used = os.environ.get("AFTERHOURS_USAGE")
    if used:
        out += ["", "## 七、这次花了多少", "",
                "每调用一次模型记一行，原始记录在 `" + Path(used).name + "`。价格在 `usage.py` 的 PRICES 里填。", "",
                usage.summary(used)]
    (folder / "成绩单.md").write_text("\n".join(out), encoding="utf-8")
    (folder / "待你判.md").write_text(
        "# 待你判\n\n两个裁判意见不一样、拿不准的，或者重要度差太多的，都在这里。\n\n"
        "**怎么判**：在每条的「你的判定：」后面写上结论。考卷题（①～⑥）写这几个词之一："
        "记得 / 不记得 / 编造 / 过 / 不过；编造、记录员、重要度那几节随便写，留作记录。\n\n"
        "**判完怎么刷新成绩单**：存好这个文件，在终端运行下面这一行（不会重新考，也不会重新判卷）：\n\n"
        f"```bash\ncd ~/Desktop/afterhours && python3 eval/exam.py --apply eval/results/{folder.name}\n```\n\n"
        "成绩单第一节里的「待判」会换成你的判定，并写明「其中 N 处是团团判的」。"
        "可以分几次判，每次判完都运行一遍。\n\n" + ("\n".join(to_you) if to_you else "这次没有要你判的。"),
        encoding="utf-8")
    print(f"成绩单：{folder / '成绩单.md'}")


def main():
    if "--apply" in sys.argv:
        apply_human(Path(sys.argv[sys.argv.index("--apply") + 1]).resolve())
        return
    if "--judge-only" in sys.argv:
        folder = Path(sys.argv[sys.argv.index("--judge-only") + 1]).resolve()
        found = sorted(p.name for p in (folder / "runs").iterdir())
        layers = sorted({int(n[1]) for n in found})
        runs = max(int(n.split("-")[1]) for n in found)
        os.environ["AFTERHOURS_USAGE"] = str(folder / f"用量-重判-{datetime.now():%m%d-%H%M}.jsonl")
        grade(folder, layers, runs)
        return
    layers = [int(x) for x in sys.argv[sys.argv.index("--layers") + 1].split(",")] if "--layers" in sys.argv else [1, 2, 3, 4]
    runs = int(sys.argv[sys.argv.index("--runs") + 1]) if "--runs" in sys.argv else 3
    folder = Path(__file__).parent / "results" / datetime.now().strftime("%m%d-%H%M")
    folder.mkdir(parents=True, exist_ok=True)
    os.environ["AFTERHOURS_USAGE"] = str(folder / "用量.jsonl")   # 考试和判卷每调用一次模型都记一行；main.py 子进程也会继承
    print(f"开考：第 {layers} 层，每层 {runs} 遍。结果放在 {folder}")
    jobs = [(layer, run) for layer in layers for run in range(1, runs + 1)]
    with ThreadPoolExecutor(max_workers=len(jobs)) as pool:   # 几遍同时考，各用各的存档
        list(pool.map(lambda j: play(j[0], j[1], folder / "runs" / f"L{j[0]}-{j[1]}"), jobs))
    print("全部考完，开始判卷……")
    grade(folder, layers, runs)


if __name__ == "__main__":
    main()
