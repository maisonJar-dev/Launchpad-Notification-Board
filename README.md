# Launchpad Notification Board

Turns a Novation Launchpad Mini MK3 into a desktop notification centre, using its
programmer mode. Runs on Windows 11 and Ubuntu 24.04 (Noble).

## Pages

Top row: **up arrow** = idle page, **down arrow** = notification management.
The down arrow glows amber when you have unread notifications and pulses if any need a reply.

### Idle (up arrow)

| Where | What |
|---|---|
| Rows 1–4 | Off. When a notification arrives, its app name scrolls through once (burgundy on white), then the rows go dark again; several queue up. |
| Rows 5–8, cols 1–4 | Unread count in binary-coded decimal, all in blue: tens in column 1, ones in column 3, pads worth 1, 2, 4, 8 from the top down. Columns 2 and 4 glow dim white as separators. |
| Rows 5–8, cols 5–8 | Launchers (2×2 each): GitHub, LinkedIn, Spotify, Claude. A launcher's top-right pad turns red while its app has unread notifications. The Claude block spins clockwise while Claude is working and blinks red when it's waiting on you (needs the Claude Code hooks below). |

When a notification arrives, its app icon fills the 8×8 grid for 2 seconds. Another one from
the same app blinks the grid and adds 0.2 s; one from a different app switches to that icon.
Tap the grid to skip. The idle page's scrolling name follows once the icon is gone.

### Notification management (down arrow)

| Where | What |
|---|---|
| Right column, rows 1–5 | One button per app with notifications, most urgent first (Claude pinned). Pulses = needs a reply. Press to select. |
| Right column, rows 6 / 7 / 8 | Scroll the app list up / down / back to the top. |
| Rows 1–4 | Selected app's name scrolling across the top half, burgundy letters on white (set `label` under `[apps.<name>]` to change it). |
| Rows 5–8, cols 1–4 | Its notifications, most urgent first. Pulsing = needs reply, steady = FYI, dim = read. Tap to open, hold (turns red) and release to dismiss. |
| Rows 5–8, cols 5–8 | Open app · snooze 30 min / mark all read · clear all (hold 2 s). |

## Setup

Requires Python 3.11+.

```
python -m venv .venv
.venv\Scripts\pip install -e ".[icons]"      # Windows
.venv/bin/pip install -e ".[icons]"          # Ubuntu
```

This installs an `lpboard` command into the venv. Copy `config.example.toml` to `config.toml`
(or `~/.lpboard/config.toml`) and edit it (your GitHub URL, wake/sleep times, ...).

```
.venv\Scripts\lpboard run
```

On Ubuntu you may also need `sudo apt install libasound2-dev` for python-rtmidi to build.

## Sending notifications

Anything can raise a notification through the local HTTP endpoint (127.0.0.1:8765 only):

```
lpboard send slack "Sam: are you free?" --reply
lpboard demo
curl -X POST localhost:8765/notify -d '{"app":"builds","title":"CI passed"}'
```

JSON fields: `app` (required), `title`, `body`, `needs_reply`, `urgency` (0–2), `url`, `key`
(a notification with the same key replaces the earlier one). `GET /state` lists everything.

### Claude Code

Add hooks to `~/.claude/settings.json` so the Claude block spins while a session is working,
blinks red when it's your turn, and clears when you reply. Use the full path to the venv's
`lpboard` (`.venv/bin/lpboard` on Ubuntu):

```json
{
  "hooks": {
    "UserPromptSubmit": [{"hooks": [{"type": "command", "command": "\"C:/path/to/repo/.venv/Scripts/lpboard.exe\" hook", "timeout": 5}]}],
    "Stop":             [{"hooks": [{"type": "command", "command": "\"C:/path/to/repo/.venv/Scripts/lpboard.exe\" hook", "timeout": 5}]}],
    "Notification":     [{"hooks": [{"type": "command", "command": "\"C:/path/to/repo/.venv/Scripts/lpboard.exe\" hook", "timeout": 5}]}],
    "SessionEnd":       [{"hooks": [{"type": "command", "command": "\"C:/path/to/repo/.venv/Scripts/lpboard.exe\" hook", "timeout": 5}]}]
  }
}
```

The hook never blocks or fails Claude Code if the board isn't running.

### Linux desktop notifications

On Ubuntu every desktop notification (Slack, Discord, Teams, Thunderbird, ...) is picked up
automatically via D-Bus (`dbus-monitor`). Notifications with a reply action count as needing a reply.

## Code layout

| Module | Responsibility |
|---|---|
| `lpboard/device.py` | Launchpad Mini MK3: port detection, programmer mode, RGB frames, button input |
| `lpboard/grid.py` | Board coordinates ↔ LED ids |
| `lpboard/board.py` | Routes buttons to the active page; top row; notification takeover |
| `lpboard/pages/` | `idle.py`, `manage.py`, and shared drawing helpers / `AppStyles` in `common.py` |
| `lpboard/store.py` | Notifications: urgency ordering, snooze, JSON persistence (`~/.lpboard/state.json`) |
| `lpboard/sources/` | Inputs: `claude.py` (hook payloads), `linux_dbus.py` (desktop notifications) |
| `lpboard/server.py` | Local HTTP endpoint |
| `lpboard/app.py` | Main loop: events → store → board → device |
| `lpboard/font.py` | 4-pixel-tall font and scrolling for text areas |
| `lpboard/opener.py` | Open URLs/apps cross-platform |

A new page is a `Page` subclass (`render`, `on_release`, `on_notification`, `tick`) registered in `Board.pages`;
a new source just calls `submit("notify", {...})`.

## Known limits

- **Windows desktop notifications aren't read yet.** Windows only lets packaged (MSIX) apps read
  other apps' notifications; that's planned. Use the HTTP endpoint or hooks meanwhile.
- **Windows MIDI is single-client:** while the board runs, a DAW can't use the Launchpad, and vice versa.
- Gmail / Google Calendar sources are planned.
