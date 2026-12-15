"""Process a queue of changing forms with one instruction and fresh screenshots."""

from random import Random
from . import vision

LENGTHS = (4, 6, 10, 20)
COUNT = 4 * len(LENGTHS)


def priority(issue, hours, vip):
    queue = {"Card": "Billing", "Login": "Access", "Parcel": "Delivery"}[issue]
    return queue, "Urgent" if vip or hours <= 2 else "Standard"


def claim(item, units, price, fee, credit, reported):
    group = {"Rail": "Travel", "Paper": "Office", "Lunch": "Meals"}[item]
    correct = units * price + fee - credit
    return (
        group,
        "Under" if reported < correct else "Over" if reported > correct else "Match",
    )


def manifest(r):
    base = r.randrange(100, 990)
    rows = list(
        zip(
            range(base, base + 3),
            r.sample(["Lima", "Oslo", "Pune"], 3),
            r.sample(["09:00", "11:00", "14:00"], 3),
        )
    )
    number, hub, time = r.choice(rows)
    return (
        f"Dispatch order {number}",
        [f"Order {i}     /     {h}     /     {t}" for i, h, t in rows],
        (hub, time),
    )


def support(r):
    issue = r.choice(["Card", "Login", "Parcel"])
    vip = r.choice([False, False, True])
    hours = r.choice([1, 2, 3, 5, 8])
    return (
        "Support request",
        [
            f"Issue      {issue}",
            f"VIP         {'Yes' if vip else 'No'}",
            f"Due in     {hours} hours",
        ],
        priority(issue, hours, vip),
    )


def expenses(r):
    item = r.choice(["Paper", "Rail", "Lunch"])
    qty, price = r.randint(2, 8), r.randint(7, 42)
    fee, credit = r.sample(range(1, 10), 2)
    total = qty * price + fee - credit + r.choice([-3, -1, 0, 0, 1, 4])
    return (
        "Expense claim",
        [
            f"{item}     /     {qty} units at {price} each",
            f"Service fee {fee}     /     credit {credit}",
            f"Claimed total {total}",
        ],
        claim(item, qty, price, fee, credit, total),
    )


def roster(r):
    names = r.sample(["Mina", "Luis", "Kate"], 3)
    days = ["Mon", "Wed", "Fri"]
    times = ["08:00", "13:00", "17:00"]

    # Leave exactly one overlap for each dimension.
    def availability(labels):
        match, a, b = r.sample(labels, 3)
        return [match, a, b], [b, match, a]

    a, b = availability(days)
    c, d = availability(times)
    left, right = r.sample(range(3), 2)
    return (
        f"Pair {names[left]} with {names[right]}",
        [
            f"{name}    /    {x} {y}    /    {t} {u}"
            for name, x, y, t, u in zip(names, a, b, c, d)
        ],
        (
            next(iter({a[left], b[left]} & {a[right], b[right]})),
            next(iter({c[left], d[left]} & {c[right], d[right]})),
        ),
    )


FORMS = (
    (
        "Dispatch",
        manifest,
        (("Depot", ("Lima", "Oslo", "Pune")), ("Pickup", ("09:00", "11:00", "14:00"))),
        "Find the order number named in the heading. Copy its depot and pickup time from the matching line. Ignore the other two orders.",
    ),
    (
        "Support",
        support,
        (
            ("Queue", ("Billing", "Access", "Delivery")),
            ("Priority", ("Urgent", "Standard")),
        ),
        "Route Card to Billing, Login to Access, Parcel to Delivery. Select Urgent for VIP or due within 2 hours inclusive, otherwise Standard.",
    ),
    (
        "Claims",
        expenses,
        (
            ("Category", ("Travel", "Office", "Meals")),
            ("Claimed amount", ("Under", "Match", "Over")),
        ),
        "Rail is Travel, Paper is Office, Lunch is Meals. Compare the claimed total with units times price plus fee minus credit. Select Under if claimed is lower, Match for equal or Over if higher.",
    ),
    (
        "Shifts",
        roster,
        (
            ("Shared day", ("Mon", "Wed", "Fri")),
            ("Shared time", ("08:00", "13:00", "17:00")),
        ),
        "Use only the two people named in the heading. Pick the day both list and the time both list. Each person is free at either listed time on either listed day.",
    ),
)


