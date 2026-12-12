# BYN exchange rates for Tidbyt: USD, EUR and CNY one at a time, with a 30-day chart.
# Values come from fetch_rates.py through update.sh (usd=, usd_d=, ..., hist=, src=nbrb|market, date=).
load("encoding/json.star", "json")
load("render.star", "render")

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

SYMBOLS = {
    "usd": ("#3ddc84", "#14532d", ["..#..", ".####", "#.#..", ".###.", "..#.#", "####.", "..#.."]),
    "eur": ("#5aa9ff", "#173a66", ["..###", ".#...", "####.", ".#...", "####.", ".#...", "..###"]),
    "cny": ("#ff6a5a", "#5c1d17", ["#...#", ".#.#.", "..#..", "#####", "..#..", "#####", "..#.."]),
}
UP = ["..#..", ".###.", "#####"]
DOWN = ["#####", ".###.", "..#.."]

def px(x, y, c, w = 1, h = 1):
    return render.Padding(pad = (x, y, 0, 0), child = render.Box(width = w, height = h, color = c))

def bitmap(rows, color):
    out = []
    for r in rows:
        out.append(render.Row(children = [render.Box(width = 1, height = 1, color = color) if ch == "#" else render.Box(width = 1, height = 1) for ch in r.elems()]))
    return render.Column(children = out)

def fmt4(v):
    s = str(int(v * 10000 + 0.5))
    s = "0" * (5 - len(s)) + s
    return s[:-4] + "." + s[-4:]

def fmt_delta(d):
    m = str(int(abs(d) * 1000 + 0.5))
    return "." + "0" * (3 - len(m)) + m

def trend(d):
    if d > 0.00005:
        return bitmap(UP, "#ff7a5a"), "#ff7a5a"
    if d < -0.00005:
        return bitmap(DOWN, "#3ddc84"), "#3ddc84"
    return render.Box(width = 5, height = 3), "#6f7a88"

def chart(values, x0, y0, w, h, line, fill):
    lo, hi = min(values), max(values)
    span = hi - lo if hi > lo else 1
    n = len(values)
    kids = []
    prev = None
    for i in range(w):
        v = values[int(i * (n - 1) / max(1, w - 1) + 0.5)]
        y = int((hi - v) / span * (h - 1) + 0.5)
        if fill:
            kids.append(px(x0 + i, y0 + y + 1, fill, 1, h - y - 1) if h - y - 1 > 0 else px(x0 + i, y0 + h - 1, fill))
            kids.append(px(x0 + i, y0 + y, line))
        else:
            a, b = (y, y) if prev == None else (min(prev, y), max(prev, y))
            if b - a > 1:
                a = a + 1 if prev < y else a
                b = b - 1 if prev > y else b
            kids.append(px(x0 + i, y0 + a, line, 1, b - a + 1))
        prev = y
    return kids

# one currency at a time: big rate, change, 30-day chart
def card(code, rate, delta, hist):
    color, dim, sym = SYMBOLS[code]
    arrow, dcol = trend(delta)
    kids = [
        render.Padding(pad = (1, 1, 0, 0), child = render.Row(cross_align = "center", children = [
            bitmap(sym, color),
            render.Padding(pad = (3, 0, 0, 0), child = render.Text(code.upper(), font = "tb-8", color = color)),
        ])),
        render.Padding(pad = (40, 3, 0, 0), child = render.Row(cross_align = "center", children = [
            render.Padding(pad = (0, 0, 2, 0), child = arrow),
            render.Text(fmt_delta(delta), font = "tom-thumb", color = dcol),
        ])),
        render.Padding(pad = (0, 10, 0, 0), child = render.Box(width = 64, height = 10, child = big_number(fmt4(rate), "#ffffff", "#cfd6df"))),
    ]
    kids.extend(chart(hist, 0, 22, 64, 10, color, dim))
    return render.Stack(children = kids)

def no_data():
    return render.Root(child = render.Box(child = render.Column(cross_align = "center", children = [
        render.Text("курсы", font = "tb-8", color = "#8d97a6"),
        render.Text("нет данных", font = "tb-8", color = "#5c6470"),
    ])))

def main(config):
    if not config.get("usd"):
        return no_data()
    hist = json.decode(config.get("hist", "{}"))
    frames = []
    for code in ("usd", "eur", "cny"):
        rate = float(config.get(code))
        h = hist.get(code) or [rate]
        if len(h) < 2:
            h = [h[0], h[0]]
        c = card(code, rate, float(config.get(code + "_d", "0")), h)
        frames.extend([c] * 40)
    return render.Root(delay = 100, child = render.Animation(children = frames))
