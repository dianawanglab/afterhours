# 规则题（12 月 28 日加）：归代码管的事，不用请模型，几秒钟，不花钱。改了任何代码，先跑这个。
#   cd ~/Desktop/afterhours && python3 eval/rules.py            全部规则查一遍
#   python3 eval/rules.py --break                               再把规则一条条故意弄坏，看题目抓不抓得住
# 做法：用一个「假模型」代替 DeepSeek（要它说什么就说什么），真的把游戏跑起来，看代码做得对不对。
# 存档放临时文件夹，不碰你自己的。
import json
import random
import re
import sys
import tempfile
from types import SimpleNamespace
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
import daily                                                 # noqa: E402
import diary                                                 # noqa: E402
import game                                                  # noqa: E402
import prompt                                                # noqa: E402
import menu                                                  # noqa: E402
import reflect                                               # noqa: E402
import views                                                 # noqa: E402
import regard                                                # noqa: E402
import retrieval                                             # noqa: E402
import scene                                                 # noqa: E402
from npcs import amei, xiaobai                               # noqa: E402

BOTH = [amei, xiaobai]
MENU = {"饭菜": ["红烧牛肉面", "水煮牛肉", "照烧鸡腿饭"], "主食": ["米饭"], "甜点": ["提拉米苏", "葡式蛋挞"], "饮品": ["手冲咖啡", "热茶", "珍珠奶茶"]}
says, seen = {}, []              # says：假模型要说什么；seen：发给它的全文


def fake_chat(messages, temperature=0, max_tokens=0, tries=2, who="阿梅"):
    text = "\n".join(m["content"] for m in messages)
    seen.append((who, text))
    if who == "记录员":
        return says.get("记录员") or messages[1]["content"].replace("\n", " ")[:300] + "\n重要度：5"
    return says.get(who, "嗯。")


def fake_embed(texts):
    return [[1.0 if c in t else 0.0 for c in "狗荷包蛋咖啡唱歌柚子雪糕面茶"] + [0.1] for t in texts]


def shop(guests=BOTH, layer=4, fresh=True, **kw):
    if fresh:
        game.use_saves(Path(tempfile.mkdtemp()))
        says.clear()
    seen.clear()
    made = game.Shop(guests, layer, tell=lambda line: None, everyone=BOTH, **kw)
    if not kw:
        made.tonight = MENU
    return made


def prompt_of(name):
    return next(t for who, t in reversed(seen) if who == name or (name in "小白阿梅" and who == "阿梅" and f"你是{name}" in t))


def heard_loud():
    s = shop(); s.say("我家小狗叫荷包蛋", "amei")
    assert "荷包蛋" in str(s.seats["xiaobai"].heard), "大声说的，旁边没听见"


def heard_whisper():
    s = shop(); s.say("柚子雪糕是秘密", "amei", True)
    assert not s.seats["xiaobai"].heard, "小声说的，旁边听见了"
    s.say("你好", "xiaobai")
    assert "柚子" not in prompt_of("小白"), "小声说的，进了小白的提示词"
    s.close()
    assert "柚子" not in str(s.seats["xiaobai"].diary.entries), "小声说的，进了小白的日记"
    assert "柚子" in str(s.seats["amei"].diary.entries), "听见的人自己没记"


def absent():
    s = shop([amei]); s.say("隔壁周奶奶送了腌萝卜", "amei"); s.close()
    s = shop(fresh=False); s.say("你好", "xiaobai")
    assert "萝卜" not in prompt_of("小白"), "没来的那晚，他也知道"


def names():
    s = shop(); s.say("你好", "amei")
    assert xiaobai.CALLED in prompt_of("阿梅") and "小白" not in prompt_of("阿梅"), "没介绍过就知道名字"
    s.say("旁边这位叫小白", "amei"); s.say("你好", "amei")
    assert "今晚小白也在" in prompt_of("阿梅"), "介绍过还不知道名字"


def who_is_who():
    s = shop(); s.say("旁边这位叫小白", "amei"); s.say("你好", "amei")
    assert "小白就是那位戴白耳机的男生" in prompt_of("阿梅"), "知道名字以后，就看不出他是男生了"
    assert "的男生" in xiaobai.PERSONA[:40] and "的女生" in amei.PERSONA[:40], "人设里没写自己是男生还是女生"


def past_by_level():
    s = shop(); s.say("你好", "xiaobai"); low = prompt_of("小白")
    assert "重庆" in low and "鼓掌的是你妈" not in low and "谁去看了" in low, "第 1 档就把第 3 档的过去发给他了"
    s.seats["xiaobai"].impression.trust = 3; s.say("你好", "xiaobai"); mid = prompt_of("小白")
    assert "鼓掌的是你妈" in mid and "坐办公室" not in mid, "到了第 3 档，过去没跟着多说"
    s.aside_start(); s.aside_next(); s.aside_next()
    assert "鼓掌的是你妈" not in [t for _, t in seen if "你是小白" in t][-1], "后厨里该看愿意聊到哪，不该看对老板的信任"


