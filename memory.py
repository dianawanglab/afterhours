# 最近几句对话（第 1 层就有）。
# deque 是一个两头都能进出的队列。
# 第 1 层：装满 10 条就自动挤掉最旧的，挤掉的就没了。
# 第 2 层：挤出去的那一轮先交出来（pop_old_round），交给记录员写进日记本。
from collections import deque


class RecentMemory:
    def __init__(self, max_messages=10, keep_overflow=False):
        self.max = max_messages                        # 10 条 = 最近 5 轮（玩家 + 阿梅）
        self.keep_overflow = keep_overflow
        self.messages = deque() if keep_overflow else deque(maxlen=max_messages)

    def add(self, role, text):
        # role 只有两种："user" 是玩家，"assistant" 是 NPC
        self.messages.append({"role": role, "content": text})

    def pop_old_round(self):
        """第 2 层用：玩家刚说完一句、总数超过 10 条时，从最旧的一头拿走一轮（2 条）交出来。
        没超过就交出空列表。"""
        if not self.keep_overflow or len(self.messages) <= self.max:
            return []
        return [self.messages.popleft(), self.messages.popleft()]

    def as_list(self):
        return list(self.messages)[-self.max:]           # 发给模型的永远只有最近 10 条
