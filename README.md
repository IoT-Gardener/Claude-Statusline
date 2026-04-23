# claude-statusline

A drop-in status line for [Claude Code](https://claude.com/claude-code) that shows, on one line:

- Account handle (the part before `@` in your logged-in email)
- Current directory (tilde-relative)
- Git branch (when inside a repo)
- Model name
- Configured thinking level (`effortLevel` from `settings.json`)
- Context window usage %
- 5-hour and 7-day rate-limit usage %, with countdowns to reset

Each percentage is rendered as an 8-cell Unicode block-bar (1/8-cell resolution) plus the numeric value. Colours: green under 50%, yellow 50–80%, red above 80%. Missing fields are silently omitted.

## Install

```sh
curl -fsSL https://raw.githubusercontent.com/IoT-Gardener/Claude-Statusline/main/install.sh | bash
```

The installer:

1. Downloads `statusline.py` into `~/.claude/`
2. Adds a `statusLine` block to `~/.claude/settings.json` without clobbering your other settings
3. Leaves a backup of your existing settings on disk only if the merge fails

Start a new Claude Code session to see it.

## Uninstall

Delete the file and remove the `statusLine` key from your settings:

```sh
rm ~/.claude/statusline.py
python3 -c "import json, os; p=os.path.expanduser('~/.claude/settings.json'); d=json.load(open(p)); d.pop('statusLine', None); json.dump(d, open(p,'w'), indent=2)"
```

## Requirements

- `python3` (macOS ships with this; Linux usually does too)
- `curl`
- `git` (only needed if you want the branch field)

## Customising

Edit `~/.claude/statusline.py` directly. Each field is a small, independent block. Comment out the `parts.append(...)` line for any field you don't want.

## Manual install (no curl)

If you'd rather not pipe a remote script to your shell, clone the repo and run the installer locally:

```sh
git clone https://github.com/IoT-Gardener/Claude-Statusline.git
cd Claude-Statusline
bash install.sh
```
