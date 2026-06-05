# Pomodoro TUI

A terminal-based Pomodoro timer with session tracking, built with [Rich](https://github.com/Textualize/rich) and [Click](https://click.palletsprojects.com/).

## Features

- 25-minute work sessions with 5-minute short breaks and 15-minute long breaks (every 4th break)
- Big ASCII-style countdown display in the terminal
- Progress bar for the current session phase
- Session history stored locally in SQLite
- Daily and weekly stats

## Installation

```bash
pip install -r requirements.txt
```

## Usage

### Start a Pomodoro session (default: 25/5/15 minutes)

```bash
python main.py start
```

### Start with custom durations

```bash
python main.py start --work 25 --short-break 5 --long-break 15
```

### View today's and this week's stats

```bash
python main.py stats
```

### View last 10 sessions

```bash
python main.py history
```

## Keyboard Controls (during session)

| Key       | Action         |
|-----------|----------------|
| `Space`   | Pause / Resume |
| `Q`       | Quit           |

## Data Storage

Sessions are stored in `~/.pomodoro/pomodoro.db` (SQLite).
