load("http.star", "http")
load("re.star", "re")
load("render.star", "render")
load("time.star", "time")

TRAFFIC_URL = "https://export.yandex.ru/bar/reginfo.xml?region=157"
UA = "Mozilla/5.0 (Macintosh; Intel Mac OS X 14_0) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/130 Safari/537.36"

# 11x11 pixel icons: "#" main color, "+" second color
ICONS = {
    "sun": ("#fc0", "#fc0", [
        ".....#.....",
        ".#...#...#.",
        "..#.....#..",
        "....###....",
        "...#####...",
        "##.#####.##",
        "...#####...",
        "....###....",
        "..#.....#..",
        ".#...#...#.",
        ".....#.....",
    ]),
    "moon": ("#cce", "#cce", [
        "...........",
        "....###....",
        "..####.....",
        ".####......",
        ".####......",
        ".####......",
        ".####......",
        ".#####.....",
        "..#######..",
        "....###....",
        "...........",
    ]),
    "partly": ("#fc0", "#ccc", [
        "..#........",
        "#.#.#......",
        ".###.......",
        "#####......",
        ".###++++...",
        "#.#++++++..",
        "..+++++++++",
        ".++++++++++",
        ".++++++++++",
        "..++++++++.",
        "...........",
    ]),
    "cloud": ("#bbb", "#bbb", [
        "...........",
        "...........",
        "....###....",
        "...#####...",
        "..#######..",
        ".#########.",
        "###########",
        "###########",
        ".#########.",
        "...........",
        "...........",
    ]),
    "rain": ("#bbb", "#4af", [
        "....###....",
        "...#####...",
        "..#######..",
        ".#########.",
        "###########",
        ".#########.",
        "...........",
        ".+...+...+.",
        "+...+...+..",
        "...........",
        ".+...+...+.",
    ]),
    "snow": ("#bbb", "#fff", [
        "....###....",
        "...#####...",
        "..#######..",
        ".#########.",
        "###########",
        ".#########.",
        "...........",
        ".+...+...+.",
        "...+...+...",
        ".+...+...+.",
        "...+...+...",
    ]),
    "storm": ("#999", "#fd0", [
        "....###....",
        "...#####...",
        "..#######..",
        ".#########.",
        "###########",
        ".####+####.",
        "....++.....",
        "...++++....",
        ".....+.....",
        "....+......",
        "...........",
    ]),
    "fog": ("#aaa", "#777", [
        "...........",
        "...........",
        "###########",
        "...........",
        ".+++++++++.",
        "...........",
        "###########",
        "...........",
        ".+++++++++.",
        "...........",
        "...........",
    ]),
}

TRAFFIC_COLORS = {"green": "#2b2", "yellow": "#eb0", "red": "#e22"}

def pixel_icon(name):
    c1, c2, rows = ICONS[name]
    lines = []
    for row in rows:
        cells = []
        for ch in row.elems():
            if ch == "#":
                cells.append(render.Box(width = 1, height = 1, color = c1))
            elif ch == "+":
                cells.append(render.Box(width = 1, height = 1, color = c2))
            else:
                cells.append(render.Box(width = 1, height = 1))
        lines.append(render.Row(children = cells))
    return render.Column(children = lines)

# Yandex Weather condition codes -> (Russian text, icon)
CONDITIONS = {
    "clear": ("ясно", "sun"),
    "partly-cloudy": ("малооблачно", "partly"),
    "cloudy": ("облачно", "partly"),
    "overcast": ("пасмурно", "cloud"),
    "light-rain": ("небольшой дождь", "rain"),
    "rain": ("дождь", "rain"),
    "heavy-rain": ("сильный дождь", "rain"),
    "showers": ("ливень", "rain"),
    "drizzle": ("морось", "rain"),
    "wet-snow": ("дождь со снегом", "snow"),
    "light-snow": ("небольшой снег", "snow"),
    "snow": ("снег", "snow"),
    "snow-showers": ("снегопад", "snow"),
    "hail": ("град", "rain"),
    "thunderstorm": ("гроза", "storm"),
    "thunderstorm-with-rain": ("гроза с дождём", "storm"),
    "thunderstorm-with-hail": ("гроза с градом", "storm"),
    "fog": ("туман", "fog"),
}

def night_icon(icon):
    if icon == "sun":
        return "moon"
    if icon == "partly":
        return "cloud"
    return icon

def get_weather(config):
    temp = config.get("temp")
    if temp == None or temp == "":
        return None
    code = config.get("cond", "")
    text, icon = CONDITIONS.get(code, (code.replace("-", " "), "cloud"))
    return {
        "temp": temp,
        "feels": config.get("feels") or None,
        "cond": text,
        "icon": icon,
    }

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
    icon = first_group(r"<icon>(\w+)</icon>", body)
    return {"level": level, "color": TRAFFIC_COLORS.get(icon, "#888")}

def main(config):
    now = time.now().in_location("Europe/Minsk")
    is_night = now.hour >= 21 or now.hour < 7

    w = get_weather(config)
    t = get_traffic()

    if w:
        temp_row = render.Row(
            cross_align = "center",
            children = [
                render.Padding(pad = (1, 0, 2, 0), child = pixel_icon(night_icon(w["icon"]) if is_night else w["icon"])),
                render.Text(w["temp"] + "°", font = "6x13"),
                render.Padding(
                    pad = (3, 0, 0, 0),
                    child = render.Stack(children = [
                        render.Padding(pad = (0, -2, 0, 0), child = render.Text("как", font = "tb-8", color = "#667")),
                        render.Padding(pad = (0, 6, 0, 0), child = render.Text(w["feels"] + "°", font = "tb-8", color = "#99a")),
                    ]),
                ) if w["feels"] != None else render.Box(width = 1),
            ],
        )
        cond_row = render.Marquee(
            width = 64,
            child = render.Text(w["cond"], font = "tb-8", color = "#8bf"),
        )
    else:
        temp_row = render.Text("погода ?", font = "6x13", color = "#888")
        cond_row = render.Text("нет данных", font = "tb-8", color = "#666")

    if t:
        traffic_row = render.Row(
            cross_align = "center",
            children = [
                render.Padding(
                    pad = (1, 0, 3, 0),
                    child = render.Box(
                        width = 11 if len(t["level"]) == 1 else 15,
                        height = 9,
                        color = t["color"],
                        child = render.Text(t["level"], font = "tb-8", color = "#000"),
                    ),
                ),
                render.Text("пробки", font = "tb-8", color = "#ccc"),
            ],
        )
    else:
        traffic_row = render.Text("пробки ?", font = "tb-8", color = "#666")

    return render.Root(
        child = render.Column(
            children = [
                render.Box(height = 13, child = render.Row(expanded = True, children = [temp_row])),
                render.Box(height = 9, child = render.Padding(pad = (1, 0, 0, 0), child = cond_row)),
                render.Box(height = 10, child = render.Row(expanded = True, children = [traffic_row])),
            ],
        ),
    )
