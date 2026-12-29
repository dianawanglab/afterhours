# 小馆网页版的后台。运行：cd ~/Desktop/afterhours && python3 server.py ，再用浏览器打开 http://localhost:8900
# 只在这台电脑上能打开（127.0.0.1），key 只留在后台，不会发给网页。
# 规则都在 game.py，这里只做三件事：收网页发来的动作、叫 game.py 去做、把结果变成网页能画的 JSON。
# 存档和终端版分开，放在 web/saves/：
#   我的小馆/     自己玩的
#   熟客第六晚/   演示用，每次开始都从 web/demo_night5/ 重新拷一份
#   旧的/         点「从第一晚开始」时，原来的存档会挪到这里，不会删
import json
import re
import shutil
import sys
import threading
from datetime import datetime
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

import game
from menu import PRICES, who_comes
from npcs import amei, xiaobai
from scene import Scene

PORT = int(sys.argv[sys.argv.index("--port") + 1]) if "--port" in sys.argv else 8900
WEB = Path(__file__).parent / "web"
MINE, DEMO = WEB / "saves" / "我的小馆", WEB / "saves" / "熟客第六晚"
LOOK = WEB / "look.json"               # 网页「调一调」存下来的样子
GUESTS = [amei, xiaobai]             # 全部客人；今晚谁来，每晚开张时由代码排（menu.py 的 who_comes）
TYPES = {".html": "text/html", ".css": "text/css", ".js": "text/javascript", ".svg": "image/svg+xml", ".png": "image/png"}

shop = None                          # 正在营业的这一晚
closed = False                       # 这一晚打烊了没有
folder = MINE                        # 现在用的是哪份存档
talk = []                            # 今晚说过的话，刷新网页也不会丢
lock = threading.Lock()              # 一次只做一件事，免得连点两下把日记写乱


def start(slot):
    """开张。new：从第一晚开始；continue：接着自己的存档；demo：熟客的第六晚；next：打烊后到下一晚。"""
    global shop, closed, folder, talk
    if slot == "next":
        if not (shop and closed):
            raise ValueError("今晚还没打烊")
    elif slot == "demo":
        folder = DEMO
        shutil.rmtree(DEMO, ignore_errors=True)
        shutil.copytree(WEB / "demo_night5", DEMO)
    elif slot in ("new", "continue"):
        folder = MINE
        if slot == "new" and MINE.exists():
            old = WEB / "saves" / "旧的"
            old.mkdir(exist_ok=True)
            MINE.rename(old / f"{datetime.now():%m%d-%H%M%S}")
    else:
        raise ValueError("没有这个存档")
    game.use_saves(folder)
    before = Scene()                     # 开张之前的场景记忆：只读一下以前谁哪晚来过
    tonight = GUESTS if slot == "demo" else who_comes(GUESTS, before.night + 1, before.visits)     # 演示的第六晚固定两位都来
    shop = game.Shop(tonight, layer=4, tell=lambda line: None, everyone=GUESTS)
    closed, talk = False, []


def state():
    """网页要画的全部东西。"""
    saved = MINE / "scene.json"
    mine = json.loads(saved.read_text(encoding="utf-8"))["night"] if saved.exists() else 0
    if not shop:
        return {"open": False, "myNight": mine}
    scene = shop.scene
    return {
        "open": True, "closed": closed, "demo": folder == DEMO, "myNight": mine,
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
        "diary": seat.diary.entries, "trust": imp.trust, "ceiling": imp.ceiling(met),
        "levels": guest.TRUST_LEVELS, "log": imp.log, "view": imp.now, "pastViews": imp.history,
    }


def save_look(look):
    """网页「调一调」改过的颜色、大小、位置。只收数字和 #rrggbb，别的一概不要。"""
    if not isinstance(look, dict) or len(look) > 200 or not all(
            re.fullmatch(r"[a-z][a-z0-9-]{0,20}(\.[a-z]{1,8})?", k)
            and (type(v) in (int, float) and abs(v) < 5000 or isinstance(v, str) and re.fullmatch(r"#[0-9a-f]{6}", v))
            for k, v in look.items()):
        raise ValueError("这份设定看不懂，没有存")
    LOOK.write_text(json.dumps(look, ensure_ascii=False, indent=2), encoding="utf-8")
    return look


def after(result, to):
    """一句说完：能留下的记进 talk，连同最新的画面一起交给网页。"""
    if result["kind"] == "回话":
        talk.append({"to": to, **{k: result[k] for k in ("player", "reply", "picked", "whisper")}})
    return {"result": result, "state": state()}


def act(path, body):
    global closed
    if path == "/api/start":
        start(body.get("slot"))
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
        if not self.local() or "application/json" not in self.headers.get("Content-Type", ""):
            return self.send({"error": "只能从小馆的网页来"}, 403)
        try:
            body = json.loads(self.rfile.read(min(int(self.headers.get("Content-Length") or 0), 20000)) or b"{}")
            if self.path == "/api/close":
                return self.close_shop()
            if self.path == "/api/look":
                return self.send(save_look(body))
            with lock:
                self.send(act(self.path, body))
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
            shop.save_log(Path(__file__).parent / "logs")
            line("好了", {"state": state()})


if __name__ == "__main__":
    print(f"小馆开着：http://localhost:{PORT}（按 Control + C 关掉）")
    try:
        ThreadingHTTPServer(("127.0.0.1", PORT), Handler).serve_forever()
    except KeyboardInterrupt:
        print("\n关掉了，明晚见。")
