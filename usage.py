# 花费统计：每调用一次模型，记一行「谁、用的哪个模型、发了多少 token、回了多少 token」。
# 只有设了环境变量 AFTERHOURS_USAGE（一个文件路径）才记；自己玩的时候不记。
# token 是模型计费的单位，中文大约一个字一个多 token。
import json
import os
import threading
from collections import defaultdict
from pathlib import Path

# 每百万 token 多少美元。12 月 19 日从官方价格页抄的：
#   DeepSeek：https://api-docs.deepseek.com/zh-cn/quick_start/pricing （用的是高峰价；低峰时段是一半）
#   OpenAI：https://developers.openai.com/api/docs/pricing （Standard、短上下文）
# 价格会变，算出来的钱只是估计，以后台账单为准。
PRICES = {
    "deepseek-flash": {"发": 0.30, "缓存": 0.006, "回": 1.20},
    "gpt-6-luna": {"发": 0.10, "缓存": 0.01, "回": 0.50},
    "text-embedding-3-small": {"发": 0.02, "缓存": 0.02, "回": 0.0},
}

_lock = threading.Lock()


def log(who, model, usage):
    path = os.environ.get("AFTERHOURS_USAGE")
    if not path or not usage:
        return
    line = {"谁": who, "模型": model,
            "发": usage.get("prompt_tokens", 0),
            "回": usage.get("completion_tokens", 0),
            "缓存命中": usage.get("prompt_cache_hit_tokens", 0)}   # DeepSeek 会告诉你有多少是缓存命中的（更便宜）
    with _lock, open(path, "a", encoding="utf-8") as f:
        f.write(json.dumps(line, ensure_ascii=False) + "\n")


def summary(path):
    """把用量文件整理成一张表（markdown）。"""
    path = Path(path)
    if not path.exists():
        return "没有用量记录。"
    rows = defaultdict(lambda: [0, 0, 0, 0])           # 次数、发、回、缓存命中
    for line in path.read_text(encoding="utf-8").splitlines():
        e = json.loads(line)
        r = rows[(e["谁"], e["模型"])]
        r[0] += 1
        r[1] += e["发"]
        r[2] += e["回"]
        r[3] += e["缓存命中"]
    priced = any(m in PRICES for _, m in rows)
    head = "| 谁 | 模型 | 调用几次 | 发出 token | 其中缓存命中 | 回来 token |" + (" 大约花了（美元） |" if priced else "")
    out = [head, "|---|---|---|---|---|---|" + ("---|" if priced else "")]
    total = [0, 0, 0, 0, 0.0]
    for (who, model), (n, sent, got, hit) in sorted(rows.items(), key=lambda kv: -kv[1][1]):
        cost = ""
        if priced:
            p = PRICES.get(model)
            c = ((sent - hit) * p["发"] + hit * p["缓存"] + got * p["回"]) / 1e6 if p else 0
            total[4] += c
            cost = f" {c:.4f} |" if p else " 没填价格 |"
        out.append(f"| {who} | {model} | {n} | {sent:,} | {hit:,} | {got:,} |{cost}")
        for i, v in enumerate((n, sent, got, hit)):
            total[i] += v
    out.append(f"| **合计** | | {total[0]} | {total[1]:,} | {total[3]:,} | {total[2]:,} |"
               + (f" {total[4]:.4f} |" if priced else ""))
    return "\n".join(out)
