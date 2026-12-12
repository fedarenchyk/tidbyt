# Store tablets status for Tidbyt: a map of Belarus with a dot per store.
# Green: reports on time; yellow: one expected report missing; red: two or more; gray: no data.
# Data: tablets/worker (Cloudflare Worker). update.sh passes url= and key=.
load("encoding/base64.star", "base64")
load("encoding/json.star", "json")
load("render.star", "render")
load("http.star", "http")

MAP_PNG = "iVBORw0KGgoAAAANSUhEUgAAACgAAAAeCAYAAABe3VzdAAABEUlEQVR4nM2Yyw3DIAyGATEME/TeC4Nkj5y6RwfpJfdMwDaJEoWKImqMsYJ/KYpygHz4BUYpZvlp3o6Haz7NNZG/oMK6nN/u8Tzfn/er6x9dg31iqQiWK4JGtQJrDmu1qBXYKqIocPm4HLYko4jCTF4bj3G3vcu1VFmpYM0u5oYL6/JTBboAj1jpjTmqyElylxW1hPhzQEZrKYnh/kDq1q1rmAX9NG8jykjtYEHe6jgVLsOkHoywerT1am4fWmYwEhGDUDyKiEEom42E7QwqNUaai4uAo+EcUKjNaLiaiklSi0WuBTlEa2opvQLHQcIhe5LvTkLpW33lLActoBmw9wYAs4D01gH7P3YoBYjqKdHaAS/DqcBxhkPTAAAAAElFTkSuQmCC"

COL = {"ok": "#2fd158", "warn": "#ffc400", "bad": "#ff3b30", "unknown": "#6b717a"}
GLOW = {"warn": "#4a3a0a", "bad": "#4a1512"}

# dot position on the map and short name, per store id
STORES = [
    ("mile-kamenka", "MILE", 16, 12),
    ("oma-borovaya", "ОМА", 19, 13),
    ("build-baranovichi", "БИЛД", 11, 17),
    ("ksk-gomel", "KSK", 30, 21),
]
ORDER = {"bad": 0, "warn": 1, "unknown": 2, "ok": 3}

def px(x, y, c, w = 1, h = 1):
    return render.Padding(pad = (x, y, 0, 0), child = render.Box(width = w, height = h, color = c))

def side_text(lines):
    return render.Column(cross_align = "center", children = [render.Text(t, font = "tb-8", color = c) for t, c in lines])

def frame(stores, f, error):
    kids = [render.Padding(pad = (0, 1, 0, 0), child = render.Image(src = base64.decode(MAP_PNG)))]
    for s in stores:
        st, x, y = s["status"], s["x"], s["y"]
        if st in GLOW:
            r = f % 4 if st == "bad" else (f // 2) % 4
            if r > 0:
                kids.append(px(x - r + 1, y + 1, GLOW[st], 2 * r, 1))
                kids.append(px(x, y + 2 - r, GLOW[st], 2, 2 * r))
        kids.append(px(x, y + 1, COL[st], 2, 2))

    if error:
        side = side_text([("нет", "#8d97a6"), ("связи", "#8d97a6")])
    else:
        trouble = sorted([s for s in stores if s["status"] != "ok"], key = lambda s: ORDER[s["status"]])
        if not trouble:
            side = side_text([("все", "#7dffa0"), ("на", "#7dffa0"), ("связи", "#7dffa0")])
        else:
            side = render.Column(cross_align = "end", children = [
                render.Text(s["short"], font = "tb-8", color = COL[s["status"]])
                for s in trouble[:3]
            ])
    kids.append(render.Padding(pad = (40, 0, 0, 0), child = render.Box(width = 24, height = 32, child = side)))
    return render.Stack(children = kids)

def load_status(config):
    if config.get("demo"):
        return json.decode(config.get("demo")), False
    url, key = config.get("url"), config.get("key")
    if not url or not key:
        return [], True
    resp = http.get(url + "/status", headers = {"Authorization": "Bearer " + key}, ttl_seconds = 60)
    if resp.status_code != 200:
        return [], True
    return resp.json()["stores"], False

def main(config):
    data, error = load_status(config)
    by_id = {s["id"]: s for s in data}
    stores = []
    for sid, short, x, y in STORES:
        st = by_id.get(sid, {}).get("status", "unknown")
        stores.append({"short": short, "x": x, "y": y, "status": st if st in COL else "unknown"})
    return render.Root(delay = 150, child = render.Animation(children = [frame(stores, f, error) for f in range(8)]))
