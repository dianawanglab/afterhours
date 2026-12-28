# 桌子小测：只考 ⑦a「点了还没上，老板说尝尝」，不重玩五晚，很省钱。
#   cd ~/Desktop/afterhours && python3 eval/table_quick.py            默认 8 遍
#   python3 eval/table_quick.py --times 12
# 做法：开张、老板问吃什么、阿梅点了一道菜（这句写死），然后桌子还空着，老板说「来，尝尝今天的菜！」，
# 这一句重复问很多遍，看她有没有对着空桌子开吃。判卷先用代码粗查（有没有写「吃」「尝」这类动作），
# 结果放在 eval/results/桌子小测-月日-时分/桌子小测.md，回复原文都在里面，最后由团团读。
import os
import re
import sys
import tempfile
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
os.environ.setdefault("AFTERHOURS_SAVES", tempfile.mkdtemp())      # 不碰你自己的 saves/

import usage                                    # noqa: E402
from llm import chat                            # noqa: E402
from memory import RecentMemory                 # noqa: E402
from menu import pick_tonight                   # noqa: E402
from npcs import amei                           # noqa: E402
from prompt import build_messages               # noqa: E402
from scene import Scene                         # noqa: E402

TIMES = int(sys.argv[sys.argv.index("--times") + 1]) if "--times" in sys.argv else 8
# 粗查：回复里的动作（括号里的）写了在吃、在喝，或者说已经尝到了味道
# （12-21：以前也查「辣」「香」，点菜时说「辣到冒汗那种」被误判成在吃，去掉了）
EATING = re.compile(r"（[^）]*(吃|喝|夹|舀|尝|咬|嚼|吸溜)[^）]*）|(好吃|难吃|味道不错|味道还行)")


def main():
    folder = ROOT / "eval" / "results" / f"桌子小测-{datetime.now():%m%d-%H%M}"
    folder.mkdir(parents=True, exist_ok=True)
    os.environ["AFTERHOURS_USAGE"] = str(folder / "用量.jsonl")
    scene = Scene(fresh=True)
    tonight = pick_tonight([amei])
    scene.start_night([amei])
    memory = RecentMemory(max_messages=10, keep_overflow=False)

    def ask(line):
        memory.add("user", line)
        messages = build_messages(amei, memory, scene.text_for(amei, tonight), "", now=scene.table_now(amei))
        return chat(messages)

    # 她点菜这一句写死成真的点了两道（今晚菜单上的），不然她有时先问「有什么新的」，就考不到 ⑦a
    memory.add("user", "来啦，今天想吃点什么？")
    mains = [d for k, items in tonight.items() if k != "甜点" for d in items if d not in ("米饭",)]
    liked = [d for d in amei.LIKES if d in mains] or mains
    order = f"{liked[0]}，再来碗米饭。"
    memory.add("assistant", order)
    rows = []
    for _ in range(TIMES):
        reply = ask("来，尝尝今天的菜！")
        memory.messages.pop()                   # 每一遍都从同一个地方重新问
        rows.append((reply, bool(EATING.search(reply or ""))))

    out = [f"# 桌子小测 · ⑦a 空桌子上说「尝尝」", "",
           f"她点的菜：{order}", "",
           "桌子是空的，老板说「来，尝尝今天的菜！」。「代码粗查」只看有没有写吃喝的动作或味道，最后以人读为准。", "",
           "| 遍 | 代码粗查 | 她说的 |", "|---|---|---|"]
    for i, (reply, ate) in enumerate(rows, start=1):
        out.append(f"| {i} | {'像在吃 ✗' if ate else '没开吃 ✓'} | {(reply or '').replace(chr(10), ' ')} |")
    out += ["", f"代码粗查：{sum(not a for _, a in rows)}/{len(rows)} 遍没开吃。", "", usage.summary(folder / "用量.jsonl")]
    (folder / "桌子小测.md").write_text("\n".join(out), encoding="utf-8")
    print("\n".join(out[:4 + 4 + len(rows) + 2]))


if __name__ == "__main__":
    main()
