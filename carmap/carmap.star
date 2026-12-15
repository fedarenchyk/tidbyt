# Where the BMW is parked: a close-up map of Minsk (about 700 m across) centred on the car.
# update.sh cuts the map window out of carmap/minsk.png with carmap/crop.py and passes map=<base64 png>,
# or far=<km> when the car is outside Minsk. Map data (c) OpenStreetMap contributors.
load("encoding/base64.star", "base64")
load("render.star", "render")

CX, CY = 32, 16
RING = ["#ffb03d", "#e0801f", "#a85614", "#5c2f0c"]

def px(x, y, c, w = 1, h = 1):
    return render.Padding(pad = (x, y, 0, 0), child = render.Box(width = w, height = h, color = c))

def ring(r, c):
    out = []
    for dx in range(-r, r + 1):
        for dy in range(-r, r + 1):
            d2 = dx * dx + dy * dy
            if d2 <= r * r + r and d2 > (r - 1) * (r - 1) + (r - 1):
                out.append(px(CX + dx, CY + dy, c))
    return out

def main(config):
    m = config.get("map", "")
    if not m:
        far = config.get("far", "")
        return render.Root(child = render.Box(child = render.Column(cross_align = "center", children = [
            render.Text("BMW", font = "tb-8", color = "#9aa"),
            render.Text(("за городом, %s км" % far) if far else "нет данных", font = "tb-8", color = "#ffb03d" if far else "#666"),
        ])))
    base = render.Image(src = base64.decode(m))
    frames = []
    for f in range(16):
        kids = [base]
        r = f // 2 + 1                                   # a ring grows out of the car, then a pause
        if r <= 4:
            kids.extend(ring(r + 1, RING[r - 1]))
        kids.append(px(CX - 1, CY - 1, "#3a1d08", 3, 3))   # dark outline so the dot reads on any street
        kids.append(px(CX - 1, CY, "#ff9a3d", 3, 1))
        kids.append(px(CX, CY - 1, "#ff9a3d", 1, 3))
        kids.append(px(CX, CY, "#ffffff"))
        frames.append(render.Stack(children = kids))
    return render.Root(delay = 90, child = render.Animation(children = frames))