def recent_ten():
    s = shop([amei])
    for i in range(6):
        s.say(f"第{i}句话", "amei")
    seat = s.seats["amei"]
    assert len(seat.memory.messages) == 10 and "第0句话" in seat.diary.entries[0]["text"] and len(seat.diary.entries) == 1, "超过 5 个来回，最早的没有当场写进日记"


def close_writes_all():
    s = shop([amei]); s.say("一", "amei"); s.say("二", "amei"); s.close()
    assert not s.seats["amei"].memory.messages and len(s.seats["amei"].diary.entries) == 2, "打烊时剩下的没写进日记"


def diary_in_order():
    """两边穿插着聊、中间去一趟后厨、退出再进来：聊到一半和打烊以后，日记都按发生的先后排。"""
    def check(s, when):
        for x in s.seats.values():
            es = x.diary.entries
            order = [int(n) for e in es for n in re.findall(r"第(\d+)件", e["text"])[:1]]
            assert order == sorted(order), f"{when}，{x.guest.NAME}的日记先后乱了：{order}"
            assert x.diary.vectors == fake_embed([e["text"] for e in es]), "日记挪了位置，向量没跟着挪"
        return s
    s, n = shop(), 0
    for i in range(4):
        n += 1; s.say(f"第{n}件 面", "amei")
    for i in range(7):
        n += 1; s.say(f"第{n}件 咖啡", "xiaobai" if i % 3 else "amei")
    n += 1; says["阿梅"] = says["小白"] = json.dumps({"选": "说话", "内容": f"第{n}件 唱歌"}, ensure_ascii=False)
    s.aside_start(); s.aside_next(); s.aside_next(); s.aside_end(); says.clear()
    check(s, "聊到一半")
    kept = json.loads(json.dumps(s.snapshot(), ensure_ascii=False)); s = shop(fresh=False, resume=kept)
    for i in range(8):
        n += 1; s.say(f"第{n}件 狗", "xiaobai" if i % 2 else "amei")
    check(s, "接着玩"); s.close(); check(s, "打烊以后")
    assert all(len(re.findall("第", str([e["text"] for e in x.diary.entries]))) >= n for x in s.seats.values()), "有的没写进日记"


def resume():
    s = shop(); s.say("我家小狗叫荷包蛋", "amei"); s.say("上菜 热茶", "amei"); s.say("柚子", "xiaobai", True)
    kept = json.loads(json.dumps(s.snapshot()))
    again = shop(fresh=False, resume=kept)
    assert again.scene.night == s.scene.night, "接着开店变成了新的一晚"
    assert json.loads(json.dumps(again.snapshot())) == kept, "接着玩以后，今晚的东西不一样了"
    assert again.scene.table_of(amei) == ["热茶"], "桌上的菜没了"


def order_short():
    want = {"手冲也来一杯": ["手冲咖啡"], "给我来两个蛋挞": ["葡式蛋挞"], "来碗牛肉面": ["红烧牛肉面"], "红烧牛肉面": ["红烧牛肉面"],
            "昨天那杯手冲不错": [], "不要那杯手冲": [], "后来那杯手冲怎么样": [], "今晚没有牛肉面？": []}
    for text, dishes in want.items():
        assert menu.ordered_in(text, MENU) == dishes, f"「{text}」认成了 {menu.ordered_in(text, MENU)}"


def order_noted():
    s = shop([amei]); says["阿梅"] = "手冲也来一杯。"; s.say("喝点什么？", "amei")
    assert s.wanted(s.seats["amei"]) == ["手冲咖啡"], "说了简称，没有「端上」"
    s.say("上菜", "amei"); s.close()
    assert "我没点" not in str(s.seats["amei"].diary.entries), "点过的菜，日记写成我没点"


def unasked():
    s = shop([amei]); s.say("上菜 红烧牛肉面（不加葱）", "amei"); s.close()
    e = s.seats["amei"].diary.entries[-1]
    assert "我没点" in e["text"] and "不加葱" in e["text"] and e["importance"] == 5, "没点的菜、定制没记对"


def off_menu():
    s = shop([amei])
    assert s.say("上菜 佛跳墙", "amei")["kind"] == "没上成" and not s.scene.table_of(amei), "菜单上没有的也端上去了"


def own_table():
    s = shop(); s.say("上菜 珍珠奶茶", "xiaobai")
    assert not s.scene.table_of(amei) and "都没有" in s.scene.table_now(amei), "别人的菜跑到她桌上了"


def tags():
    s = shop([amei]); s.say("上菜 热茶", "amei")
    says["阿梅"] = "喝完了。\n〔喝完：热茶〕〔这行不写〕"
    assert s.say("好喝吗", "amei")["reply"] == "喝完了。", "给代码看的标记漏出来了"
    assert s.scene.table["amei"][0]["吃完"], "喝完没记上"