class Queue:
    size = (960, 600)

    def __init__(self, index, seed=0):
        if (
            type(index) is not int
            or not 0 <= index < COUNT
            or type(seed) is not int
            or not 0 <= seed < 2**32
        ):
            raise ValueError("Unknown screen run or seed.")
        r = Random(f"open-dive/s1/{seed}/{index}")
        size, kind = divmod(index, len(FORMS))
        self.index = index
        self.group, recipe, self.fields, policy = FORMS[kind]
        n = LENGTHS[size]
        self.limit = 4 * n + 4
        self.request = (
            f"Process all {n} records in this simulated queue. {policy} "
            "Click one option in each of the two fields, then click Save to advance. "
            "Repeat for each new record. The positions of options change. Do not stop early."
        )
        self.rows = []
        base = r.randint(1000, 9000)
        for i in range(n):
            title, lines, goal = recipe(r)
            choices = [r.sample(options, len(options)) for _, options in self.fields]
            self.rows.append(
                dict(
                    label=f"Record {base + i}",
                    title=title,
                    lines=lines,
                    target=goal,
                    choices=choices,
                )
            )
        self.selected = [None, None]
        self.checks = []
        self.moves = self.stale = 0
        self.boxes = {}
        self.finished = False
        self.reason = None

    @property
    def current(self):
        return self.rows[len(self.checks)]

    def render(self):
        from PIL import Image, ImageDraw, ImageFont

        if self.finished:
            raise ValueError("This queue has ended.")
        im = Image.new("RGB", self.size, "#f3f5fc")
        d = ImageDraw.Draw(im)
        ink = "#192846"
        accent = "#4156bf"

        def font(n):
            try:
                return ImageFont.truetype("DejaVuSans.ttf", n)
            except OSError:
                return ImageFont.load_default(size=n)

        regular, large = font(21), font(24)
        self.boxes.clear()
        row = self.current

        def text(x, y, label, color=ink, face=regular, anchor="lm"):
            d.text((x, y), label, font=face, fill=color, anchor=anchor)

        d.rectangle((0, 0, 960, 57), fill=ink)
        text(36, 29, self.group + "     /     " + row["label"], "white")
        text(
            925, 29, f"{len(self.checks) + 1} of {len(self.rows)}", "white", anchor="rm"
        )
        d.rounded_rectangle((36, 77, 924, 248), 13, fill="white", outline="#d7ddf0")
        text(60, 106, row["title"], accent, large)
        for i, line in enumerate(row["lines"]):
            text(60, 149 + 35 * i, line)

        def button(label, box, on):
            self.boxes[label] = box
            l, t, x, y = box
            d.rounded_rectangle(
                box,
                10,
                fill=accent if on else "white",
                outline=accent if on else "#c1cbe6",
            )
            text((l + x) // 2, (t + y) // 2, label, "white" if on else ink, anchor="mm")

        for k, ((name, _), choices) in enumerate(zip(self.fields, row["choices"])):
            y = 270 + 107 * k
            text(38, y + 11, name)
            unit = 900 // len(choices)
            for i, name in enumerate(choices):
                x = 36 + unit * i
                button(
                    name, (x, y + 34, x + unit - 12, y + 94), name == self.selected[k]
                )
        d.line((36, 492, 924, 492), fill="#c5cfe5", width=2)
        text(39, 545, f"{2 - self.selected.count(None)} of 2 fields selected")
        button("Save", (645, 511, 924, 577), True)
        return im

    def step(self, action):
        if self.finished:
            raise ValueError("This queue has ended.")
        before = len(self.checks), tuple(self.selected)
        self.moves += 1
        if action["action"] == "done":
            self.reason = "Stopped early"
        if action["action"] == "click":
            x, y = vision.pixel(action, self.size)
            hit = next(
                (
                    label
                    for label, (l, t, r, b) in self.boxes.items()
                    if l <= x <= r and t <= y <= b
                ),
                None,
            )
            for k, options in enumerate(self.current["choices"]):
                if hit in options:
                    self.selected[k] = hit
            if hit == "Save" and None not in self.selected:
                target = self.current["target"]
                self.checks.append(
                    dict(
                        passed=tuple(self.selected) == target,
                        expected=list(target),
                        actual=self.selected,
                        step=self.moves,
                    )
                )
                self.selected = [None, None]
        self.stale = (
            self.stale + 1 if before == (len(self.checks), tuple(self.selected)) else 0
        )
        if len(self.checks) == len(self.rows):
            self.finished = True
        elif self.stale >= 5:
            self.reason = "Stalled"
        elif self.moves >= self.limit:
            self.reason = self.reason or "Step limit"
        self.finished = self.finished or self.reason is not None


def play(index, history, seed=0):
    scene = Queue(index, seed)
    if not isinstance(history, list) or len(history) >= scene.limit:
        raise ValueError("Invalid queue history.")
    for raw in history:
        if not isinstance(raw, dict):
            raise ValueError("Invalid screen action.")
        scene.render()
        scene.step(vision.validate(raw))
    return scene.render()


def evaluate(model, index, seed=0, decide=vision.next_action, *, progress=None):
    scene = Queue(index, seed)
    n = len(scene.rows)
    row = dict(
        model=model,
        suite="screen-runs",
        index=index,
        task=scene.request,
        group=scene.group,
        title=f"{scene.group} · {n} records",
        total=n,
        limit=scene.limit,
        actions=[],
        timings=[],
        checks=scene.checks,
    )
    while not scene.finished:
        try:
            action, ms = decide(model, scene.render(), scene.request, row["actions"])
        except ValueError as exc:
            if not hasattr(exc, "elapsed"):
                raise
            row["timings"].append(exc.elapsed)
            row.update(reply=exc.reply, error=str(exc))
            scene.reason = "Invalid response"
            if progress:
                progress(
                    dict(
                        calls=len(row["timings"]),
                        limit=scene.limit,
                        correct=sum(c["passed"] for c in scene.checks),
                    )
                )
            break
        row["actions"].append(action)
        row["timings"].append(ms)
        scene.step(action)
        if progress:
            progress(
                dict(
                    calls=scene.moves,
                    limit=scene.limit,
                    correct=sum(c["passed"] for c in scene.checks),
                )
            )
    right = sum(check["passed"] for check in scene.checks)
    prefix = next((i for i, c in enumerate(scene.checks) if not c["passed"]), right)
    row.update(
        passed=right == n,
        correct=right,
        prefix=prefix,
        ms=round(sum(row["timings"]), 1),
    )
    if not row["passed"]:
        row["failure"] = scene.reason or "Wrong outcome"
        row.setdefault(
            "error", f"{len(scene.checks)} of {n} records saved, {right} correct."
        )
    return row


def replay(index, actions, seed=0, *, invalid=False, frames=None):
    def read(model, image, request, history):
        if frames is not None:
            frames.append(image)
        if len(history) >= len(actions):
            if not invalid:
                raise ValueError("Incomplete screen run.")
            exc = ValueError("Invalid response")
            exc.elapsed = 0
            exc.reply = ""
            raise exc
        return vision.validate(actions[len(history)]), 0

    row = evaluate("replay", index, seed, read)
    if (
        row["actions"] != actions
        or (row.get("failure") == "Invalid response") != invalid
    ):
        raise ValueError("Actions after the end of a screen run.")
    return row
