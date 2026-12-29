# 第 2 层记忆：场景记忆（店里的「公告板」）。
# 只有代码会写它，模型只读，所以永远只有一个版本。
# demo v1 只有阿梅一位客人，所以先只记三件事：今天是第几晚、每位客人哪几晚来过、今晚的菜单。
# 以后客人多了，再给每件事标上「谁在场」（设计方案「还在讨论」最后一条）。
# 12 月 19 日加了第四件：桌上有什么（空间记忆）。老板输入「上菜」，代码把菜写到桌上，
# 阿梅只能吃喝桌上有的东西。以前没点汤却「把汤喝了」，就是因为没人记得桌上到底有什么。
# 桌子是每位客人一块（团团提的）：以后客人多了，每个人面前的东西不一样，各看各的。
# 吃完：阿梅自己决定哪一句说吃完（在回复末尾写〔吃完：菜名〕），代码检查了才记；
# 代码管时间：上桌 3 轮以后提示「吃了一阵了」，6 轮还没吃完就直接记成吃完（保底）。
import json
import re

from diary import SAVE_DIR
from menu import menu_text

SAVE_FILE = SAVE_DIR / "scene.json"      # 和日记本放在同一个存档文件夹
EATING_HINT = 3       # 上桌几轮以后，提示「吃了一阵了」
EATING_DONE = 6       # 上桌几轮以后还没说吃完，代码直接记成吃完（默认值；角色可以在人设文件里写自己的 EATING_DONE）
FINISH_TAG = re.compile(r"\s*〔[吃喝]完[:：]?\s*([^〕]*)〕")    # 阿梅写给代码看的标记，老板看不到
STRAY_TAG = re.compile(r"\s*〔[^〕]*〕?")      # 〔〕只给代码用：写歪了的（比如「〔这行不写〕」）也不给老板看，12 月 28 日加
# 12 月 21 日：她偶尔写空的〔吃完：〕，以前的规则要求冒号后至少一个字，空的就漏到对话里、还被记录员看到了。现在空的也去掉。
# 12 月 28 日：热茶她写成〔喝完：热茶〕，也漏到了对话里。现在「吃完」「喝完」都认。