def not_yet():
    s = shop([amei]); says["阿梅"] = "好了。〔吃完：水煮牛肉〕"; s.say("好吃吗", "amei")
    assert not s.scene.table_of(amei), "没上的菜被记成吃完"


def tonight_label():
    e = lambda n, t: {"entry": {"night": n, "text": t}}
    text = retrieval.as_text([e(1, "旧事"), e(3, "松饼")], 3)
    assert "今晚：松饼" in text and "第 1 晚：旧事" in text and "不是上回" in text, "今晚的日记没标清楚"


def pick_relevant():
    es = [{"night": 1, "text": "老板家小狗叫荷包蛋", "importance": 6}] + [{"night": 9, "text": f"热茶{i}", "importance": 3} for i in range(20)]
    got = retrieval.pick(es, fake_embed([e["text"] for e in es]), fake_embed(["你还记得我家狗荷包蛋吗"])[0], 10)
    assert len(got) == 8 and got[0]["entry"] is es[0], "很久以前、最相关的那条没挑中"


def big_fades_slow():
    """重要的忘得慢：同一晚的两件事，过几晚以后 9 分的比 3 分的清楚；小事照旧每晚 × 0.9；今晚的都是 1；重要度本身不变。"""
    big, small = ({"night": 1, "text": "x", "importance": i} for i in (9, 3))
    f = retrieval.recency_of
    assert f(big, 1) == f(small, 1) == 1, "今晚的事应该最清楚"
    assert abs(f(small, 8) - 0.9 ** 7) < 1e-9, "小事不该淡得更快"
    assert f(big, 8) > f(small, 8) + 0.2 and f(big, 8) < 1, "大事没有忘得慢"
    got = retrieval.score_all([big, small], [[1.0, 0.0]] * 2, [1.0, 0.0], 8)
    assert [s["importance"] for s in got] == [0.9, 0.3] and got[0]["recency"] == f(big, 8), "打分没用上，或者重要度被改了"


def later_attached():
    """约好的事后来做完了：旧日记被想起来时，下文要接上；没有下文的不接；下文已经想起来的不重复接。"""
    es = [{"night": 4, "text": "老板约我明晚看单子", "importance": 6}, {"night": 5, "text": "单子贴好了，我看过", "importance": 3},
          {"night": 5, "text": "小狗荷包蛋咬鞋", "importance": 5}]
    vs = [[1.0, 0.0], [0.9, 0.2], [0.0, 1.0]]
    pick = lambda *ids: [{"entry": es[i]} for i in ids]
    text = retrieval.as_text(pick(0, 2), 6, retrieval.later(pick(0, 2), es, vs))
    assert "明晚看单子（后来，第 5 晚：单子贴好了" in text and text.count("后来") == 1, "约定的下文没接对"
    assert not retrieval.later(pick(0, 1), es, vs), "下文已经想起来了，又接了一遍"


def views_dated():
    """看法要写明第几晚想的，根据的那条日记有下文也接上；还要写明老板问「我」问的是老板自己。"""
    shop([amei])
    imp = reflect.Impression(amei)
    first = {"night": 3, "看法": [{"一句": "老板约我明晚写黑板", "根据": [0]}]}
    imp.history, imp.now = [first], {"night": 5, "看法": [{"一句": "老板约我明晚写黑板", "根据": "以前"}]}
    book = SimpleNamespace(entries=[{"night": 3, "text": "约好明晚写黑板"}, {"night": 4, "text": "黑板写好了"}], vectors=[[1.0, 0.0], [0.9, 0.2]])
    text = imp.as_text(book)
    assert "第 3 晚想的：老板约我明晚写黑板（后来，第 4 晚：黑板写好了）" in text, "看法没标晚数，或者下文没接上"
    assert "老板自己" in text, "没写明老板问「我」问的是谁"


def judge_deeds(night, deeds, past=1, guest=amei, trust=1, met=5, entries=None):
    shop([guest])
    imp = reflect.Impression(guest); imp.trust = trust
    entries = entries or [{"night": n, "text": f"第{n}晚的事"} for n in range(1, night + 1)]
    says["反思"] = json.dumps({"新的": [{"一句": "老板靠谱", "根据": [night - 1]}, {"一句": "没根据", "根据": [99]}], "老板做的事": deeds}, ensure_ascii=False)
    imp.reflect(night, entries, met, fake_embed([e["text"] for e in entries]))
    return imp


GOOD = {"事": "照她说的改了", "类别": "回应得好", "对上哪一条": "把你当同行，不当可怜人", "根据": [2]}
OVER = {"事": "可怜她", "类别": "越界", "根据": [2]}


