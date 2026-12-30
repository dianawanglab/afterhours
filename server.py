# 小馆网页版的后台。运行：cd ~/Desktop/afterhours && python3 server.py ，再用浏览器打开 http://localhost:8900
# 只在这台电脑上能打开（127.0.0.1），key 只留在后台，不会发给网页。
# 规则都在 game.py，这里只做三件事：收网页发来的动作、叫 game.py 去做、把结果变成网页能画的 JSON。
# 存档和终端版分开，放在 web/saves/：
#   我的小馆/     自己玩的
#   熟客第六晚/   演示用，点「重新开始」会从 web/demo_night5/ 重新拷一份
#   老友第十晚/   演示用，同上，从 web/demo_night9/ 拷
#   每份里的 tonight.json 是「今晚聊到哪了」：说一句存一次，退回门口、关掉后台都能接着聊；打烊后就删掉
#   旧的/         点「从第一晚开始」时，原来的存档会挪到这里，不会删
import json
import shutil
import sys
import threading
from datetime import datetime
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

import game
from llm import chat
from menu import PRICES, who_comes
from npcs import amei, xiaobai
from retrieval import recency_of
from scene import Scene

PORT = int(sys.argv[sys.argv.index("--port") + 1]) if "--port" in sys.argv else 8900
WEB = Path(__file__).parent / "web"
SAVES = WEB / "saves"
FOLDERS = {"mine": "我的小馆", "six": "熟客第六晚", "ten": "老友第十晚"}
PACKED = {"six": WEB / "demo_night5", "ten": WEB / "demo_night9"}     # 两份演示存档的原件
LOOK = WEB / "look.json"               # 店里东西的位置、大小、颜色
GUESTS = [amei, xiaobai]             # 全部客人；今晚谁来，每晚开张时由代码排（menu.py 的 who_comes）
TYPES = {".html": "text/html", ".css": "text/css", ".js": "text/javascript", ".svg": "image/svg+xml", ".png": "image/png"}

shop = None                          # 正在营业的这一晚
closed = False                       # 这一晚打烊了没有
which = "mine"                       # 现在用的是哪份存档
talk = []                            # 今晚说过的话，刷新网页也不会丢
moves = 0                            # 老板做过几次动作：客人想好要开口时，数变了，就是老板先开口了，那句作废
lock = threading.Lock()              # 一次只做一件事，免得连点两下把日记写乱


def peek(name):
    """这份存档到哪了：第几晚、今晚打烊了没有、说过几句话。没有存档返回 None。"""
    scene = SAVES / FOLDERS[name] / "scene.json"
    if not scene.exists():
        return None
    night, kept = json.loads(scene.read_text(encoding="utf-8"))["night"], unfinished(name)
    if name in PACKED and not kept and night == json.loads((PACKED[name] / "scene.json").read_text(encoding="utf-8"))["night"]:
        return None                      # 演示存档刚拷出来、还没开张
    return {"night": night, "going": bool(kept), "said": len(kept["talk"]) if kept else 0}


def unfinished(name):
    """今晚聊到一半的记录。没有、或者对不上现在是第几晚，就返回 None。"""
    place = SAVES / FOLDERS[name]
    try:
        kept = json.loads((place / "tonight.json").read_text(encoding="utf-8"))
        return kept if kept["shop"]["night"] == json.loads((place / "scene.json").read_text(encoding="utf-8"))["night"] else None
    except (OSError, ValueError, KeyError):
        return None


def keep():
    """把今晚聊到哪了存下来。先写到旁边再换名字，写到一半断电也不会坏。"""
    file = SAVES / FOLDERS[which] / "tonight.json"
    if closed:
        file.unlink(missing_ok=True)
        return
    new = file.with_suffix(".new")
    new.write_text(json.dumps({"talk": talk, "shop": shop.snapshot()}, ensure_ascii=False), encoding="utf-8")
    new.replace(file)


def start(slot, name="mine"):
    """开张。new：从头开始（自己的从第一晚，演示的重新拷一份）；continue：接着这份存档；next：打烊后到下一晚。"""
    global shop, closed, which, talk
    if slot == "next":
        if not (shop and closed):
            raise ValueError("今晚还没打烊")
    elif slot in ("new", "continue") and name in FOLDERS:
        which, place = name, SAVES / FOLDERS[name]
        if slot == "new" and name in PACKED:
            shutil.rmtree(place, ignore_errors=True)
            shutil.copytree(PACKED[name], place)
        elif slot == "new" and place.exists():
            old = SAVES / "旧的"
            old.mkdir(exist_ok=True)
            place.rename(old / f"{datetime.now():%m%d-%H%M%S}")
    else:
        raise ValueError("没有这个存档")
    game.use_saves(SAVES / FOLDERS[which])
    kept = unfinished(which) if slot == "continue" else None
    if kept:                             # 今晚聊到一半：还是这一晚，接着聊
        guests = [g for g in GUESTS if g.KEY in kept["shop"]["guests"]]
        shop = game.Shop(guests, layer=4, tell=lambda line: None, everyone=GUESTS, resume=kept["shop"])
        closed, talk = False, kept["talk"]
        return
    before = Scene()                     # 开张之前的场景记忆：只读一下以前谁哪晚来过
    tonight = GUESTS if slot == "new" and which in PACKED else who_comes(GUESTS, before.night + 1, before.visits)     # 演示的那一晚固定两位都来
    shop = game.Shop(tonight, layer=4, tell=lambda line: None, everyone=GUESTS)
    closed, talk = False, []
    keep()


