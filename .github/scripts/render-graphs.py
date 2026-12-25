#!/usr/bin/env python3
"""Draw my GitHub activity card from my real GitHub data.

It shows four key numbers and the contribution calendar.

Colors are written on each shape, so GitHub always shows them.
If GitHub's API fails, the last good card is kept.
"""

import json
import os
import sys
import urllib.request
from datetime import date, datetime, timedelta
from zoneinfo import ZoneInfo

LOGIN = "hisshanzzz"
API = "https://api.github.com/graphql"
FOLDER = "profile"
FONT = "-apple-system, BlinkMacSystemFont, Segoe UI, Helvetica, Arial, sans-serif"

COLORS = {
    "bg": "#0d1117", "line": "#30363d", "grid": "#21262d",
    "ink": "#e6edf3", "muted": "#8b949e", "empty": "#1b2129",
    "steps": ["#0e4429", "#006d32", "#26a641", "#39d353"],
}


# ---------- get the data ----------

def ask_github(token, query, variables):
    """Send one question to the GitHub API and return the answer."""
    request = urllib.request.Request(
        API,
        data=json.dumps({"query": query, "variables": variables}).encode(),
        headers={
            "Authorization": f"bearer {token}",
            "Content-Type": "application/json",
            "User-Agent": "hisshanzzz-profile-charts",
        },
    )
    with urllib.request.urlopen(request, timeout=30) as response:
        answer = json.loads(response.read().decode())
    if answer.get("errors"):
        raise RuntimeError(json.dumps(answer["errors"]))
    return answer["data"]


def get_days(token, today):
    """Return {date: number of contributions} from 2024 until today."""
    query = """
    query($login: String!, $from: DateTime!, $to: DateTime!) {
      user(login: $login) {
        contributionsCollection(from: $from, to: $to) {
          contributionCalendar {
            weeks { contributionDays { date contributionCount } }
          }
        }
      }
    }
    """
    days = {}
    for year in range(2024, today.year + 1):
        data = ask_github(token, query, {
            "login": LOGIN,
            "from": f"{year}-01-01T00:00:00Z",
            "to": f"{year}-12-31T23:59:59Z",
        })
        calendar = data["user"]["contributionsCollection"]["contributionCalendar"]
        for week in calendar["weeks"]:
            for item in week["contributionDays"]:
                day = date.fromisoformat(item["date"])
                if day <= today:
                    days[day] = item["contributionCount"]
    if not days:
        raise RuntimeError("the contribution calendar was empty")
    return days


def get_repo_count(token):
    """Return how many public repos are my own (forks are not counted)."""
    query = """
    query($login: String!) {
      user(login: $login) {
        repositories(ownerAffiliations: OWNER, privacy: PUBLIC, isFork: false) {
          totalCount
        }
      }
    }
    """
    return ask_github(token, query, {"login": LOGIN})["user"]["repositories"]["totalCount"]


# ---------- work out the numbers ----------

def longest_streak(days):
    """Return the most days in a row that have a contribution."""
    best = run = 0
    day = min(days)
    while day <= max(days):
        run = run + 1 if days.get(day, 0) > 0 else 0
        best = max(best, run)
        day += timedelta(days=1)
    return best


# ---------- draw the card ----------

def text(x, y, value, color, size=12, weight=400, anchor="start"):
    return (f'<text x="{x:g}" y="{y:g}" fill="{color}" font-family="{FONT}" '
            f'font-size="{size}" font-weight="{weight}" text-anchor="{anchor}">{value}</text>')


def card(width, height, title, parts):
    """Put the shapes inside a card with a thin border."""
    return "\n".join([
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" '
        f'viewBox="0 0 {width} {height}" role="img" aria-label="{title}">',
        f'<rect x="0.5" y="0.5" width="{width - 1}" height="{height - 1}" rx="8" '
        f'fill="{COLORS["bg"]}" stroke="{COLORS["line"]}"/>',
        *parts, "</svg>", ""])


def draw_activity(days, repo_count, today):
    # The calendar has 53 columns. Each column is a week that starts on Sunday.
    this_sunday = today - timedelta(days=(today.weekday() + 1) % 7)
    first = this_sunday - timedelta(weeks=52)
    shown = {d: n for d, n in days.items() if first <= d <= today}

    numbers = [
        (f"{sum(shown.values()):,}", "Contributions in the Last Year"),
        (sum(1 for n in shown.values() if n), "Active Days in the Last Year"),
        (longest_streak(days), "Days in My Longest Streak"),
        (repo_count, "Public Repositories of My Own"),
    ]
    parts = []
    for i, (number, label) in enumerate(numbers):
        x = 24 + i * 202
        parts.append(text(x, 46, number, COLORS["ink"], 28, 600))
        parts.append(text(x, 66, label, COLORS["muted"], 12))
    parts.append(f'<line x1="24" y1="84" x2="816" y2="84" stroke="{COLORS["grid"]}"/>')

    # Split the busy days into four equal groups to choose the shade.
    busy = sorted(n for n in shown.values() if n)
    limits = [busy[len(busy) * q // 4] for q in (1, 2, 3)] if busy else [0, 0, 0]
    left, top, step, cell = 54, 120, 14.4, 11.6
    for row, label in ((1, "Mon"), (3, "Wed"), (5, "Fri")):
        parts.append(text(24, top + row * step + 10, label, COLORS["muted"], 11))
    old_month = first.month
    for week in range(53):
        x = left + week * step
        sunday = first + timedelta(weeks=week)
        if sunday.month != old_month:
            old_month = sunday.month
            if week < 52:
                parts.append(text(x, top - 9, sunday.strftime("%b"), COLORS["muted"], 11))
        for row in range(7):
            day = sunday + timedelta(days=row)
            if day > today:
                continue
            n = shown.get(day, 0)
            shade = COLORS["steps"][sum(n > limit for limit in limits)] if n else COLORS["empty"]
            parts.append(f'<rect x="{x:g}" y="{top + row * step:g}" width="{cell}" '
                         f'height="{cell}" rx="2.5" fill="{shade}"/>')

    y = top + 7 * step + 12
    parts.append(text(702, y + 10, "Less", COLORS["muted"], 11, anchor="end"))
    for i, shade in enumerate([COLORS["empty"], *COLORS["steps"]]):
        parts.append(f'<rect x="{710 + i * 15}" y="{y:g}" width="{cell}" height="{cell}" '
                     f'rx="2.5" fill="{shade}"/>')
    parts.append(text(790, y + 10, "More", COLORS["muted"], 11))
    return card(840, 258, "GitHub contributions in the last year", parts)


def save_card(days, repo_count, today):
    os.makedirs(FOLDER, exist_ok=True)
    path = os.path.join(FOLDER, "activity.svg")
    with open(path, "w", encoding="utf-8", newline="\n") as file:
        file.write(draw_activity(days, repo_count, today))


def main():
    token = os.environ.get("GITHUB_TOKEN")
    if not token:
        print("No token, so the old card is kept.", file=sys.stderr)
        return
    today = datetime.now(ZoneInfo("Asia/Colombo")).date()
    try:
        days = get_days(token, today)
        repo_count = get_repo_count(token)
        save_card(days, repo_count, today)
    except (OSError, RuntimeError, KeyError, TypeError, ValueError) as problem:
        print(f"Could not update ({problem}), so the old card is kept.", file=sys.stderr)
        return
    print(f"Card updated for {today}: {sum(days.values())} contributions, {repo_count} repos.")


if __name__ == "__main__":
    main()