def trust_up_down():
    assert judge_deeds(3, [GOOD]).trust == 2, "回应得好没升一档"
    assert judge_deeds(3, [GOOD, GOOD]).trust == 2, "一晚升了不止一档"
    assert judge_deeds(3, [OVER], trust=3).trust == 2, "越界没降一档"
    assert judge_deeds(3, [GOOD, OVER], trust=2).trust == 2, "好坏都有，应该不变"
    assert judge_deeds(3, []).trust == 1, "什么都没发生，信任变了"


def value_said_as_me():
    """反思用「我」写，把「记得你说过的事」写成「记得我说过的事」，也是同一条；真的对不上的照样不算。"""
    imp = judge_deeds(3, [{**GOOD, "对上哪一条": GOOD["对上哪一条"].replace("你", "我")}])
    assert "你" in GOOD["对上哪一条"] and imp.trust == 2, "写成「我」就不认了"
    assert imp.log[-1]["老板做的事"][0]["对上哪一条"] == GOOD["对上哪一条"], "存下来的名字没改回原样"
    assert judge_deeds(3, [{**GOOD, "对上哪一条": "夸我好看"}]).trust == 1, "对不上的也收了"


def trust_ceiling():
    assert judge_deeds(3, [GOOD], met=2).trust == 1, "见两次就升到第 2 档了"
    assert [reflect.Impression(xiaobai).ceiling(n) for n in (1, 2, 3, 7, 8)] == [1, 2, 3, 3, 4], "小白的上限不对"
    assert [reflect.Impression(amei).ceiling(n) for n in (1, 2, 3, 5, 7)] == [1, 1, 2, 3, 4], "阿梅的上限不对"


def basis_checked():
    imp = judge_deeds(3, [{**GOOD, "根据": [0]}])
    assert imp.trust == 1, "根据全是以前的事，也算了一次"
    assert [x["一句"] for x in imp.now["看法"]] == ["老板靠谱"], "没有根据的看法也收了"
    assert judge_deeds(3, [{**GOOD, "对上哪一条": "人特别好"}]).trust == 1, "对不上她看重的，也算回应得好"
    assert judge_deeds(3, [{**GOOD, "对上哪一条": "说到做到"}]).trust == 1, "说到做到没有以前的根据，也算了"


def kindness_to_others():
    es = [{"night": 1, "text": "一"}, {"night": 2, "text": "二"}, {"night": 3, "text": "听见老板夸小白", "heard": "小白"}]
    assert judge_deeds(3, [GOOD], entries=es).trust == 1, "老板对别人的好，算成了对她好"


def regard_needs_meeting():
    s = shop([amei]); r = regard.Regard(amei)
    assert r.reflect(xiaobai, "小白", 1, [{"night": 1, "text": "吃了面"}], 1) == (None, []), "没碰见也改了对他的看法"
    assert s


def think(old, answer, night=5, tonight=5):
    """拿旧看法和模型的回答，走一遍「一条一条过」。日记第 i 条就是第 i+1 晚。"""
    now = {"night": night - 1, "看法": [{"一句": t, "根据": "以前", "想起": n, "重要": w} for t, n, w in ((*x, 5)[:3] for x in old)]} if old else None
    kept, changes, dropped = views.update(now, answer, {i: {"importance": tonight} for i in range(night)}, {night - 1: {}}, night)
    return [x["一句"] for x in kept], [(c["怎么"], c["原来"]) for c in changes]


def views_never_vanish():
    old = [("甲", 1), ("乙", 2), ("丙", 3), ("丁", 4)]
    kept, changes = think(old, {"以前的": [{"编号": "b", "现在": "不这么想了", "一句": "乙二", "根据": [4]},
                                        {"编号": "c", "现在": "不这么想了", "一句": "丙二", "根据": [0]}],
                               "新的": [{"一句": "戊", "根据": [4]}]})
    assert kept == ["甲", "乙二", "丙", "丁", "戊"], f"旧看法没有原因就变了：{kept}"
    assert changes == [("不这么想了", "乙")], "改了哪句没记下来"


def views_have_cap():
    old = [("甲", 1), ("乙", 1, 9), ("丙", 2), ("丁", 3), ("戊", 4), ("己", 4)]
    kept, changes = think(old, {"以前的": [{"编号": "a", "现在": "还这么想", "一句": "", "根据": [4]}], "新的": [{"一句": f"新{i}", "根据": [4]} for i in range(3)]})
    assert len(kept) == 6 and "甲" in kept, f"超过 6 句，或者今晚刚想起的也被放下：{kept}"
    assert "乙" in kept and changes == [("放下了", "丙"), ("放下了", "丁")], f"重要的先被放下了，或者没记下来：{kept} {changes}"
    kept, changes = think([(t, 4, 6) for t in "甲乙丙丁戊己"], {"新的": [{"一句": "上了热茶", "根据": [4]}]}, tonight=2)
    assert "上了热茶" not in kept and not changes, "今晚的小事挤掉了更重要的看法"


