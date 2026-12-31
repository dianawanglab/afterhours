# 小馆 After Hours

**LLM NPC 记忆研究：受人脑记忆启发的分层记忆——工作记忆、长时记忆、检索、反思、遗忘，以及多个 NPC 之间的记忆。**
*Brain-inspired layered memory for LLM NPCs: working memory, long-term memory, retrieval, reflection, forgetting, and memory between NPCs.*

深夜小餐馆，玩家是新来的老板，常客是摆咖啡车的阿梅和还没什么人气的小歌手小白。研究的问题是：**怎样让 NPC 记得住、记得对、而且像人一样记？**

---

![小馆 After Hours](docs/screenshot.png)

## 快速开始 Quick Start

需要 Python 3.9+，无第三方依赖。*Requires Python 3.9+, no dependencies.*

```bash
git clone https://github.com/dianawanglab/afterhours.git
cd afterhours
cp .env.example .env
python3 server.py
```

打开 <http://localhost:8900>，在「演示用」里选「第十晚」。*Open the URL and pick 第十晚 (Night 10) under 演示用 (Demo).*

- **API key**：在 `.env` 中填入 `DEEPSEEK_API_KEY` 和 `OPENAI_API_KEY`。不填也能浏览演示存档，但不能对话。*Without keys you can browse the demo save, but not chat.*
- **Mac**：也可以双击 `start.command`，后台意外断开会自动重开。*On a Mac you can also double-click `start.command`; it restarts the server if it stops.*
- **Windows**：把后两行换成 `copy .env.example .env` 和 `python server.py`。*On Windows, use these two commands instead.*

**演示建议**：问阿梅「你之前教过我什么？」，再点开调料瓶选「四味都尝」，对比第 1～4 层记忆对同一句话的回答。

---

## English summary

A late-night diner. You are the new owner; the regulars are Amei, who runs a coffee cart, and Xiaobai, a little-known singer. The project studies NPC memory rather than game content.

