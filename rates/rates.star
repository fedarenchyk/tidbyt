# BYN exchange rates for Tidbyt: USD, EUR, CNY with the change since the previous day.
# Values come from fetch_rates.py through update.sh (usd=, usd_d=, ..., src=nbrb|market, date=).
load("render.star", "render")

SYMBOLS = {
    "usd": ("#3ddc84", ["..#..", ".####", "#.#..", ".###.", "..#.#", "####.", "..#.."]),
    "eur": ("#5aa9ff", ["..###", ".#...", "####.", ".#...", "####.", ".#...", "..###"]),
    "cny": ("#ff6a5a", ["#...#", ".#.#.", "..#..", "#####", "..#..", "#####", "..#.."]),
}
UP = ["..#..", ".###.", "#####"]
DOWN = ["#####", ".###.", "..#.."]

def bitmap(rows, color):
    out = []
    for r in rows:
        cells = []
        for ch in r.elems():
            cells.append(render.Box(width = 1, height = 1, color = color) if ch == "#" else render.Box(width = 1, height = 1))
        out.append(render.Row(children = cells))
    return render.Column(children = out)

def row(code, rate, delta):
    color, sym = SYMBOLS[code]
    d = float(delta)
    if d > 0.00005:
        arrow, dcolor = bitmap(UP, "#ff7a5a"), "#ff7a5a"
    elif d < -0.00005:
        arrow, dcolor = bitmap(DOWN, "#3ddc84"), "#3ddc84"
    else:
        arrow, dcolor = render.Box(width = 5, height = 3), "#6f7a88"
    milli = str(int(abs(d) * 1000 + 0.5))
    dtext = "." + "0" * (3 - len(milli)) + milli if len(milli) <= 3 else str(int(abs(d) + 0.5))  # ".010"
    return render.Box(
        height = 8,
        child = render.Row(
            expanded = True,
            main_align = "space_between",
            cross_align = "center",
            children = [
                render.Row(cross_align = "center", children = [
                    render.Padding(pad = (1, 0, 3, 0), child = bitmap(sym, color)),
                    render.Text(rate, font = "tb-8", color = "#ffffff"),
                ]),
                render.Row(cross_align = "center", children = [
                    render.Padding(pad = (0, 0, 2, 0), child = arrow),
                    render.Padding(pad = (0, 0, 1, 0), child = render.Text(dtext, font = "tom-thumb", color = dcolor)),
                ]),
            ],
        ),
    )

def main(config):
    if not config.get("usd"):
        return render.Root(child = render.Box(child = render.Column(cross_align = "center", children = [
            render.Text("курсы", font = "tb-8", color = "#8d97a6"),
            render.Text("нет данных", font = "tb-8", color = "#5c6470"),
        ])))
    title = ("НБРБ" if config.get("src") == "nbrb" else "рынок") + " " + config.get("date", "")
    return render.Root(child = render.Column(children = [
        render.Box(height = 8, child = render.Text(title, font = "tb-8", color = "#8d97a6")),
        row("usd", config.get("usd"), config.get("usd_d", "0")),
        row("eur", config.get("eur"), config.get("eur_d", "0")),
        row("cny", config.get("cny"), config.get("cny_d", "0")),
    ]))
