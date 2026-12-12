load("render.star", "render")

def main():
    return render.Root(
        child = render.Box(
            child = render.Column(
                main_align = "center",
                cross_align = "center",
                children = [
                    render.Text("Privet!", color = "#0f0"),
                    render.Text("Tidbyt", color = "#fa0", font = "tom-thumb"),
                ],
            ),
        ),
    )
