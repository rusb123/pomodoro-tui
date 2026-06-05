"""Statistics helpers that format DB results as Rich renderables."""

from datetime import datetime, timedelta

from rich.table import Table
from rich.text import Text

from .database import (
    fetch_daily_stats,
    fetch_recent_sessions,
    fetch_weekly_stats,
)


def _fmt_duration(seconds: int) -> str:
    """Format a number of seconds as ``Xh Ym`` or ``Ym``."""
    if seconds <= 0:
        return "0m"
    hours, rem = divmod(seconds, 3600)
    minutes = rem // 60
    if hours:
        return f"{hours}h {minutes}m"
    return f"{minutes}m"


def build_stats_table() -> Table:
    """Return a Rich Table showing today's and this week's stats."""
    today_str = datetime.now().strftime("%Y-%m-%d")
    monday = datetime.now() - timedelta(days=datetime.now().weekday())
    week_start = monday.strftime("%Y-%m-%d")

    daily = fetch_daily_stats(today_str)
    weekly = fetch_weekly_stats(week_start)

    table = Table(title="📊 Pomodoro Statistics", show_header=True, header_style="bold magenta")
    table.add_column("Period", style="bold cyan", no_wrap=True)
    table.add_column("Sessions", justify="center")
    table.add_column("Completed", justify="center")
    table.add_column("Focus Time", justify="center", style="bold green")

    table.add_row(
        f"Today ({today_str})",
        str(daily["work_sessions"]),
        str(daily["completed_work"]),
        _fmt_duration(daily["total_focus_seconds"]),
    )
    table.add_row(
        f"This week (from {week_start})",
        str(weekly["work_sessions"]),
        str(weekly["completed_work"]),
        _fmt_duration(weekly["total_focus_seconds"]),
    )

    return table


def build_history_table(limit: int = 10) -> Table:
    """Return a Rich Table showing the last *limit* sessions."""
    rows = fetch_recent_sessions(limit)

    _TYPE_LABELS = {
        "work": "🍅 Work",
        "short_break": "☕ Short Break",
        "long_break": "🌿 Long Break",
    }
    _TYPE_STYLES = {
        "work": "red",
        "short_break": "green",
        "long_break": "cyan",
    }

    table = Table(
        title="📋 Session History (last 10)",
        show_header=True,
        header_style="bold magenta",
    )
    table.add_column("#", justify="right", style="dim", no_wrap=True)
    table.add_column("Date", no_wrap=True)
    table.add_column("Type", no_wrap=True)
    table.add_column("Duration", justify="center")
    table.add_column("Status", justify="center")

    if not rows:
        table.add_row("-", "-", "No sessions recorded yet", "-", "-")
        return table

    for row in rows:
        session_type = row["type"]
        label = _TYPE_LABELS.get(session_type, session_type)
        style = _TYPE_STYLES.get(session_type, "white")
        status = "[bold green]✔ Done[/]" if row["completed"] else "[dim]✗ Partial[/]"

        table.add_row(
            str(row["id"]),
            row["date"],
            Text(label, style=style),
            _fmt_duration(row["duration"]),
            Text.from_markup(status),
        )

    return table
