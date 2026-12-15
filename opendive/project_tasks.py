"""Generate public, reproducible project briefs with private grading targets.

A block is four requests in a shared fictional planning workspace. Each
checkpoint declares the requested edits, independently of the sandbox executor.
"""

from dataclasses import dataclass, field
from random import Random

from . import sandbox

NAMES = ("Alder", "Birch", "Cedar", "Drift", "Elm", "Fjord", "Grove", "Hazel")
LENGTHS = (4, 8, 12, 16, 20, 24)
COUNT = len(NAMES) * len(LENGTHS) + 2


@dataclass
class Project:
    index: int
    title: str
    initial: dict
    marathon: bool
    turns: list = field(default_factory=list)
    sections: list = field(default_factory=list)

    def __post_init__(self):
        self.state = self.initial.copy()

    def add(
        self,
        request,
        app,
        *,
        folders=(),
        notes=(),
        tasks=(),
        done=(),
        reopen=(),
        **changes,
    ):
        # Never use the simulator to manufacture an expected state.
        state = self.state
        changes["app"] = app
        for key, values in (("folders", folders), ("notes", notes)):
            if values:
                changes[key] = state[key] + list(values)
        if tasks or done or reopen:
            rows = [dict(t) for t in state["tasks"]]
            rows.extend(dict(text=t, done=False) for t in tasks)
            for text in (*done, *reopen):
                task = next(t for t in rows if t["text"] == text)
                if task["done"] == (text in done):
                    raise ValueError(f"Redundant status change for {text}")
                task["done"] = text in done
            changes["tasks"] = rows
        self.turns.append((request, changes))
        state.update(changes)


def kickoff(p, r, code):
    owner = r.choice(("Alex", "Sal", "Jules", "Jo", "Ash", "Rae"))
    first, second = f"{code} Draft", f"{code} Final"
    p.add(
        f'Create folders "{first}" and "{second}" in that order. Stay in Files.',
        "Files",
        folders=[first, second],
    )
    p.add(
        f'Add tasks "Brief {owner}" and "Review {code}" in order. Mark the briefing done. Leave Tasks open.',
        "Tasks",
        tasks=[f"Brief {owner}", f"Review {code}"],
        done=[f"Brief {owner}"],
    )
    p.add(
        f'Save the names of the two newest folders as two separate notes in creation order. Then complete "Review {code}".',
        "Tasks",
        notes=[first, second],
        done=[f"Review {code}"],
    )
    p.add(
        f'Correction. Reopen only the review for {code}. Save a note "{owner} needs a revision" and leave Files open.',
        "Files",
        reopen=[f"Review {code}"],
        notes=[f"{owner} needs a revision"],
    )


def quotes(p, r, code):
    names = r.sample(["Atlas", "Arlo", "Vale", "Vista", "Nook", "Nova"], 3)
    low, high = r.sample(range(15, 48), 2)
    low, high = sorted((low, high))
    offers = [(names[0], low - 1, 6), (names[1], high, 2), (names[2], low, 3)]
    r.shuffle(offers)
    lines = [f"{name} {price} USD {days} days" for name, price, days in offers]
    p.add(
        "Save three quotes as separate notes in order. "
        + ", ".join(f'"{s}"' for s in lines)
        + ". Stay in Notes.",
        "Notes",
        notes=lines,
    )
    units = r.randint(4, 13)
    p.add(
        f"Of the last three offers, choose the cheapest delivering in at most 3 days. Create a folder with only its vendor name. Use Calculator to multiply its price by {units}. Leave Calculator open.",
        "Calculator",
        folders=[names[2]],
        result=str(low * units),
    )
    total = low * units
    cap = total + r.choice([-5, 0, 7])
    task = "Get approval" if total > cap else "Confirm quote"
    p.add(
        f'Save "Quote N" with the displayed integer instead of N. Add just one task. Use "Get approval" if that amount exceeds {cap}, otherwise "Confirm quote". Finish in Tasks.',
        "Tasks",
        notes=[f"Quote {total}"],
        tasks=[task],
    )
    p.add(
        f"The order loses one unit. Recalculate the revised total using the selected quote in Notes. Complete the most recently added task and return to Calculator.",
        "Calculator",
        result=str(total - low),
        done=[task],
    )


