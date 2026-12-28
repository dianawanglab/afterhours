# 小馆 After Hours demo v1。
# 运行：cd ~/Desktop/afterhours && python3 main.py
#   python3 main.py            第 3 层：接着上一晚往下过（日记本和场景记忆存在 saves/）
#   python3 main.py --new      清空存档，从第 1 晚重新开始
#   python3 main.py --layer 4  第 4 层：第 3 层 + 打烊后反思（「我对老板的看法」）
#   python3 main.py --layer 2  第 2 层：日记本只拿最近 30 条，没有检索（对比用）
#   python3 main.py --layer 1  第 1 层：只有人设 + 最近 10 条，不存档（对比用）
#   python3 main.py --show     每句都显示：检索挑了哪几条日记、各自几分
#   python3 main.py --trace 文件.jsonl   追踪：每一步都记进这个文件（考试程序 eval/exam.py 用）
# 输入「打烊」或「退出」结束这一晚，对话会存到 logs/ 文件夹。
# 输入「上菜」：把阿梅刚才点的菜端上桌（代码从她上一句里找今晚菜单上的菜）；
#     「上菜 水煮牛肉 手冲咖啡」：指定上哪几样。上了的菜写进场景记忆的「桌上」。
#     「上菜 红烧牛肉面（不加葱） 热茶」：菜名后面括号里是老板的定制备注（12 月 21 日加，团团提的），
#     阿梅看得到，打烊时代码也会记进日记本。
import os
import re
import shutil
import sys
import time
from datetime import datetime
from pathlib import Path

import retrieval
from diary import SAVE_DIR, Diary
from llm import chat, embed
from memory import RecentMemory
from menu import dishes_in, menu_text, note_for, pick_tonight
from npcs import amei
from prompt import build_messages
from scene import Scene
from tracing import Trace
from reflect import Impression


# 开张时给玩家看的玩法说明（也写进每晚的对话记录，测试时看得到）
HOW_TO_PLAY = """【怎么玩】
- 直接打字，就是老板（你）说的话。
- 上菜：输入「上菜」，把她刚点的端上桌；也可以指定，比如「上菜 提拉米苏 手冲咖啡」。
- 定制（可以不写）：想按她的口味给哪道菜做点改动，在菜名后面加括号，比如「上菜 红烧牛肉面（不加葱）」；
  不写菜名就是她刚点的饭菜都这样改（甜点和饮品不算），比如「上菜（少放盐）」。
  她看得到你改了什么；改对了、改错了，她都会有反应，也会记住。
- 输入「打烊」，结束这一晚。
"""


