# 和模型说话的地方：把一串消息发给 deepseek-flash，拿回一句回复。
# key 放在本文件夹的 .env 里。程序不会打印 key。
import http.client
import json
import os
import random
import time
import urllib.error
import urllib.request
from pathlib import Path

import usage                      # 花费统计（只在考试时记）

MODEL = "deepseek-flash"          # 演 NPC 的模型就是在这一行选的
URL = "https://api.deepseek.com/chat/completions"
ENV_FILES = [Path(__file__).parent / ".env"]


def post(request, timeout, limit=60):
    """把请求发出去。对方说「太忙了」（429 或 5xx）就等一等再试；别的错照样报。
    玩游戏时最多等 4 秒左右；考试时（有 AFTERHOURS_USAGE）同时问的人多，肯多等几次。
    timeout：多久没动静就算断了；limit：一次总共最多等几秒。对方有时一直说「还在想」却不回话，挂过六分钟，所以两样都要。"""
    waits = (2, 5, 10, 20, 40) if os.environ.get("AFTERHOURS_USAGE") else (1, 3)
    for wait in (*waits, None):
        try:
            with urllib.request.urlopen(request, timeout=timeout) as response:
                end, parts = time.time() + limit, []
                while part := response.read1(65536):
                    parts.append(part)
                    if time.time() > end:
                        raise TimeoutError("等太久了")
                data = json.loads(b"".join(parts))
                if not isinstance(data, dict):               # 偶尔只回一个 null，也算没回答
                    raise ValueError("模型回了一个空的回答")
                return data
        except urllib.error.HTTPError as error:
            if wait is None or not (error.code == 429 or error.code >= 500):
                raise
        except (urllib.error.URLError, OSError, http.client.HTTPException, ValueError):      # 断了一下网、或者很久没动静：也再试。12 月 29 日加：以前打烊时断一下，正在写的那轮日记就丢了
            if wait is None:
                raise
        time.sleep(wait * random.uniform(0.7, 1.3))          # 错开一点，免得大家又同时来问


def load_key(name="DEEPSEEK_API_KEY"):
    for env_file in ENV_FILES:
        if env_file.exists():
            # 写明编码：中文 Windows 默认按 GBK 读，碰到 .env 里的中文说明会报错；-sig 是防记事本在开头加的记号
            for line in env_file.read_text(encoding="utf-8-sig", errors="replace").splitlines():
                if line.startswith(name + "="):
                    value = line.split("=", 1)[1].strip()
                    if value:                  # 等号后面是空的，就去下一个文件找
                        return value
    return None


def chat(messages, temperature=0.6, max_tokens=800, tries=2, who="阿梅"):
    # deepseek-flash 回答前会先「想一想」（reasoning），想的部分也算在 max_tokens 里。
    # 偶尔会想完了却没说话（回复是空的），所以空了就再问一次。
    for _ in range(tries):
        reply = _call(messages, temperature, max_tokens, who)
        if reply:
            return reply
    return ""


def _call(messages, temperature, max_tokens, who):
    key = load_key()
    if not key:
        raise RuntimeError("没找到 DEEPSEEK_API_KEY，请检查 .env")
    body = json.dumps({
        "model": MODEL,
        "messages": messages,
        "temperature": temperature,
        "max_tokens": max_tokens,
    }).encode("utf-8")
    request = urllib.request.Request(URL, data=body, headers={
        "Content-Type": "application/json",
        "Authorization": f"Bearer {key}",
    })
    data = post(request, timeout=45, limit=60 if max_tokens <= 2000 else 240)      # 反思要想很久，多给一点
    usage.log(who, MODEL, data.get("usage"))
    return (data["choices"][0]["message"].get("content") or "").strip()


# ---- 第 3 层用：把一句话变成向量（一串 1536 个数），意思越像，向量离得越近 ----
EMBED_MODEL = "text-embedding-3-small"      # DeepSeek 没有向量模型，所以这一步用 OpenAI
EMBED_URL = "https://api.openai.com/v1/embeddings"


def embed(texts):
    """texts 是一串句子，返回同样多的向量。一次可以送很多句，只算一次调用。"""
    key = load_key("OPENAI_API_KEY")
    if not key:
        raise RuntimeError("没找到 OPENAI_API_KEY，请检查 .env")
    body = json.dumps({"model": EMBED_MODEL, "input": texts}).encode("utf-8")
    request = urllib.request.Request(EMBED_URL, data=body, headers={
        "Content-Type": "application/json",
        "Authorization": f"Bearer {key}",
    })
    data = post(request, timeout=60)
    usage.log("向量", EMBED_MODEL, data.get("usage"))
    return [item["embedding"] for item in data["data"]]
