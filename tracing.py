# 追踪（trace）：把每一步都记下来，出了问题能顺着记录找到是哪一步错的。
# （文件名叫 tracing.py，不叫 trace.py，是因为 Python 自带一个叫 trace 的模块，重名会打架）
# 用法：python3 main.py --trace 文件名.jsonl
# 每一行是一个 JSON，记一件事：开张、老板说了一句（检索挑了哪几条、发给模型的全文、回了什么、用了几秒）、记录员写了什么。
# 考试程序 eval/exam.py 会读这个文件，再整理成人能读的「追踪-*.md」。
import json
import time


class Trace:
    def __init__(self, path=None):
        self.file = open(path, "a", encoding="utf-8") if path else None

    def event(self, kind, **data):
        if self.file:
            self.file.write(json.dumps({"kind": kind, "time": round(time.time(), 2), **data},
                                       ensure_ascii=False) + "\n")
            self.file.flush()
