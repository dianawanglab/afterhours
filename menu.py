# 菜单：大菜单放在这里，每晚由代码挑出「今日菜单」。
# 规则（设计方案「菜单」一节）：每晚 6 道饭菜 + 2 道甜点，饮品和米饭天天有；
# 12 月 19 日团团加的：米饭（天天有）、阳春面；绿豆糕换成鲜花饼。
# 今晚来的每位客人，菜单上至少有 1 道他喜欢的。
import random
import re

DISHES = {
    "饭": ["照烧鸡腿饭", "鳗鱼饭", "茶泡饭", "咖喱饭", "韩式石锅拌饭", "西班牙海鲜饭", "寿司手卷"],
    "面": ["红烧牛肉面", "奶油培根意面", "千层面", "越南牛肉河粉", "阳春面"],
    "菜和小吃": ["红烧小排", "水煮牛肉", "广式肠粉", "饺子", "关东煮", "一人份寿喜烧", "薯条", "汉堡"],
    "蔬菜和豆腐": ["蒜蓉炒青菜", "番茄炒蛋", "麻婆豆腐"],
}
DESSERTS = ["提拉米苏", "葡式蛋挞", "冰淇淋厚多士", "松饼", "鲜花饼"]
STAPLES = ["米饭"]                 # 主食，天天有，想配菜就能来一碗
DRINKS = ["手冲咖啡", "啤酒", "热茶", "鲜榨果汁", "珍珠奶茶"]
HIDDEN = ["家常红烧鸡腿"]          # 听故事解锁，现在还不会出现在菜单上

# 价格（元）：街角小店，按普通上班族吃得起来定。代码定价，阿梅照着付，不用每次问。
PRICES = {
    "照烧鸡腿饭": 22, "鳗鱼饭": 32, "茶泡饭": 15, "咖喱饭": 20, "韩式石锅拌饭": 24, "西班牙海鲜饭": 35, "寿司手卷": 18,
    "红烧牛肉面": 20, "奶油培根意面": 24, "千层面": 26, "越南牛肉河粉": 20, "阳春面": 10,
    "红烧小排": 28, "水煮牛肉": 30, "广式肠粉": 12, "饺子": 15, "关东煮": 15, "一人份寿喜烧": 38, "薯条": 10, "汉堡": 18,
    "蒜蓉炒青菜": 12, "番茄炒蛋": 14, "麻婆豆腐": 15,
    "提拉米苏": 18, "葡式蛋挞": 8, "冰淇淋厚多士": 22, "松饼": 14, "鲜花饼": 6,
    "米饭": 2,
    "绿豆糕": 8,          # 已经下了菜单；留着价格，是因为旧的考试记录里还有它，重新判卷要用
    "手冲咖啡": 15, "啤酒": 10, "热茶": 5, "鲜榨果汁": 12, "珍珠奶茶": 12,
}

ALL_DISHES = [dish for dishes in DISHES.values() for dish in dishes]


def pick_tonight(guests):
    """挑出今晚的菜单。guests 是今晚来的客人（每位客人有一个 LIKES 列表）。"""
    dishes, desserts = [], []
    for guest in guests:                                  # 先给每位客人放 1 道他喜欢的
        liked = [d for d in guest.LIKES if d not in dishes + desserts]
        if liked:
            choice = random.choice(liked)
            (desserts if choice in DESSERTS else dishes).append(choice)
    rest = [d for d in ALL_DISHES if d not in dishes]     # 剩下的位置随机补满
    dishes += random.sample(rest, 6 - len(dishes))
    rest = [d for d in DESSERTS if d not in desserts]
    desserts += random.sample(rest, 2 - len(desserts))
    random.shuffle(dishes)                                # 打乱顺序，看不出哪道是特意放的
    return {"饭菜": dishes, "主食": STAPLES, "甜点": desserts, "饮品": DRINKS}


def who_comes(everyone, night, visits):
    """今晚谁来，由代码排（12 月 28 日定）。everyone 是全部客人，visits 是每位客人哪几晚来过。
    还没到他第一次来的那晚就不来；到了那晚一定来；连着两晚没来，第三晚一定来；其他时候看各自的 COMES。
    至少来一位：都没排上，就请最常来的那位。"""
    able = [g for g in everyone if night >= g.FIRST_NIGHT]
    def comes(g):
        nights = visits.get(g.KEY, [])
        return not nights or night - nights[-1] > 2 or random.random() < g.COMES
    return [g for g in able if comes(g)] or [max(able, key=lambda g: g.COMES)]


def dishes_in(text, tonight):
    """找出这句话里提到的、今晚菜单上有的菜（按菜单顺序）。上菜用。"""
    return [d for items in tonight.values() for d in items if d in text]


# 客人点菜常说简称（「手冲也来一杯」「来两个蛋挞」）。12 月 28 日修：以前只认全名，端上按钮不出现，日记还会错写成「我没点」。
SHORT = {"手冲": "手冲咖啡", "蛋挞": "葡式蛋挞", "厚多士": "冰淇淋厚多士", "寿喜烧": "一人份寿喜烧", "牛肉面": "红烧牛肉面", "河粉": "越南牛肉河粉",
         "奶茶": "珍珠奶茶", "石锅拌饭": "韩式石锅拌饭", "拌饭": "韩式石锅拌饭", "意面": "奶油培根意面", "青菜": "蒜蓉炒青菜", "肠粉": "广式肠粉"}


def ordered_in(text, tonight):
    """客人这句话里点了哪几道：全名都算；简称要像在点菜（「来杯……」「……来一份」）才算，光是聊到不算。"""
    hits = set(dishes_in(text, tonight))
    for short, dish in SHORT.items():
        if re.search(rf"(?<![不没后本原起])(?:来|要|加|点)(?:上|了)?(?:[一两二三半]?[个份杯碗块盘]|[一两]点)(?:热的?)?{short}"
                     rf"|{short}(?:也|再|就|给我|先)*(?:来|要)(?:上)?[一两二三个份杯碗块盘]", text):
            hits.add(dish)
    return [d for items in tonight.values() for d in items if d in hits]


def note_for(text, dish):
    """「上菜 红烧牛肉面（不加葱）」里，这道菜后面括号里的定制备注。没有就返回空字符串。"""
    found = re.search(re.escape(dish) + r"\s*[（(]([^）)]+)[）)]", text)
    return found.group(1).strip() if found else ""


def menu_text(tonight):
    return "\n".join(f"{kind}：{'、'.join(f'{d} {PRICES[d]}元' for d in items)}"
                     for kind, items in tonight.items())
