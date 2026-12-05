from rich import box
from rich.console import Console, Group
from rich.panel import Panel
from rich.table import Table
from rich.text import Text

from skilltest.paths import get_resource_path


TAMESHI_BLUE = "#4C8DFF"
BLUE_DEEP = "#1F4FBF"
SHADOW = "#1F3F8F"
STEEL = "#E6EDF7"
GOLD = "#E5B567"
MUTED = "#7F8AA3"

# Top-to-bottom gradient for the 5 letter rows (light to deep blue).
ROW_COLORS = ["#C4D8FF", "#97BAFF", "#6FA2FF", "#4C8DFF", "#2F66DB"]

console = Console()

WORD = "TAMESHI"
PIXEL = 2  # same logo size as before

# 5-row pixel font. 1 = filled.
FONT = {
    "T": ["11111", "00100", "00100", "00100", "00100"],
    "A": ["01110", "10001", "11111", "10001", "10001"],
    "M": ["10001", "11011", "10101", "10001", "10001"],
    "E": ["11111", "10000", "11110", "10000", "11111"],
    "S": ["01111", "10000", "01110", "00001", "11110"],
    "H": ["10001", "10001", "11111", "10001", "10001"],
    "I": ["111", "010", "010", "010", "111"],
}

COMMANDS = [
    "tameshi --provider groq --model MODEL",
    "tameshi --archive",
    "tameshi --help",
]

LEFT_PAD = (1, 1)
RIGHT_W = 46          # width of the info and commands boxes
INFO_H = 7            # 5 content lines + 2 border
COMMANDS_H = 5        # 3 content lines + 2 border


def count_bundled_tasks() -> int:
    tasks_dir = get_resource_path("tasks")

    if not tasks_dir.is_dir():
        return 0

    return sum(
        1
        for task_dir in tasks_dir.iterdir()
        if task_dir.is_dir() and (task_dir / "task.json").is_file()
    )


# ------------------------------------------------------------
# Logo and katana
# ------------------------------------------------------------

def build_grid() -> list[list[bool]]:
    """Join the letters into one bitmap, with one empty pixel between them."""
    grid = [[] for _ in range(5)]

    for index, letter in enumerate(WORD):
        glyph = FONT[letter]
        for row in range(5):
            grid[row].extend(char == "1" for char in glyph[row])
            if index < len(WORD) - 1:
                grid[row].append(False)

    return grid


def logo_width() -> int:
    return (len(build_grid()[0]) + 1) * PIXEL


def build_logo() -> Group:
    """Solid letters with a shadow one pixel down and to the right."""
    grid = build_grid()
    width = len(grid[0])

    def filled(row: int, col: int) -> bool:
        return 0 <= row < 5 and 0 <= col < width and grid[row][col]

    lines = []

    for row in range(6):  # 5 letter rows plus the shadow row
        line = Text()

        for col in range(width + 1):
            if filled(row, col):
                line.append("█" * PIXEL, style=f"bold {ROW_COLORS[row]}")
            elif filled(row - 1, col - 1):
                line.append("▒" * PIXEL, style=SHADOW)
            else:
                line.append(" " * PIXEL)

        lines.append(line)

    return Group(*lines)


def build_katana(total: int) -> Text:
    """The existing katana line, as wide as the logo."""
    blade = max(8, total - 5)

    katana = Text()
    katana.append("▬▬▬", style=BLUE_DEEP)
    katana.append("╋", style=f"bold {GOLD}")
    katana.append("━" * blade, style=STEEL)
    katana.append("▶", style=f"bold {TAMESHI_BLUE}")
    return katana


# ------------------------------------------------------------
# Boxes
# ------------------------------------------------------------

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


def build_info(version: str, tool_count: int) -> Group:
    title = Text()
    title.append("Tameshi", style=f"bold {TAMESHI_BLUE}")
    title.append(f"  v{version}", style=MUTED)

    subtitle = Text("AI agent benchmarking framework", style=MUTED)

    tools = Text()
    tools.append("tools          ", style=MUTED)
    tools.append(str(tool_count), style=f"bold {STEEL}")

    bundled = Text()
    bundled.append("bundled tasks  ", style=MUTED)
    bundled.append(str(count_bundled_tasks()), style=f"bold {STEEL}")

    return Group(title, subtitle, Text(""), tools, bundled)


def build_commands() -> Group:
    lines = []

    for command in COMMANDS:
        line = Text()
        line.append("■ ", style=BLUE_DEEP)
        line.append(command, style=f"bold {TAMESHI_BLUE}")
        lines.append(line)

    return Group(*lines)


# ------------------------------------------------------------
# Startup screen
# ------------------------------------------------------------

def display_startup(
    *,
    version: str,
    task_id: str,
    tool_count: int,
) -> None:
    # task_id is accepted so cli.py does not change, but it is not shown.
    logo_w = logo_width()

    left_w = logo_w + 2 * LEFT_PAD[1] + 2
    left_h = 6 + 1 + 1 + 2 * LEFT_PAD[0] + 2  # logo, gap, katana, padding, border
    outer_chrome = 4  # outer border + 1 padding each side

    side_by_side_w = left_w + 1 + RIGHT_W + outer_chrome
    stacked_w = left_w + outer_chrome

    info = build_info(version, tool_count)
    commands = build_commands()

    if console.width >= stacked_w:
        mark = Group(
            build_logo(),
            Text(""),
            build_katana(logo_w),
        )
        left_box = box_panel(
            mark,
            width=left_w,
            height=left_h,
            padding=LEFT_PAD,
        )

        if console.width >= side_by_side_w:
            right = Group(
                box_panel(info, width=RIGHT_W, height=INFO_H),
                box_panel(
                    commands,
                    title="COMMANDS",
                    width=RIGHT_W,
                    height=COMMANDS_H,
                ),
            )
            body = Table.grid(padding=(0, 1))
            body.add_column(no_wrap=True)
            body.add_column(no_wrap=True)
            body.add_row(left_box, right)
        else:
            body = Group(
                left_box,
                box_panel(info, width=left_w),
                box_panel(commands, title="COMMANDS", width=left_w),
            )
    else:
        # Too narrow for the pixel logo.
        width = max(40, min(console.width - outer_chrome, 60))
        wordmark = Text("T A M E S H I", style=f"bold {TAMESHI_BLUE}")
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
        Text("> Ready to benchmark.", style=f"bold {TAMESHI_BLUE}")
    )
    console.print()