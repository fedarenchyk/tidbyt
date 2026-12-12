# Minsk traffic screen for Tidbyt: Yandex traffic score, more and slower cars as the jams grow.
load("http.star", "http")
load("re.star", "re")
load("render.star", "render")

TRAFFIC_URL = "https://export.yandex.ru/bar/reginfo.xml?region=157"
UA = "Mozilla/5.0 (Macintosh; Intel Mac OS X 14_0) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/130 Safari/537.36"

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

def big_number(text, top, bottom, scale = 1):
    kids = []
    for i, ch in enumerate(text.codepoints()):
        if ch in GLYPHS:
            kids.append(render.Padding(pad = (0, 0, scale if i < len(text) - 1 else 0, 0), child = glyph(ch, top, bottom, scale)))
    return render.Row(children = kids)

def first_group(pattern, text):
    m = re.match(pattern, text)
    if m and len(m) > 0 and len(m[0]) > 1:
        return m[0][1]
    return None

def get_traffic():
    resp = http.get(TRAFFIC_URL, headers = {"User-Agent": UA}, ttl_seconds = 300)
    if resp.status_code != 200:
        return None
    body = resp.body()
    level = first_group(r"<level>(\d+)</level>", body)
    if level == None:
        return None
    return {
        "level": int(level),
        "hint": first_group(r'(?s).*<hint lang="ru">([^<]*)</hint>', body) or "",
    }


# side view car, 9x5, facing right. b body, d darker body, w window, h headlight, t tail light, o wheel
CAR = [
    "..bbbb...",
    ".bwwbww..",
    "dbbbbbbbh",
    "tbbbbbbbb",
    ".oo...oo.",
]
CAR_COLORS = [("#e84a4a", "#a52a2a"), ("#4a9cff", "#2a62b0"), ("#f2f2f2", "#a8adb5"), ("#ffd23f", "#c49a10"), ("#3fd17a", "#20864a"), ("#b07cff", "#7044b8"), ("#ff8a3d", "#c05a18")]

def car(body, dark, flip = False, size = 1):
    rows = []
    for line in CAR:
        cells = []
        chars = list(line.elems())
        if flip:
            chars = list(reversed(chars))
        for ch in chars:
            c = {"b": body, "d": dark, "w": "#9fd6ff", "h": "#fff6b0", "t": "#ff3030", "o": "#15171a"}.get(ch)
            cells.append(render.Box(width = size, height = size, color = c) if c else render.Box(width = size, height = size))
        rows.append(render.Row(children = cells))
    return render.Column(children = rows)

LEVEL_COLORS = {"green": ("#7dffa0", "#2fd158"), "yellow": ("#ffe680", "#ffc400"), "red": ("#ff8a80", "#ff3b30")}

def level_color(lvl):
    return "green" if lvl <= 3 else ("yellow" if lvl <= 6 else "red")

def plural(lvl):
    n = lvl % 100
    return "балл" if n % 10 == 1 and n != 11 else ("балла" if n % 10 in (2, 3, 4) and not (n >= 12 and n <= 14) else "баллов")

def header(lvl, hint):
    top, bottom = LEVEL_COLORS[level_color(lvl)]
    return render.Row(
        expanded = True,
        main_align = "center",
        cross_align = "end",
        children = [
            render.Padding(pad = (0, 0, 4, 0), child = big_number(str(lvl), top, bottom)),
            render.Text(plural(lvl), font = "tb-8", color = "#c8ced8"),
        ],
    )

ROAD_Y = 14
LOOP = 72

# Each lane has 6 slots of 12px (a car is 9px), 6 cars fill a lane bumper to bumper.
# Cars per lane for each level: only 9 and 10 fill the road completely.
LANE_CARS = [(0, 0), (1, 1), (2, 1), (2, 2), (3, 2), (3, 3), (4, 3), (4, 4), (5, 5), (6, 6), (6, 6)]
SLOTS = 6
SLOT = LOOP // SLOTS

# frames per pixel of movement: the higher the level, the slower the cars
def hold_for(lvl):
    if lvl <= 6:
        return 1
    if lvl <= 8:
        return 2
    return 3 if lvl == 9 else 5

# two lanes; more cars and slower traffic as the level grows
def road_frames(lvl):
    lanes = LANE_CARS[min(max(lvl, 0), 10)]
    speed = 2 if lvl <= 3 else 1
    hold = hold_for(lvl)
    frames = []
    steps = LOOP // speed
    for step in range(steps):
        kids = [
            render.Box(width = 64, height = 18, color = "#24272c"),
            render.Box(width = 64, height = 1, color = "#4a4f57"),
            render.Padding(pad = (0, 17, 0, 0), child = render.Box(width = 64, height = 1, color = "#4a4f57")),
        ]
        dash_off = (step * speed) % 8
        for i in range(-1, 9):
            kids.append(render.Padding(pad = (i * 8 + dash_off, 8, 0, 0), child = render.Box(width = 4, height = 1, color = "#6b717a")))
        for lane, count in enumerate(lanes):
            if count == 0:
                continue
            for k in range(count):
                slot = k * SLOTS // count
                if lane == 0:
                    x = (slot * SLOT + 24 + step * speed) % LOOP - 9
                    y = 2
                else:
                    x = LOOP - 9 - ((slot * SLOT + SLOT // 2 + step * speed) % LOOP)
                    y = 11
                ci = (k * 3 + lane * 2) % len(CAR_COLORS)
                body, dark = CAR_COLORS[ci]
                kids.append(render.Padding(pad = (x, y, 0, 0), child = car(body, dark, flip = lane == 1)))
        frame = render.Stack(children = kids)
        for _ in range(hold):
            frames.append(frame)
    return render.Animation(children = frames)

def screen_road(t):
    return render.Column(children = [
        render.Box(height = ROAD_Y, child = render.Padding(pad = (0, 1, 0, 0), child = header(t["level"], t["hint"]))),
        road_frames(t["level"]),
    ])

def no_data():
    return render.Column(
        expanded = True,
        main_align = "center",
        cross_align = "center",
        children = [
            render.Text("пробки", font = "tb-8", color = "#8d97a6"),
            render.Text("нет данных", font = "tb-8", color = "#5c6470"),
        ],
    )

def main(config):
    t = get_traffic()
    if config.get("level"):
        t = {"level": int(config.get("level")), "hint": ""}
    if t == None:
        return render.Root(child = render.Box(child = no_data()))
    return render.Root(delay = 90, child = screen_road(t))