def talk_after(deeds, together=2, level=1, direct=True):
    shop([amei]); r = regard.Regard(amei)
    es = [{"night": 1, "text": "小白说爱唱歌", "with": "小白"}, {"night": 2, "text": "小白说欠了债", **({"with": "小白"} if direct else {"heard": "小白"})}]
    r.pages["xiaobai"] = {"now": {"night": 1, "看法": [{"一句": "小白爱笑", "根据": [0]}], "算什么": "熟客", "聊到": level}, "history": []}
    says["反思"] = json.dumps({"以前的": [], "新的": [], "算什么": "熟客", "处出来的事": deeds}, ensure_ascii=False)
    r.reflect(xiaobai, "小白", 2, es, together, fake_embed([e["text"] for e in es]))
    return r.level(xiaobai)


NEAR = {"事": "说了欠债", "类别": "走近", "哪一种": "交底", "根据": [1]}


def talk_levels():
    assert talk_after([NEAR, NEAR]) == 2, "走近了没升，或者一晚升了不止一档"
    assert talk_after([{**NEAR, "类别": "疏远"}], level=2) == 1, "疏远了没降"
    assert talk_after([NEAR, {**NEAR, "类别": "疏远"}]) == 1 and talk_after([]) == 1, "没有明确走近，也升了"
    assert talk_after([NEAR], together=1) == 1, "第一晚就超过了上限"
    assert talk_after([NEAR], direct=False) == 1, "旁听来的，算成了对方跟她交底"
    assert talk_after([{**NEAR, "哪一种": "人好"}]) == 1 and talk_after([{**NEAR, "根据": [0]}]) == 1, "说不出是哪一种、没有今晚根据的也算了"
    assert talk_after([NEAR], level=3) == 3, "已经到的档，被上限往下拽了"
    assert talk_after([NEAR], together=7, level=3) == 3 and talk_after([NEAR], together=8, level=3) == 4, "第 4 档「交心」的上限不对"
    for g in BOTH:
        assert len(g.TALK_LEVELS) == len(g.TALK_PACE) == len(g.TRUST_LEVELS) == 4, f"{g.NAME}对老板和对客人的档数不一样"


def day(text="雪糕化了一手。", ok=True, night=2):
    """第 1 晚打烊，写好第 2 天白天的事。"""
    s = shop(); s.say("你好", "amei")
    says["白天"] = json.dumps({"事": text, "重要度": 9}, ensure_ascii=False)
    says["白天检查"] = json.dumps({"行": ok, "为什么": "对不上"}, ensure_ascii=False)
    s.close()
    return shop([amei], fresh=False)


def day_event():
    s = day(); es = [e for e in s.seats["amei"].diary.entries if e.get("day")]
    assert len(es) == 1 and es[0]["night"] == 2 and es[0]["importance"] <= daily.IMPORTANCE_MAX, "白天的事没进日记，或者分太高"
    s.say("雪糕好吃吗", "amei"); text = prompt_of("阿梅")
    assert "【今天白天】" in text and text.count("雪糕化了一手") == 1, "今天白天的事没给她看，或者写了两遍"
    absent_book = diary.Diary(xiaobai).entries
    assert any(e.get("day") for e in absent_book), "今晚没来的小白，白天的事没记"


def day_checked():
    for text, ok in (("雪糕化了一手。", False), ("老板送我雪糕。", True), ("小白来买雪糕。", True), ("粉丝涨了三百个。", True), ("他买了雪糕。", True)):
        s = day(text, ok); assert not any(e.get("day") for e in s.seats["amei"].diary.entries), f"不该收的也收了：{text}"


def day_not_boss():
    s = day(); says["记录员"] = "老板问好。\n重要度：3"; s.say("你好", "amei"); seen.clear(); s.close()
    asked = [t for who, t in seen if who == "反思"]
    assert asked and not any("雪糕化了一手" in t for t in asked), "反思把白天的事当成了和老板的事"


def secret_next_night():
    s = shop(); s.say("柚子雪糕是秘密", "amei", True); s.close()
    s = shop(fresh=False); s.say("柚子雪糕那件事你怎么看", "amei")
    assert "不要暗示" in prompt_of("阿梅"), "隔了一晚，想起小声说的事时没有提醒"


def speak_once():
    s = shop(); seat = s.seats["amei"]; s.speak_say(seat, "单子贴了没？")
    assert seat not in s.speak_who(), "一晚能主动开口两次"
    assert s.seats["amei"] not in s.speak_who("amei") and "单子" in str(s.seats["xiaobai"].heard), "主动说的，旁边没听见"


def speak_format():
    s = shop(); seat = s.seats["amei"]; m = [{"content": ""}, {"content": ""}]
    assert s.speak_read(seat, m, "乱写一通") == "" and s.speak_read(seat, m, '{"选": "不说话", "内容": "哈"}') == "", "没说要开口，也替她说了"