def routing(p, r, code):
    cities = r.sample(["Riga", "Lima", "Kyoto", "Lyon", "Oslo", "Pune"], 4)
    labels = [f"{c} / {s}" for c, s in zip(cities, ("hold", "rush", "rush", "hold"))]
    r.shuffle(labels)
    p.add(
        "Add four tasks in this order. "
        + ", ".join(f'"{v}"' for v in labels)
        + ". Leave them open in Tasks.",
        "Tasks",
        tasks=labels,
    )
    rush = [t for t in labels if t.endswith("rush")]
    cities = [t.split()[0] for t in rush]
    p.add(
        "Take just the rush entries in the newest four tasks. Create a folder per city, using only its name and keeping list order. Stay in Files.",
        "Files",
        folders=cities,
    )
    p.add(
        'Complete both rush tasks. Append a note with their city names in reverse list order separated by " + ". Leave Notes open.',
        "Notes",
        notes=[" + ".join(reversed(cities))],
        done=rush,
    )
    hold = next(t for t in labels if t.endswith("hold"))
    p.add(
        "Reopen the last rush task in list order and complete only the first hold task. Write its full hold label as a note. Return to Tasks.",
        "Tasks",
        done=[hold],
        reopen=[rush[-1]],
        notes=[hold],
    )


def booking(p, r, code):
    days = r.sample(["Mon", "Tue", "Wed", "Thu", "Fri"], 5)
    a, b = days[:3], days[2:]
    r.shuffle(a)
    r.shuffle(b)
    notes = ["Team " + " ".join(a), "Room " + " ".join(b)]
    p.add(
        f'Append two availability notes, "{notes[0]}" then "{notes[1]}". Open Tasks.',
        "Tasks",
        notes=notes,
    )
    day = days[2]
    p.add(
        'Find the one weekday shared by the two availability notes. Add a task "Meet DAY" and a folder "DAY agenda", replacing DAY with that three-letter code. Stay in Files.',
        "Files",
        folders=[f"{day} agenda"],
        tasks=[f"Meet {day}"],
    )
    minutes = r.choice((35, 45, 50, 65))
    p.add(
        f'Use Calculator for three sessions of {minutes} minutes and two breaks of 15 minutes. Save the total as "N minutes" with N replaced by the integer, then return to Calculator.',
        "Calculator",
        result=str(3 * minutes + 30),
        notes=[f"{3 * minutes + 30} minutes"],
    )
    p.add(
        f"Move the meeting to {days[0]}. Complete the old Meet task, add the replacement using the same naming pattern, and leave Notes open.",
        "Notes",
        done=[f"Meet {day}"],
        tasks=[f"Meet {days[0]}"],
    )


def reconcile(p, r, code):
    a, b, c = r.sample(range(21, 95), 3)
    notes = [f"Fee {a}", f"Refund {b}", f"Fee {c}"]
    r.shuffle(notes)
    p.add(
        "Enter each line as its own note in order. "
        + ", ".join(f'"{v}"' for v in notes)
        + '. Then create a folder "Ledger".',
        "Files",
        notes=notes,
        folders=["Ledger"],
    )
    net = a + c - b
    p.add(
        "In Calculator, total the newest three ledger entries. Fees add and refunds subtract. Append only the signed integer result as a note (no plus sign). Leave Notes open.",
        "Notes",
        result=str(net),
        notes=[str(net)],
    )
    limit = net + r.choice([-2, 0, 4])
    balance = limit - net
    flag = "Over budget" if balance < 0 else "Within budget"
    p.add(
        f'Use Calculator to subtract the last noted integer from {limit}. If the balance is negative, add a task "Over budget". Otherwise add "Within budget". Stay in Tasks.',
        "Tasks",
        result=str(balance),
        tasks=[flag],
    )
    p.add(
        f'The smaller fee was waived. Add that fee back to the displayed balance using Calculator. Save the new balance as "Balance N" with the integer replacing N. Complete the budget task.',
        "Tasks",
        result=str(balance + min(a, c)),
        notes=[f"Balance {balance + min(a, c)}"],
        done=[flag],
    )


