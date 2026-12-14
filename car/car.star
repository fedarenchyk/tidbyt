# BMW 840i status for Tidbyt: range, fuel level, mileage and whether the car is locked.
# Values come from the BMW CarData Worker through update.sh: url= key= (GET url/car with the read key).
load("encoding/base64.star", "base64")
load("http.star", "http")
load("render.star", "render")

CAR_PNG = "iVBORw0KGgoAAAANSUhEUgAAAB4AAAAKCAYAAACjd+4vAAAAwUlEQVR4nGNkIAG8efflPyE1IkI8jMSYxUiKhUZWHhhy547twBAHiRFyBAu5FuIDMPUw/dgcwIgvKF+9+cBADSAmIgBnwxwBJp7Jyf1nu3CNahbhA594pME0I8iX6BYG+flgaFi3aQvRhhOjnxHdYpCmZ88eYWiUkpIjynJi9C9atISBBRTmFTUd8LgFaerom4GhsaIoA6yBECBGf0dLBSM4VYMYMAV8fEI48yqyOlyAWP1YDcKm+dOnd0TleWL1AwAnjGlLfUrd2gAAAABJRU5ErkJggg=="

# bold 6x10 digits
GLYPHS = {
    "0": [".####.", "######", "##..##", "##..##", "##..##", "##..##", "##..##", "##..##", "######", ".####."],
    "1": ["..##..", ".###..", "####..", "..##..", "..##..", "..##..", "..##..", "..##..", "######", "######"],
    "2": [".####.", "######", "##..##", "....##", "...###", "..###.", ".###..", "###...", "######", "######"],
    "3": [".####.", "######", "##..##", "....##", "..###.", "..###.", "....##", "##..##", "######", ".####."],
    "4": ["...###", "..####", ".##.##", "##..##", "##..##", "######", "######", "....##", "....##", "....##"],
    "5": ["######", "######", "##....", "#####.", "######", "....##", "....##", "##..##", "######", ".####."],
    "6": [".####.", "######", "##....", "#####.", "######", "##..##", "##..##", "##..##", "######", ".####."],
    "7": ["######", "######", "....##", "...###", "...##.", "..###.", "..##..", ".###..", ".##...", ".##..."],
    "8": [".####.", "######", "##..##", "##..##", ".####.", "######", "##..##", "##..##", "######", ".####."],
    "9": [".####.", "######", "##..##", "##..##", "######", ".#####", "....##", "....##", "######", ".####."],
    "-": ["....", "....", "....", "....", "####", "####", "....", "....", "....", "...."],
    "+": ["....", "....", ".##.", ".##.", "####", "####", ".##.", ".##.", "....", "...."],
    "°": [".##.", "#..#", "#..#", ".##.", "....", "....", "....", "....", "....", "...."],
}

def glyph(ch, top, bottom, scale = 1):
    rows = []
    for i, line in enumerate(GLYPHS[ch]):
        color = top if i < 5 else bottom
        cells = []
        run = 0
        on = False
        for c in line.elems():
            filled = c == "#"
            if filled == on:
                run += 1
            else:
                if run > 0:
                    cells.append(render.Box(width = run * scale, height = scale, color = color) if on else render.Box(width = run * scale, height = scale))
                on = filled
                run = 1
        cells.append(render.Box(width = run * scale, height = scale, color = color) if on else render.Box(width = run * scale, height = scale))
        rows.append(render.Row(children = cells))
    return render.Column(children = rows)
GLYPHS["."] = ["..", "..", "..", "..", "..", "..", "..", "..", "##", "##"]

def big_number(text, top, bottom, gap = 1):
    kids = []
    for i, ch in enumerate(text.codepoints()):
        if ch in GLYPHS:
            kids.append(render.Padding(pad = (0, 0, gap if i < len(text) - 1 else 0, 0), child = glyph(ch, top, bottom)))
    return render.Row(children = kids)


LOCK = [".###.", "#...#", "#...#", "#####", "##.##", "##.##", "#####"]
OPEN = [".###.", "#...#", "#....", "#####", "##.##", "##.##", "#####"]
PUMP = ["####..", "#..#..", "#..#.#", "####.#", "####.#", "####.#", "####.."]

def px(x, y, c, w = 1, h = 1):
    return render.Padding(pad = (x, y, 0, 0), child = render.Box(width = w, height = h, color = c))

def icon(rows, x, y, c):
    return [px(x + i, y + j, c) for j, r in enumerate(rows) for i, ch in enumerate(r.elems()) if ch == "#"]

def fmt_km(n):
    s = str(n)
    out = ""
    for i, ch in enumerate(s.elems()):
        if i > 0 and (len(s) - i) % 3 == 0:
            out += " "
        out += ch
    return out

def fetch(config):
    url = config.get("url", "")
    key = config.get("key", "")
    if config.get("fuel"):
        return {"fuel": int(config.get("fuel")), "range": int(config.get("range", "0")),
                "odo": int(config.get("odo", "0")), "lock": config.get("lock", "")}
    if not url or not key:
        return None
    resp = http.get(url + "/car", headers = {"Authorization": "Bearer " + key}, ttl_seconds = 60)
    if resp.status_code != 200:
        return None
    d = resp.json().get("data") or {}
    if "fuel" not in d:
        return None
    return {"fuel": int(d["fuel"]), "range": int(d.get("range", 0)), "odo": int(d.get("odo", 0)), "lock": d.get("lock", "")}

def main(config):
    d = fetch(config)
    if d == None:
        return render.Root(child = render.Box(child = render.Column(cross_align = "center", children = [
            render.Text("BMW", font = "tb-8", color = "#9aa"),
            render.Text("нет данных", font = "tb-8", color = "#666"),
        ])))
    fuel = d["fuel"]
    bar = "#2ec27e" if fuel >= 30 else ("#ffb43c" if fuel >= 15 else "#ff4040")
    kids = [render.Padding(pad = (1, 1, 0, 0), child = render.Image(src = base64.decode(CAR_PNG)))]

    # range, big, top right
    rng = str(d["range"])
    kids.append(render.Padding(pad = (33 + (3 - len(rng)) * 7, 0, 0, 0), child = big_number(rng, "#ffffff", "#9fd0ff")))
    kids.append(render.Padding(pad = (54, 3, 0, 0), child = render.Text("км", font = "tb-8", color = "#9fd0ff")))

    # fuel bar
    kids.extend(icon(PUMP, 1, 13, "#c8ccd6"))
    kids.append(px(9, 14, "#2a2d36", 36, 5))
    fill = max(1, fuel * 36 // 100)
    kids.append(px(9, 14, bar, fill, 5))
    kids.append(px(9, 14, "#ffffff40", fill, 1))
    kids.append(render.Padding(pad = (47, 13, 0, 0), child = render.Text("%d%%" % fuel, font = "tb-8", color = bar)))

    # mileage and lock
    kids.append(render.Padding(pad = (1, 23, 0, 0), child = render.Text(fmt_km(d["odo"]) + " км", font = "tb-8", color = "#c8ccd6")))
    locked = d["lock"] in ("SECURED", "LOCKED", "DOUBLE_LOCKED")
    kids.extend(icon(LOCK if locked else OPEN, 58, 23, "#2ec27e" if locked else "#ff4040"))
    return render.Root(child = render.Stack(children = kids))
