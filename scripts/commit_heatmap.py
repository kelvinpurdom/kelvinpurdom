#!/usr/bin/env python3
"""Generate an SVG heatmap of commits per day for a GitHub user.

Pulls commit counts from the GitHub GraphQL API for the last few months (6 by default) and
writes a light and a dark SVG for use in a profile README.

Usage:
    GITHUB_TOKEN=... python scripts/commit_heatmap.py --user kelvinpurdom
    python scripts/commit_heatmap.py --demo   # random data, no token needed

Only the Python standard library is used.
"""

import argparse
import datetime as dt
import json
import math
import os
import random
import sys
import urllib.request
from collections import defaultdict

API_URL = "https://api.github.com/graphql"

# Each window is at most 92 days, so a single repo can never have more than
# 100 daily contribution nodes in one window and no pagination is needed.
QUERY = """
query($login: String!, $from: DateTime!, $to: DateTime!) {
  user(login: $login) {
    contributionsCollection(from: $from, to: $to) {
      commitContributionsByRepository(maxRepositories: 100) {
        contributions(first: 100) {
          nodes { occurredAt commitCount }
        }
      }
    }
  }
}
"""

THEMES = {
    "light": {
        "bg": "#ffffff",
        "border": "#d0d7de",
        "text": "#1f2328",
        "muted": "#656d76",
        "scale": ["#ebedf0", "#d6efdf", "#acdfbe", "#5fae7c", "#2a6b44"],
    },
    "dark": {
        "bg": "#0d1117",
        "border": "#30363d",
        "text": "#e6edf3",
        "muted": "#8d96a0",
        "scale": ["#161b22", "#1f4a31", "#357a52", "#6fb88a", "#acdfbe"],
    },
}

LEGEND_CELL = 11
LEGEND_STEP = 14
LEFT = 40
TOP = 96
GRID_WIDTH = 742  # cells grow to fill this, so shorter periods get bigger squares
MAX_STEP = 28


def graphql(token, variables):
    req = urllib.request.Request(
        API_URL,
        data=json.dumps({"query": QUERY, "variables": variables}).encode(),
        headers={
            "Authorization": f"bearer {token}",
            "Content-Type": "application/json",
            "User-Agent": "commit-heatmap",
        },
    )
    with urllib.request.urlopen(req, timeout=30) as resp:
        payload = json.load(resp)
    if payload.get("errors"):
        sys.exit(f"GraphQL error: {payload['errors']}")
    return payload["data"]


def fetch_commits(user, token, start, end):
    """Return {date: commit_count} for every day in [start, end]."""
    counts = defaultdict(int)
    window_start = start
    while window_start <= end:
        window_end = min(window_start + dt.timedelta(days=91), end)
        data = graphql(token, {
            "login": user,
            "from": f"{window_start.isoformat()}T00:00:00Z",
            "to": f"{window_end.isoformat()}T23:59:59Z",
        })
        if data["user"] is None:
            sys.exit(f"User '{user}' not found")
        repos = data["user"]["contributionsCollection"]["commitContributionsByRepository"]
        for repo in repos:
            for node in repo["contributions"]["nodes"]:
                counts[dt.date.fromisoformat(node["occurredAt"][:10])] += node["commitCount"]
        window_start = window_end + dt.timedelta(days=1)
    return counts


def demo_commits(start, end):
    rng = random.Random(42)
    counts = {}
    day = start
    while day <= end:
        weekend = day.weekday() >= 5
        if rng.random() < (0.35 if weekend else 0.8):
            counts[day] = int(rng.expovariate(0.25)) + 1
        day += dt.timedelta(days=1)
    return counts


def streaks(counts, start, end):
    longest = run = 0
    day = start
    while day <= end:
        run = run + 1 if counts.get(day, 0) else 0
        longest = max(longest, run)
        day += dt.timedelta(days=1)
    # The current streak survives a quiet "today" so it doesn't reset each morning.
    current = 0
    day = end if counts.get(end, 0) else end - dt.timedelta(days=1)
    while day >= start and counts.get(day, 0):
        current += 1
        day -= dt.timedelta(days=1)
    return current, longest


def thresholds(counts):
    """Split active days into four buckets by quartile."""
    values = sorted(v for v in counts.values() if v)
    if not values:
        return [1, 2, 3, 4]
    q = [values[min(len(values) - 1, int(len(values) * p))] for p in (0.25, 0.5, 0.75)]
    return [1, max(q[0], 1), max(q[1], q[0] + 1), max(q[2], q[1] + 2)]


def level(n, t):
    if n <= 0:
        return 0
    return sum(n >= x for x in t)