def aside_flow():
    s = shop(); says["阿梅"] = says["小白"] = '{"选": "说话", "内容": "聊唱歌。"}'
    s.aside_start(); n = 0
    while s.aside_next()["who"]:
        n += 1
    assert n == game.ASIDE_MAX, "停不下来，或者没到上限就停了"
    s.aside_end(2)
    assert len(s.asides[0]) == 2, "还没演出来的也算聊过了"
    assert all(e["with"] for x in s.seats.values() for e in x.diary.entries), "聊天没记进两本日记"
    s.say("你好", "amei")
    assert "老板没听见" in prompt_of("阿梅"), "刚聊过的，自己不知道"


def who_comes():
    random.seed(1); visits, came = {}, []
    for night in range(1, 301):
        tonight = [g.KEY for g in menu.who_comes(BOTH, night, visits)]
        came.append(tonight)
        for k in tonight:
            visits.setdefault(k, []).append(night)
    assert came[0] == ["amei"] and "xiaobai" in came[1] and all(came), "第 1、2 晚谁来不对，或者有一晚没人来"
    gap = max(b - a for a, b in zip(visits["xiaobai"], visits["xiaobai"][1:]))
    assert gap <= 3 and 0.6 < len(visits["xiaobai"]) / 300 < 0.85, "小白来得太多、太少，或者连着三晚没来"


def menu_ok():
    for _ in range(200):
        tonight = menu.pick_tonight(BOTH); every = [d for v in tonight.values() for d in v]
        assert len(tonight["饭菜"]) == 6 and len(tonight["甜点"]) == 2 and len(set(every)) == len(every), "菜单道数不对"
        assert all(d in menu.PRICES for d in every) and all(any(d in every for d in g.LIKES) for g in BOTH), "有菜没标价，或者没有他爱吃的"


def recorder_pronoun():
    d = shop([amei]).seats["amei"].diary
    says["记录员"] = "老板说小白会弹吉他，其他没说。\n重要度：4"; d.write_point([{"role": "user", "content": "x"}]); assert not d.rewrites, "「吉他」被当成了「他」"
    says["记录员"] = "他说会唱歌。\n重要度：4"; d.write_point([{"role": "user", "content": "x"}]); assert d.rewrites, "写了「他」，没让重写"


def layers():
    s = shop([amei]); [s.say(f"我家小狗叫荷包蛋{i}", "amei") for i in range(7)]
    for layer, has in ((1, False), (2, True), (3, True), (4, True)):
        seen.clear(); s.taste(layer, "我家狗叫什么", "amei")
        assert ("荷包蛋0" in seen[-1][1].split("\n【你记得的事】\n")[-1] and "\n【你记得的事】\n" in seen[-1][1]) == has, f"第 {layer} 层看到的记忆不对"
    assert "信任：第" in seen[-1][1], "第 4 层没带上信任"
    n = len(s.seats["amei"].diary.entries); s.taste(4, "测试", "amei"); assert len(s.seats["amei"].diary.entries) == n, "尝调料也写进了日记"


def prices_in_prompt():
    s = shop([amei]); s.say("你好", "amei"); assert "手冲咖啡 15元" in prompt_of("阿梅"), "她看不到价钱"


def web_text():
    for f in ("app.js", "art.js"):
        code = (ROOT / "web" / f).read_text(encoding="utf-8")
        assert not re.search(r"'<[^'`\n]*\$\{[^'`\n]*>'", code), f"{f} 里有 ${{}} 写在普通引号里，会原样显示出来"