class Scene:
    def __init__(self, fresh=False):
        # fresh=True：不读存档，从第 0 晚开始（第 1 层对比用，也不会存档）
        self.fresh = fresh
        if SAVE_FILE.exists() and not fresh:
            data = json.loads(SAVE_FILE.read_text(encoding="utf-8"))
        else:
            data = {"night": 0, "visits": {}}
        self.night = data["night"]        # 新老板开张以来的第几晚
        self.visits = data["visits"]      # 比如 {"amei": [1, 2]}：阿梅第 1、2 晚来过
        self.names = data.get("names", {})    # 谁知道谁的名字，比如 {"amei": ["xiaobai"]}
        # 今晚每位客人面前那块桌上有的菜，每人一块，互不相干。比如
        # {"amei": [{"菜": "水煮牛肉", "上桌": 2, "吃完": False}]}：第 2 轮上的桌，还没吃完
        table = data.get("table", {})
        self.table = {k: [d if isinstance(d, dict) else {"菜": d, "上桌": 0, "吃完": False} for d in v]
                      for k, v in table.items()} if isinstance(table, dict) else {}
        self.round = data.get("round", 0)     # 今晚老板说到第几句了（算吃了多久用）

    def start_night(self, guests):
        """开张：晚数 +1，记下今晚来了谁。"""
        self.night += 1
        self.table = {}                   # 新的一晚，桌子都是空的
        self.round = 0
        for guest in guests:
            self.visits.setdefault(guest.KEY, []).append(self.night)
        self.save()

    def save(self):
        if self.fresh:
            return
        SAVE_FILE.parent.mkdir(parents=True, exist_ok=True)
        SAVE_FILE.write_text(json.dumps({"night": self.night, "visits": self.visits, "table": self.table,
                                         "round": self.round, "names": self.names},
                                        ensure_ascii=False, indent=2), encoding="utf-8")

    def tick(self):
        """老板每说一句，过一轮。上桌太久还没吃完的，代码直接记成吃完（保底）。返回这一轮被保底吃完的菜。"""
        self.round += 1
        done = []
        for key, dishes in self.table.items():
            for d in dishes:
                if not d["吃完"] and self.round - d["上桌"] >= d.get("保底", EATING_DONE):
                    d["吃完"] = True
                    done.append((key, d["菜"]))
        self.save()
        return done

    def serve(self, guest, dishes, notes=None, ordered=None):
        """上菜：只有代码会往桌上放东西。放在这位客人面前。
        notes：老板的定制备注，比如 {"红烧牛肉面": "不加葱"}；ordered：今晚她说起过的菜，不在里面的就是老板自己上的。"""
        mine = self.table.setdefault(guest.KEY, [])
        for dish in dishes:
            if dish not in self.table_of(guest):
                mine.append({"菜": dish, "上桌": self.round + 1, "吃完": False,   # 端上桌这一轮算第 0 轮
                             "保底": getattr(guest, "EATING_DONE", EATING_DONE),
                             "备注": (notes or {}).get(dish, ""),
                             "点了": ordered is None or dish in ordered})
        self.save()

    def table_of(self, guest):
        """这位客人桌上有过的菜名（吃完的也算，免得同一道又上一次）。"""
        return [d["菜"] for d in self.table.get(guest.KEY, [])]

    def finish(self, guest, dish):
        """阿梅说吃完了：代码检查过才记。返回 None 表示记上了，否则返回为什么没记。"""
        found = next((d for d in self.table.get(guest.KEY, []) if d["菜"] == dish), None)
        if not found:
            return "桌上没有这道"
        if found["吃完"]:
            return "已经吃完过了"
        if self.round - found["上桌"] < 1:
            return "刚端上来，还没开始吃"
        found["吃完"] = True
        self.save()
        return None

    def take_tags(self, guest, reply):
        """从阿梅的回复里取出〔吃完：……〕标记，交给 finish 检查。返回（去掉标记的回复，[(菜, 没记上的原因或 None)]）。"""
        results = []
        for name in FINISH_TAG.findall(reply):
            name = re.sub(r"[（(][^）)]*[）)]", "", name)       # 她偶尔连定制备注一起写，比如〔吃完：红烧牛肉面（不加葱）〕
            for dish in re.split(r"[、，,\s]+", name.strip()):
                if dish and dish not in ("无", "没有"):      # 12-19 考试里出现过〔吃完：无〕
                    results.append((dish, self.finish(guest, dish)))
        return STRAY_TAG.sub("", FINISH_TAG.sub("", reply)).strip(), results

    def text_for(self, guest, tonight):
        """拼给这位客人看的那一段「店里的情况」。"""
        lines = [f"今晚是新老板接手小馆的第 {self.night} 晚。"]
        nights = self.visits.get(guest.KEY, [])
        if len(nights) <= 1:
            lines.append("今晚是你第一次见到新老板。")
        else:
            lines.append(f"这是你第 {len(nights)} 次见到新老板，上一次是第 {nights[-2]} 晚。")

        lines.append(f"\n今晚的菜单：\n{menu_text(tonight)}")
        all_tonight = [d for items in tonight.values() for d in items]
        has = [d for d in guest.LIKES if d in all_tonight]          # 喜欢的菜里，今晚有的
        missing = [d for d in guest.LIKES if d not in all_tonight]  # 今晚没有的
        if has:
            lines.append(f"你喜欢的菜里，今晚有：{'、'.join(has)}。")
        if missing:
            lines.append(f"今晚没有：{'、'.join(missing)}，做不了，不要点，最多随口说一句想吃。")
        lines.append("只能从上面的菜单里点。")
        # 12 月 28 日：团团说「菜单20」（指面），她把 15 的手冲也跟着改成 20，所以加了后两句；同一天改轻：她老在报价钱
        lines.append("价钱都写在菜单上。结账照菜单算，不用问老板多少钱。点菜时不用报价钱。"
                     "只有老板说的价和菜单对不上，才照菜单说清是哪一样、多少钱，不要跟着改。")
        return "\n".join(lines)

    # ---- 名字：没听见过，就不知道（12 月 28 日团团提的）----
    def label(self, guest, other):
        """这位客人心里怎么称呼那一位：听见过名字才叫名字，不然就是「那位戴白耳机的男生」。"""
        return other.NAME if other.KEY in self.names.get(guest.KEY, []) else other.CALLED

    def hear_name(self, guest, other):
        """听见那一位的名字了。第一次听见返回 True。"""
        known = self.names.setdefault(guest.KEY, [])
        if other.KEY in known:
            return False
        known.append(other.KEY)
        self.save()
        return True

    def together(self, guest, other):
        """这两位客人哪几晚都在店里（算上今晚）。"""
        return [n for n in self.visits.get(guest.KEY, []) if n in self.visits.get(other.KEY, [])]

    def company_text(self, guest, everyone, mode="说话", chatted=()):
        """店里还有谁（12 月 28 日加，小白来了以后）。只有一位客人、也没遇见过别人时，什么都不写。
        只写代码知道的事实：谁在、谁没来、碰见过几次、别人桌上有什么。别人聊过什么，靠她自己的日记。
        mode：说话（老板正常跟你说）、小声（旁边的人听不见）、后厨（老板不在，客人自己聊）。
        chatted：已经和哪几位自己聊过天（聊过了，那杯咖啡就不用再从头提）。"""
        lines = []
        for other in everyone:
            if other.KEY == guest.KEY:
                continue
            who, here = self.label(guest, other), self.night in self.visits.get(other.KEY, [])
            together = [n for n in self.together(guest, other) if n < self.night]
            if here:
                lines.append(f"今晚{who}也在，就坐在你旁边。" + (f"你们以前在这家店碰见过 {len(together)} 次。" if together else "你们在这家店是第一次碰见。"))
                if who == other.NAME:       # 知道名字以后也要写明是谁：不写，就看不出是男生还是女生（12 月 29 日，小白被喊「阿姨」，阿梅没觉得不对）
                    lines.append(f"{who}就是{other.CALLED}。")
                else:
                    lines.append(f"你不知道{other.TA}叫什么。老板要是提起一个你没听过的名字，多半说的就是旁边这位，先问一句「是旁边这位吗」，再照你知道的答。")
                knows = guest.KNOWS.get(other.KEY, "")
                lines.append(knows.replace("除了这件事，你们不熟。", "这件事你们早就聊过了，不用再从头提。") if other.KEY in chatted else knows)
                table = [d["菜"] + ("（吃完了）" if d["吃完"] else "") for d in self.table.get(other.KEY, [])]
                lines.append(f"{who}面前的桌上：{'、'.join(table) or '还空着'}。那是{other.TA}的，你不能吃。")
                lines.append({"小声": f"老板现在是小声跟你说话，{who}听不见。",
                              "后厨": "老板去后厨忙了，听不见你们说话。",
                              "主动": f"老板在柜台后面忙，这会儿没在跟谁说话。你要是开口，{who}也听得见。老板小声跟你说过的事，别在这时候说出来。",
                              "说话": f"老板现在是在跟你说话，{who}听得见，但没有插嘴。老板小声跟你说过的事，别在这时候说出来。"}[mode])
                lines.append(f"关于{other.TA}，你只知道上面写的、【你记得的事】里有的、和今晚听{other.TA}说过的。别的不知道就说不知道。不要替{other.TA}说话。")
            elif together:
                lines.append(f"{who}今晚没来。你们在这家店碰见过 {len(together)} 次。你不知道今晚为什么没来，老板问起就说不知道，不要替{other.TA}编原因。")
        return "\n".join(x for x in lines if x)

    def meal_notes(self, guest):
        """打烊时给日记本的几条：[(要点, 重要度), …]。从桌上抄，代码写的，不会编。
        12 月 21 日加：桌子第二天会清空，所以由代码每晚记一条「吃了什么、哪样没吃完」（重要度 2，平常事），
        第二天老板问「昨天吃的啥」她答得上。记录员也会记点菜那几轮，这条是代码抄的总账，不会编。
        另外两种不平常的，各单独记一条（团团定的）：
          老板没等她点、自己上的菜：是她喜欢的（LIKES）重要度 5，不是的 3；
          老板给菜写了定制备注（不加葱之类）：重要度 4。两样都有的，合成一条，重要度取高的。"""
        mine = self.table.get(guest.KEY, [])
        if not mine:
            return []
        eaten = [d["菜"] for d in mine if d["吃完"]]
        left = [d["菜"] for d in mine if not d["吃完"]]
        parts = []
        if eaten:
            parts.append(f"在小馆吃了{'、'.join(eaten)}")
        if left:
            parts.append(f"{'、'.join(left)}上了但没吃完")
        notes = [("，".join(parts) + "。", 2)]
        likes = getattr(guest, "LIKES", [])
        for d in mine:
            unasked = not d.get("点了", True)
            if not unasked and not d.get("备注"):
                continue
            text, score = f"老板上的{d['菜']}", 0
            if unasked:
                text = f"我没点，老板自己上了{d['菜']}" + ("，是我爱吃的" if d["菜"] in likes else "")
                score = 5 if d["菜"] in likes else 3
            if d.get("备注"):
                text += f"，做法是：{d['备注']}"
                score = max(score, 4)
            notes.append((text + "。", score))
        return notes

    def table_now(self, guest):
        """「此刻你面前的桌上」：每一轮放在发给模型的最后面，离老板那句话最近。
        12-19 考试发现：桌子写在前面的【店里的情况】里，老板一说「尝尝」，她就开吃了，对话里的暗示压过了规则。
        这一条只在阿梅说话时临时加上，不存进对话记录，记录员看不到。"""
        mine = self.table.get(guest.KEY, [])
        if not mine:
            return "【此刻店里的情况，不是老板说的话】\n你面前的桌上：还什么都没有。点的菜还没上，不能吃、不能喝，也不要说已经吃到了。"
        def state(d):
            if d.get("备注"):                  # 老板的定制备注，她看得到
                return ("老板的做法：" + d["备注"] + "，") + plain(d)
            return plain(d)

        def plain(d):
            if d["吃完"]:
                return "吃完了"
            return "已上，吃了一阵了" if self.round - d["上桌"] >= EATING_HINT else "已上"
        return ("【此刻店里的情况，不是老板说的话】\n"
                f"你面前的桌上：{'、'.join(d['菜'] + '（' + state(d) + '）' for d in mine)}。\n"
                "只有桌上没吃完的东西能吃、能喝。点了还没上的，不要说已经吃到、喝到了；吃完了的，就没有了。\n"
                "你把桌上哪样吃完、喝完的时候，在这次回复的最后另起一行写〔吃完：菜名〕。"
                "这一行是给店里记账用的，老板看不到。没吃完就不写。什么时候吃完你自己定，按你平时吃饭的速度。")
