"""Timer state machine for the Pomodoro technique."""

import copy
import time
import threading
from enum import Enum
from dataclasses import dataclass
from typing import Callable


class Phase(Enum):
    WORK = "work"
    SHORT_BREAK = "short_break"
    LONG_BREAK = "long_break"


PHASE_LABELS = {
    Phase.WORK: "🍅 Work",
    Phase.SHORT_BREAK: "☕ Short Break",
    Phase.LONG_BREAK: "🌿 Long Break",
}

PHASE_COLORS = {
    Phase.WORK: "bold red",
    Phase.SHORT_BREAK: "bold green",
    Phase.LONG_BREAK: "bold cyan",
}


@dataclass
class TimerConfig:
    work_minutes: int = 25
    short_break_minutes: int = 5
    long_break_minutes: int = 15
    sessions_before_long_break: int = 4

    def duration_for(self, phase: Phase) -> int:
        """Return the duration in seconds for the given phase."""
        if phase == Phase.WORK:
            return self.work_minutes * 60
        if phase == Phase.SHORT_BREAK:
            return self.short_break_minutes * 60
        return self.long_break_minutes * 60


@dataclass
class TimerState:
    phase: Phase = Phase.WORK
    # Number of completed work sessions in the current pomodoro cycle
    completed_work_sessions: int = 0
    # Total sessions started (including current)
    session_number: int = 1
    # Seconds elapsed in the current phase
    elapsed: float = 0.0
    # Total duration of the current phase in seconds
    total: int = 0
    # Whether the timer is running
    running: bool = False
    # Whether the timer has been paused by the user
    paused: bool = False
    # Whether the entire timer loop has been stopped
    stopped: bool = False

    @property
    def remaining(self) -> float:
        return max(0.0, self.total - self.elapsed)

    @property
    def progress_fraction(self) -> float:
        if self.total == 0:
            return 0.0
        return min(1.0, self.elapsed / self.total)


class PomodoroTimer:
    """
    State-machine-based Pomodoro timer.

    The timer runs in a background thread and calls *on_tick* once per
    second so that the display layer can refresh itself.  When a phase
    finishes it calls *on_phase_complete* and automatically advances to
    the next phase.
    """

    def __init__(
        self,
        config: TimerConfig,
        on_tick: Callable[["PomodoroTimer"], None] | None = None,
        on_phase_complete: Callable[["PomodoroTimer", Phase, int, bool], None]
        | None = None,
    ) -> None:
        self.config = config
        self.on_tick = on_tick or (lambda _: None)
        self.on_phase_complete = on_phase_complete or (lambda *_: None)

        self.state = TimerState()
        self.state.total = config.duration_for(Phase.WORK)
        self._thread: threading.Thread | None = None
        self._lock = threading.Lock()

    # ------------------------------------------------------------------
    # Public API
    # ------------------------------------------------------------------

    def start(self) -> None:
        """Start the timer loop in a background thread."""
        with self._lock:
            if self.state.stopped:
                return
            self.state.running = True
            self.state.paused = False

        self._thread = threading.Thread(target=self._run, daemon=True)
        self._thread.start()

    def pause(self) -> None:
        """Toggle pause/resume."""
        with self._lock:
            if self.state.running and not self.state.stopped:
                self.state.paused = not self.state.paused

    def stop(self) -> None:
        """Stop the timer loop permanently."""
        with self._lock:
            self.state.stopped = True
            self.state.running = False

    def join(self, timeout: float | None = None) -> None:
        """Wait for the background thread to finish."""
        if self._thread is not None:
            self._thread.join(timeout=timeout)

    # ------------------------------------------------------------------
    # Internal helpers
    # ------------------------------------------------------------------

    def _run(self) -> None:
        """Background thread: tick once per second."""
        tick_interval = 1.0

        while True:
            with self._lock:
                if self.state.stopped:
                    break
                paused = self.state.paused

            if not paused:
                with self._lock:
                    self.state.elapsed += tick_interval

                    if self.state.elapsed >= self.state.total:
                        # Phase complete
                        finished_phase = self.state.phase
                        finished_elapsed = int(self.state.elapsed)
                        self._advance_phase()
                        self.on_tick(self)
                        self.on_phase_complete(
                            self, finished_phase, finished_elapsed, True
                        )
                        time.sleep(tick_interval)
                        continue

            self.on_tick(self)
            time.sleep(tick_interval)

    def _advance_phase(self) -> None:
        """Move to the next phase (must be called with self._lock held)."""
        current = self.state.phase

        if current == Phase.WORK:
            self.state.completed_work_sessions += 1
            if (
                self.state.completed_work_sessions
                % self.config.sessions_before_long_break
                == 0
            ):
                self.state.phase = Phase.LONG_BREAK
            else:
                self.state.phase = Phase.SHORT_BREAK
        else:
            # After any break, start another work session
            self.state.phase = Phase.WORK
            self.state.session_number += 1

        self.state.elapsed = 0.0
        self.state.total = self.config.duration_for(self.state.phase)

    def snapshot(self) -> TimerState:
        """Return a thread-safe copy of the current state."""
        with self._lock:
            return copy.copy(self.state)
