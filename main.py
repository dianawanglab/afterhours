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
# 一晚上怎么过的规则在 game.py（网页版 server.py 也用它）；这里只管读你打的字、把结果打印出来。
import os
import shutil
import sys
from pathlib import Path

from diary import SAVE_DIR
from game import HOW_TO_PLAY, Shop
from menu import menu_text
from npcs import amei
from tracing import Trace


def main():
    layer = int(sys.argv[sys.argv.index("--layer") + 1]) if "--layer" in sys.argv else 3
    trace = Trace(sys.argv[sys.argv.index("--trace") + 1] if "--trace" in sys.argv else None)
    if layer >= 2 and "--new" in sys.argv:
        shutil.rmtree(SAVE_DIR, ignore_errors=True)   # 清空存档

    shop = Shop([amei], layer, trace)               # 今晚来的客人只有阿梅
    shop.show = "--show" in sys.argv
    print(f"【{shop.header}】\n【今晚的菜单】\n{menu_text(shop.tonight)}\n")
    print(HOW_TO_PLAY)
    print(amei.OPENING)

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
        shop.say(player)

    shop.close()
    log_file = shop.save_log(Path(os.environ.get("AFTERHOURS_LOGS") or Path(__file__).parent / "logs"))   # 考试时放进考试的文件夹
    trace.event("打烊", night=shop.scene.night, diary_size=shop.diary_size())
    print(f"\n（对话已存到 {log_file}）")


if __name__ == "__main__":
    main()
