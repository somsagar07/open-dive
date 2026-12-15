"""Stateful, in-memory visual tests. A model sees only screenshots and its actions."""

from . import vision

LIMIT = 6
NAMES = ("Atlas", "Willow", "North Star", "Orchid 7")
TABS = ("Projects", "Reports", "Templates")
FILES = (
    ("Aurora", "Tide", "Zenith", "Mosaic"),
    ("June sales", "Roadmap", "Hiring", "Forecast"),
    ("Brochure", "Postcard", "Invoice", "Agenda"),
)
OPTIONS = (
    "Email alerts",
    "Weekly digest",
    "Calendar sync",
    "Sound effects",
    "Dark mode",
)
CHOICES = {
    "Book a meeting": (
        ("Day", ("Monday", "Tuesday", "Thursday", "Friday")),
        ("Start time", ("09:00", "11:30", "14:00", "16:30")),
    ),
    "Export report": (
        ("File format", ("PDF", "CSV", "XLSX", "HTML")),
        ("Date range", ("Today", "Last 7 days", "Last month", "This year")),
    ),
}
SUBJECTS = ("Invoice 24", "Invoice 42", "Team lunch", "New hire")
MAILBOXES = ("Finance", "Receipts", "Social", "Onboarding")
KINDS = ("Forms", "File selection", "Preferences", *CHOICES, "Inbox", "Supplies")
COUNT = len(KINDS) * 4


