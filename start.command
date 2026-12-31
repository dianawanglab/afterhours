#!/bin/bash
# 双击打开小馆（Mac）。后台意外断了会自己重开；开着的时候电脑不会睡着。关掉：在这个窗口按 Control + C
cd "$(dirname "$0")" || exit 1
for pid in $(lsof -ti tcp:8900 -sTCP:LISTEN); do      # 已经有一个小馆开着，就换成这一个
  ps -o command= -p "$pid" | grep -q "server.py" && kill "$pid" && sleep 1
done
trap 'echo; echo "关掉了，明晚见。"; exit 0' INT
(sleep 2; open "http://localhost:8900") &
while true; do
  caffeinate -di python3 server.py && break
  echo "后台断了，1 秒后自动重开。"
  sleep 1
done
