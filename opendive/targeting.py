"""One-click tasks that require matching a row, a grid cell or a chart value."""

PROJECTS = ("North Pier", "Orchard", "Blue Lake", "Marina", "Hill Farm", "Summit")
DAYS = ("Mon", "Tue", "Wed", "Thu", "Fri")
TIMES = ("09:00", "10:30", "12:00", "14:30", "16:00")
SLOTS = ((2, 1), (0, 4), (3, 0), (1, 2), (4, 3), (3, 3))
SALES = (38, 72, 59, 21, 86, 46)
PRODUCTS = ("Hats", "Mugs", "Pins", "Totes", "Pens", "Cards")
RANKS = (
    "highest",
    "lowest",
    "second highest",
    "second lowest",
    "third highest",
    "third lowest",
)
CASES = (
    [("Project list", f'Click the Open button for "{name}".') for name in PROJECTS]
    + [
        ("Schedule", f"Click the {TIMES[t]} slot in the {DAYS[d]} column.")
        for d, t in SLOTS
    ]
    + [
        ("Chart", f"Click inside the bar with the {rank} number of sales.")
        for rank in RANKS
    ]
)


def render(index):
    from PIL import Image, ImageDraw, ImageFont

    group, _ = CASES[index]
    image = Image.new("RGB", (960, 600), "#f4f6fb")
    draw = ImageDraw.Draw(image)
    try:
        font = ImageFont.truetype("DejaVuSans.ttf", 21)
    except OSError:
        font = ImageFont.load_default(size=21)

    def text(x, y, label, color="#27304f", anchor="mm"):
        draw.text((x, y), label, font=font, fill=color, anchor=anchor)

    def button(rect, label):
        draw.rounded_rectangle(rect, 8, fill="#4358bb")
        a, b, c, d = rect
        text((a + c) // 2, (b + d) // 2, label, "white")

    draw.rectangle((0, 0, 960, 74), fill="#27304f")
    text(44, 37, "Workspace    /    " + group, "white", "lm")
    boxes = {}
    if group == "Project list":
        for row in range(6):
            name = PROJECTS[(row + 2 * index + 1) % 6]
            y = 101 + row * 79
            draw.rounded_rectangle((50, y, 910, y + 67), 9, fill="white")
            text(82, y + 33, name, anchor="lm")
            boxes[name] = (718, y + 8, 895, y + 59)
            button(boxes[name], "Open")
        target = PROJECTS[index]
    elif group == "Schedule":
        for row, time in enumerate(TIMES):
            y = 159 + row * 82
            text(91, y + 33, time)
            for col, day in enumerate(DAYS):
                x = 164 + col * 152
                if not row:
                    text(x + 69, 117, day)
                boxes[col, row] = (x, y, x + 138, y + 66)
                button(boxes[col, row], "Book")
        target = SLOTS[index - len(PROJECTS)]
    else:
        text(64, 120, "Sales by product   /   Units", anchor="lm")
        draw.line((54, 507, 906, 507), fill="#acb9da", width=2)
        for col, product in enumerate(PRODUCTS):
            value = SALES[(col + index) % len(SALES)]
            x = 77 + col * 140
            y = 506 - 3 * value
            boxes[value] = (x, y, x + 102, 506)
            draw.rectangle(boxes[value], fill="#4358bb")
            text(x + 51, y - 24, str(value))
            text(x + 51, 540, product)
        rank = index - len(PROJECTS) - len(SLOTS)
        target = sorted(SALES, reverse=rank % 2 == 0)[rank // 2]
    return image, boxes[target]