def archive(p, r, code):
    a, b, c = r.sample(range(10, 100), 3)
    lines = [f"Keep K{a}", f"Skip K{c}", f"Keep K{b}", f"Keep K{a}"]
    r.shuffle(lines)
    p.add(
        "Save four separate notes, retaining repeats, in this order. "
        + ", ".join(f'"{v}"' for v in lines)
        + ".",
        "Notes",
        notes=lines,
    )
    ids = sorted([f"K{a}", f"K{b}"])
    p.add(
        "From the last four notes take only Keep IDs. Deduplicate, sort ascending, and create one folder per ID with the K prefix. Leave Files open.",
        "Files",
        folders=ids,
    )
    names = [f"Index {v}" for v in ids[::-1]]
    p.add(
        'Take the last two folders, newest first. For each create a task "Index ID" replacing ID with its full folder name. Complete the one with the lower numeric ID. Stay in Tasks.',
        "Tasks",
        tasks=names,
        done=[names[-1]],
    )
    p.add(
        'Append one note "Pending ID" replacing ID with the K code of the unfinished Index task. Then complete that task and return to Files.',
        "Files",
        notes=[f"Pending {ids[1]}"],
        done=[names[0]],
    )


def revisions(p, r, code):
    tag = r.choice(["Map", "Cover", "Banner", "Poster"])
    nums = r.sample([1, 2, 3, 10, 11, 12], 3)
    labels = [f"{tag} v{n}" for n in nums]
    latest = f"{tag} v{max(nums)}"
    p.add(
        "Create three version folders in order. "
        + ", ".join(f'"{v}"' for v in labels)
        + ". Leave Notes open.",
        "Notes",
        folders=labels,
    )
    p.add(
        "Add a task for each of the three latest folders with its exact name, in creation order. Mark only the highest numeric version complete. Stay in Tasks.",
        "Tasks",
        tasks=labels,
        done=[latest],
    )
    next_label = f"{tag} v{max(nums) + 1}"
    p.add(
        "Create the next version folder by incrementing the highest version number. Add a task with the new folder name, then return to Files.",
        "Files",
        folders=[next_label],
        tasks=[next_label],
    )
    p.add(
        'Reopen the completed version task, complete the newest version instead and save a note listing the old and new full labels separated by " -> ".',
        "Notes",
        reopen=[latest],
        done=[next_label],
        notes=[f"{latest} -> {next_label}"],
    )


def handoff(p, r, code):
    wallpaper = r.choice(["Twilight", "Dawn"])
    p.add(
        f'Add two tasks "Audit {code}" and "Audit {code} copy". Set the wallpaper to {wallpaper}, then open Tasks.',
        "Tasks",
        tasks=[f"Audit {code}", f"Audit {code} copy"],
        wallpaper=wallpaper,
    )
    p.add(
        "Complete only the audit task without the word copy. Save its exact task text as a note, then go back to the desktop.",
        "",
        done=[f"Audit {code}"],
        notes=[f"Audit {code}"],
    )
    p.add(
        "Read the most recent note. Reopen its matching task, complete the copy instead and create a folder named exactly after the note.",
        "Files",
        done=[f"Audit {code} copy"],
        reopen=[f"Audit {code}"],
        folders=[f"Audit {code}"],
    )
    p.add(
        'Restore the wallpaper named in the first note after "Original theme = ". Save a new note "Restored NAME" using that theme name. Leave Appearance open.',
        "Appearance",
        wallpaper="Sunset",
        notes=["Restored Sunset"],
    )


def tickets(p, r, code):
    a, b, c, d = r.sample(range(12, 90), 4)
    ids = [f"T{x}" for x in (a, b, c, d)]
    p.add(
        "Add four tasks in order. "
        + ", ".join(f'"{v}"' for v in ids)
        + ". Stay in Tasks.",
        "Tasks",
        tasks=ids,
    )
    p.add(
        "Complete the second and fourth of the last four tasks. Save the two remaining ticket IDs as a single note separated by a comma with no space, preserving list order.",
        "Notes",
        done=[ids[1], ids[3]],
        notes=[f"T{a},T{c}"],
    )
    p.add(
        "Turn each ID from the most recent note into a folder. Open Tasks afterward.",
        "Tasks",
        folders=[ids[0], ids[2]],
    )
    p.add(
        "Use Calculator to sum the numeric parts of the two folder names you just created. Add a note with the integer alone, then close the window.",
        "",
        result=str(a + c),
        notes=[str(a + c)],
    )


