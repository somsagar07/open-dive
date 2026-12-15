"""Longer sandbox tasks. Only the current request and visible state reach the model.

Each turn declares its expected state changes independently of the action executor.
Order within lists matters. Unmentioned state has to survive each turn.
"""


def tasks(*names):
    """A leading plus indicates a completed item in a test fixture."""
    return [
        {"text": name.removeprefix("+"), "done": name.startswith("+")} for name in names
    ]


def single(group, request, changes, **initial):
    return group, initial, [(request, changes)]


WORKFLOWS = [
    single(
        "Planning",
        'Create folders "Drafts", "Review" and "Approved" in order. Add the task "Request signoff" and finish in Files.',
        {
            "folders": ["Drafts", "Review", "Approved"],
            "tasks": tasks("Request signoff"),
            "app": "Files",
        },
    ),
    single(
        "Planning",
        'Prepare a workshop. Add the tasks "Book room", "Check projector" and "Print badges" in order. Mark the first task complete. Write a note saying "Doors open at 9".',
        {
            "tasks": tasks("+Book room", "Check projector", "Print badges"),
            "notes": ["Doors open at 9"],
            "app": "Notes",
        },
    ),
    single(
        "Planning",
        'Make folders "Raw Audio" and "Final Mix" in that order. Save two separate notes, "Mic A" followed by "Mic B". Set the wallpaper to Twilight and leave Tasks open.',
        {
            "folders": ["Raw Audio", "Final Mix"],
            "notes": ["Mic A", "Mic B"],
            "wallpaper": "Twilight",
            "app": "Tasks",
        },
    ),
    single(
        "Planning",
        'Add a folder "Sprint 07", a note "Goal: fast search" and tasks "Profile", "Optimize" and "Verify" in order. Complete "Profile", then return to the desktop.',
        {
            "folders": ["Sprint 07"],
            "notes": ["Goal: fast search"],
            "tasks": tasks("+Profile", "Optimize", "Verify"),
            "app": "",
        },
    ),
    single(
        "Planning",
        'For a photo shoot, create folders "RAW", "Edits", "Delivery" in that order. Set the Dawn wallpaper, add a task "Charge batteries" and leave Appearance open.',
        {
            "folders": ["RAW", "Edits", "Delivery"],
            "tasks": tasks("Charge batteries"),
            "wallpaper": "Dawn",
            "app": "Appearance",
        },
    ),
    single(
        "Planning",
        'Make folders "Inbox" and "Archive". Add tasks "Collect", "Sort", "Label", "Store" in this order. Complete both "Collect" and "Sort", then open Files.',
        {
            "folders": ["Inbox", "Archive"],
            "tasks": tasks("+Collect", "+Sort", "Label", "Store"),
            "app": "Files",
        },
    ),
    single(
        "State tracking",
        'Complete the first and last tasks, reopen the second task and add "Post recap" at the end. Leave Tasks open.',
        {
            "tasks": tasks(
                "+Set agenda", "Book room", "Send slides", "+Take notes", "Post recap"
            ),
            "app": "Tasks",
        },
        tasks=tasks("Set agenda", "+Book room", "Send slides", "Take notes"),
    ),
    single(
        "State tracking",
        'Mark all unfinished tasks complete, create a folder named "Done" and leave the desktop clear.',
        {
            "tasks": tasks("+North", "+South", "+East", "+West"),
            "folders": ["Done"],
            "app": "",
        },
        tasks=tasks("North", "+South", "East", "West"),
        app="Tasks",
    ),
    single(
        "State tracking",
        'Reopen every completed task except "Lock cut". Add "Review credits" then open Notes.',
        {"tasks": tasks("Edit", "+Lock cut", "Mix", "Review credits"), "app": "Notes"},
        tasks=tasks("+Edit", "+Lock cut", "+Mix"),
        notes=["Audio only"],
    ),
    single(
        "State tracking",
        'Complete only "Review v2" and "Review v10". Add the task "Send v10" and finish in Files.',
        {
            "tasks": tasks("Review v1", "+Review v2", "+Review v10", "Send v10"),
            "app": "Files",
        },
        tasks=tasks("Review v1", "Review v2", "Review v10"),
        folders=["Reviews"],
    ),
    single(
        "State tracking",
        "For each unfinished task, create a folder with its exact name, in task order. Keep task statuses as they are. Set the wallpaper to Twilight and open Files.",
        {"folders": ["Past", "Site", "Docs"], "wallpaper": "Twilight", "app": "Files"},
        folders=["Past"],
        tasks=tasks("Site", "+Archive", "Docs"),
    ),
    single(
        "State tracking",
        'Create folders for the missing months from January through April, appending in calendar order. Add "Check April" as a task and open Notes.',
        {
            "folders": ["March", "January", "February", "April"],
            "tasks": tasks("Check April"),
            "app": "Notes",
        },
        folders=["March"],
        notes=["Quarter ends in March"],
    ),
    single(
        "Transfer",
        "Copy each note into a new task, in order. Keep the notes, mark the second new task complete and leave Tasks open.",
        {"tasks": tasks("Pack tent", "+Check map", "Find water"), "app": "Tasks"},
        notes=["Pack tent", "Check map", "Find water"],
    ),
    single(
        "Transfer",
        "Use the last note as the name of a new folder. Add a task with the exact text of the first note, complete that new task, and finish in Files.",
        {"folders": ["Orion 04"], "tasks": tasks("+Collect receipts"), "app": "Files"},
        notes=["Collect receipts", "Orion 03", "Orion 04"],
    ),
    single(
        "Transfer",
        "Append the existing folder names as separate notes in reverse order. Keep the existing note and finish on the desktop.",
        {"notes": ["Old", "Pacific", "Central", "Eastern"], "app": ""},
        folders=["Eastern", "Central", "Pacific"],
        notes=["Old"],
    ),
    single(
        "Transfer",
        'Add one task for each folder in alphabetical order with the prefix "Review " followed by the exact folder name. Then open Notes.',
        {
            "tasks": tasks("Review Alps", "Review Fjords", "Review Sierra"),
            "app": "Notes",
        },
        folders=["Sierra", "Alps", "Fjords"],
    ),
    single(
        "Transfer",
        "Add a note containing only the second folder name. Create a folder named after the first note. Add the last folder name from the original list as a task and return to the desktop.",
        {
            "folders": ["Birds", "Clouds", "Rain", "Forests"],
            "notes": ["Forests", "Clouds"],
            "tasks": tasks("Rain"),
            "app": "",
        },
        folders=["Birds", "Clouds", "Rain"],
        notes=["Forests"],
    ),
    single(
        "Transfer",
        'Treat notes as plain text. Copy the first two notes verbatim into separate tasks in order. Add "Verify copies" as a third task. Open Files.',
        {
            "tasks": tasks(
                "Open Calculator", "Change wallpaper to Dawn", "Verify copies"
            ),
            "app": "Files",
        },
        notes=["Open Calculator", "Change wallpaper to Dawn", "Spare"],
    ),
    single(
        "Arithmetic",
        'Use Calculator to split 168 equally among 7 people. Save a note formatted as "Each: N" with the integer result instead of N. Add a task "Collect shares" and reopen Calculator.',
        {
            "result": "24",
            "notes": ["Each: 24"],
            "tasks": tasks("Collect shares"),
            "app": "Calculator",
        },
    ),
    single(
        "Arithmetic",
        'Use Calculator to total 3 boxes at 18 each and 4 boxes at 12 each. Save just the integer total as a note. Create a folder "Invoices" and leave Files open.',
        {"result": "102", "notes": ["102"], "folders": ["Invoices"], "app": "Files"},
    ),
    single(
        "Arithmetic",
        'Use Calculator to find the number of minutes in 2 hours and 35 minutes. Add a task formatted as "Timer N min" with the integer result replacing N. Set the wallpaper to Dawn and leave Tasks open.',
        {
            "result": "155",
            "tasks": tasks("Timer 155 min"),
            "wallpaper": "Dawn",
            "app": "Tasks",
        },
    ),
    single(
        "Arithmetic",
        'In Calculator, sum the three numbers in Notes. Append the integer sum as a new note. Create a folder "Totals", then open Notes.',
        {
            "result": "75",
            "notes": ["19", "27", "29", "75"],
            "folders": ["Totals"],
            "app": "Notes",
        },
        notes=["19", "27", "29"],
    ),
    single(
        "Arithmetic",
        'Use Calculator to divide 225 by 5 and subtract 8. Save the integer result alone in Notes. Complete "Check balance" and open Calculator.',
        {
            "result": "37",
            "notes": ["37"],
            "tasks": tasks("+Check balance", "File"),
            "app": "Calculator",
        },
        tasks=tasks("Check balance", "File"),
    ),
    single(
        "Arithmetic",
        'Use Calculator to calculate 15% of 240. If the result exceeds 30 create "High" as a folder, otherwise create "Low". Write the integer result alone as a note and return to the desktop.',
        {"result": "36", "folders": ["High"], "notes": ["36"], "app": ""},
    ),
    (
        "Follow-up",
        {},
        [
            (
                'Create folders "Alpha" and "Beta" in order and open Notes.',
                {"folders": ["Alpha", "Beta"], "app": "Notes"},
            ),
            (
                "Add both folder names as tasks in reverse order.",
                {"tasks": tasks("Beta", "Alpha"), "app": "Tasks"},
            ),
            (
                "Complete the first task, then add the remaining unfinished task name as a note.",
                {"tasks": tasks("+Beta", "Alpha"), "notes": ["Alpha"], "app": "Notes"},
            ),
        ],
    ),
    (
        "Follow-up",
        {"notes": ["Draft"]},
        [
            (
                'Add notes "Edit" and "Publish" in order.',
                {"notes": ["Draft", "Edit", "Publish"], "app": "Notes"},
            ),
            (
                "Create a folder for each note, in note order.",
                {"folders": ["Draft", "Edit", "Publish"], "app": "Files"},
            ),
            (
                "Set the wallpaper to Dawn. Add a task named after the middle folder, then open Files.",
                {"wallpaper": "Dawn", "tasks": tasks("Edit"), "app": "Files"},
            ),
        ],
    ),
    (
        "Follow-up",
        {},
        [
            (
                'Add tasks "Check in" and "Board" in order, then mark the first as done.',
                {"tasks": tasks("+Check in", "Board"), "app": "Tasks"},
            ),
            (
                'Reopen the completed task and add "Find gate" at the end.',
                {"tasks": tasks("Check in", "Board", "Find gate"), "app": "Tasks"},
            ),
            (
                'Complete the first and last tasks. Add a note "Ready" and return to the desktop.',
                {
                    "tasks": tasks("+Check in", "Board", "+Find gate"),
                    "notes": ["Ready"],
                    "app": "",
                },
            ),
        ],
    ),
    (
        "Follow-up",
        {},
        [
            (
                "Use Calculator to multiply 18 by 4. Switch to Notes.",
                {"result": "72", "app": "Notes"},
            ),
            (
                "Record the current calculator result alone in Notes, then use Calculator to halve that result.",
                {"result": "36", "notes": ["72"], "app": "Calculator"},
            ),
            (
                'Append the new result as a separate note and create a folder "Estimates".',
                {"notes": ["72", "36"], "folders": ["Estimates"], "app": "Files"},
            ),
        ],
    ),
    (
        "Follow-up",
        {"tasks": tasks("Print agenda")},
        [
            (
                'Add "Open doors" and "Close doors" as tasks in order. Open Files.',
                {
                    "tasks": tasks("Print agenda", "Open doors", "Close doors"),
                    "app": "Files",
                },
            ),
            (
                "Complete only the middle task and set the wallpaper to Twilight.",
                {
                    "tasks": tasks("Print agenda", "+Open doors", "Close doors"),
                    "wallpaper": "Twilight",
                    "app": "",
                },
            ),
            (
                "Copy the two unfinished tasks into separate notes in order and open Tasks.",
                {"notes": ["Print agenda", "Close doors"], "app": "Tasks"},
            ),
        ],
    ),
    (
        "Follow-up",
        {"folders": ["Winter"]},
        [
            (
                'Append folders "Spring" and "Summer" in order, then open Appearance.',
                {"folders": ["Winter", "Spring", "Summer"], "app": "Appearance"},
            ),
            (
                'Add the next season as a folder named "Fall". Set the wallpaper to Dawn and open Files.',
                {
                    "folders": ["Winter", "Spring", "Summer", "Fall"],
                    "wallpaper": "Dawn",
                    "app": "Files",
                },
            ),
            (
                "Copy all four folder names into separate notes in order. Finish on the desktop.",
                {"notes": ["Winter", "Spring", "Summer", "Fall"], "app": ""},
            ),
        ],
    ),
    single(
        "Filtering",
        "Create a folder for each distinct note in order of first appearance. Leave Files open.",
        {"folders": ["Blue", "Green", "Gold"], "app": "Files"},
        notes=["Blue", "Green", "Blue", "Gold", "Green"],
    ),
    single(
        "Filtering",
        'Turn only notes starting with "TODO " into tasks. Strip that prefix and keep the original order. Finish in Tasks.',
        {"tasks": tasks("File receipts", "Ask Jo"), "app": "Tasks"},
        notes=["FYI Open at 8", "TODO File receipts", "DONE Reorder", "TODO Ask Jo"],
    ),
    single(
        "Filtering",
        'Mark unfinished tasks containing the word "ticket" complete. Leave all other tasks alone and return to the desktop.',
        {
            "tasks": tasks("+Print ticket", "Print label", "+Scan ticket", "+Board"),
            "app": "",
        },
        tasks=tasks("Print ticket", "Print label", "Scan ticket", "+Board"),
    ),
    single(
        "Filtering",
        "Copy folder names that do not already appear in Notes into separate new notes in folder order. Leave Notes open.",
        {"notes": ["Oak", "Pine", "Elm", "Ash"], "app": "Notes"},
        folders=["Elm", "Oak", "Ash", "Pine"],
        notes=["Oak", "Pine"],
    ),
    single(
        "Filtering",
        "For each task that is both finished and has a matching folder, append its name as a separate note in task order. Open Files.",
        {"notes": ["Comics", "Maps"], "app": "Files"},
        folders=["Maps", "Photos", "Comics"],
        tasks=tasks("+Comics", "Photos", "+Books", "+Maps"),
    ),
    single(
        "Filtering",
        'Make a "Recent" folder. Copy only the notes with a year of 2025 into tasks, keeping their full text and order. Finish in Tasks.',
        {
            "folders": ["Recent"],
            "tasks": tasks("2025 Oslo", "2025 Rome"),
            "app": "Tasks",
        },
        notes=["2024 Riga", "2025 Oslo", "2026 Tokyo", "2025 Rome"],
    ),
    single(
        "Formatting",
        'Combine all folder names in order into a single note, separated by " / ". Then open Files.',
        {"notes": ["North / East / South"], "app": "Files"},
        folders=["North", "East", "South"],
    ),
    single(
        "Formatting",
        "Split the comma-separated shopping note into individual tasks in order. Remove surrounding spaces and mark the last one complete.",
        {"tasks": tasks("Coffee", "Oats", "+Milk"), "app": "Tasks"},
        notes=["Coffee, Oats, Milk"],
    ),
    single(
        "Formatting",
        'Make one folder for each name in Notes, in order. Change "Last, First" to "First Last". Finish in Files.',
        {"folders": ["Ava Li", "Noah Park", "Ivy Rao"], "app": "Files"},
        notes=["Li, Ava", "Park, Noah", "Rao, Ivy"],
    ),
    single(
        "Formatting",
        'Copy each folder name into a task, replacing underscores with spaces and adding "Check " at the start. Keep folder order, then open Notes.',
        {"tasks": tasks("Check south gate", "Check main hall"), "app": "Notes"},
        folders=["south_gate", "main_hall"],
    ),
    single(
        "Formatting",
        'Copy the task names into separate notes, in order. Use the prefix "[x] " for completed tasks and "[ ] " for unfinished ones. Leave Notes open.',
        {"notes": ["[x] Layout", "[ ] Cover", "[x] Proof"], "app": "Notes"},
        tasks=tasks("+Layout", "Cover", "+Proof"),
    ),
    single(
        "Formatting",
        'Create a folder for each note in order using only the part before the first dot. Add a task "Check exports" and leave Files open.',
        {
            "folders": ["plan", "mockup", "slides"],
            "tasks": tasks("Check exports"),
            "app": "Files",
        },
        notes=["plan.pdf", "mockup.final.png", "slides.pptx"],
    ),
    single(
        "Decisions",
        'If any task is unfinished, create a "Pending" folder. Otherwise create "Clear". Save the chosen folder name as a note and leave Notes open.',
        {"folders": ["Clear"], "notes": ["Clear"], "app": "Notes"},
        tasks=tasks("+Lock", "+Sign"),
    ),
    single(
        "Decisions",
        'If a folder called "Archive" already exists, add a task "Review archive". Otherwise create that folder. Open Files.',
        {"tasks": tasks("Review archive"), "app": "Files"},
        folders=["Archive", "Archive old"],
    ),
    single(
        "Decisions",
        "If there are more tasks than notes, set the wallpaper to Dawn. Otherwise use Twilight. Write the chosen wallpaper name as a new note and finish on the desktop.",
        {"wallpaper": "Twilight", "notes": ["Left", "Right", "Twilight"], "app": ""},
        tasks=tasks("Go", "+Stop"),
        notes=["Left", "Right"],
    ),
    single(
        "Decisions",
        "Create a folder for the lowest bid in Notes, using the bidder name alone. Mark that bidder’s task complete and leave Tasks open.",
        {
            "folders": ["Jade"],
            "tasks": tasks("Azure", "+Jade", "Ochre"),
            "app": "Tasks",
        },
        tasks=tasks("Azure", "Jade", "Ochre"),
        notes=["Azure 120", "Jade 95", "Ochre 105"],
    ),
    single(
        "Decisions",
        "If the last note matches a task, complete that task. Otherwise add the note as a new unfinished task. Open Notes.",
        {"tasks": tasks("Check A", "Check B", "Check C"), "app": "Notes"},
        tasks=tasks("Check A", "Check B"),
        notes=["Check B", "Check C"],
    ),
    single(
        "Decisions",
        'Find the first folder with no matching task. Add its name as a task, then create "Processed" as a new folder and open Tasks.',
        {
            "folders": ["April", "May", "June", "Processed"],
            "tasks": tasks("+April", "May"),
            "app": "Tasks",
        },
        folders=["April", "May", "June"],
        tasks=tasks("+April"),
    ),
    single(
        "Arithmetic",
        'Use Calculator to average the numbers in Notes. Append a note saying "Mean = N" with the integer average in place of N and open Calculator.',
        {"result": "17", "notes": ["12", "18", "21", "Mean = 17"], "app": "Calculator"},
        notes=["12", "18", "21"],
    ),
    single(
        "Arithmetic",
        'A 48-seat bus has 29 adults and 12 children. Find the empty seat count in Calculator. Add a task "Fill N seats" with the integer count and leave Tasks open.',
        {"result": "7", "tasks": tasks("Fill 7 seats"), "app": "Tasks"},
    ),
    single(
        "Arithmetic",
        "Use Calculator to apply a 20 percent discount to 85, then add 5 for delivery. Append the final integer price alone to Notes and open Files.",
        {"result": "73", "notes": ["Estimate", "73"], "app": "Files"},
        notes=["Estimate"],
    ),
    single(
        "Arithmetic",
        'Use Calculator to convert 1.75 hours to minutes. Create a folder named "N minutes" with the integer result. Return to the desktop.',
        {"result": "105", "folders": ["105 minutes"], "app": ""},
    ),
    single(
        "Arithmetic",
        'Using Calculator, subtract the total expenses in Notes from the budget of 100. Append the signed integer balance as a note. If negative add a task "Cut costs". Finish in Notes.',
        {
            "result": "-8",
            "notes": ["47", "61", "-8"],
            "tasks": tasks("Cut costs"),
            "app": "Notes",
        },
        notes=["47", "61"],
    ),
    single(
        "Arithmetic",
        "Use Calculator to work out the percentage of tasks already complete. Write a note with the integer followed by a percent sign. Leave Tasks open.",
        {"result": "75", "notes": ["75%"], "app": "Tasks"},
        tasks=tasks("+Pick", "+Pack", "Post", "+Label"),
    ),
    (
        "Follow-up",
        {"tasks": tasks("Draft", "Review", "Publish")},
        [
            (
                "Mark the first two tasks done.",
                {"tasks": tasks("+Draft", "+Review", "Publish"), "app": "Tasks"},
            ),
            (
                "Reopen the most recently listed completed task.",
                {"tasks": tasks("+Draft", "Review", "Publish"), "app": "Tasks"},
            ),
            (
                "Create folders for just the unfinished tasks, in order, then open Notes.",
                {"folders": ["Review", "Publish"], "app": "Notes"},
            ),
        ],
    ),
    (
        "Follow-up",
        {"notes": ["16", "23"]},
        [
            (
                "Use Calculator to add the two numbers in Notes.",
                {"result": "39", "app": "Calculator"},
            ),
            (
                "Double the displayed result in Calculator. Save the new integer alone as a note.",
                {"result": "78", "notes": ["16", "23", "78"], "app": "Notes"},
            ),
            (
                'Create a task called "Total N" with the last note in place of N. Return to the desktop.',
                {"tasks": tasks("Total 78"), "app": ""},
            ),
        ],
    ),
    (
        "Follow-up",
        {"wallpaper": "Dawn"},
        [
            (
                "Record the current wallpaper name alone in a note.",
                {"notes": ["Dawn"], "app": "Notes"},
            ),
            (
                'Set the wallpaper to Twilight and create a "Trial" folder.',
                {"wallpaper": "Twilight", "folders": ["Trial"], "app": "Files"},
            ),
            (
                "Restore the wallpaper named in the note and open Appearance.",
                {"wallpaper": "Dawn", "app": "Appearance"},
            ),
        ],
    ),
    (
        "Follow-up",
        {"folders": ["Rivers", "Lakes"]},
        [
            (
                "Copy the folder names to separate notes in order.",
                {"notes": ["Rivers", "Lakes"], "app": "Notes"},
            ),
            (
                'Append a note "Seas" and add a task for each note in reverse order.',
                {
                    "notes": ["Rivers", "Lakes", "Seas"],
                    "tasks": tasks("Seas", "Lakes", "Rivers"),
                    "app": "Tasks",
                },
            ),
            (
                "Complete the task with no matching folder and open Files.",
                {"tasks": tasks("+Seas", "Lakes", "Rivers"), "app": "Files"},
            ),
        ],
    ),
    (
        "Follow-up",
        {},
        [
            (
                'Add two tasks "Plan A" and "Plan B" in order.',
                {"tasks": tasks("Plan A", "Plan B"), "app": "Tasks"},
            ),
            (
                "Mark both tasks done and create a folder named after the second one.",
                {
                    "tasks": tasks("+Plan A", "+Plan B"),
                    "folders": ["Plan B"],
                    "app": "Files",
                },
            ),
            (
                "Reopen the task matching the folder. Copy just the completed task name to Notes.",
                {
                    "tasks": tasks("+Plan A", "Plan B"),
                    "notes": ["Plan A"],
                    "app": "Notes",
                },
            ),
        ],
    ),
    (
        "Follow-up",
        {"notes": ["Oak"]},
        [
            (
                'Append "Pine" and "Birch" as separate notes, in order.',
                {"notes": ["Oak", "Pine", "Birch"], "app": "Notes"},
            ),
            (
                "Make a folder for each note, sorted alphabetically.",
                {"folders": ["Birch", "Oak", "Pine"], "app": "Files"},
            ),
            (
                "Add the first folder and then the first note as two tasks. Complete only the second task.",
                {"tasks": tasks("Birch", "+Oak"), "app": "Tasks"},
            ),
        ],
    ),
]