def render(user, counts, end, theme, weeks, period):
    c = THEMES[theme]
    step = min(GRID_WIDTH // weeks, MAX_STEP)
    gap = max(3, step // 7)
    cell = step - gap
    radius = max(2, cell // 6)
    # The grid ends on the Saturday of the current week, GitHub-style (Sun-Sat columns).
    last_col_sunday = end - dt.timedelta(days=(end.weekday() + 1) % 7)
    first_sunday = last_col_sunday - dt.timedelta(weeks=weeks - 1)
    start = first_sunday

    total = sum(v for d, v in counts.items() if start <= d <= end)
    active = sum(1 for d, v in counts.items() if start <= d <= end and v)
    best_day, best = max(((d, v) for d, v in counts.items() if start <= d <= end),
                         key=lambda x: x[1], default=(None, 0))
    current, longest = streaks(counts, start, end)
    t = thresholds(counts)

    width = LEFT + GRID_WIDTH + 20
    height = TOP + 7 * step + 44

    out = [
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" '
        f'viewBox="0 0 {width} {height}" font-family="-apple-system,BlinkMacSystemFont,'
        f'Segoe UI,Helvetica,Arial,sans-serif">',
        f'<rect x="0.5" y="0.5" width="{width - 1}" height="{height - 1}" rx="8" '
        f'fill="{c["bg"]}" stroke="{c["border"]}"/>',
        f'<text x="{LEFT}" y="28" font-size="15" font-weight="600" fill="{c["text"]}">'
        f"{user}&#8217;s commits per day &#183; last {period}</text>",
    ]

    stats = [
        (f"{total:,}", "commits"),
        (f"{active}", "active days"),
        (f"{best}", "best day"),
        (f"{current}", "current streak"),
        (f"{longest}", "longest streak"),
    ]
    x = LEFT
    for value, label in stats:
        out.append(f'<text x="{x}" y="54" font-size="12" fill="{c["muted"]}">'
                   f'<tspan font-weight="600" fill="{c["text"]}">{value}</tspan> {label}</text>')
        x += int(7.5 * (len(value) + len(label) + 1)) + 28

    # Month labels
    month_starts = [w for w in range(weeks)
                    if w == 0 or (first_sunday + dt.timedelta(weeks=w)).month
                    != (first_sunday + dt.timedelta(weeks=w - 1)).month]
    # Drop the partial first month's label if it would crowd the next one.
    if len(month_starts) > 1 and month_starts[1] - month_starts[0] < 3:
        month_starts.pop(0)
    for w in month_starts:
        if w < weeks - 2:
            sunday = first_sunday + dt.timedelta(weeks=w)
            out.append(f'<text x="{LEFT + w * step}" y="{TOP - 8}" font-size="10" '
                       f'fill="{c["muted"]}">{sunday.strftime("%b")}</text>')

    for row, name in ((1, "Mon"), (3, "Wed"), (5, "Fri")):
        out.append(f'<text x="{LEFT - 8}" y="{TOP + row * step + cell / 2 + 4}" font-size="10" '
                   f'text-anchor="end" fill="{c["muted"]}">{name}</text>')

    for w in range(weeks):
        for d in range(7):
            day = first_sunday + dt.timedelta(weeks=w, days=d)
            if day > end:
                continue
            n = counts.get(day, 0)
            plural = "commit" if n == 1 else "commits"
            out.append(
                f'<rect x="{LEFT + w * step}" y="{TOP + d * step}" width="{cell}" height="{cell}" '
                f'rx="{radius}" fill="{c["scale"][level(n, t)]}">'
                f"<title>{n} {plural} on {day:%a %d %b %Y}</title></rect>"
            )

    # Legend
    ly = TOP + 7 * step + 18
    lx = width - 20 - 5 * LEGEND_STEP - 34
    out.append(f'<text x="{lx - 6}" y="{ly + LEGEND_CELL - 2}" font-size="10" text-anchor="end" '
               f'fill="{c["muted"]}">Less</text>')
    for i, color in enumerate(c["scale"]):
        out.append(f'<rect x="{lx + i * LEGEND_STEP}" y="{ly}" width="{LEGEND_CELL}" height="{LEGEND_CELL}" '
                   f'rx="2" fill="{color}"/>')
    out.append(f'<text x="{lx + 5 * LEGEND_STEP + 3}" y="{ly + LEGEND_CELL - 2}" font-size="10" '
               f'fill="{c["muted"]}">More</text>')
    if best_day:
        out.append(f'<text x="{LEFT}" y="{ly + LEGEND_CELL - 2}" font-size="10" fill="{c["muted"]}">'
                   f"Busiest day: {best_day:%d %b %Y} &#183; updated {end:%d %b %Y}</text>")

    out.append("</svg>")
    return "\n".join(out)


def main():
    p = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    p.add_argument("--user", default=os.environ.get("GITHUB_USER", "kelvinpurdom"))
    p.add_argument("--out-dir", default="assets")
    p.add_argument("--months", type=int, default=6, help="how far back to show (1-12)")
    p.add_argument("--demo", action="store_true", help="use random data instead of the API")
    args = p.parse_args()

    end = dt.datetime.now(dt.timezone.utc).date()
    months = max(1, min(args.months, 12))
    weeks = math.ceil(months * 30.44 / 7)
    period = f"{months} months" if months > 1 else "month"
    if months == 12:
        weeks, period = 53, "year"
    start = end - dt.timedelta(weeks=weeks)

    if args.demo:
        counts = demo_commits(start, end)
    else:
        token = os.environ.get("GH_TOKEN") or os.environ.get("GITHUB_TOKEN")
        if not token:
            sys.exit("Set GITHUB_TOKEN (or GH_TOKEN), or pass --demo")
        counts = fetch_commits(args.user, token, start, end)

    os.makedirs(args.out_dir, exist_ok=True)
    for theme in THEMES:
        path = os.path.join(args.out_dir, f"commit-heatmap-{theme}.svg")
        with open(path, "w", encoding="utf-8") as f:
            f.write(render(args.user, counts, end, theme, weeks, period))
        print(f"wrote {path}")


if __name__ == "__main__":
    main()