CHECKS = [
    ("谁知道什么", "大声说的，旁边听得见", heard_loud), ("谁知道什么", "小声说的，提示词和日记里都没有", heard_whisper),
    ("谁知道什么", "没来的那晚，他不知道", absent), ("谁知道什么", "没介绍过，叫不出名字", names), ("谁知道什么", "过去的事，到了那一档才发给他", past_by_level), ("谁知道什么", "知道名字以后，还知道是男生还是女生", who_is_who),
    ("记忆", "超过 5 个来回，最早的当场写进日记", recent_ten), ("记忆", "打烊时剩下的一起写", close_writes_all),
    ("记忆", "接着开店，今晚一样不少", resume), ("记忆", "同一晚的日记按发生的先后排", diary_in_order), ("记忆", "今晚的日记标着「今晚」", tonight_label),
    ("记忆", "检索挑得中很久以前最相关的", pick_relevant), ("记忆", "记录员：「吉他」不算「他」", recorder_pronoun),
    ("记忆", "重要的事忘得慢，小事照旧", big_fades_slow),
    ("记忆", "尝调料：每层看到的记忆对", layers),
    ("点菜上菜", "点菜说简称也认得，闲聊不算", order_short), ("点菜上菜", "说了简称，日记不写成「我没点」", order_noted),
    ("点菜上菜", "没点的菜、定制都记进日记", unasked), ("点菜上菜", "菜单上没有的端不上去", off_menu),
    ("点菜上菜", "别人的菜不在她桌上", own_table), ("点菜上菜", "没上的菜不会吃完", not_yet),
    ("点菜上菜", "价钱在她看得到的地方", prices_in_prompt), ("点菜上菜", "菜单道数、价钱、爱吃的", menu_ok),
    ("信任", "好升一档、坏降一档、每晚最多一档", trust_up_down), ("信任", "见几次定的上限", trust_ceiling), ("信任", "看重的那条写成「我」也认得", value_said_as_me),
    ("信任", "没有根据的不收", basis_checked), ("信任", "老板对别人的好，不算对她好", kindness_to_others),
    ("信任", "没碰见，对他的看法不变", regard_needs_meeting),
    ("记忆", "约好的事，做完了要接上「后来」", later_attached), ("看法", "看法标着第几晚想的，过期的约定有下文", views_dated),
    ("看法", "旧看法不会没有原因就消失", views_never_vanish), ("看法", "最多 6 句，重要的不会被小事挤掉", views_have_cap),
    ("看法", "愿意聊到哪：一晚一档、有上限、要两人自己聊的", talk_levels), ("谁知道什么", "小声说的，隔一晚也提醒别说漏", secret_next_night),
    ("自己做主", "一晚只主动开口一次，旁边听得见", speak_once), ("自己做主", "没选说话，就不替她说", speak_format),
    ("自己做主", "后厨聊天：有上限、能打断、记两本日记", aside_flow), ("自己做主", "每晚谁来", who_comes),
    ("白天", "白天的事进自己的日记，只给看一遍，没来的也有", day_event), ("白天", "对不上的、提到老板的、写数目的都不收", day_checked),
    ("白天", "反思不把白天的事算到老板头上", day_not_boss),
    ("画面", "给代码看的标记不漏出来", tags), ("画面", "网页没有漏出来的 ${}", web_text),
]


def broken():
    """每一种弄坏的办法，和它应该被哪几题抓住。"""
    S, D, I = game.Shop, diary.Diary, reflect.Impression
    talk, tick = S._talk, scene.Scene.serve
    yield "小声说的，旁边也听见", heard_whisper, patch.object(S, "_talk", lambda self, seat, p, whisper=False: talk(self, seat, p, False))
    yield "大声说的，旁边听不见", heard_loud, patch.object(S, "_others", lambda self, seat: [])
    yield "没来的人也写进日记", absent, patch.object(D, "__init__", (lambda real: lambda self, g: (real(self, g), self.entries.append({"night": 1, "text": "腌萝卜", "importance": 5}), self.vectors.append(fake_embed(["萝卜"])[0]))[0])(D.__init__))
    yield "过去的事一次全给", past_by_level, patch.object(prompt, "past_text", (lambda real: lambda g, n: real(g, 4))(prompt.past_text))
    yield "不写明是谁", who_is_who, patch.object(xiaobai, "CALLED", "那位客人")
    yield "没介绍也知道名字", names, patch.object(scene.Scene, "label", lambda self, a, b: b.NAME)
    yield "挤出去的不写日记", recent_ten, patch.object(S, "_write_diary", lambda self, *a, **k: None)
    yield "打烊不写剩下的", close_writes_all, patch.object(S, "_close_seat", lambda self, seat, step: None)
    yield "日记写好就接在最后", diary_in_order, patch.object(D, "_place", lambda self, e, v: (self.entries.append(e), self.vectors.append(v)))
    yield "接着玩丢了最近几句", resume, patch.object(S, "_restore", lambda self, data: None)
    yield "日记不标今晚", tonight_label, patch.object(retrieval, "as_text", lambda p, n, after=None: "\n".join(f"第 {s['entry']['night']} 晚：{s['entry']['text']}" for s in p))
    yield "不接「后来」", later_attached, patch.object(retrieval, "later", lambda *a: {})
    yield "看法不标晚数", views_dated, patch.object(views, "as_lines", lambda now, *a: "\n".join(x["一句"] for x in now["看法"]))
    yield "检索只看新近", pick_relevant, patch.object(retrieval, "score_all", lambda es, vs, q, n: [{"entry": e, "total": e["night"]} for e in sorted(es, key=lambda e: -e["night"])])
    yield "大事小事忘得一样快", big_fades_slow, patch.object(retrieval, "SLOWER", 1)
    yield "点菜只认全名", order_noted, patch.object(game, "ordered_in", menu.dishes_in)
    yield "点菜只认全名", order_short, patch.object(menu, "ordered_in", menu.dishes_in)
    yield "没点的不记", unasked, patch.object(scene.Scene, "meal_notes", lambda self, g: [("吃了面。", 2)])
    yield "菜单外的也认", off_menu, patch.object(game, "dishes_in", lambda t, m: ["佛跳墙"])
    yield "菜端错桌", own_table, patch.object(scene.Scene, "serve", lambda self, g, *a: tick(self, amei, *a))
    yield "标记不去掉", tags, patch.object(scene, "STRAY_TAG", re.compile("$^"))
    yield "没上的也能吃完", not_yet, patch.object(scene.Scene, "finish", lambda self, g, d: self.table.setdefault(g.KEY, []).append({"菜": d, "吃完": True, "上桌": 0}))
    yield "写成「我」就不认", value_said_as_me, patch.object(reflect, "plain", lambda t: str(t or "").strip())
    yield "没有上限", trust_ceiling, patch.object(I, "ceiling", lambda self, n: 4)
    yield "信任从来不变", trust_up_down, patch.object(I, "ceiling", lambda self, n: 1)
    yield "旁听的也算对她好", kindness_to_others, _heard_counts()
    yield "他字查得太宽", recorder_pronoun, patch.object(diary.re, "search", (lambda real: lambda p, s, *a: real("他|她" if p.startswith("(?<![吉其]") else p, s, *a))(re.search))
    yield "能一直主动开口", speak_once, patch.object(game, "SPEAK_MAX", 99)
    yield "没选说话也说", speak_format, patch.object(S, "speak_read", lambda self, seat, m, a: a)
    yield "演到一半也全算", aside_flow, patch.object(S, "aside_end", (lambda real: lambda self, shown=None: real(self))(S.aside_end))
    yield "第一晚小白就来", who_comes, patch.object(xiaobai, "FIRST_NIGHT", 1)
    yield "第 1 层也给日记", layers, patch.object(S, "_remember", (lambda real: lambda self, seat, p, layer: real(self, seat, p, max(2, layer)))(S._remember))
    yield "有菜没标价", menu_ok, patch.object(menu, "PRICES", {})
    yield "不给看价钱", prices_in_prompt, patch.object(scene, "menu_text", lambda t: "面")
    yield "不相关也收看法", basis_checked, patch.object(reflect.Impression, "reflect", (lambda real: lambda self, *a: (real(self, *a), setattr(self, "trust", 2))[0])(I.reflect))
    yield "看法整页重写", views_never_vanish, patch.object(views, "update", (lambda real: lambda now, *a: real(None, *a))(views.update))
    yield "看法没有上限", views_have_cap, patch.object(views, "MAX", 99)
    yield "只放下最久没想起的", views_have_cap, patch.object(views, "DECAY", 0.01)
    yield "聊到哪没有上限", talk_levels, patch.object(regard.Regard, "ceiling", lambda self, n: 4)
    yield "隔晚的秘密不提醒", secret_next_night, patch.object(S, "_now", (lambda real: lambda self, seat, w=False, said="", remembered="": real(self, seat, w, said))(S._now))
    yield "白天的事不进日记", day_event, patch.object(daily, "arrive", lambda *a: None)
    yield "白天的事不检查", day_checked, patch.object(daily, "problem", lambda *a: "")
    yield "反思看得到白天的事", day_not_boss, patch.object(game.daily, "arrive", (lambda real: lambda *a: [e.pop("day", 0) for e in [real(*a)] if e] and None)(daily.arrive))
    yield "没碰见也想他", regard_needs_meeting, patch.object(regard.Regard, "reflect", lambda self, *a: ({}, []))


