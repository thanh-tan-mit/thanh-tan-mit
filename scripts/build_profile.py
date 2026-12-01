#!/usr/bin/env python3
"""Draw the watchlist card and refresh the generated parts of README.md.

Data sources (all public):
  - blog posts:      https://thanhtanmit.com/feed.xml
  - solved problems: a local checkout of thanh-tan-mit/competitive-programming
                     (first commit date of each <folder>/<folder>.cpp)
  - public repos:    GitHub REST API

Usage:
    python3 scripts/build_profile.py --cp-dir .cp
Standard library only, so the workflow needs no pip install.
"""

import argparse
import json
import os
import re
import subprocess
import urllib.request
import xml.etree.ElementTree as ET
from datetime import date, datetime, timedelta, timezone
from email.utils import parsedate_to_datetime
from html import escape
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
README = ROOT / "README.md"
ASSETS = ROOT / "assets"
LOGIN = "thanh-tan-mit"
FEED_URL = "https://thanhtanmit.com/feed.xml"
ICT = timezone(timedelta(hours=7))
WEEKS = 12
LATEST_POSTS = 5

THEMES = {
    "dark": {
        "bg": "#0d1117", "panel": "#161b22", "line": "#30363d", "text": "#e6edf3",
        "muted": "#8b949e", "accent": "#e3b341", "up": "#3fb950", "flat": "#6e7681",
        "bar": "#3fb950", "bar_off": "#21262d",
    },
    "light": {
        "bg": "#ffffff", "panel": "#f6f8fa", "line": "#d0d7de", "text": "#1f2328",
        "muted": "#59636e", "accent": "#9a6700", "up": "#1a7f37", "flat": "#8c959f",
        "bar": "#1a7f37", "bar_off": "#eaeef2",
    },
}

PROFILE_LINES = [
    ("role", "backend engineer, mostly Go"),
    ("domain", "fintech, trading systems"),
    ("cares", "idempotency, reconciliation"),
    ("lately", "C++ problems, writing"),
    ("blog", "thanhtanmit.com"),
]


def fetch(url):
    headers = {"User-Agent": "profile-card-builder"}
    token = os.environ.get("GITHUB_TOKEN")
    if token and "api.github.com" in url:
        headers["Authorization"] = f"Bearer {token}"
    request = urllib.request.Request(url, headers=headers)
    with urllib.request.urlopen(request, timeout=20) as response:
        return response.read()


def list_posts():
    root = ET.fromstring(fetch(FEED_URL))
    posts = []
    for item in root.iter("item"):
        published = parsedate_to_datetime(item.findtext("pubDate")).astimezone(ICT).date()
        posts.append({
            "title": (item.findtext("title") or "").strip(),
            "link": (item.findtext("link") or "").strip(),
            "date": published,
        })
    posts.sort(key=lambda p: p["date"], reverse=True)
    return posts


def list_solved_dates(cp_dir):
    """One date per problem. `x_optimize` folders are a second take on `x`."""
    first_seen = {}
    for folder in sorted(Path(cp_dir).iterdir()):
        source = folder / f"{folder.name}.cpp"
        if not folder.is_dir() or not source.exists():
            continue
        log = subprocess.run(
            ["git", "-C", str(cp_dir), "log", "--diff-filter=A", "--format=%as", "--", folder.name],
            capture_output=True, text=True, check=True,
        ).stdout.split()
        added = date.fromisoformat(log[-1]) if log else date.today()
        problem = re.sub(r"_optimize$", "", folder.name)
        first_seen[problem] = min(added, first_seen.get(problem, added))
    return sorted(first_seen.values())


def count_public_repos():
    return json.loads(fetch(f"https://api.github.com/users/{LOGIN}"))["public_repos"]


def count_weekly(dates, today):
    start = today - timedelta(days=today.weekday()) - timedelta(weeks=WEEKS - 1)
    counts = [0] * WEEKS
    for day in dates:
        index = (day - start).days // 7
        if 0 <= index < WEEKS:
            counts[index] += 1
    return counts


def draw_bars(counts, x, y, width, height, theme):
    peak = max(counts) or 1
    gap = 3
    bar_width = (width - gap * (len(counts) - 1)) / len(counts)
    parts = []
    for i, value in enumerate(counts):
        bar_height = max(2, height * value / peak) if value else 2
        color = theme["bar"] if value else theme["bar_off"]
        bx = x + i * (bar_width + gap)
        parts.append(
            f'<rect x="{bx:.1f}" y="{y + height - bar_height:.1f}" width="{bar_width:.1f}" '
            f'height="{bar_height:.1f}" rx="1.5" fill="{color}"/>'
        )
    return "".join(parts)