- **Layer 1**: persona + last 10 messages (baseline).
- **Layer 2**: scene memory (facts written only by code: night, visits, menu, what's on the table) + a diary. Messages pushed out of the window are summarized by a "recorder" model into diary entries.
- **Layer 3**: retrieval. Each diary entry is scored by recency, importance and relevance (embeddings); the top 8 are recalled. Based on *Generative Agents* (Park et al., 2023).
- **Layer 4**: reflection. After closing, each guest updates their views of the owner, citing diary entries; trust (4 levels) is computed by code and gates what they will share.
- **Layer 5**: forgetting. Memories rated above 5 fade more slowly; nothing is deleted.
- **Layer 6**: multiple NPCs, each with a separate memory. A guest knows only what they saw, heard or were told. Guests decide on their own whether to talk to each other, when to stop, and whether to speak first; they also form views of each other.
- **Evaluation**: the same exam (5-night scripts, 3 runs per layer) for every layer, graded by two models from different vendors (DeepSeek + OpenAI). They must agree; disagreements go to a human. Every turn is traced.

Principle: *code runs the process; the LLM summarizes, scores and speaks.*

Models: `deepseek-flash` (NPC, recorder, judge 1), `gpt-6-luna` (judge 2), `text-embedding-3-small` (embeddings).

---

## 从哪看起

1. **结果**：`eval/results/` 里每个文件夹是一次考试，先看 `成绩单.md`。
   - `eval/results/1219-0216/成绩单.md`：第 1、2、3 层的对比。
   - `eval/results/1219-0722/成绩单.md`：很久以前的事（③④），第 2 层 0/3，第 3 层 3/3。
2. **每一句背后发生了什么**：同一个文件夹里的 `追踪-L3-第1遍.md`，写着每一句检索挑了哪几条日记、发给模型的全文、模型回了什么。
3. **代码**：从 `game.py` 开始，每一层记忆各占一个文件（见下面的表）。

## 记忆分层

| 层 | 加了什么 | 像人脑的 | 文件 |
|---|---|---|---|
| 1 | 人设 + 最近 10 条对话 | 工作记忆（working memory） | `memory.py`、`npcs/` |
| 2 | 场景记忆（只有代码写）+ 日记本（记录员把挤出去的对话写成要点） | 长时记忆（long-term memory） | `scene.py`、`diary.py` |
| 3 | 检索：新近度、重要度、相关度三个分加起来，挑最该想起的 8 条 | 遗忘曲线、提取线索（retrieval cue） | `retrieval.py` |
| 4 | 反思：打烊后更新对老板的看法，每句都要有日记当依据；信任 4 档由代码计算 | 熟悉、信任、自我暴露 | `reflect.py` |
| 5 | 遗忘：重要度 6 分以上的事淡得慢；日记不删除 | 遗忘曲线 | `retrieval.py` |
| 6 | 多个 NPC，各有各的记忆：旁边的人听得见，小声说的听不见，没来的不知道，没介绍过就叫不出名字。老板去后厨时，两人自己决定聊不聊、聊什么、什么时候停。店里安静下来，或旁边那位上了菜，客人也会自己决定要不要主动开口。打烊后更新对另一位客人的看法 | 心理理论（theory of mind） | `game.py`、`scene.py`、`regard.py` |

每次客人说话前，模型按固定顺序收到：人设 → 店里的情况 → 对老板的看法（第 4 层）→ 记得的事 → 最近几句（`prompt.py`）。

## 运行

### 模型

| 用途 | 模型 | 代码 |
|---|---|---|
| 客人说话 | deepseek-flash | `game.py`、`llm.py` |
| 记录员：写日记、打重要度 | deepseek-flash | `diary.py` |
| 反思：对老板、对另一位客人 | deepseek-flash | `reflect.py`、`regard.py` |
| 客人白天碰上的事 | deepseek-flash | `daily.py` |
| 向量：日记条目、检索时的查询 | text-embedding-3-small | `diary.py`、`llm.py` |
| 评估：裁判 1 / 裁判 2 | deepseek-flash / gpt-6-luna | `eval/exam.py` |

裁判只在评估时使用。只运行第 1 层时，只需要 DeepSeek 的 key。

### 网页版

四个入口：继续自己的存档、从第一晚开始，以及两份演示存档。「第六晚」来自评估中实际跑过的五晚，小白第一次来；「第十晚」在它之后又跑了四晚，两位客人已经认识。演示存档里只有老板的台词是写好的，客人的话、日记和看法都由模型生成。每说一句自动存档，退出后可以接着当晚继续。

店内物件均可点击，对应不同的记忆模块：

| 物件 | 内容 |
|---|---|
| 客人 | 选择对话对象（阿梅、小白）；对话框里的「小声」只让选中的那位听见 |
| 左上角四盏灯笼 | 信任等级（4 档）和每晚变化的原因 |
| 墙上的木牌 | 今日菜单，点击上菜；红色「饮品」打开完整菜单 |
| 门帘 / 「去后厨」 | 老板离开，看客人自己聊；聊完并排看两本日记 |
| 照片墙 | 客人眼里的另一位客人：看法、依据、愿意聊到哪（4 档），以及旧看法后来怎么了 |
| 日记本 | 本轮检索到的日记和三项得分；全部日记，墨水深浅对应新近度 |
| 招财猫 | 反思结果：客人对老板的看法、依据，以及旧看法后来怎么了 |
| 四味调料 | 同一句话用第 1～4 层记忆分别回答（不写入日记） |
| 挂历 | 场景记忆：第几晚、见过几次、桌上有什么 |
| 「营业中」木牌 | 打烊：写日记、反思，进入下一晚 |

画面全部由 SVG 代码绘制（`web/art.js`）。布局和配色的参数在 `web/look.json`。

网页版存档在 `web/saves/`，与终端版的 `saves/` 分开。

### 终端版

    python3 main.py --new             # 第 3 层，清空存档，从第 1 晚开始
    python3 main.py                   # 接着上一晚往下过
    python3 main.py --layer 4         # 第 4 层（加反思）；--layer 1 / 2 对比用
    python3 main.py --show            # 每句都显示检索挑了哪几条日记、各几分
    python3 main.py --trace 文件.jsonl # 追踪：每一步记进文件
    python3 main.py --new < eval/scripts/night1.txt   # 用台词文件自动跑

玩的时候：
- **上菜**：输入「上菜」，把阿梅刚点的、今晚菜单上有的端上桌；也可以写「上菜 提拉米苏 手冲咖啡」。阿梅只能吃喝桌上有的东西。
- **打烊**：结束这一晚。对话存在 `logs/`，日记本、场景记忆、看法存在 `saves/`（`saves/` 不上传）。

## 评估（考试）

考卷在 `eval/questions.py`，长剧本 5 晚台词在 `eval/scripts/`。考试用自己的临时存档，不碰 `saves/`。

| 档 | 命令 | 什么时候用 |
|---|---|---|
| **一次全考** | `python3 eval/all.py --yes` | 最贵，开考前先想好。改完一大块再考：下面这些全跑，合成一张按「本事」排的总成绩单 |
| 规则题 | `python3 eval/rules.py` | 改了任何代码都先跑：44 条规则，几秒，不花钱。加 `--break` 会故意弄坏 44 种，看题目抓不抓得住 |
| 考官自测 | `python3 eval/judge_check.py` | 改了题目或判卷标准：每题给裁判一句对的、一句错的，看分不分得清 |
| 小测 | `python3 eval/quick.py` | 只改了记录员：拿录好的对话让记录员重写，不重玩 |
| 反思小测 | `python3 eval/reflect_quick.py` | 只改了反思：拿存好的日记直接反思 |
| 只重判 | `python3 eval/exam.py --judge-only eval/results/文件夹` | 只改了判卷规则，不重考 |
| 只考几层 | `python3 eval/exam.py --layers 3 --runs 3` | 只改了某一层 |
| 阿梅主考卷 | `python3 eval/exam.py` | 第 1～4 层各 3 遍，最贵，改完一大块再考 |
| 多位客人 | `python3 eval/company.py` | 改了旁听、小声说、谁来、后厨、主动开口：连过三晚。加 `--break whisper` 或 `--break names` 是故意弄坏 |
| 小白 | `python3 eval/xiaobai.py` | 改了小白或信任：好老板四晚、劝退老板三晚 |
| 好老板、凶老板 | `python3 eval/good.py`、`python3 eval/rude.py` | 改了反思或信任：看阿梅的信任升降对不对 |
| 填人工判定 | `python3 eval/exam.py --apply eval/results/文件夹` | 不花钱 |

**判卷**：每道题两个裁判（deepseek-flash 和 gpt-6-luna）都判，意见一样才算数。不一样的放进 `待你判.md`，在「你的判定：」后面写上结论，再运行 `--apply`，成绩单就换上人工判定。

**没考完整就不算成绩**：模型连不上时考试会直接停下。`402` 是 DeepSeek 余额不足，`429` 是问得太密（会先自动等一等再试）。

每次考试和小测最后都有一张「这次花了多少」的表（`usage.py` 记的）。

## 文件

| 文件 | 做什么 |
| --- | --- |
| game.py | 一晚怎么过：说话、上菜、打烊、换一层记忆重答。终端版和网页版都用它 |
| main.py | 终端版：读玩家输入、打印回复 |
| server.py | 网页版的后台，只在自己电脑上开 |
| web/ | 网页：`art.js` 画面，`app.js` 动作，`style.css` 样式，`demo_night5/`、`demo_night9/` 演示存档 |
| llm.py | 和 deepseek-flash 说话；`embed()` 用 OpenAI 算向量 |
| prompt.py | 按固定顺序拼发给模型的消息 |
| memory.py | 第 1 层：最近 10 条对话，挤出去的那一轮交给记录员 |
| scene.py | 第 2 层：场景记忆（第几晚、谁来过几次、今晚的菜单、桌上有什么），只有代码写 |
| diary.py | 第 2 层：记录员 + 每位客人的日记本；第 3 层顺手打重要度、存向量 |
| retrieval.py | 第 3 层：三个分加起来挑 8 条（参数在文件开头） |
| reflect.py | 第 4 层：打烊后反思，写看法、算信任 |
| regard.py | 第 4 层：打烊后写「我眼里的他／她」（客人对另一位客人的看法），算愿意聊到哪 |
| daily.py | 每晚带一件新鲜事来：打烊后在后台替每位客人写一件第二天白天的小事，检查过才进日记 |
| views.py | 第 4 层：两种反思共用。回看 6 条旧日记，旧看法逐条更新，最多留 6 句 |
| menu.py | 大菜单，每晚挑「今日菜单」、排谁来的规则 |
| npcs/ | 每位客人一个文件：人设、在乎什么（`ABOUT`）、留意什么（`NOTICES`）、看重什么（`VALUES`）、不让步的（`LINES`）、过去的事（`PAST`，到了那一档才发给模型）、信任升得多快（`TRUST_PACE`）、和别的客人聊到哪（`TALK_LEVELS`）、白天会碰上什么（`DAY_THREADS`、`DAY_LIMITS`）、多久来一次（`COMES`） |
| tracing.py | 追踪 |
| usage.py | 记每次调用用了多少 token、花了多少钱 |
| eval/ | 考试：`exam.py` 考试程序、`questions.py` 考卷、`scripts/` 长剧本、`results/` 每次的结果 |
| .env.example | 填 key 的模板 |
| docs/ | README 里的截图 |
