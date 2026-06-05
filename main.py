"""Pomodoro TUI – CLI entry point."""

import click
from rich.console import Console

from pomodoro.database import init_db, save_session
from pomodoro.display import run_display
from pomodoro.stats import build_history_table, build_stats_table
from pomodoro.timer import Phase, PomodoroTimer, TimerConfig

console = Console()


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def _phase_complete_handler(
    timer: PomodoroTimer,
    phase: Phase,
    elapsed_seconds: int,
    completed: bool,
) -> None:
    """Callback wired to PomodoroTimer; persists finished sessions."""
    save_session(
        session_type=phase.value,
        duration_seconds=elapsed_seconds,
        completed=completed,
    )


# ---------------------------------------------------------------------------
# CLI
# ---------------------------------------------------------------------------

@click.group()
def cli() -> None:
    """🍅 Pomodoro TUI – a terminal Pomodoro timer."""
    init_db()


@cli.command()
@click.option(
    "--work",
    default=25,
    show_default=True,
    metavar="MINUTES",
    help="Work session duration in minutes.",
)
@click.option(
    "--short-break",
    default=5,
    show_default=True,
    metavar="MINUTES",
    help="Short break duration in minutes.",
)
@click.option(
    "--long-break",
    default=15,
    show_default=True,
    metavar="MINUTES",
    help="Long break duration in minutes (every 4th break).",
)
def start(work: int, short_break: int, long_break: int) -> None:
    """Start a Pomodoro session.

    Work phases and breaks alternate automatically:
    after every 4 work sessions the break is a long break.

    Press  Space  to pause/resume, Q  to quit.
    """
    config = TimerConfig(
        work_minutes=work,
        short_break_minutes=short_break,
        long_break_minutes=long_break,
    )

    timer = PomodoroTimer(
        config=config,
        on_phase_complete=_phase_complete_handler,
    )

    timer.start()

    try:
        run_display(timer)
    except KeyboardInterrupt:
        pass
    finally:
        # Capture state before stopping so we can record the partial session.
        state = timer.snapshot()
        timer.stop()
        timer.join(timeout=2.0)

        elapsed = int(state.elapsed)
        # Only record a partial session if the phase was genuinely interrupted
        # (i.e. we have elapsed time and the phase did not just finish naturally).
        # A naturally-completed phase resets elapsed to 0 in _advance_phase.
        if elapsed > 0 and elapsed < state.total:
            save_session(
                session_type=state.phase.value,
                duration_seconds=elapsed,
                completed=False,
            )
            console.print(
                f"\n[dim]Interrupted {state.phase.value} session saved "
                f"({elapsed // 60}m {elapsed % 60}s elapsed).[/dim]"
            )

    console.print("\n[bold green]Goodbye! Keep up the good work. 🍅[/bold green]\n")


@cli.command()
def stats() -> None:
    """Show today's and this week's Pomodoro statistics."""
    table = build_stats_table()
    console.print()
    console.print(table)
    console.print()


@cli.command()
def history() -> None:
    """Show the last 10 recorded sessions."""
    table = build_history_table(limit=10)
    console.print()
    console.print(table)
    console.print()


if __name__ == "__main__":
    cli()
