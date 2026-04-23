#!/usr/bin/env python3
"""Claude Code status line.

Reads a JSON payload from stdin (sent by Claude Code) and prints a single
formatted status line to stdout. Designed to fail gracefully: any missing or
malformed field is silently omitted rather than crashing.
"""
from __future__ import annotations

import json
import os
import re
import subprocess
import sys
import time

RESET = "\033[0m"
BOLD = "\033[1m"
DIM = "\033[2m"
CYAN = "\033[36m"
GREEN = "\033[32m"
YELLOW = "\033[33m"
RED = "\033[31m"
MAGENTA = "\033[35m"
BLUE = "\033[34m"
WHITE = "\033[37m"

SEP = f"{DIM} ┃ {RESET}"

BAR_WIDTH = 8
_PARTIAL = " ▏▎▍▌▋▊▉"  # 0 = empty, 1–7 = 1/8..7/8 filled
_RAMP = "▁▂▃▄▅▆▇█"     # 8-level vertical ramp for single-char intensity


def ramp(pct: float) -> str:
    """One-character vertical ramp glyph for pct (0–100)."""
    pct = max(0.0, min(100.0, float(pct)))
    idx = min(7, int(round(pct / 100.0 * 7)))
    return _RAMP[idx]


def bar(pct: float, width: int = BAR_WIDTH):
    """Return (filled_str, empty_str) for a 1/8-resolution Unicode block-bar."""
    pct = max(0.0, min(100.0, float(pct)))
    eighths = int(round(pct / 100.0 * width * 8))
    full = min(width, eighths // 8)
    partial = eighths % 8 if full < width else 0
    filled = "█" * full + (_PARTIAL[partial] if partial else "")
    empty = "░" * (width - full - (1 if partial else 0))
    return filled, empty


def get(d, *path, default=None):
    cur = d
    for key in path:
        if not isinstance(cur, dict) or key not in cur:
            return default
        cur = cur[key]
    return cur if cur not in (None, "") else default


def pct_colour(pct: float) -> str:
    if pct >= 80:
        return RED
    if pct >= 50:
        return YELLOW
    return GREEN


def git_state(cwd: str):
    """Return (branch, suffix) where suffix captures dirty/ahead/behind."""
    try:
        r = subprocess.run(
            ["git", "-C", cwd, "--no-optional-locks", "rev-parse", "--abbrev-ref", "HEAD"],
            capture_output=True, text=True, timeout=0.5,
        )
        if r.returncode != 0:
            return None, ""
        name = r.stdout.strip()
        if name == "HEAD":
            s = subprocess.run(
                ["git", "-C", cwd, "--no-optional-locks", "rev-parse", "--short", "HEAD"],
                capture_output=True, text=True, timeout=0.5,
            )
            name = f"({s.stdout.strip()})" if s.returncode == 0 else "HEAD"

        # Porcelain v2 --branch gives ahead/behind + tracked files in one shot.
        p = subprocess.run(
            ["git", "-C", cwd, "--no-optional-locks", "status",
             "--porcelain=2", "--branch", "--untracked-files=no"],
            capture_output=True, text=True, timeout=0.5,
        )
        dirty = False
        ahead = behind = 0
        if p.returncode == 0:
            for line in p.stdout.splitlines():
                if line.startswith("# branch.ab "):
                    m = re.match(r"# branch\.ab \+(\d+) -(\d+)", line)
                    if m:
                        ahead, behind = int(m.group(1)), int(m.group(2))
                elif line and not line.startswith("#"):
                    dirty = True
        suffix = ""
        if dirty:
            suffix += f"{YELLOW}*{RESET}"
        if ahead:
            suffix += f"{GREEN}↑{ahead}{RESET}"
        if behind:
            suffix += f"{RED}↓{behind}{RESET}"
        return name, suffix
    except (subprocess.TimeoutExpired, FileNotFoundError):
        return None, ""


def main() -> int:
    try:
        raw = sys.stdin.read()
        data = json.loads(raw) if raw.strip() else {}
    except json.JSONDecodeError:
        data = {}

    parts: list[str] = []
    home = os.path.expanduser("~")

    # 1. Account handle
    try:
        with open(os.path.expanduser("~/.claude.json")) as f:
            acct = json.load(f).get("oauthAccount", {}) or {}
        email = acct.get("emailAddress")
        if email:
            handle = email.split("@", 1)[0]
            parts.append(f"{BLUE}{handle}{RESET}")
    except (OSError, json.JSONDecodeError):
        pass

    # 3. Current directory (basename only)
    cwd = get(data, "cwd") or get(data, "workspace", "current_dir")
    if cwd:
        display = "~" if cwd == home else (os.path.basename(cwd) or cwd)
        parts.append(f"{CYAN}{BOLD}{display}{RESET}")

    # 4. Git branch + dirty/ahead/behind
    if cwd:
        branch, suffix = git_state(cwd)
        if branch:
            parts.append(f"{GREEN} {branch}{RESET}{suffix}")

    # 5. Model (+ fast-mode lightning bolt when enabled)
    model = get(data, "model", "display_name") or get(data, "model", "id")
    if model:
        model = re.sub(r"\s*\([^)]*\)\s*$", "", model).strip()
        fast = " " + YELLOW + "⚡" + RESET if get(data, "fast_mode") else ""
        parts.append(f"{DIM}model {RESET}{WHITE}{model}{RESET}{fast}")

    # 6. Thinking / effort level (read from settings.json; not in stdin payload)
    effort = None
    for path in (
        os.path.expanduser("~/.claude/settings.json"),
        os.path.join(cwd, ".claude/settings.json") if cwd else None,
        os.path.join(cwd, ".claude/settings.local.json") if cwd else None,
    ):
        if not path or not os.path.exists(path):
            continue
        try:
            with open(path) as f:
                cfg = json.load(f)
            val = cfg.get("effortLevel") or cfg.get("effort_level")
            if val:
                effort = val
        except (OSError, json.JSONDecodeError):
            pass
    if effort:
        effort_levels = {
            "minimal": 1, "min": 1, "low": 1,
            "medium": 2, "med": 2,
            "high": 3,
            "max": 4, "ultra": 4, "ultrathink": 4,
        }
        level = effort_levels.get(str(effort).strip().lower())
        if level:
            filled = "●" * level
            empty = "○" * (4 - level)
            parts.append(f"{DIM}think {RESET}{YELLOW}{filled}{RESET}{DIM}{empty}{RESET}")
        else:
            parts.append(f"{DIM}think {RESET}{YELLOW}{effort}{RESET}")

    # 7. Context usage
    pct = get(data, "context_window", "used_percentage")
    if pct is None:
        used = get(data, "context_window", "current_usage", "input_tokens")
        total = get(data, "context_window", "context_window_size")
        try:
            if used and total:
                pct = (float(used) / float(total)) * 100.0
        except (TypeError, ValueError, ZeroDivisionError):
            pct = None
    if pct is not None:
        try:
            p = int(round(float(pct)))
            filled, empty = bar(p)
            c = pct_colour(p)
            parts.append(f"{DIM}ctx {RESET}{c}{filled}{RESET}{DIM}{empty}{RESET} {c}{p}%{RESET}")
        except (TypeError, ValueError):
            pass

    # 8. Rate-limit usage — 5-hour window (single-char vertical ramp)
    five = get(data, "rate_limits", "five_hour", "used_percentage")
    if five is not None:
        try:
            p = int(round(float(five)))
            c = pct_colour(p)
            reset_at = get(data, "rate_limits", "five_hour", "resets_at")
            suffix = ""
            if reset_at is not None:
                remaining = max(0, int(float(reset_at) - time.time()))
                hours = remaining // 3600
                mins = (remaining % 3600) // 60
                suffix = f" {DIM}({hours}h{mins:02d}m){RESET}" if hours else f" {DIM}({mins}m){RESET}"
            parts.append(f"{DIM}5h {RESET}{c}{ramp(p)}{RESET} {c}{p}%{RESET}{suffix}")
        except (TypeError, ValueError):
            pass

    # 9. Rate-limit usage — 7-day window (single-char vertical ramp)
    seven = get(data, "rate_limits", "seven_day", "used_percentage")
    if seven is not None:
        try:
            p = int(round(float(seven)))
            c = pct_colour(p)
            reset_at = get(data, "rate_limits", "seven_day", "resets_at")
            suffix = ""
            if reset_at is not None:
                remaining = max(0, int(float(reset_at) - time.time()))
                days = remaining // 86400
                hours = (remaining % 86400) // 3600
                suffix = f" {DIM}({days}d){RESET}" if days else f" {DIM}({hours}h){RESET}"
            parts.append(f"{DIM}7d {RESET}{c}{ramp(p)}{RESET} {c}{p}%{RESET}{suffix}")
        except (TypeError, ValueError):
            pass

    # 10. Session lines added / removed
    added = get(data, "cost", "total_lines_added")
    removed = get(data, "cost", "total_lines_removed")
    if added is not None or removed is not None:
        a = int(added or 0)
        r = int(removed or 0)
        if a or r:
            parts.append(f"{GREEN}+{a}{RESET}{DIM}/{RESET}{RED}-{r}{RESET}")

    print(SEP.join(parts))
    return 0


if __name__ == "__main__":
    sys.exit(main())
