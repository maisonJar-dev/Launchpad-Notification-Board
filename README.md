# Launchpad Notification Board

Turns a Novation Launchpad Mini MK3 into a desktop notification centre, using its
programmer mode. Runs on Windows 11 and Ubuntu 24.04 (Noble).

## Pages

Top row: **up arrow** = idle page, **down arrow** = notification management.
The down arrow glows amber when you have unread notifications and pulses if any need a reply.

### Idle (up arrow)

| Where | What |
|---|---|
| Rows 1–4 | Off. When a notification arrives, its app name scrolls through once (burgundy on white), then the rows go dark again; several queue up. Tap here while a name is scrolling to open that notification (its link, else its app; if neither is known it pops up on the desktop again). |
| Rows 5–8, cols 1–4 | Unread count in binary-coded decimal, all in blue: tens in column 1, ones in column 3, pads worth 1, 2, 4, 8 from the top down. Columns 2 and 4 glow dim white as separators. |
| Rows 5–8, cols 5–8 | Launchers (2×2 each): GitHub, LinkedIn, Slack, Claude. A launcher's top-right pad turns red while its app has unread notifications; tapping the launcher marks them read. The Claude block spins clockwise while Claude is working and blinks red when it's waiting on you (needs the Claude Code hooks below). |

When a notification arrives, its app icon fills the 8×8 grid for 2 seconds. Another one from
the same app blinks the grid and adds 0.2 s; one from a different app switches to that icon.
Tap the grid to skip. The idle page's scrolling name follows once the icon is gone.

### Notification management (down arrow)

| Where | What |
|---|---|
| Right column, rows 1–5 | One button per app with notifications, most urgent first (Claude pinned). Pulses = needs a reply. Press to select. |
| Right column, rows 6 / 7 / 8 | Scroll the app list up / down / back to the top. |
| Rows 1–4 | Selected app's name scrolling across the top half, burgundy letters on white (set `label` under `[apps.<name>]` to change it). Tap anywhere here to replay: the name restarts with its first letter entering at the right edge, and the app's top notification pops up again on the desktop. |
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
blinks red when it's your turn, and clears when you reply. Replying also clears any
desktop notifications the Claude app itself posted (e.g. "response ready"), so they don't
keep the block blinking. Use the full path to the venv's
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

### Desktop notifications

The board picks up the operating system's own notifications (Slack, Discord, Teams, Outlook, ...):

- **Windows:** reads the Action Center through `UserNotificationListener`, checking every second.
  If nothing shows up, allow notification access under *Settings › Privacy & security ›
  Notifications*. Notifications already in the Action Center at start-up aren't replayed.
- **Ubuntu:** watches D-Bus (`dbus-monitor`). Notifications with a reply action count as needing a reply.

Rules shared by every source, in `[sources]` of the config: `ignore_apps` drops system noise
(Settings, Wi-Fi, Windows Update, ...) and `reply_apps` marks chat apps as needing a reply.
Set `desktop = false` to turn desktop notifications off.

## Code layout

| Module | Responsibility |
|---|---|
| `lpboard/device.py` | Launchpad Mini MK3: port detection, programmer mode, RGB frames, button input |
| `lpboard/grid.py` | Board coordinates ↔ LED ids |
| `lpboard/board.py` | Routes buttons to the active page; top row; notification takeover |
| `lpboard/pages/` | `idle.py`, `manage.py`, and shared drawing helpers / `AppStyles` in `common.py` |
| `lpboard/store.py` | Notifications: urgency ordering, snooze, JSON persistence (`~/.lpboard/state.json`) |
| `lpboard/sources/` | Inputs: `claude.py` (hook payloads), `windows_toast.py` / `linux_dbus.py` (desktop notifications) |
| `lpboard/server.py` | Local HTTP endpoint |
| `lpboard/app.py` | Main loop: events → store → board → device |
| `lpboard/font.py` | 4-pixel-tall font and scrolling for text areas |
| `lpboard/opener.py` | Open URLs/apps cross-platform, switching to an open window/tab first |
| `lpboard/focus.py` | Find an open window or browser tab by title and bring it to the front (Windows) |
| `lpboard/toast.py` | Show a desktop notification; remembers its own so sources don't read them back |

A new page is a `Page` subclass (`render`, `on_release`, `on_notification`, `tick`) registered in `Board.pages`;
a new source just calls `submit("notify", {...})`.

## Switching to what's already open

Everything that opens an app or notification (launchers, the scrolling name, notification pads,
"open app") tries, in order:

1. **An open window**: a desktop app window whose title contains the app's `find` text
   (default: its label, e.g. "Claude").
2. **An open browser tab** with that text in its title (Firefox, Chrome, Edge, Brave, via
   Windows UI Automation).
3. **The installed desktop app**, via its `app` URI (`claude:`, `discord:`, `slack:`, `spotify:`,
   `msteams:`), if one is registered.
4. **The `open` link** (usually the web app), or the launcher's `target`.

Some pages don't name the site in their title (GitHub repo pages are `owner/repo`), so add more words:

```toml
[apps.github]
find = ["GitHub", "your-username"]
```

## Known limits

- **Windows notification actions aren't visible:** Windows exposes a notification's text but not its
  buttons, so "needs a reply" comes from `reply_apps` rather than a reply button.
- **Windows MIDI is single-client:** while the board runs, a DAW can't use the Launchpad, and vice versa.
- Gmail / Google Calendar sources are planned.
