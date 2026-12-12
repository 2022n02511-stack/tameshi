from rich import box
from rich.align import Align
from rich.console import Console, Group
from rich.panel import Panel
from rich.table import Table
from rich.text import Text

TAMESHI_BLUE = "#4C8DFF"
BLUE_DEEP = "#1F4FBF"
SHADOW = "#1F3F8F"
STEEL = "#E6EDF7"
MUTED = "#7F8AA3"

ROW_COLORS = ["#C4D8FF", "#97BAFF", "#6FA2FF", "#4C8DFF", "#2F66DB"]

console = Console()

WORDS = ["TAMESHI", "AGENTS"]
PIXEL = 2

FONT = {
    "T": ["11111", "00100", "00100", "00100", "00100"],
    "A": ["01110", "10001", "11111", "10001", "10001"],
    "M": ["10001", "11011", "10101", "10001", "10001"],
    "E": ["11111", "10000", "11110", "10000", "11111"],
    "S": ["01111", "10000", "01110", "00001", "11110"],
    "H": ["10001", "10001", "11111", "10001", "10001"],
    "I": ["111", "010", "010", "010", "111"],
    "G": ["01111", "10000", "10111", "10001", "01110"],
    "N": ["10001", "11001", "10101", "10011", "10001"],
}

COMMANDS = [
    "tameshi-agents init",
    "tameshi-agents run --config agents.json",
    "tameshi-agents same-task",
    "tameshi-agents different-tasks",
    "tameshi-agents reports list",
]

LEFT_PAD = (1, 1)
RIGHT_W = 54
INFO_H = 8


def build_grid():
    word_grids = []

    for word in WORDS:
        rows = [[] for _ in range(5)]

        for index, letter in enumerate(word):
            for row in range(5):
                rows[row].extend(
                    char == "1" for char in FONT[letter][row]
                )
                if index < len(word) - 1:
                    rows[row].append(False)

        word_grids.append(rows)

    width = max(len(rows[0]) for rows in word_grids)
    grid = []

    for rows in word_grids:
        offset = (width - len(rows[0])) // 2

        for row in rows:
            grid.append([False] * offset + row + [False] * (width - offset - len(row)))

        grid.extend([[False] * width for _ in range(2)])

    return grid[:-1]


def build_logo():
    grid = build_grid()
    height = len(grid)
    width = len(grid[0])

    def filled(row, col):
        return 0 <= row < height and 0 <= col < width and grid[row][col]

    lines = []

    for row in range(height + 1):
        line = Text()

        for col in range(width + 1):
            if filled(row, col):
                line.append(
                    "█" * PIXEL,
                    style=f"bold {ROW_COLORS[row % 5]}",
                )
            elif filled(row - 1, col - 1):
                line.append("▒" * PIXEL, style=SHADOW)
            else:
                line.append(" " * PIXEL)

        lines.append(line)

    return Group(*lines)


def box_panel(content, *, title=None, width=None, height=None, padding=(0, 2)):
    return Panel(
        content,
        title=Text(title, style=f"bold {TAMESHI_BLUE}") if title else None,
        title_align="left",
        border_style=TAMESHI_BLUE,
        box=box.ROUNDED,
        padding=padding,
        width=width,
        height=height,
    )


def build_info(version):
    title = Text()
    title.append("Tameshi Agents", style=f"bold {TAMESHI_BLUE}")
    title.append(f"  v{version}", style=MUTED)

    return Group(
        title,
        Text("Multi-agent orchestration framework", style=MUTED),
        Text(""),
        Text("manifest-driven configuration", style=STEEL),
        Text("parallel agent execution", style=STEEL),
        Text("analysis and orchestration reports", style=STEEL),
    )


def build_commands():
    lines = []

    for command in COMMANDS:
        line = Text()
        line.append("■ ", style=BLUE_DEEP)
        line.append(command, style=f"bold {TAMESHI_BLUE}")
        lines.append(line)

    return Group(*lines)


def display_agents_startup(version="0.1.0"):
    grid = build_grid()
    logo_w = (len(grid[0]) + 1) * PIXEL
    logo_h = len(grid) + 1  # letter rows plus the shadow row

    left_w = logo_w + 2 * LEFT_PAD[1] + 2

    # Height the left box needs so the whole logo fits (padding + border).
    needed_h = logo_h + 2 * LEFT_PAD[0] + 2

    info_h = INFO_H
    commands_h = len(COMMANDS) + 2
    right_h = info_h + commands_h

    # Both columns end up the same height; extra rows go to the right boxes.
    left_h = max(needed_h, right_h)
    extra = left_h - right_h
    info_h += extra // 2 + extra % 2
    commands_h += extra // 2

    outer_chrome = 4
    side_by_side_w = left_w + 1 + RIGHT_W + outer_chrome
    stacked_w = left_w + outer_chrome

    info = build_info(version)
    commands = build_commands()

    if console.width >= stacked_w:
        left_box = box_panel(
            build_logo(),
            width=left_w,
            height=left_h,
            padding=LEFT_PAD,
        )

        if console.width >= side_by_side_w:
            right = Group(
                box_panel(
                    Align(info, vertical="middle"),
                    width=RIGHT_W,
                    height=info_h,
                ),
                box_panel(
                    Align(commands, vertical="middle"),
                    title="COMMANDS",
                    width=RIGHT_W,
                    height=commands_h,
                ),
            )

            body = Table.grid(padding=(0, 1))
            body.add_column(no_wrap=True)
            body.add_column(no_wrap=True)
            body.add_row(left_box, right)
        else:
            left_box.height = None
            body = Group(
                left_box,
                box_panel(info, width=left_w),
                box_panel(
                    commands,
                    title="COMMANDS",
                    width=left_w,
                ),
            )
    else:
        width = max(40, min(console.width - outer_chrome, 65))
        wordmark = Text(
            "T A M E S H I   A G E N T S",
            style=f"bold {TAMESHI_BLUE}",
        )
        body = Group(
            box_panel(Group(wordmark, Text(""), info), width=width),
            box_panel(commands, title="COMMANDS", width=width),
        )

    console.print()
    console.print(
        Panel(
            body,
            border_style=TAMESHI_BLUE,
            box=box.ROUNDED,
            padding=(0, 1),
            expand=False,
        )
    )
    console.print(
        Text("> Ready to orchestrate.", style=f"bold {TAMESHI_BLUE}")
    )
    console.print()