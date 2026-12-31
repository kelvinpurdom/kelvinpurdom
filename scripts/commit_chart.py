#!/usr/bin/env python3
"""Generate an animated SVG line chart of commits per week for a GitHub user.

Pulls commit counts from the GitHub GraphQL API for the last few weeks (12 by
default) and writes one SVG for use in a profile README.

Usage:
    GITHUB_TOKEN=... python scripts/commit_chart.py --user kelvinpurdom
    python scripts/commit_chart.py --demo   # random data, no token needed

Only the Python standard library is used.
"""

import argparse
import base64
import datetime as dt
import json
import os
import pathlib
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

FONT_FILE = pathlib.Path(__file__).with_name("league-spartan-600.woff2")

BG = "#12351F"
LINE = "#ACDFBE"
TEXT = "#FFFFFF"
MUTED = "#B7CFBF"

WIDTH, HEIGHT = 1200, 400
LEFT, RIGHT, TOP, BOTTOM = 84, 1130, 120, 330
CYCLE = 14  # seconds between redraws


def graphql(token, variables):
    req = urllib.request.Request(
        API_URL,
        data=json.dumps({"query": QUERY, "variables": variables}).encode(),
        headers={
            "Authorization": f"bearer {token}",
            "Content-Type": "application/json",
            "User-Agent": "commit-chart",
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


def weekly_totals(counts, end, weeks):
    """Return [(last day of week, commits)] for rolling 7-day weeks ending on `end`."""
    out = []
    for back in range(weeks - 1, -1, -1):
        last = end - dt.timedelta(weeks=back)
        out.append((last, sum(counts.get(last - dt.timedelta(days=i), 0) for i in range(7))))
    return out


def axis_step(top):
    """Smallest round step that covers `top` in at most four intervals."""
    step = 1
    while True:
        for m in (1, 2, 5):
            if step * m * 4 >= top:
                return step * m
        step *= 10


def short(day):
    return f"{day.day} {day:%b}"


def render(counts, end, weeks):
    data = weekly_totals(counts, end, weeks)
    values = [v for _, v in data]
    start = end - dt.timedelta(days=7 * weeks - 1)
    active = sum(1 for d, v in counts.items() if start <= d <= end and v)
    total = sum(values)

    step = axis_step(max(values))
    ymax = step * max(1, -(-max(values) // step))
    points = [
        (LEFT + i * (RIGHT - LEFT) / (weeks - 1), BOTTOM - v / ymax * (BOTTOM - TOP))
        for i, v in enumerate(values)
    ]
    path = "M" + " L".join(f"{x:.1f} {y:.1f}" for x, y in points)
    font = base64.b64encode(FONT_FILE.read_bytes()).decode()
    label = f"{total} commits in the last {weeks} weeks, {values[-1]} in the latest week"

    out = [
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{WIDTH}" height="{HEIGHT}" '
        f'viewBox="0 0 {WIDTH} {HEIGHT}" role="img" aria-label="{label}"><title>{label}</title>',
        f"""<style>
@font-face{{font-family:LS;src:url(data:font/woff2;base64,{font}) format("woff2")}}
text{{font-family:LS,'League Spartan',Verdana,sans-serif;font-weight:600}}
.plot{{animation:fade {CYCLE}s linear infinite}}
.cover{{transform:translateX({WIDTH}px);animation:draw {CYCLE}s ease-in-out infinite}}
.pulse{{transform-box:fill-box;transform-origin:center;animation:pulse 3.5s ease-out infinite}}
@keyframes fade{{0%,96%{{opacity:1}}99.5%,100%{{opacity:0}}}}
@keyframes draw{{0%{{transform:none}}24%,100%{{transform:translateX({WIDTH}px)}}}}
@keyframes pulse{{0%{{transform:none;opacity:.7}}60%,100%{{transform:scale(2.6);opacity:0}}}}
@media (prefers-reduced-motion:reduce){{.plot,.cover,.pulse{{animation:none}}}}
</style>""",
        f'<defs><linearGradient id="a" x1="0" y1="0" x2="0" y2="1"><stop stop-color="{LINE}" '
        f'stop-opacity=".45"/><stop offset="1" stop-color="{LINE}" stop-opacity="0"/></linearGradient></defs>',
        f'<rect width="{WIDTH}" height="{HEIGHT}" rx="14" fill="{BG}"/>',
        f'<text x="40" y="58" font-size="30" fill="{TEXT}">Commits per week</text>',
        f'<text x="1160" y="57" font-size="23" text-anchor="end" fill="{MUTED}">'
        f'<tspan fill="{TEXT}">{total:,}</tspan> commits · <tspan fill="{TEXT}">{active}</tspan> active days'
        f" · last {weeks} weeks</text>",
        '<g class="plot">',
        f'<path d="{path} L{RIGHT} {BOTTOM} L{LEFT} {BOTTOM}Z" fill="url(#a)"/>',
        f'<path d="{path}" fill="none" stroke="{LINE}" stroke-width="4" stroke-linejoin="round" '
        'stroke-linecap="round"/>',
    ]
    last = weeks - 1
    best = max(range(weeks), key=lambda i: (values[i], i))
    for i, (x, y) in enumerate(points):
        if i == last:
            out.append(f'<circle class="pulse" cx="{x:.1f}" cy="{y:.1f}" r="9" fill="{LINE}"/>')
        out.append(f'<circle cx="{x:.1f}" cy="{y:.1f}" r="{9 if i in (best, last) else 6}" fill="{LINE}" '
                   f'stroke="{BG}" stroke-width="3"/>')
    for i in sorted({best, last}):
        x, y = points[i]
        out.append(f'<text x="{x:.1f}" y="{y - 18:.1f}" font-size="26" text-anchor="middle" '
                   f'fill="{TEXT}">{values[i]}</text>')
    # A panel in the background colour slides away to reveal the line.
    out.append(f'<rect class="cover" x="{LEFT - 14}" y="{TOP - 48}" width="{WIDTH}" '
               f'height="{BOTTOM - TOP + 64}" fill="{BG}"/></g>')

    for v in range(0, ymax + 1, step):
        y = BOTTOM - v / ymax * (BOTTOM - TOP)
        out.append(f'<path d="M{LEFT} {y:.1f}H{RIGHT}" stroke="{LINE}" stroke-opacity=".16" stroke-width="1.5"/>')
        out.append(f'<text x="{LEFT - 22}" y="{y + 7:.1f}" font-size="20" text-anchor="end" fill="{MUTED}">{v}</text>')
    every = max(1, -(-weeks // 6))
    for i, (day, _) in enumerate(data):
        if (last - i) % every == 0:
            out.append(f'<text x="{points[i][0]:.1f}" y="{BOTTOM + 38}" font-size="20" text-anchor="middle" '
                       f'fill="{MUTED}">{short(day)}</text>')
    out.append("</svg>")
    return "\n".join(out) + "\n"


def main():
    p = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    p.add_argument("--user", default=os.environ.get("GITHUB_USER", "kelvinpurdom"))
    p.add_argument("--out", default="assets/commit-chart.svg")
    p.add_argument("--weeks", type=int, default=12, help="how far back to show (4-52)")
    p.add_argument("--demo", action="store_true", help="use random data instead of the API")
    args = p.parse_args()

    end = dt.datetime.now(dt.timezone.utc).date()
    weeks = max(4, min(args.weeks, 52))
    start = end - dt.timedelta(days=7 * weeks - 1)

    if args.demo:
        counts = demo_commits(start, end)
    else:
        token = os.environ.get("GH_TOKEN") or os.environ.get("GITHUB_TOKEN")
        if not token:
            sys.exit("Set GITHUB_TOKEN (or GH_TOKEN), or pass --demo")
        counts = fetch_commits(args.user, token, start, end)

    os.makedirs(os.path.dirname(args.out) or ".", exist_ok=True)
    with open(args.out, "w", encoding="utf-8") as f:
        f.write(render(counts, end, weeks))
    print(f"wrote {args.out}")


if __name__ == "__main__":
    main()
