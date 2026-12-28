# 小馆 After Hours

**LLM NPC 记忆研究：受人脑记忆启发的分层记忆——工作记忆、长时记忆、检索、反思。**
*Brain-inspired layered memory for LLM NPCs: working memory, long-term memory, retrieval, and reflection.*

深夜小餐馆，玩家是新来的老板，常客阿梅每晚来吃饭。研究的问题是：**怎样让 NPC 记得住、记得对、而且像人一样记？**
这是暑假项目「回声列车（EchoTransit）」的重置版：第一版只留最后 6 条对话，NPC 三个来回以前的事就不记得了。

---

## 打开网页版 Quick start

![小馆：阿梅坐在柜台边](docs/screenshot.png)

不用装别的东西，电脑上有 Python 3.9 以上就行（在 Mac 上试过）。网页要靠自己电脑上的小后台，所以直接双击 `web/index.html` 打不开。

**1. 下载**（或者点 GitHub 页面绿色的 Code → Download ZIP，解压后在终端进到那个文件夹）

    git clone https://github.com/dianawanglab/afterhours.git
    cd afterhours

**2. 填 key**：运行下面这句，再打开 `.env`，填上自己的 DeepSeek 和 OpenAI key。只想先看看画面，可以跳过这一步。

    cp .env.example .env

**3. 开店**

    python3 server.py

**4.** 浏览器打开 <http://localhost:8900>，选「熟客的第六晚」。

| | 没填 key | 填了 key |
|---|---|---|
| 看画面，翻演示存档里的日记本、灯笼、招财猫、挂历 | 可以 | 可以 |
| 和阿梅聊天、上菜、打烊、尝四味调料 | 不行 | 可以 |

**可以试试**：问她「你之前教过我什么？」，再点调料瓶选「四味都尝」，看同一句话第 1～4 层记忆分别怎么答。

*No packages to install (Python 3.9+). Clone, copy `.env.example` to `.env` and add your own DeepSeek and OpenAI keys, run `python3 server.py`, open http://localhost:8900 and pick the second save (熟客的第六晚, "a regular's sixth night"). Without keys you can still look around the demo save, but you can't chat.*

---

## English summary

A late-night diner. You are the new owner; Amei, a regular, comes in every night. The project studies NPC memory rather than game content.