def draw_card(theme_name, rows, today):
    t = THEMES[theme_name]
    width, height = 860, 270
    mono = "ui-monospace,SFMono-Regular,Menlo,Consolas,monospace"
    out = [
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" '
        f'viewBox="0 0 {width} {height}" role="img" aria-label="Tan Huynh profile card">',
        f'<style>text{{font-family:{mono};}}</style>',
        f'<rect x="0.5" y="0.5" width="{width - 1}" height="{height - 1}" rx="12" fill="{t["bg"]}" stroke="{t["line"]}"/>',
        # title bar
        f'<circle cx="24" cy="24" r="5" fill="#ff5f57"/><circle cx="42" cy="24" r="5" fill="#febc2e"/>'
        f'<circle cx="60" cy="24" r="5" fill="#28c840"/>',
        f'<text x="80" y="28" font-size="12" fill="{t["muted"]}">tan@mit: ~/watchlist</text>',
        f'<text x="{width - 24}" y="28" font-size="12" fill="{t["muted"]}" text-anchor="end">'
        f'updated {today.isoformat()} ICT</text>',
        f'<line x1="0" y1="44" x2="{width}" y2="44" stroke="{t["line"]}"/>',
        # left: who
        f'<text x="28" y="84" font-size="24" font-weight="700" fill="{t["text"]}">Tan Huynh</text>',
        f'<text x="28" y="106" font-size="13" fill="{t["accent"]}">Huỳnh Thanh Tân · Vietnam</text>',
    ]
    for i, (key, value) in enumerate(PROFILE_LINES):
        y = 140 + i * 22
        out.append(f'<text x="28" y="{y}" font-size="13" fill="{t["muted"]}">{key}</text>')
        out.append(f'<text x="100" y="{y}" font-size="13" fill="{t["text"]}">{escape(value)}</text>')
    # right: watchlist
    px, py, pw, ph = 420, 62, 416, 188
    out.append(f'<rect x="{px}" y="{py}" width="{pw}" height="{ph}" rx="8" fill="{t["panel"]}" stroke="{t["line"]}"/>')
    header_y = py + 26
    cols = {"sym": px + 18, "last": px + 128, "chg": px + 196, "spark": px + 252}
    for label, x, anchor in (("SYMBOL", cols["sym"], "start"), ("LAST", cols["last"], "end"),
                             (f"{WEEKS}W", cols["chg"], "end"), (f"PER WEEK, {WEEKS}W", cols["spark"], "start")):
        out.append(f'<text x="{x}" y="{header_y}" font-size="11" fill="{t["muted"]}" text-anchor="{anchor}">{label}</text>')
    out.append(f'<line x1="{px + 12}" y1="{header_y + 10}" x2="{px + pw - 12}" y2="{header_y + 10}" stroke="{t["line"]}"/>')
    for i, row in enumerate(rows):
        y = header_y + 44 + i * 44
        change = row["change"]
        if change is None:
            chg_text, chg_color = "--", t["flat"]
        elif change > 0:
            chg_text, chg_color = f"▲ +{change}", t["up"]
        else:
            chg_text, chg_color = "0", t["flat"]
        out.append(f'<text x="{cols["sym"]}" y="{y}" font-size="14" font-weight="700" fill="{t["text"]}">{row["symbol"]}</text>')
        out.append(f'<text x="{cols["sym"]}" y="{y + 15}" font-size="10" fill="{t["muted"]}">{escape(row["note"])}</text>')
        out.append(f'<text x="{cols["last"]}" y="{y}" font-size="14" fill="{t["text"]}" text-anchor="end">{row["last"]}</text>')
        out.append(f'<text x="{cols["chg"]}" y="{y}" font-size="12" fill="{chg_color}" text-anchor="end">{chg_text}</text>')
        if row["weekly"] is not None:
            out.append(draw_bars(row["weekly"], cols["spark"], y - 20, 146, 24, t))
        else:
            out.append(f'<text x="{cols["spark"]}" y="{y}" font-size="11" fill="{t["muted"]}">public only</text>')
    out.append("</svg>")
    return "\n".join(out)


def render_posts(posts):
    lines = []
    for post in posts[:LATEST_POSTS]:
        title = post["title"].replace("|", "-").replace("[", "(").replace("]", ")")
        lines.append(f"- [{title}]({post['link']}) <sub>{post['date'].strftime('%d %b %Y')}</sub>")
    return "\n".join(lines)


def replace_block(text, name, body):
    start, end = f"<!-- {name}:start -->", f"<!-- {name}:end -->"
    pattern = re.compile(re.escape(start) + r".*?" + re.escape(end), re.S)
    if not pattern.search(text):
        raise SystemExit(f"README.md is missing the {name} markers")
    return pattern.sub(lambda _: f"{start}\n{body}\n{end}", text)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--cp-dir", required=True, help="checkout of competitive-programming")
    args = parser.parse_args()

    today = datetime.now(ICT).date()
    posts = list_posts()
    solved = list_solved_dates(args.cp_dir)
    repos = count_public_repos()

    post_weekly = count_weekly([p["date"] for p in posts], today)
    solved_weekly = count_weekly(solved, today)
    rows = [
        {"symbol": "SOLVED", "note": "C++ problems", "last": len(solved),
         "change": sum(solved_weekly), "weekly": solved_weekly},
        {"symbol": "POSTS", "note": "on thanhtanmit.com", "last": len(posts),
         "change": sum(post_weekly), "weekly": post_weekly},
        {"symbol": "REPOS", "note": "public on GitHub", "last": repos,
         "change": None, "weekly": None},
    ]

    ASSETS.mkdir(exist_ok=True)
    for theme in THEMES:
        (ASSETS / f"card-{theme}.svg").write_text(draw_card(theme, rows, today), encoding="utf-8")

    text = README.read_text(encoding="utf-8")
    text = replace_block(text, "posts", render_posts(posts))
    text = re.sub(r"badge/solved-\d+-", f"badge/solved-{len(solved)}-", text)
    README.write_text(text, encoding="utf-8")
    print(f"solved={len(solved)} posts={len(posts)} repos={repos}")


if __name__ == "__main__":
    main()
