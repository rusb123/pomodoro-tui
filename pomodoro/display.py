"""Rich Live display for the Pomodoro timer."""

import sys
import time

from rich.align import Align
from rich.console import Console
from rich.live import Live
from rich.panel import Panel
from rich.progress import BarColumn, Progress, TextColumn
from rich.table import Table
from rich.text import Text

from .timer import Phase, PomodoroTimer, TimerConfig, TimerState, PHASE_LABELS, PHASE_COLORS

# ---------------------------------------------------------------------------
# ASCII digit bitmaps (7 rows x 5 cols)
# ---------------------------------------------------------------------------
_DIGITS: dict[str, list[str]] = {
    "0": [
        " ███ ",
        "█   █",
        "█   █",
        "█   █",
        "█   █",
        "█   █",
        " ███ ",
    ],
    "1": [
        "  █  ",
        " ██  ",
        "  █  ",
        "  █  ",
        "  █  ",
        "  █  ",
        " ███ ",
    ],
    "2": [
        " ███ ",
        "█   █",
        "    █",
        "  ██ ",
        " █   ",
        "█    ",
        "█████",
    ],
    "3": [
        " ███ ",
        "█   █",
        "    █",
        "  ██ ",
        "    █",
        "█   █",
        " ███ ",
    ],
    "4": [
        "█   █",
        "█   █",
        "█   █",
        "█████",
        "    █",
        "    █",
        "    █",
    ],
    "5": [
        "█████",
        "█    ",
        "█    ",
        "████ ",
        "    █",
        "█   █",
        " ███ ",
    ],
    "6": [
        " ███ ",
        "█    ",
        "█    ",
        "████ ",
        "█   █",
        "█   █",
        " ███ ",
    ],
    "7": [
        "█████",
        "    █",
        "   █ ",
        "  █  ",
        " █   ",
        "█    ",
        "█    ",
    ],
    "8": [
        " ███ ",
        "█   █",
        "█   █",
        " ███ ",
        "█   █",
        "█   █",
        " ███ ",
    ],
    "9": [
        " ███ ",
        "█   █",
        "█   █",
        " ████",
        "    █",
        "█   █",
        " ███ ",
    ],
    ":": [
        "     ",
        "  █  ",
        "  █  ",
        "     ",
        "  █  ",
        "  █  ",
        "     ",
    ],
}

_HEIGHT = 7


def _render_big_time(mm: int, ss: int, color: str) -> Text:
    """Render MM:SS as a 7-row block of ASCII art using Rich Text."""
    chars = f"{mm:02d}:{ss:02d}"
    rows = [""] * _HEIGHT
    for ch in chars:
        bitmap = _DIGITS.get(ch, _DIGITS["0"])
        for row_idx in range(_HEIGHT):
            rows[row_idx] += bitmap[row_idx] + "  "

    text = Text()
    for i, row in enumerate(rows):
        text.append(row.replace("█", "█").replace(" ", " "), style=color)
        if i < _HEIGHT - 1:
            text.append("\n")
    return text


def _build_layout(state: TimerState, config: TimerConfig) -> Table:
    """Build a Rich renderable representing the current timer state."""
    phase = state.phase
    color = PHASE_COLORS[phase]
    label = PHASE_LABELS[phase]

    remaining = state.remaining
    minutes = int(remaining) // 60
    seconds = int(remaining) % 60

    # Big countdown
    big_time = _render_big_time(minutes, seconds, color)

    # Progress bar
    progress = Progress(
        TextColumn(""),
        BarColumn(bar_width=40, style=color, complete_style=color),
        TextColumn("[progress.percentage]{task.percentage:>3.0f}%"),
    )
    task = progress.add_task("", total=100, completed=int(state.progress_fraction * 100))

    # Session info line
    sessions_before_long = config.sessions_before_long_break
    session_in_cycle = (state.session_number - 1) % sessions_before_long + 1
    session_info = Text(
        f"Session {session_in_cycle}/{sessions_before_long}",
        style="bold white",
        justify="center",
    )

    # Pause indicator
    pause_text = Text(
        " ⏸  PAUSED" if state.paused else "",
        style="bold yellow",
        justify="center",
    )

    # Controls hint
    controls = Text(
        "[ Space ] Pause/Resume    [ Q ] Quit",
        style="dim",
        justify="center",
    )

    # Compose into a single table (single column, centered rows)
    root = Table.grid(expand=True)
    root.add_column(justify="center")

    root.add_row(Text(""))
    root.add_row(Text(label, style=f"bold {color}", justify="center"))
    root.add_row(Text(""))
    root.add_row(Align.center(big_time))
    root.add_row(Text(""))
    root.add_row(Align.center(progress))
    root.add_row(Text(""))
    root.add_row(session_info)
    root.add_row(pause_text)
    root.add_row(Text(""))
    root.add_row(controls)
    root.add_row(Text(""))

    panel = Panel(root, title="[bold]🍅 Pomodoro Timer[/bold]", border_style=color)
    wrapper = Table.grid(expand=True)
    wrapper.add_column(justify="center")
    wrapper.add_row(panel)
    return wrapper


# ---------------------------------------------------------------------------
# Keyboard input (non-blocking, cross-platform)
# ---------------------------------------------------------------------------

def _setup_keyboard():
    """
    Return a callable ``read_key()`` that returns a single character
    (lowercase) if available, or ``None``.  Works on Windows and Unix.
    """
    if sys.platform == "win32":
        import msvcrt

        def read_key():
            if msvcrt.kbhit():
                ch = msvcrt.getwch()
                return ch.lower()
            return None

    else:
        import tty
        import termios
        import select

        fd = sys.stdin.fileno()
        old_settings = termios.tcgetattr(fd)
        tty.setraw(fd)

        def read_key():
            dr, _, _ = select.select([sys.stdin], [], [], 0)
            if dr:
                return sys.stdin.read(1).lower()
            return None

        # Restore terminal on exit
        import atexit
        atexit.register(termios.tcsetattr, fd, termios.TCSADRAIN, old_settings)

    return read_key


# ---------------------------------------------------------------------------
# Main display driver
# ---------------------------------------------------------------------------

def run_display(timer: PomodoroTimer) -> None:
    """
    Drive a ``rich.live.Live`` display until the timer is stopped.

    Handles keyboard input (Space = pause/resume, Q = quit) and
    refreshes the display approximately once per second.
    """
    console = Console()
    read_key = _setup_keyboard()

    with Live(console=console, refresh_per_second=4, screen=True) as live:
        while True:
            state = timer.snapshot()

            if state.stopped:
                break

            live.update(_build_layout(state, timer.config))

            # Poll keyboard
            key = read_key()
            if key == "q":
                timer.stop()
                break
            elif key == " ":
                timer.pause()

            time.sleep(0.25)