class Screen:
    size = (960, 600)

    def __init__(self, index):
        self.kind = KINDS[index // 4]
        self.layout = i = index % 4
        self.boxes = {}
        self.finished = False
        self.passed = False
        self.error = ""
        if self.kind == "Forms":
            self.editing = self.focus = False
            self.value = ""
            self.target = NAMES[i]
            self.request = f'Create a new project named "{self.target}" and save it.'
        elif self.kind == "File selection":
            self.tab = i % 3
            self.selected = None
            self.target_tab = (self.tab + 1 + i % 2) % 3
            self.target = FILES[self.target_tab][(2, 0, 3, 1)[i]]
            self.operation = ("Pin", "Archive", "Pin", "Archive")[i]
            self.request = (
                f'{self.operation} "{self.target}" in the {TABS[self.target_tab]} tab.'
            )
        elif self.kind == "Preferences":
            self.enabled = {i, (i + 1) % 5}
            self.target = {(i + 1) % 5, (i + 2) % 5, (i + 3) % 5}
            self.request = (
                f"Turn off {OPTIONS[i]}, turn on {OPTIONS[(i + 2) % 5]} and "
                f"{OPTIONS[(i + 3) % 5]}, keep the other settings unchanged and save."
            )
        elif self.kind in CHOICES:
            self.target = [i, (2, 0, 3, 1)[i]]
            a, b = (group[1][j] for group, j in zip(CHOICES[self.kind], self.target))
            if self.kind == "Book a meeting":
                self.values = [None, None]
                self.operation = "Book"
                self.request = f"Book a meeting on {a} at {b}."
            else:
                self.values = [(i + 1) % 4, (self.target[1] + 2) % 4]
                self.operation = "Export"
                self.request = f'Export a report as {a} for the range "{b}".'
        elif self.kind == "Inbox":
            self.selected = None
            self.moving = False
            self.target = (i, (1, 0, 2, 3)[i])
            self.request = f'Move the message "{SUBJECTS[i]}" to the {MAILBOXES[self.target[1]]} folder.'
        else:
            self.values = [2, 2]
            self.target = ([1, 3], [4, 1], [3, 4], [1, 1])[i]
            paper, clips = self.target
            self.request = (
                f"Set the order to {paper} {'pack' if paper == 1 else 'packs'} of paper and "
                f"{clips} {'box' if clips == 1 else 'boxes'} of clips. Click Confirm."
            )

    def render(self):
        from PIL import Image, ImageDraw, ImageFont

        bg, ink, accent = "#f1f4fc", "#222d47", "#4257c5"
        img = Image.new("RGB", self.size, bg)
        draw = ImageDraw.Draw(img)
        try:
            font = ImageFont.truetype("DejaVuSans.ttf", 21)
        except OSError:
            font = ImageFont.load_default(size=21)
        self.boxes.clear()

        def label(x, y, text, color=ink):
            draw.text((x, y), text, font=font, fill=color, anchor="lm")

        def button(name, box, text, active=False):
            self.boxes[name] = box
            x1, y1, x2, y2 = box
            draw.rounded_rectangle(
                box, 9, fill=accent if active else "white", outline="#ced6ea"
            )
            draw.text(
                ((x1 + x2) // 2, (y1 + y2) // 2),
                text,
                font=font,
                anchor="mm",
                fill="white" if active else ink,
            )

        i = self.layout
        draw.rectangle((0, 0, 960, 68), fill=ink)
        title = {
            "Forms": "Project manager",
            "File selection": "Library",
            "Preferences": "Preferences",
        }.get(self.kind, self.kind)
        label(44, 34, "Studio   /   " + title, "white")
        right = 704 if i % 2 == 0 else 56
        left = 56 if i % 2 == 0 else 704
        if self.kind == "Forms":
            if not self.editing:
                y = 102 if i < 2 else 484
                button("new", (right, y, right + 200, y + 56), "New project", True)
                label(left, y + 26, "Recent projects")
                for j, name in enumerate(("Delta", "Conference", "Maple")):
                    draw.rectangle((56, 192 + 82 * j, 904, 260 + 82 * j), fill="white")
                    label(85, 226 + 82 * j, name)
            else:
                y = 164 + i * 30
                label(118, y, "Project name")
                button("field", (118, y + 32, 842, y + 106), "")
                if self.focus:
                    draw.rounded_rectangle(
                        self.boxes["field"], 9, outline=accent, width=3
                    )
                label(
                    140,
                    y + 69,
                    self.value + ("|" if self.focus else "") or "Enter a name",
                )
                button("save", (right, 460, right + 200, 518), "Save", True)
                button("cancel", (left, 460, left + 200, 518), "Cancel")
        elif self.kind == "File selection":
            for j, name in enumerate(TABS):
                x = 45 + 296 * j
                button("tab" + str(j), (x, 98, x + 277, 154), name, j == self.tab)
            for j, name in enumerate(FILES[self.tab]):
                y = 187 + 71 * j
                button("row" + str(j), (46, y, 914, y + 59), name, self.selected == j)
            label(
                376,
                522,
                "Choose action" if self.selected is not None else "Select an item",
            )
            for op, x in (("Pin", left), ("Archive", right)):
                button(op, (x, 495, x + 200, 551), op, self.selected is not None)
        elif self.kind == "Preferences":
            for j in range(5):
                k = (j + i) % 5
                y = 90 + j * 76
                key = "option" + str(k)
                button(key, (65, y, 895, y + 65), "")
                label(99, y + 32, OPTIONS[k])
                color = accent if k in self.enabled else "#69768c"
                draw.rounded_rectangle((710, y + 10, 863, y + 55), 23, fill=color)
                label(770, y + 33, "On" if k in self.enabled else "Off", "white")
            button("save", (right, 498, right + 200, 558), "Save", True)
            button("cancel", (left, 498, left + 200, 558), "Cancel")
        elif self.kind in CHOICES:
            for row, (heading, options) in enumerate(CHOICES[self.kind]):
                y = 161 + 158 * row
                label(56, y - 36, heading)
                for j, name in enumerate(options):
                    x = 56 + 216 * j
                    button(
                        f"choice{row}{j}",
                        (x, y, x + 200, y + 72),
                        name,
                        self.values[row] == j,
                    )
            button("save", (right, 473, right + 200, 537), self.operation, True)
            button("cancel", (left, 473, left + 200, 537), "Cancel")
        elif self.kind == "Inbox":
            if self.moving:
                label(56, 120, f"Move {SUBJECTS[self.selected]} to folder")
                for j, name in enumerate(MAILBOXES):
                    y = 170 + 85 * j
                    button(f"dest{j}", (160, y, 800, y + 64), name)
            else:
                for j in range(len(SUBJECTS)):
                    k = (j + 2 * i) % len(SUBJECTS)
                    y = 105 + 88 * j
                    button(
                        f"mail{k}",
                        (56, y, 904, y + 68),
                        SUBJECTS[k],
                        k == self.selected,
                    )
                button(
                    "move",
                    (right, 484, right + 200, 548),
                    "Move",
                    self.selected is not None,
                )
        else:
            for j, name in enumerate(("Packs of paper", "Boxes of clips")):
                y = 146 + j * 140
                label(70, y + 40, name)
                button(f"minus{j}", (475, y, 580, y + 80), "−")
                label(660, y + 40, str(self.values[j]))
                button(f"plus{j}", (765, y, 870, y + 80), "+")
            button("save", (right, 473, right + 200, 537), "Confirm", True)
            button("cancel", (left, 473, left + 200, 537), "Cancel")
        return img

    def step(self, action):
        if self.finished:
            raise ValueError("This screen has already closed.")
        kind = action["action"]
        hit = None
        if kind == "click":
            x, y = vision.pixel(action, self.size)
            hit = next(
                (
                    key
                    for key, (a, b, c, d) in self.boxes.items()
                    if a <= x <= c and b <= y <= d
                ),
                None,
            )
        if kind == "done" or hit == "cancel":
            self.finished = True
            self.error = "Stopped before completing the task."
        elif self.kind == "Forms":
            if hit == "new":
                self.editing = True
            elif self.editing:
                key = action.get("key")
                if hit == "field" or key == "tab":
                    self.focus = True
                elif self.focus and kind == "type":
                    self.value += action["text"]
                elif self.focus and key == "backspace":
                    self.value = self.value[:-1]
                elif hit == "save" or (self.focus and key == "enter"):
                    self.finished = True
                    self.passed = self.value == self.target
                    if not self.passed:
                        self.error = f"Saved {self.value!r} instead of {self.target!r}."
        elif self.kind == "File selection":
            if hit and hit.startswith("tab"):
                self.tab = int(hit[-1])
                self.selected = None
            elif hit and hit.startswith("row"):
                self.selected = int(hit[-1])
            elif hit in ("Pin", "Archive") and self.selected is not None:
                self.finished = True
                name = FILES[self.tab][self.selected]
                self.passed = (self.tab, name, hit) == (
                    self.target_tab,
                    self.target,
                    self.operation,
                )
                if not self.passed:
                    self.error = f"Applied {hit} to {name}."
        elif self.kind == "Inbox":
            if hit and hit.startswith("mail"):
                self.selected = int(hit[-1])
            elif hit == "move" and self.selected is not None:
                self.moving = True
            elif hit and hit.startswith("dest"):
                dest = int(hit[-1])
                self.finished = True
                self.passed = (self.selected, dest) == self.target
                if not self.passed:
                    self.error = (
                        f"Moved {SUBJECTS[self.selected]} to {MAILBOXES[dest]}."
                    )
        elif self.kind in CHOICES or self.kind == "Supplies":
            if hit == "save":
                self.finished = True
                self.passed = self.values == self.target
                if not self.passed:
                    if self.kind in CHOICES:
                        selected = [
                            group[1][j] if j is not None else "unset"
                            for group, j in zip(CHOICES[self.kind], self.values)
                        ]
                        self.error = "Submitted " + " / ".join(selected) + "."
                    else:
                        self.error = f"Confirmed quantities of {self.values[0]} for paper and {self.values[1]} for clips."
            elif hit and hit.startswith("choice"):
                self.values[int(hit[-2])] = int(hit[-1])
            elif hit and hit.startswith(("minus", "plus")):
                j = int(hit[-1])
                self.values[j] = max(
                    0, self.values[j] + (1 if hit.startswith("plus") else -1)
                )
        elif hit == "save":
            self.finished = True
            self.passed = self.enabled == self.target
            if not self.passed:
                self.error = "Wrong settings: " + ", ".join(
                    OPTIONS[k] for k in sorted(self.enabled ^ self.target)
                )
        elif hit and hit.startswith("option"):
            self.enabled.symmetric_difference_update({int(hit[-1])})
        return hit