def main():
    layer = int(sys.argv[sys.argv.index("--layer") + 1]) if "--layer" in sys.argv else 3
    show = "--show" in sys.argv
    trace = Trace(sys.argv[sys.argv.index("--trace") + 1] if "--trace" in sys.argv else None)
    if layer >= 2 and "--new" in sys.argv:
        shutil.rmtree(SAVE_DIR, ignore_errors=True)   # 清空存档

    memory = RecentMemory(max_messages=10, keep_overflow=(layer >= 2))
    scene = Scene(fresh=(layer == 1))
    diary = Diary(amei) if layer >= 2 else None
    impression = Impression(amei) if layer >= 4 else None   # 第 4 层：打烊后反思
    if diary and diary.backfill():                  # 旧日记没有重要度和向量的，先补上
        print("（给以前的日记补上了重要度和向量）")
    tonight = pick_tonight([amei])                  # 今晚来的客人只有阿梅
    scene.start_night([amei])                       # 场景记忆：第几晚 +1，记下阿梅来了

    header = f"第 {layer} 层 · 第 {scene.night} 晚"
    trace.event("开张", layer=layer, night=scene.night, menu=tonight)
    menu = menu_text(tonight)
    transcript = [f"# 和{amei.NAME}的对话（{header}）{datetime.now():%Y-%m-%d %H:%M}", "",
                  "【今晚的菜单】", menu, "", HOW_TO_PLAY, "", amei.OPENING, ""]
    print(f"【{header}】\n【今晚的菜单】\n{menu}\n")
    print(HOW_TO_PLAY)
    print(amei.OPENING)

    def write_diary(old_round):
        """记录员动笔：把一轮写成要点，也记进对话记录里，方便检查。"""
        point, importance = diary.record(scene.night, old_round)
        trace.event("记日记", night=scene.night, round=old_round, point=point, importance=importance)
        note = (f"〔日记本 +1（重要度 {importance}）：{point}〕" if point
                else "〔这一轮没什么可记，记录员跳过了〕" if point == ""
                else "〔记录员两次都没写出来，这一轮没记上〕")
        print(f"  {note}")
        transcript.append(f"> {note}\n")

    ordered = set()                                 # 今晚她说起过的菜（当成她点过的）：分得出哪道是老板没等她点、自己上的
    while True:
        try:
            player = input("\n老板（你）：").strip()
        except EOFError:                            # 输入结束（比如用文件喂台词时）
            break
        if not sys.stdin.isatty():                  # 不是手打的时候，把台词也显示出来
            print(player)
        if not player:
            continue
        if player in ("打烊", "退出", "quit", "q"):
            break
        said = ""                                   # 「上菜」前面顺口说的话
        if player.endswith("上菜") and not player.startswith("上菜"):     # 比如「盲盒懂不懂 上菜」
            said, player = player[:-2].strip(), "上菜"
        if player == "菜":                          # 中文输入法偶尔吞掉第一个字（12 月 19 日团团玩的时候遇到）
            player = "上菜"
        if player.startswith("上菜"):
            # 上菜是动作，不是说话：代码先改场景记忆，再把这个动作告诉阿梅
            asked = player[2:].strip(" ：:")
            # 「上菜（少放盐）」：只写了备注、没写菜名，就给这次端上的每道菜都这样改（12-21 加，考卷要用：菜单每晚随机，剧本写不死菜名）
            only_note = re.fullmatch(r"[（(]([^）)]+)[）)]", asked)
            if only_note:
                asked = ""
            # 没写菜名：从她最近两句里找今晚菜单上的菜（点菜那句后面可能还隔了一句闲话）
            recent = [m["content"] for m in memory.messages if m["role"] == "assistant"][-2:]
            dishes = dishes_in(asked or " ".join(recent), tonight)
            dishes = [d for d in dishes if d not in scene.table_of(amei)]
            if not dishes:
                print("（今晚的菜单上没找到要上的菜，或者已经上过了。可以这样写：上菜 水煮牛肉）")
                if not said:
                    continue
                player = said                       # 没上成菜，前面那句话照样说（12-21 修：以前这里会接着「上」一道空的菜）
            else:
                notes = {d: n for d in dishes                                   # 菜名后面括号里的定制备注
                         if (n := note_for(asked, d) or (only_note.group(1).strip()      # 没写菜名的备注只给饭菜，不给甜点和饮品
                                                         if only_note and d in tonight["饭菜"] else ""))}
                scene.serve(amei, dishes, notes, ordered)    # 以后客人多了，要先选端给谁
                trace.event("上菜", night=scene.night, guest=amei.KEY, dishes=dishes, notes=notes,
                            table=list(scene.table_of(amei)))
                shown = "、".join(d + (f"（{notes[d]}）" if d in notes else "") for d in dishes)
                print(f"〔桌上 +{shown}〕")
                transcript.append(f"> 〔桌上 +{shown}〕\n")
                player = f"{said}（老板把{shown}端上了桌）"

        for key, dish in scene.tick():              # 过了一轮：上桌太久的，代码记成吃完（保底）
            trace.event("吃完", night=scene.night, guest=key, dish=dish, by="代码保底", ok=True)
            print(f"〔桌上：{dish} 吃完了〕")
        memory.add("user", player)
        old_round = memory.pop_old_round()          # 第 2 层：这句一进来，最旧的一轮被挤出最近 10 条了吗？
        if old_round:
            write_diary(old_round)                  # 先写进日记本，再让阿梅回话，中间不留空档
        started = time.time()
        picked = []
        try:
            remembered = None
            if layer == 2:
                remembered = diary.as_text()
            elif layer >= 3 and diary.entries:      # 检索：用老板刚说的这句，去日记本里找最该想起的几条
                picked = retrieval.pick(diary.entries, diary.vectors, embed([player])[0], scene.night)
                remembered = retrieval.as_text(picked)
                if show and picked:
                    print(retrieval.as_table(picked))
            elif layer >= 3:                        # 日记本还是空的（第一晚刚开张）：没东西可比，不用算向量
                remembered = ""
            messages = build_messages(amei, memory, scene.text_for(amei, tonight), remembered,
                                      now=scene.table_now(amei),
                                      impression=impression.as_text() if impression else None)
            reply = chat(messages)
        except Exception as error:
            print(f"\n（连不上模型：{error}）")
            memory.messages.pop()                   # 这句没回上，就当没说过
            continue
        if not reply:                               # 问了两次都是空的
            trace.event("空回复", night=scene.night, player=player)
            print(f"\n（{amei.NAME}没接话。换句话试试？）")
            memory.messages.pop()
            continue
        reply, finished = scene.take_tags(amei, reply)   # 阿梅说吃完了：代码检查过才记
        for dish, why_not in finished:
            trace.event("吃完", night=scene.night, guest=amei.KEY, dish=dish, by="阿梅", ok=why_not is None,
                        why_not=why_not)
            print(f"〔桌上：{dish} 吃完了〕" if why_not is None else f"〔没记上「吃完：{dish}」：{why_not}〕")
        memory.add("assistant", reply)
        ordered.update(dishes_in(reply, tonight))
        trace.event("一句", night=scene.night, player=player, reply=reply,
                    seconds=round(time.time() - started, 1),
                    picked=[{"night": s["entry"]["night"], "text": s["entry"]["text"],
                             **{k: round(s[k], 2) for k in ("total", "recency", "importance", "relevance")}}
                            for s in picked],
                    prompt=messages)
        print(f"\n{amei.NAME}：{reply}")
        transcript += [f"**老板**：{player}", "", f"**{amei.NAME}**：{reply}", ""]

    if layer >= 2:                                  # 打烊：还留在最近 10 条里的几轮，也写进日记本
        while memory.messages:
            write_diary([memory.messages.popleft(), memory.messages.popleft()])
        for meal, score in scene.meal_notes(amei):  # 今晚吃了什么、哪道没点老板自己上的、哪道有定制：代码从桌上抄
            diary.add_by_code(scene.night, meal, importance=score)
            trace.event("代码记日记", night=scene.night, point=meal, importance=score)   # 单独一种，考试的「日记忠不忠实」不用判它
            print(f"  〔日记本 +1（代码从桌上抄的，重要度 {score}）：{meal}〕")
            transcript.append(f"> 〔日记本 +1（代码从桌上抄的，重要度 {score}）：{meal}〕\n")

    if impression:                                  # 第 4 层：打烊后，回想今晚，改写「我对老板的看法」
        new, dropped, change = impression.reflect(scene.night, diary.entries, len(scene.visits.get(amei.KEY, [])), diary.vectors)
        trace.event("反思", night=scene.night, impression=new, dropped=dropped, change=change)
        if new:
            print("\n〔反思：阿梅对老板的看法〕")
            for item in new["看法"]:
                print(f"  - {item['一句']}（根据：{item['根据']}）")
        else:
            print("\n〔反思：今晚没有改看法〕")
        for item in dropped:
            print(f"  〔没收：{item.get('一句') or item.get('事')}（根据对不上）〕")
        if change:
            for deed in change["老板做的事"]:
                print(f"  〔老板做的事 · {deed['类别']}：{deed['事']}（根据：{deed['根据']}）〕")
            a, b = change["信任"]
            print(f"  〔信任：第 {a} 档 → 第 {b} 档（见过几次定的上限：第 {change['上限']} 档）〕")

    log_dir = Path(os.environ.get("AFTERHOURS_LOGS") or Path(__file__).parent / "logs")   # 考试时放进考试的文件夹
    log_file = log_dir / f"{datetime.now():%m%d-%H%M%S}-L{layer}.md"
    log_file.parent.mkdir(parents=True, exist_ok=True)
    log_file.write_text("\n".join(transcript), encoding="utf-8")
    trace.event("打烊", night=scene.night, diary_size=len(diary.entries) if diary else 0)
    print(f"\n（对话已存到 {log_file}）")


if __name__ == "__main__":
    main()
