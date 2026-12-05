from datetime import date, timedelta
from typing import Mapping, Sequence

DEFAULT_PROVIDER_COLOR = "#A1A1AA"


SPARK_CHARS = "▁▂▃▄▅▆▇█"
HEAT_CHARS = " ░▒▓█"

PROVIDER_COLORS = {
    "groq": "#F97316",
    "gemini": "#4285F4",
    "openai": "#10A37F",
    "claude": "#D97757",
    "mistral": "#E10500",
}

PROVIDER_PALETTES = {
    "groq": [
        "#431407",
        "#9A3412",
        "#C2410C",
        "#F97316",
        "#FDBA74",
    ],
    "gemini": [
        "#172B4D",
        "#174EA6",
        "#1967D2",
        "#4285F4",
        "#AECBFA",
    ],
    "openai": [
        "#073B30",
        "#08745A",
        "#0B8F6B",
        "#10A37F",
        "#7EDCC0",
    ],
    "claude": [
        "#44251D",
        "#87432F",
        "#B85B40",
        "#D97757",
        "#F0B49A",
    ],
    "mistral": [
        "#4A0808",
        "#920D0D",
        "#C51616",
        "#E10500",
        "#FF8A80",
    ],
}

DEFAULT_PROVIDER_PALETTE = [
    "#27272A",
    "#52525B",
    "#71717A",
    "#A1A1AA",
    "#D4D4D8",
]


def format_tokens(value: int | float | None) -> str:
    """Format token counts into compact, readable values."""
    if value is None:
        return "N/A"

    value = int(value)

    if abs(value) >= 1_000_000:
        return f"{value / 1_000_000:.1f}M"

    if abs(value) >= 1_000:
        return f"{value / 1_000:.1f}K"

    return str(value)


def render_bar(
    value: int | float,
    maximum: int | float,
    width: int = 24,
) -> str:
    """Render a horizontal Unicode bar."""
    if width <= 0:
        return ""

    if maximum <= 0:
        filled = 0
    else:
        filled = round((value / maximum) * width)

    filled = max(0, min(width, filled))
    return "█" * filled + "░" * (width - filled)


def render_sparkline(
    values: Sequence[int | float],
    width: int | None = None,
) -> str:
    """Render a compact Unicode sparkline."""
    if not values:
        return "No data"

    values = list(values)

    if width is not None and width > 0 and len(values) > width:
        step = len(values) / width
        values = [
            values[int(index * step)]
            for index in range(width)
        ]

    minimum = min(values)
    maximum = max(values)

    if minimum == maximum:
        middle = SPARK_CHARS[len(SPARK_CHARS) // 2]
        return middle * len(values)

    result = []

    for value in values:
        position = (value - minimum) / (maximum - minimum)
        index = round(position * (len(SPARK_CHARS) - 1))
        result.append(SPARK_CHARS[index])

    return "".join(result)


def render_provider_bars(
    totals: Mapping[str, int | float],
    width: int = 24,
) -> list[str]:
    """Render aligned provider bars with token totals."""
    if not totals:
        return ["No provider usage data found."]

    maximum = max(totals.values(), default=0)
    label_width = max(len(name) for name in totals)

    lines = []

    for provider, total in totals.items():
        bar = render_bar(total, maximum, width)
        label = provider.capitalize().ljust(label_width)

        lines.append(
            f"{label}  {bar}  {format_tokens(total)}"
        )

    return lines


def render_heatmap(
    daily_totals: Mapping[str, int | float],
    days: int = 84,
    end_date: date | None = None,
) -> list[str]:
    """
    Render a GitHub-style contribution heatmap.

    Keys in daily_totals must be ISO dates: YYYY-MM-DD.
    Weeks run from Monday to Sunday.
    """
    if days <= 0:
        return ["No days requested."]

    end_date = end_date or date.today()
    first_date = end_date - timedelta(days=days - 1)

    # Align the first column to Monday.
    grid_start = first_date - timedelta(days=first_date.weekday())

    # Include the complete final week.
    grid_end = end_date + timedelta(days=6 - end_date.weekday())

    dates = []
    current = grid_start

    while current <= grid_end:
        dates.append(current)
        current += timedelta(days=1)

    values = [
        float(daily_totals.get(day.isoformat(), 0))
        if first_date <= day <= end_date
        else 0
        for day in dates
    ]

    maximum = max(values, default=0)

    def intensity(value: float) -> str:
        if value <= 0 or maximum <= 0:
            return HEAT_CHARS[0]

        ratio = value / maximum

        if ratio <= 0.25:
            return HEAT_CHARS[1]
        if ratio <= 0.50:
            return HEAT_CHARS[2]
        if ratio <= 0.75:
            return HEAT_CHARS[3]

        return HEAT_CHARS[4]

    weeks = []

    for offset in range(0, len(dates), 7):
        week = dates[offset:offset + 7]
        weeks.append(week)

    lines = ["       " + " ".join(
        f"{week[0].isocalendar().week:02d}" for week in weeks
    )]

    weekday_names = ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"]

    for weekday, name in enumerate(weekday_names):
        cells = []

        for week in weeks:
            day = week[weekday]

            if first_date <= day <= end_date:
                value = float(daily_totals.get(day.isoformat(), 0))
                cells.append(intensity(value))
            else:
                cells.append(" ")

        lines.append(f"{name}    " + "  ".join(cells))

    lines.append("       Less  " + " ".join(HEAT_CHARS) + "  More")

    return lines