def _heard_counts():
    real = reflect.Impression.reflect
    return patch.object(reflect.Impression, "reflect", lambda self, n, es, *a: real(self, n, [{k: v for k, v in e.items() if k != "heard"} for e in es], *a))


def run(check):
    try:
        check()
        return ""
    except AssertionError as error:
        return str(error) or "没过"
    except Exception as error:
        return f"程序报错：{type(error).__name__} {error}"
    finally:
        daily.wait()


def run_all():
    return [(kind, name, run(check)) for kind, name, check in CHECKS]


def main():
    with patch.object(game, "chat", fake_chat), patch.object(diary, "chat", fake_chat), patch.object(reflect, "chat", fake_chat), \
            patch.object(regard, "chat", fake_chat), patch.object(daily, "chat", fake_chat), patch.object(daily, "embed", fake_embed), patch.object(game, "embed", fake_embed), patch.object(diary, "embed", fake_embed):
        rows = run_all()
        for kind, name, why in rows:
            print(f"{'✗' if why else '✓'} {kind}：{name}" + (f"　→ {why}" if why else ""))
        print(f"\n规则题：{sum(not r[2] for r in rows)}/{len(rows)} 过")
        if "--break" in sys.argv:
            caught, names_ = 0, {c: n for _, n, c in CHECKS}
            print("\n故意弄坏，看抓不抓得住：")
            tried = list(broken())
            for how, check, fault in tried:
                with fault:
                    why = run(check)
                caught += bool(why)
                print(f"{'✓ 抓住了' if why else '✗ 没抓住'}　弄坏「{how}」→ {names_[check]}" + (f"：{why}" if why else ""))
            print(f"\n弄坏 {len(tried)} 种，抓住 {caught} 种")
            return caught < len(tried) or any(r[2] for r in rows)
    return any(r[2] for r in rows)


if __name__ == "__main__":
    sys.exit(main())