def state():
    """网页要画的全部东西。"""
    saves = {name: peek(name) for name in FOLDERS}
    if not shop:
        return {"open": False, "saves": saves}
    scene = shop.scene
    return {
        "open": True, "closed": closed, "which": which, "saves": saves,
        "night": scene.night, "round": scene.round, "talk": talk, "asides": shop.asides,
        "menu": {kind: [{"name": d, "price": PRICES[d]} for d in items] for kind, items in shop.tonight.items()},
        "guests": [guest_state(seat) for seat in shop.seats.values()],
    }


def guest_state(seat):
    """一位客人的全部东西：每人一份，互不相干。坐哪个位子写在各自的 SEAT。"""
    guest, imp, scene = seat.guest, seat.impression, shop.scene
    met = len(scene.visits.get(guest.KEY, []))
    return {
        "key": guest.KEY, "name": guest.NAME, "ta": guest.TA, "seat": guest.SEAT, "opening": guest.OPENING, "met": met,
        "wanted": [d for d in shop.wanted(seat) if d not in scene.table_of(guest)],
        "table": [{"name": d["菜"], "done": d["吃完"], "note": d.get("备注", "")} for d in scene.table.get(guest.KEY, [])],
        "diary": [{**e, "clear": round(recency_of(e, scene.night), 2)} for e in seat.diary.entries],   # clear：还剩多清楚，日记本照它调墨水深浅
        "trust": imp.trust, "ceiling": imp.ceiling(met),
        "cards": guest.TRUST_CARDS, "log": imp.log, "view": imp.now, "pastViews": imp.history,
        "others": [{"key": o.KEY, "name": o.NAME, "ta": o.TA, "nights": len(scene.together(guest, o)),
                    "level": seat.regard.level(o), "talkNames": {n: card[0] for n, card in guest.TRUST_CARDS.items()},
                    **seat.regard.page(o)} for o in GUESTS if o.KEY != guest.KEY and scene.together(guest, o)],
    }


def after(result, to):
    """一句说完：能留下的记进 talk，连同最新的画面一起交给网页。"""
    if result["kind"] in ("回话", "主动"):
        talk.append({"to": to, **{k: result[k] for k in ("player", "reply", "picked", "whisper")}})
    keep()                               # 先存再画，主界面上的句数才是最新的
    return {"result": result, "state": state()}


def act(path, body):
    global closed
    if path == "/api/start":
        start(body.get("slot"), body.get("save") or "mine")
        return {"state": state()}
    if not shop:
        raise ValueError("还没开张")
    to = body.get("to") or shop.seat().guest.KEY          # 跟哪位客人说；不写就是第一位
    if to not in shop.seats:
        raise ValueError("这位客人不在店里")
    if path == "/api/taste":
        layer = int(body.get("layer", 0))
        if layer not in (1, 2, 3, 4):
            raise ValueError("只有四层")
        if closed:
            raise ValueError("打烊了，明晚再尝")
        return shop.taste(layer, str(body.get("question", "")).strip()[:300], to) or {"none": True}
    if closed:
        raise ValueError("今晚已经打烊了")
    if path == "/api/say":
        text = str(body.get("text", "")).strip()[:300]
        if not text:
            raise ValueError("还没说话")
        return after(shop.say(text, to, whisper=bool(body.get("whisper"))), to)
    if path == "/api/serve":
        guest = shop.seat(to).guest
        on_menu = [d for items in shop.tonight.values() for d in items]
        dishes = [d for d in body.get("dishes", []) if d in on_menu and d not in shop.scene.table_of(guest)]
        if not dishes:
            raise ValueError("这道已经上过了")
        note = str(body.get("note", "")).strip(" （）()")[:30]
        return after(shop.serve(dishes, {dishes[0]: note} if note else {}, to=to), to)
    if path == "/api/aside":                              # 老板去后厨，看客人自己聊：网页演完一句，再来要下一句
        what = body.get("do")
        if what == "start":
            shop.aside_start()
            return {}
        if what == "next":
            return {"line": shop.aside_next()}
        if what == "end":
            shown = body.get("shown")
            return {"wrote": shop.aside_end(shown if isinstance(shown, int) and shown >= 0 else None), "state": state()}
    raise KeyError(path)