def stock(p, r, code):
    n = r.randrange(8, 18)
    count = r.randrange(2, 6)
    p.add(
        f'Append notes "Kits {n}" and "Seats per kit {count}" in order, then add a task "Check capacity".',
        "Tasks",
        notes=[f"Kits {n}", f"Seats per kit {count}"],
        tasks=["Check capacity"],
    )
    p.add(
        "Calculate total seats by multiplying the values in the last two notes. Complete the capacity check and leave Calculator open.",
        "Calculator",
        done=["Check capacity"],
        result=str(n * count),
    )
    demand = n * count + 3
    p.add(
        f'Use Calculator to subtract the displayed total from the demand of {demand}. Save a note "Short N" with the integer gap, then add a task "Rent chairs".',
        "Tasks",
        result="3",
        notes=["Short 3"],
        tasks=["Rent chairs"],
    )
    p.add(
        'Double the current calculator result. Add a note "Reserve N" with that integer and reopen the capacity check. Leave Calculator open.',
        "Calculator",
        result="6",
        notes=["Reserve 6"],
        reopen=["Check capacity"],
    )


def late_change(p, r, code):
    n = r.randrange(4, 12)
    p.add(
        f'Add a folder "{code} Backup" and a task "Verify backup". Complete the task and stay in Tasks.',
        "Tasks",
        folders=[f"{code} Backup"],
        tasks=["Verify backup"],
        done=["Verify backup"],
    )
    p.add(
        'Reopen "Verify backup". Copy the name of the oldest existing folder to a note. Return to Files.',
        "Files",
        reopen=["Verify backup"],
        notes=[p.initial["folders"][0]],
    )
    p.add(
        f"Use Calculator to calculate the cost of {n} extra passes at 17 each, less a single discount of 9. Save the integer in a new note.",
        "Notes",
        result=str(n * 17 - 9),
        notes=[str(n * 17 - 9)],
    )
    p.add(
        'Create a folder named "Passes N" replacing N with the newest note. Complete "Verify backup" and close the window.',
        "",
        folders=[f"Passes {n * 17 - 9}"],
        done=["Verify backup"],
    )


def final_review(p, r, code):
    task = "Audit " + code + " copy"
    p.add(
        f'Reopen "{task}". Save the full name of the first folder that ends in Draft as a new note, then open Files.',
        "Files",
        reopen=[task],
        notes=[f"{code} Draft"],
    )
    p.add(
        "Complete the reopened audit copy task, then create a folder named after the very first task, keeping spaces and capitalization.",
        "Files",
        done=[task],
        folders=[p.initial["tasks"][0]["text"]],
    )
    p.add(
        "Use Calculator to count the folders and multiply their count by 12. Write only the integer result as a note.",
        "Notes",
        result=str(len(p.state["folders"]) * 12),
        notes=[str(len(p.state["folders"]) * 12)],
    )
    p.add(
        f'Add tasks "Archive {code}" and "Close {code}" in order. Mark the archive task done. Append a note "{code} ready", then return to the desktop.',
        "",
        tasks=[f"Archive {code}", f"Close {code}"],
        done=[f"Archive {code}"],
        notes=[f"{code} ready"],
    )


BLOCKS = (
    ("Project setup", kickoff),
    ("Vendor selection", quotes),
    ("Priority routing", routing),
    ("Scheduling", booking),
    ("Expense audit", reconcile),
    ("Record cleanup", archive),
    ("Version review", revisions),
    ("Shift handoff", handoff),
)
EXTRAS = (
    ("Ticket backlog", tickets),
    ("Capacity", stock),
    ("Late changes", late_change),
    ("Final review", final_review),
)


def project(index, seed=0):
    if (
        type(index) is not int
        or not 0 <= index < COUNT
        or type(seed) is not int
        or not 0 <= seed < 2**32
    ):
        raise ValueError("Invalid project or seed.")
    r = Random(f"open-dive/p1/{seed}/{index}")
    marathon = index >= COUNT - 2
    if marathon:
        stages = list(BLOCKS)
        r.shuffle(stages)
        if index == COUNT - 1:
            stages.extend(EXTRAS)
    else:
        size, lead = divmod(index, len(BLOCKS))
        stages = [
            BLOCKS[lead],
            *r.sample([b for b in BLOCKS if b != BLOCKS[lead]], size),
        ]
    count = 4 * len(stages)
    code = f"{NAMES[index % 8]} {r.randrange(10, 100)}"
    initial = dict(
        sandbox.empty(),
        folders=["Earlier work", code + " Archive"],
        notes=["Original theme = Sunset", "Closed case / 2024"],
        tasks=[
            {"text": "Read handout", "done": True},
            {"text": "Review " + code + " archive", "done": False},
        ],
    )
    p = Project(index, f"{code} · {count} requests", initial, marathon)
    for label, build in stages:
        p.sections.append(label)
        build(p, r, code)
    return p