- **Layer 1**: persona + last 10 messages (baseline, like v1).
- **Layer 2**: scene memory (facts written only by code: night, visits, menu, what's on the table) + a diary. Messages pushed out of the window are summarized by a "recorder" model into diary entries.
- **Layer 3**: retrieval. Each diary entry is scored by recency, importance and relevance (embeddings); the top 8 are recalled. Based on *Generative Agents* (Park et al., 2023).
- **Layer 4**: reflection. After closing, Amei writes her impression of the owner, citing diary entries; trust (4 levels) is computed by code and gates what she will share.
- **Evaluation**: the same exam (5-night scripts, 3 runs per layer) for every layer, graded by two models from different vendors (DeepSeek + OpenAI). They must agree; disagreements go to a human. Every turn is traced.

Principle: *code runs the process; the LLM summarizes, scores and speaks.*

Models: `deepseek-flash` (NPC, recorder, judge 1), `gpt-6-luna` (judge 2), `text-embedding-3-small` (embeddings).

---

## 从哪看起

1. **结果**：`eval/results/` 里每个文件夹是一次考试，先看 `成绩单.md`。
   - `eval/results/1219-0216/成绩单.md`：第 1、2、3 层的对比。
   - `eval/results/1219-0722/成绩单.md`：很久以前的事（③④），第 2 层 0/3，第 3 层 3/3。
2. **每一句背后发生了什么**：同一个文件夹里的 `追踪-L3-第1遍.md`，写着每一句检索挑了哪几条日记、发给模型的全文、模型回了什么。
3. **代码**：从 `main.py` 开始，每一层记忆各占一个文件（见下面的表）。

## 记忆分层

| 层 | 加了什么 | 像人脑的 | 文件 |
|---|---|---|---|
| 1 | 人设 + 最近 10 条对话 | 工作记忆（working memory） | `memory.py`、`npcs/amei.py` |
| 2 | 场景记忆（只有代码写）+ 日记本（记录员把挤出去的对话写成要点） | 长时记忆（long-term memory） | `scene.py`、`diary.py` |
| 3 | 检索：新近度、重要度、相关度三个分加起来，挑最该想起的 8 条 | 遗忘曲线、提取线索（retrieval cue） | `retrieval.py` |
| 4 | 反思：打烊后写「我对老板的看法」，信任 4 档跟着变 | 熟悉、信任、自我暴露 | `reflect.py` |
| 5 | （计划）设计好的遗忘 | | |
| 6 | （计划）多个 NPC，各有各的记忆 | 心理理论（theory of mind） | |

每次阿梅说话前，模型按固定顺序收到：人设 → 店里的情况 → 她对老板的看法（第 4 层）→ 她记得的事 → 最近几句（`prompt.py`）。

## 运行

需要两个 key，放在本文件夹的 `.env` 里（`.env` 不会传到 GitHub，照 `.env.example` 自己建一份）：

    DEEPSEEK_API_KEY=你的 DeepSeek key
    OPENAI_API_KEY=你的 OpenAI key

每个 key 用在哪：

| 什么时候 | 做什么 | 模型（key） | 代码位置 |
|---|---|---|---|
| 玩的时候 | 演阿梅说话 | deepseek-flash（DeepSeek） | `main.py` |
| 玩的时候 | 记录员：把挤出去的对话写成日记，顺手打重要度 | deepseek-flash（DeepSeek） | `diary.py` |
| 玩的时候 | 每条日记、第 3 层起老板的每句话算向量 | text-embedding-3-small（OpenAI） | `diary.py`、`main.py` |
| 玩的时候（第 4 层） | 打烊后反思 | deepseek-flash（DeepSeek） | `reflect.py` |
| 只在考试时 | 裁判 1 | deepseek-flash（DeepSeek） | `eval/exam.py` 的 `JUDGES` 第 1 个 |
| 只在考试时 | 裁判 2 | gpt-6-luna（OpenAI） | `eval/exam.py` 的 `JUDGES` 第 2 个 |
| 只在考试时 | 重要度检查：两家各再打一遍分，和记录员比 | 两家都用 | `eval/exam.py` |

玩的时候没有裁判，裁判只在 `eval/` 里考试时出现。只玩第 1 层（没有日记本）的话，只要 DeepSeek 的 key 就够了。

*Setup: create a `.env` file in this folder with your own `DEEPSEEK_API_KEY` and `OPENAI_API_KEY` (OpenAI is used for embeddings and the second judge).*

### 网页版（展示用）

    python3 server.py                 # 然后用浏览器打开 http://localhost:8900，按 Control + C 关掉

门口有三个入口：接着开店、从第一晚开始、熟客的第六晚（演示存档：考试里真的玩过的五晚）。店里的东西都能点：

| 点什么 | 看到什么 |
|---|---|
| 客人 | 选跟谁说话，对话框里会写上名字。店里有三个座位，现在只有阿梅 |
| 左上角四盏灯笼 | 正在说话的这位客人信任第几档，每晚因为什么变 |
| 墙上的木牌 | 一块一道菜，点了端到客人面前；红牌子「饮品」打开整张菜单 |
| 日记本 | 刚才想起了哪几条、三个分各多少；整本日记 |
| 招财猫 | 打烊后的反思：她觉得老板是个什么样的人，每晚新想到了什么，根据哪几条日记（和灯笼不同：灯笼管她愿意说多少） |
| 四味调料 | 同一句话，用第 1～4 层记忆各答一次（不写进日记） |
| 挂历 | 场景记忆：第几晚、见过几次、桌上有什么 |
| 营业中 | 打烊，写日记，反思 |

画面全是代码画的（`web/art.js`），没有图片。右上角「调一调」（`web/tune.js`）可以拖店里的东西，改颜色、大小和阿梅的样子；点「存好」会写进 `web/look.json`，想回到原样就点「恢复原样」再「存好」。

网页的存档在 `web/saves/`，和终端版的 `saves/` 分开。字体要联网才有，断网时换成电脑自带的楷体。

### 终端版

    python3 main.py --new             # 第 3 层，清空存档，从第 1 晚开始
    python3 main.py                   # 接着上一晚往下过
    python3 main.py --layer 4         # 第 4 层（加反思）；--layer 1 / 2 对比用
    python3 main.py --show            # 每句都显示检索挑了哪几条日记、各几分
    python3 main.py --trace 文件.jsonl # 追踪：每一步记进文件
    python3 main.py --new < tests/night1.txt   # 用台词文件自动跑

玩的时候：
- **上菜**：输入「上菜」，把阿梅刚点的、今晚菜单上有的端上桌；也可以写「上菜 提拉米苏 手冲咖啡」。阿梅只能吃喝桌上有的东西。
- **打烊**：结束这一晚。对话存在 `logs/`，日记本、场景记忆、看法存在 `saves/`（`saves/` 不上传）。

## 评估（考试）

考卷在 `eval/questions.py`，长剧本 5 晚台词在 `eval/scripts/`。考试用自己的临时存档，不碰 `saves/`。

| 档 | 命令 | 什么时候用 |
|---|---|---|
| 小测 | `python3 eval/quick.py` | 只改了记录员：拿录好的对话让记录员重写，不重玩 |
| 反思小测 | `python3 eval/reflect_quick.py` | 只改了反思：拿存好的日记直接反思 |
| 只重判 | `python3 eval/exam.py --judge-only eval/results/文件夹` | 只改了判卷规则，不重考 |
| 只考几层 | `python3 eval/exam.py --layers 3 --runs 3` | 只改了某一层 |
| 全考 | `python3 eval/exam.py` | 第 1～4 层各 3 遍，最贵，改完一大块再考 |
| 填人工判定 | `python3 eval/exam.py --apply eval/results/文件夹` | 不花钱 |

**判卷**：每道题两个裁判（deepseek-flash 和 gpt-6-luna）都判，意见一样才算数。不一样的放进 `待你判.md`，在「你的判定：」后面写上结论，再运行 `--apply`，成绩单就换上人工判定。

每次考试和小测最后都有一张「这次花了多少」的表（`usage.py` 记的）。

## 文件

| 文件 | 做什么 |
| --- | --- |
| game.py | 一晚怎么过：说话、上菜、打烊、换一层记忆重答。终端版和网页版都用它 |
| main.py | 终端版：读玩家输入、打印回复 |
| server.py | 网页版的后台，只在自己电脑上开 |
| web/ | 网页：`art.js` 画面，`app.js` 动作，`style.css` 样式，`demo_night5/` 演示存档 |
| llm.py | 和 deepseek-flash 说话；`embed()` 用 OpenAI 算向量 |
| prompt.py | 按固定顺序拼发给模型的消息 |
| memory.py | 第 1 层：最近 10 条对话，挤出去的那一轮交给记录员 |
| scene.py | 第 2 层：场景记忆（第几晚、谁来过几次、今晚的菜单、桌上有什么），只有代码写 |
| diary.py | 第 2 层：记录员 + 每位客人的日记本；第 3 层顺手打重要度、存向量 |
| retrieval.py | 第 3 层：三个分加起来挑 8 条（参数在文件开头） |
| reflect.py | 第 4 层：打烊后反思，写看法、算信任 |
| menu.py | 大菜单，和每晚挑「今日菜单」的规则 |
| npcs/amei.py | 阿梅的静态人设、信任升得多快（`TRUST_PACE`） |
| tracing.py | 追踪 |
| usage.py | 记每次调用用了多少 token、花了多少钱 |
| eval/ | 考试：`exam.py` 考试程序、`questions.py` 考卷、`scripts/` 长剧本、`results/` 每次的结果 |
| .env.example | 填 key 的模板 |
| docs/ | README 里的截图 |
| tests/ | 手动测试用的台词 |