def speak_up(served=None):
    """客人要不要主动开口。模型在想的时候不锁门：老板随时可以先说话，说了，这一次就不算。返回谁说了什么，没人说就是 None。"""
    with lock:
        if not shop or closed:
            return {"who": None}
        mark, here = moves, shop
        able = here.speak_who(served if served in here.seats else None)
    for seat in able:                    # 一位一位地问，有人开口就停
        with lock:
            if moves != mark or closed or shop is not here:
                return {"who": None}
            messages, picked = here.speak_ask(seat, served if served in here.seats else None)
        answer = chat(messages, who=seat.guest.NAME)
        with lock:
            if moves != mark or closed or shop is not here:
                return {"who": None}
            text = here.speak_read(seat, messages, answer)
            if text:
                result = here.speak_say(seat, text, picked)
                return {"who": seat.guest.KEY, **after(result, seat.guest.KEY)}
    return {"who": None}


class Handler(BaseHTTPRequestHandler):
    def log_message(self, *args):
        pass

    def local(self):
        """只认从这台电脑、从小馆自己的网页来的请求，别的网站叫不动它。"""
        hosts = {f"localhost:{PORT}", f"127.0.0.1:{PORT}"}
        origin = self.headers.get("Origin")
        return self.headers.get("Host") in hosts and (origin is None or origin.split("//")[-1] in hosts)

    def send(self, data, status=200, kind="application/json"):
        body = data if isinstance(data, bytes) else json.dumps(data, ensure_ascii=False).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", f"{kind}; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        if not self.local():
            return self.send({"error": "只能在这台电脑上打开"}, 403)
        path = self.path.split("?")[0]
        if path == "/api/state":
            with lock:
                return self.send(state())
        if path == "/api/look":
            return self.send(json.loads(LOOK.read_text(encoding="utf-8")) if LOOK.exists() else {})
        file = WEB / ("index.html" if path == "/" else path.lstrip("/"))
        # 只给网页本身的文件，存档不给
        if file.parent != WEB or file.suffix not in TYPES or not file.is_file():
            return self.send({"error": "没有这一页"}, 404)
        self.send(file.read_bytes(), kind=TYPES[file.suffix])

    def do_POST(self):
        global moves
        if not self.local() or "application/json" not in self.headers.get("Content-Type", ""):
            return self.send({"error": "只能从小馆的网页来"}, 403)
        try:
            body = json.loads(self.rfile.read(min(int(self.headers.get("Content-Length") or 0), 20000)) or b"{}")
            if self.path == "/api/close":
                moves += 1
                return self.close_shop()
            if self.path == "/api/speakup":
                return self.send(speak_up(body.get("served")))
            moves += self.path != "/api/taste"          # 先记一笔再排队：客人正想开口的，就让给老板
            with lock:
                answer = act(self.path, body)
                if shop and not closed:
                    keep()
                self.send(answer)
        except KeyError:
            self.send({"error": "没有这个动作"}, 404)
        except ValueError as error:
            self.send({"error": str(error)}, 400)
        except Exception as error:                  # 多半是断网或者 key 不对
            print("出错：", repr(error))
            self.send({"error": f"连不上模型：{error}"}, 502)

    def close_shop(self):
        """打烊要好一会儿（写日记、反思），所以写完一件就发一行，网页一页一页地演。"""
        global closed
        with lock:
            if not shop or closed:
                raise ValueError("今晚已经打烊了")
            self.send_response(200)
            self.send_header("Content-Type", "application/x-ndjson; charset=utf-8")
            self.send_header("Cache-Control", "no-store")
            self.end_headers()

            def line(kind, data):
                try:
                    self.wfile.write((json.dumps({"kind": kind, **data}, ensure_ascii=False) + "\n").encode("utf-8"))
                    self.wfile.flush()
                except OSError:                     # 网页关了也要把日记写完
                    pass
            try:
                shop.close(line)
            except Exception as error:
                print("打烊时出错：", repr(error))
                line("出错", {"why": str(error)})
            closed = True
            keep()
            shop.save_log(Path(__file__).parent / "logs")
            line("好了", {"state": state()})


if __name__ == "__main__":
    print(f"小馆开着：http://localhost:{PORT}（按 Control + C 关掉）")
    try:
        ThreadingHTTPServer(("127.0.0.1", PORT), Handler).serve_forever()
    except KeyboardInterrupt:
        print("\n关掉了，明晚见。")
