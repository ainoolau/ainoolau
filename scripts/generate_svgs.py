#!/usr/bin/env python3
"""
Generates animated neon-pink GitHub Profile README SVGs (Dark & Light modes)
for Hazel Bernardo (@ainoolau), powered by live GitHub GraphQL metrics.
"""

from __future__ import annotations

import json
import math
import os
import sys
import urllib.request
from datetime import datetime, timezone
from html import escape
from pathlib import Path

USERNAME = "ainoolau"
ROOT = Path(__file__).resolve().parent.parent
ASSETS = ROOT / "assets"

THEMES = {
    "dark": {
        "bg": "#0d1117",
        "card": "#13171e",
        "card_alt": "#171c25",
        "border": "#2a333d",
        "border_accent": "#5c2139",
        "text": "#E5D4CB",
        "text_strong": "#FFF5F0",
        "text_muted": "#8b98a5",
        "slate": "#36434A",
        "pink": "#FF4777",
        "pink_bright": "#FF7AA2",
        "pink_mid": "#D6285B",
        "pink_dim": "#6E1D39",
        "pink_subtle": "#2b1622",
        "empty_sq": "#1d242d",
        "ramp": ["#1d242d", "#521a30", "#8f2149", "#d6285b", "#ff4777"],
        "lang_palette": ["#FF4777", "#FF85A8", "#E5D4CB", "#A8325C", "#5E727D"],
    },
    "light": {
        "bg": "#ffffff",
        "card": "#faf7f5",
        "card_alt": "#f3ece8",
        "border": "#dfd2cb",
        "border_accent": "#f3b3c4",
        "text": "#36434A",
        "text_strong": "#1e272c",
        "text_muted": "#667680",
        "slate": "#36434A",
        "pink": "#E62E63",
        "pink_bright": "#FF4777",
        "pink_mid": "#C41E50",
        "pink_dim": "#F5B8C8",
        "pink_subtle": "#fde8ee",
        "empty_sq": "#ece3de",
        "ramp": ["#ece3de", "#f9c2d1", "#f585a4", "#ff4777", "#c41e50"],
        "lang_palette": ["#E62E63", "#FF7AA2", "#36434A", "#9E3B5E", "#99A6AD"],
    },
}

# 5x7 crisp pixel font for "HAZEL"
PIXEL_FONT = {
    "H": [
        "10001",
        "10001",
        "10001",
        "11111",
        "10001",
        "10001",
        "10001",
    ],
    "A": [
        "01110",
        "10001",
        "10001",
        "11111",
        "10001",
        "10001",
        "10001",
    ],
    "Z": [
        "11111",
        "00001",
        "00010",
        "00100",
        "01000",
        "10000",
        "11111",
    ],
    "E": [
        "11111",
        "10000",
        "10000",
        "11110",
        "10000",
        "10000",
        "11111",
    ],
    "L": [
        "10000",
        "10000",
        "10000",
        "10000",
        "10000",
        "10000",
        "11111",
    ],
}

GRAPHQL_QUERY = """
query($login: String!) {
  user(login: $login) {
    name
    followers { totalCount }
    repositories(first: 100, ownerAffiliations: OWNER, isFork: false) {
      totalCount
      nodes {
        name
        stargazerCount
        isPrivate
        languages(first: 10, orderBy: {field: SIZE, direction: DESC}) {
          edges {
            size
            node { name color }
          }
        }
      }
    }
    pullRequests { totalCount }
    issues { totalCount }
    contributionsCollection {
      totalCommitContributions
      restrictedContributionsCount
      totalPullRequestContributions
      totalIssueContributions
      contributionCalendar {
        totalContributions
        weeks {
          contributionDays {
            date
            contributionCount
          }
        }
      }
    }
  }
}
"""


def fetch_github_data() -> dict:
    # Allow offline generation from a local snapshot JSON file
    snapshot = os.environ.get("GITHUB_DATA_JSON")
    if snapshot and Path(snapshot).is_file():
        raw = json.loads(Path(snapshot).read_text(encoding="utf-8"))
        return raw["data"]["user"] if "data" in raw else raw

    token = os.environ.get("GITHUB_TOKEN") or os.environ.get("GH_TOKEN")
    if not token:
        raise RuntimeError("GITHUB_TOKEN or GITHUB_DATA_JSON is required")

    payload = json.dumps({"query": GRAPHQL_QUERY, "variables": {"login": USERNAME}}).encode("utf-8")
    req = urllib.request.Request(
        "https://api.github.com/graphql",
        data=payload,
        headers={
            "Authorization": f"bearer {token}",
            "Content-Type": "application/json",
            "User-Agent": "ainoolau-readme-generator",
        },
        method="POST",
    )
    with urllib.request.urlopen(req, timeout=20) as resp:
        data = json.loads(resp.read().decode("utf-8"))
    if "errors" in data:
        raise RuntimeError(f"GraphQL errors: {data['errors']}")
    return data["data"]["user"]


def compute_metrics(user: dict) -> dict:
    cc = user["contributionsCollection"]
    cal = cc["contributionCalendar"]
    weeks = cal["weeks"]
    days = [d for w in weeks for d in w["contributionDays"]]

    # Streaks
    longest_streak = 0
    cur = 0
    for d in days:
        if d["contributionCount"] > 0:
            cur += 1
            longest_streak = max(longest_streak, cur)
        else:
            cur = 0

    # Current streak (allowing today to be 0 if yesterday had activity)
    current_streak = 0
    idx = len(days) - 1
    if idx >= 0 and days[idx]["contributionCount"] == 0:
        idx -= 1
    while idx >= 0 and days[idx]["contributionCount"] > 0:
        current_streak += 1
        idx -= 1

    # Public languages & stars
    lang_bytes: dict[str, int] = {}
    stars = 0
    public_repos = 0
    for repo in user["repositories"]["nodes"]:
        if repo.get("isPrivate"):
            continue
        public_repos += 1
        stars += repo.get("stargazerCount", 0)
        for edge in repo.get("languages", {}).get("edges", []):
            lname = edge["node"]["name"]
            lang_bytes[lname] = lang_bytes.get(lname, 0) + edge["size"]

    total_bytes = sum(lang_bytes.values()) or 1
    sorted_langs = sorted(lang_bytes.items(), key=lambda x: x[1], reverse=True)
    top_langs = []
    other_bytes = 0
    for i, (lname, sz) in enumerate(sorted_langs):
        if i < 4:
            top_langs.append((lname, sz / total_bytes * 100.0))
        else:
            other_bytes += sz
    if other_bytes > 0:
        top_langs.append(("Other", other_bytes / total_bytes * 100.0))

    commits = cc.get("totalCommitContributions", 0) + cc.get("restrictedContributionsCount", 0)
    return {
        "commits": commits,
        "contributions": cal.get("totalContributions", 0),
        "prs": user["pullRequests"]["totalCount"],
        "issues": user["issues"]["totalCount"],
        "stars": stars,
        "public_repos": public_repos,
        "followers": user["followers"]["totalCount"],
        "current_streak": current_streak,
        "longest_streak": longest_streak,
        "weeks": weeks,
        "top_langs": top_langs,
    }


FONT_MONO = "'JetBrains Mono', 'Fira Code', 'Cascadia Code', ui-monospace, SFMono-Regular, Menlo, Monaco, Consolas, monospace"
FONT_SANS = "'Inter', -apple-system, BlinkMacSystemFont, 'Segoe UI', Helvetica, Arial, sans-serif"


def svg_wrap(w: int, h: int, body: str, styles: str = "", defs: str = "") -> str:
    return (
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{w}" height="{h}" viewBox="0 0 {w} {h}" fill="none">\n'
        f"  <defs>\n{defs}\n  </defs>\n"
        f"  <style>\n{styles}\n  </style>\n"
        f"{body}\n"
        f"</svg>\n"
    )


def glow_defs(t: dict, mode: str) -> str:
    opacity = "0.55" if mode == "dark" else "0.22"
    return f"""    <filter id="neon" x="-30%" y="-30%" width="160%" height="160%">
      <feGaussianBlur stdDeviation="2.6" result="blur"/>
      <feFlood flood-color="{t['pink']}" flood-opacity="{opacity}" result="color"/>
      <feComposite in="color" in2="blur" operator="in" result="glow"/>
      <feMerge>
        <feMergeNode in="glow"/>
        <feMergeNode in="SourceGraphic"/>
      </feMerge>
    </filter>
    <linearGradient id="pinkGrad" x1="0" y1="0" x2="1" y2="1">
      <stop offset="0%" stop-color="{t['pink_bright']}"/>
      <stop offset="100%" stop-color="{t['pink']}"/>
    </linearGradient>"""


def generate_hero(mode: str) -> str:
    t = THEMES[mode]
    w, h = 860, 214

    # Decorative background matrix squares (subtle ambient grid across the card)
    bg_squares = []
    cols, rows = 49, 11
    start_x, start_y, cell, gap = 22, 18, 11, 6
    for r in range(rows):
        for c in range(cols):
            # Subtle pseudo-random density concentrated slightly towards right
            seed = (r * 31 + c * 17 + r * c * 7) % 29
            if c > 30 and seed < 10:
                fill = t["ramp"][2] if seed < 3 else t["ramp"][1]
                op = "0.42" if mode == "dark" else "0.35"
            elif seed < 4:
                fill = t["empty_sq"]
                op = "0.55" if mode == "dark" else "0.45"
            else:
                continue
            x = start_x + c * (cell + gap)
            y = start_y + r * (cell + gap)
            delay = round(((c * 0.04) + (r * 0.09)) % 3.2, 2)
            bg_squares.append(
                f'  <rect x="{x}" y="{y}" width="{cell}" height="{cell}" rx="2.2" fill="{fill}" opacity="{op}" class="amb" style="animation-delay:{delay}s"/>'
            )

    # Pixel wordmark "HAZEL" built from glowing neon-pink contribution squares
    word = "HAZEL"
    sq, sp = 11, 3
    letter_gap = 12
    letter_w = 5 * sq + 4 * sp  # 67
    ox, oy = 38, 34
    word_rects = []
    for li, ch in enumerate(word):
        grid = PIXEL_FONT[ch]
        lx = ox + li * (letter_w + letter_gap)
        for r, row in enumerate(grid):
            for c, bit in enumerate(row):
                if bit == "1":
                    px = lx + c * (sq + sp)
                    py = oy + r * (sq + sp)
                    # Gradient shading by row for vibrant neon depth
                    if r <= 1:
                        fill = t["pink_bright"]
                    elif r <= 4:
                        fill = t["pink"]
                    else:
                        fill = t["pink_mid"]
                    delay = round((li * 0.14) + (r * 0.04) + (c * 0.03), 2)
                    word_rects.append(
                        f'  <rect x="{px}" y="{py}" width="{sq}" height="{sq}" rx="2.5" fill="{fill}" class="px" style="animation-delay:{delay}s"/>'
                    )

    # Right-side crisp terminal badge (no avatar!)
    styles = f"""    .mono {{ font-family: {FONT_MONO}; }}
    .sans {{ font-family: {FONT_SANS}; }}
    .px {{ animation: neonShimmer 3.8s ease-in-out infinite; }}
    .amb {{ animation: ambPulse 5.2s ease-in-out infinite; }}
    .cursor {{ animation: blink 1.1s steps(1) infinite; }}
    @keyframes neonShimmer {{
      0%, 100% {{ opacity: 1; }}
      50% {{ opacity: 0.72; }}
    }}
    @keyframes ambPulse {{
      0%, 100% {{ opacity: 0.22; }}
      50% {{ opacity: 0.62; }}
    }}
    @keyframes blink {{
      0%, 50% {{ opacity: 1; }}
      51%, 100% {{ opacity: 0; }}
    }}"""

    body = f"""  <rect x="0.5" y="0.5" width="{w-1}" height="{h-1}" rx="12" fill="{t['card']}" stroke="{t['border']}"/>
  <rect x="0.5" y="0.5" width="{w-1}" height="3" rx="1.5" fill="url(#pinkGrad)" opacity="0.9"/>
  <g>{''.join(bg_squares)}</g>
  <g filter="url(#neon)">{''.join(word_rects)}</g>

  <!-- Right subtle terminal metadata block -->
  <rect x="536" y="34" width="286" height="94" rx="8" fill="{t['card_alt']}" stroke="{t['border_accent']}" stroke-opacity="0.75"/>
  <circle cx="552" cy="50" r="3.5" fill="{t['pink']}"/>
  <circle cx="564" cy="50" r="3.5" fill="{t['text']}" opacity="0.5"/>
  <circle cx="576" cy="50" r="3.5" fill="{t['slate']}"/>
  <text x="594" y="54" class="mono" font-size="11" fill="{t['text_muted']}">ainoolau@github ~</text>
  <text x="552" y="78" class="mono" font-size="11.5" fill="{t['pink']}">$</text>
  <text x="566" y="78" class="mono" font-size="11.5" fill="{t['text_strong']}">whoami</text>
  <text x="552" y="96" class="mono" font-size="11.5" fill="{t['text']}">Hazel Bernardo · AI &amp; Backend</text>
  <text x="552" y="114" class="mono" font-size="11" fill="{t['text_muted']}">Java 21 · Python · RAG · SDD</text>
  <rect x="752" y="104" width="7" height="12" rx="1" fill="{t['pink']}" class="cursor"/>

  <!-- Bottom crisp tagline & credentials -->
  <text x="38" y="160" class="sans" font-size="15.5" font-weight="600" fill="{t['text_strong']}">Hazel Bernardo</text>
  <text x="172" y="160" class="mono" font-size="13" fill="{t['pink']}">@ainoolau</text>
  <text x="38" y="184" class="sans" font-size="13" fill="{t['text']}">AI Resident @ Instituto Eldorado &amp; UnB (Softex)  ·  ADS @ Unisinos '27  ·  NASA Space Apps Winner</text>"""

    return svg_wrap(w, h, body, styles=styles, defs=glow_defs(t, mode))


def generate_about(mode: str) -> str:
    t = THEMES[mode]
    w, h = 860, 260

    # Single-line crisp git log commits with neon-pink tag pills
    clean_commits = [
        ("a1f2026", "HEAD -> main", "AI Resident @ Eldorado & UnB (Softex) — RAG, multi-agent & deep learning"),
        ("9c8e401", "winner", "NASA Space Apps Challenge — Sonatlas NASA (Earth science sonification)"),
        ("7b3d119", "", "Ex-Resident Full-stack & Data — Instituto Eldorado / Apple Dev Academy"),
        ("5e4a820", "award", "PBL RBS Awardee — Java 21 & Spring Boot track @ Instituto Caldeira"),
        ("3d9c027", "", "Systems Analysis & Development @ Unisinos (2027) — Java, Python & SQL"),
        ("001init", "", "Off-duty: Spec-Driven Development (SDD), TFT & modded Minecraft"),
    ]
    y0 = 66
    step = 31
    rail_x = 34
    rows_svg = [
        f'  <line x1="{rail_x}" y1="{y0 - 4}" x2="{rail_x}" y2="{y0 - 4 + step * (len(clean_commits) - 1)}" stroke="{t["pink_dim"]}" stroke-width="2"/>'
    ]
    for i, (sha, tag, msg) in enumerate(clean_commits):
        y = y0 + i * step
        dot_fill = t["pink"] if i == 0 else t["card"]
        dot_stroke = t["pink"] if i <= 1 else t["pink_mid"]
        glow = ' filter="url(#neon)" class="head-dot"' if i == 0 else ""
        # Split on " — " for crisp contrast between headline and detail
        if " — " in msg:
            head, tail = msg.split(" — ", 1)
            msg_svg = f'<tspan font-weight="600" fill="{t["text_strong"]}">{escape(head)}</tspan><tspan fill="{t["text_muted"]}"> — {escape(tail)}</tspan>'
        elif ": " in msg:
            head, tail = msg.split(": ", 1)
            msg_svg = f'<tspan font-weight="600" fill="{t["text_strong"]}">{escape(head)}:</tspan><tspan fill="{t["text_muted"]}"> {escape(tail)}</tspan>'
        else:
            msg_svg = f'<tspan font-weight="600" fill="{t["text_strong"]}">{escape(msg)}</tspan>'

        tag_svg = ""
        msg_x = 114
        if tag:
            tw = len(tag) * 6.8 + 14
            tag_svg = (
                f'<rect x="{msg_x}" y="{y - 12}" width="{tw:.0f}" height="17" rx="4" fill="{t["pink_subtle"]}" stroke="{t["pink"]}" stroke-opacity="0.55"/>'
                f'<text x="{msg_x + 7}" y="{y}" class="mono" font-size="10.2" fill="{t["pink"]}">{escape(tag)}</text>'
            )
            msg_x += int(tw) + 10

        rows_svg.append(f"""  <g>
    <circle cx="{rail_x}" cy="{y - 4}" r="4.5" fill="{dot_fill}" stroke="{dot_stroke}" stroke-width="2"{glow}/>
    <text x="52" y="{y}" class="mono" font-size="11.5" fill="{t['pink_bright'] if i == 0 else t['pink']}">{sha}</text>
    {tag_svg}
    <text x="{msg_x}" y="{y}" class="sans" font-size="12.5">{msg_svg}</text>
  </g>""")

    styles = f"""    .mono {{ font-family: {FONT_MONO}; }}
    .sans {{ font-family: {FONT_SANS}; }}
    .head-dot {{ animation: headPulse 2.8s ease-in-out infinite; }}
    @keyframes headPulse {{
      0%, 100% {{ opacity: 1; }}
      50% {{ opacity: 0.55; }}
    }}"""

    body = f"""  <rect x="0.5" y="0.5" width="{w-1}" height="{h-1}" rx="12" fill="{t['card']}" stroke="{t['border']}"/>
  <rect x="24" y="20" width="9" height="9" rx="2" fill="{t['pink']}" filter="url(#neon)"/>
  <text x="41" y="29" class="mono" font-size="13" font-weight="700" fill="{t['text_strong']}">about</text>
  <text x="94" y="29" class="mono" font-size="11.5" fill="{t['text_muted']}">git log --graph --oneline</text>
  <line x1="24" y1="42" x2="{w-24}" y2="42" stroke="{t['border']}" stroke-opacity="0.7"/>
{''.join(rows_svg)}"""

    return svg_wrap(w, h, body, styles=styles, defs=glow_defs(t, mode))


def generate_stack(mode: str) -> str:
    t = THEMES[mode]
    w, h = 860, 144

    items = [
        ("Java 21", "JV", True, "Backend"),
        ("Spring Boot", "SB", True, "APIs"),
        ("Python", "PY", True, "AI / RAG"),
        ("TypeScript", "TS", False, "PWA / Web"),
        ("PostgreSQL", "PG", False, "Database"),
        ("Docker", "DK", False, "Containers"),
        ("Git", "GT", False, "VCS"),
        ("Figma", "FG", False, "UI / UX"),
    ]

    tiles = []
    start_x = 24
    tile_w = 94
    gap = 8.5
    tile_y = 54
    tile_h = 70

    for i, (name, abbr, core, role) in enumerate(items):
        x = start_x + i * (tile_w + gap)
        accent = t["pink"] if core else t["text"]
        badge_bg = t["pink_subtle"] if core else t["card"]
        badge_border = t["pink"] if core else t["border"]
        delay = round(0.06 * i, 2)
        tiles.append(f"""  <g class="tile" style="animation-delay:{delay}s">
    <rect x="{x:.1f}" y="{tile_y}" width="{tile_w}" height="{tile_h}" rx="9" fill="{t['card_alt']}" stroke="{t['border_accent'] if core else t['border']}"/>
    <rect x="{x + 31:.1f}" y="{tile_y + 10}" width="32" height="22" rx="5" fill="{badge_bg}" stroke="{badge_border}" stroke-opacity="0.75"/>
    <text x="{x + 47:.1f}" y="{tile_y + 25}" text-anchor="middle" class="mono" font-size="11" font-weight="700" fill="{accent}">{abbr}</text>
    <text x="{x + 47:.1f}" y="{tile_y + 48}" text-anchor="middle" class="sans" font-size="11.5" font-weight="600" fill="{t['text_strong']}">{escape(name)}</text>
    <text x="{x + 47:.1f}" y="{tile_y + 62}" text-anchor="middle" class="mono" font-size="9.2" fill="{t['text_muted']}">{escape(role)}</text>
  </g>""")

    styles = f"""    .mono {{ font-family: {FONT_MONO}; }}
    .sans {{ font-family: {FONT_SANS}; }}
    .tile {{ animation: subtleGlow 4.5s ease-in-out infinite; }}
    @keyframes subtleGlow {{
      0%, 100% {{ opacity: 1; }}
      50% {{ opacity: 0.88; }}
    }}"""

    body = f"""  <rect x="0.5" y="0.5" width="{w-1}" height="{h-1}" rx="12" fill="{t['card']}" stroke="{t['border']}"/>
  <rect x="24" y="20" width="9" height="9" rx="2" fill="{t['pink']}" filter="url(#neon)"/>
  <text x="41" y="29" class="mono" font-size="13" font-weight="700" fill="{t['text_strong']}">stack</text>
  <text x="94" y="29" class="mono" font-size="11.5" fill="{t['text_muted']}">ls ~/stack | wc -l</text>
  <text x="234" y="29" class="mono" font-size="11.5" font-weight="700" fill="{t['pink']}">{len(items)}</text>
  <line x1="24" y1="42" x2="{w-24}" y2="42" stroke="{t['border']}" stroke-opacity="0.7"/>
{''.join(tiles)}"""

    return svg_wrap(w, h, body, styles=styles, defs=glow_defs(t, mode))


def generate_stats(mode: str, m: dict) -> str:
    t = THEMES[mode]
    w, h = 860, 236
    left_w = 422
    right_x = 438
    right_w = 422

    # Left card: Stacked square bar chart (commits, contribs, PRs, issues, stars)
    bars = [
        ("CONTRIBS", m["contributions"]),
        ("COMMITS", m["commits"]),
        ("PRs", m["prs"]),
        ("ISSUES", m["issues"]),
        ("STARS", m["stars"]),
    ]
    max_val = max(v for _, v in bars) or 1
    max_rows = 8
    sq_w, sq_h, gap_y = 32, 9, 4
    base_y = 194

    bar_svg = []
    for bi, (label, val) in enumerate(bars):
        bx = 34 + bi * 76
        # Log-smoothed height so smaller metrics (like stars) still look crisp and intentional
        ratio = math.log1p(val) / math.log1p(max_val) if val > 0 else 0.0
        filled = max(1, round(ratio * max_rows)) if val > 0 else 0
        top_y = base_y - filled * (sq_h + gap_y) - 8

        for r in range(max_rows):
            sy = base_y - (r + 1) * (sq_h + gap_y)
            if r < filled:
                if r == filled - 1:
                    fill = t["pink_bright"]
                    gl = ' filter="url(#neon)"'
                elif r >= filled - 3:
                    fill = t["pink"]
                    gl = ""
                else:
                    fill = t["pink_mid"]
                    gl = ""
                delay = round(bi * 0.09 + r * 0.05, 2)
                bar_svg.append(
                    f'  <rect x="{bx}" y="{sy}" width="{sq_w}" height="{sq_h}" rx="2.2" fill="{fill}"{gl} class="bar" style="animation-delay:{delay}s"/>'
                )
            else:
                bar_svg.append(
                    f'  <rect x="{bx}" y="{sy}" width="{sq_w}" height="{sq_h}" rx="2.2" fill="{t["empty_sq"]}" opacity="0.55"/>'
                )

        bar_svg.append(
            f'  <text x="{bx + sq_w / 2:.1f}" y="{max(64, top_y)}" text-anchor="middle" class="mono" font-size="13" font-weight="700" fill="{t["text_strong"]}">{val}</text>'
        )
        bar_svg.append(
            f'  <text x="{bx + sq_w / 2:.1f}" y="214" text-anchor="middle" class="mono" font-size="9.5" fill="{t["text_muted"]}">{label}</text>'
        )

    # Right card: 12 x 7 Waffle grid (84 contribution squares) for languages
    top_langs = m["top_langs"] or [("Python", 50.0), ("TypeScript", 35.0), ("Java", 15.0)]
    g_cols, g_rows = 12, 7
    total_cells = g_cols * g_rows
    counts = [max(1, round(pct / 100.0 * total_cells)) for _, pct in top_langs]
    # Normalize exact total to 84
    diff = total_cells - sum(counts)
    if counts:
        counts[0] = max(1, counts[0] + diff)

    cell_colors = []
    palette = t["lang_palette"]
    for idx, cnt in enumerate(counts):
        col = palette[idx % len(palette)]
        cell_colors.extend([col] * cnt)
    cell_colors = cell_colors[:total_cells]

    waffle_svg = []
    wx0, wy0 = right_x + 24, 62
    ws, wg = 14, 4
    for i, col in enumerate(cell_colors):
        r = i // g_cols
        c = i % g_cols
        x = wx0 + c * (ws + wg)
        y = wy0 + r * (ws + wg)
        delay = round((c * 0.025) + (r * 0.04), 2)
        waffle_svg.append(
            f'  <rect x="{x}" y="{y}" width="{ws}" height="{ws}" rx="2.8" fill="{col}" class="bar" style="animation-delay:{delay}s"/>'
        )

    # Language legend beside waffle grid
    legend_svg = []
    lx = right_x + 254
    ly0 = 76
    for idx, (lname, pct) in enumerate(top_langs):
        ly = ly0 + idx * 28
        col = palette[idx % len(palette)]
        legend_svg.append(f"""  <rect x="{lx}" y="{ly - 9}" width="10" height="10" rx="2.5" fill="{col}"/>
  <text x="{lx + 18}" y="{ly}" class="sans" font-size="12" font-weight="600" fill="{t['text_strong']}">{escape(lname)}</text>
  <text x="{right_x + right_w - 24}" y="{ly}" text-anchor="end" class="mono" font-size="11.5" fill="{t['text_muted']}">{pct:.1f}%</text>""")

    styles = f"""    .mono {{ font-family: {FONT_MONO}; }}
    .sans {{ font-family: {FONT_SANS}; }}
    .bar {{ animation: barShimmer 4.2s ease-in-out infinite; }}
    @keyframes barShimmer {{
      0%, 100% {{ opacity: 1; }}
      50% {{ opacity: 0.78; }}
    }}"""

    body = f"""  <!-- Left Panel: Stats -->
  <rect x="0.5" y="0.5" width="{left_w - 1}" height="{h - 1}" rx="12" fill="{t['card']}" stroke="{t['border']}"/>
  <rect x="24" y="20" width="9" height="9" rx="2" fill="{t['pink']}" filter="url(#neon)"/>
  <text x="41" y="29" class="mono" font-size="13" font-weight="700" fill="{t['text_strong']}">stats</text>
  <text x="94" y="29" class="mono" font-size="11" fill="{t['text_muted']}">last 12 months</text>
  <line x1="24" y1="42" x2="{left_w - 24}" y2="42" stroke="{t['border']}" stroke-opacity="0.7"/>
{''.join(bar_svg)}

  <!-- Right Panel: Languages -->
  <rect x="{right_x + 0.5}" y="0.5" width="{right_w - 1}" height="{h - 1}" rx="12" fill="{t['card']}" stroke="{t['border']}"/>
  <rect x="{right_x + 24}" y="20" width="9" height="9" rx="2" fill="{t['pink']}" filter="url(#neon)"/>
  <text x="{right_x + 41}" y="29" class="mono" font-size="13" font-weight="700" fill="{t['text_strong']}">languages</text>
  <text x="{right_x + 126}" y="29" class="mono" font-size="11" fill="{t['text_muted']}">public repos</text>
  <line x1="{right_x + 24}" y1="42" x2="{w - 24}" y2="42" stroke="{t['border']}" stroke-opacity="0.7"/>
{''.join(waffle_svg)}
{''.join(legend_svg)}"""

    return svg_wrap(w, h, body, styles=styles, defs=glow_defs(t, mode))


def generate_streak(mode: str, m: dict) -> str:
    t = THEMES[mode]
    w, h = 860, 166
    weeks = m["weeks"][-48:]  # 48 crisp columns fit spaciously alongside the metrics panel!

    max_day = max((d["contributionCount"] for wk in weeks for d in wk["contributionDays"]), default=1) or 1
    cells_svg = []
    ox, oy = 24, 58
    cs, cg = 10, 3

    for wi, wk in enumerate(weeks):
        for di, day in enumerate(wk["contributionDays"]):
            cnt = day["contributionCount"]
            if cnt == 0:
                lvl = 0
            else:
                ratio = cnt / max_day
                if ratio <= 0.18:
                    lvl = 1
                elif ratio <= 0.40:
                    lvl = 2
                elif ratio <= 0.70:
                    lvl = 3
                else:
                    lvl = 4
            x = ox + wi * (cs + cg)
            y = oy + di * (cs + cg)
            fill = t["ramp"][lvl]
            gl = ' filter="url(#neon)"' if lvl == 4 else ""
            cls = ' class="hot"' if lvl >= 3 else ""
            delay = round((wi * 0.015) + (di * 0.03), 2)
            st = f' style="animation-delay:{delay}s"' if lvl >= 3 else ""
            cells_svg.append(
                f'  <rect x="{x}" y="{y}" width="{cs}" height="{cs}" rx="2.2" fill="{fill}"{gl}{cls}{st}/>'
            )

    # Right summary metrics
    mx = 668
    styles = f"""    .mono {{ font-family: {FONT_MONO}; }}
    .sans {{ font-family: {FONT_SANS}; }}
    .hot {{ animation: pulse 3.6s ease-in-out infinite; }}
    @keyframes pulse {{
      0%, 100% {{ opacity: 1; }}
      50% {{ opacity: 0.72; }}
    }}"""

    body = f"""  <rect x="0.5" y="0.5" width="{w-1}" height="{h-1}" rx="12" fill="{t['card']}" stroke="{t['border']}"/>
  <rect x="24" y="20" width="9" height="9" rx="2" fill="{t['pink']}" filter="url(#neon)"/>
  <text x="41" y="29" class="mono" font-size="13" font-weight="700" fill="{t['text_strong']}">streak</text>
  <text x="102" y="29" class="mono" font-size="11.5" fill="{t['text_muted']}">contribution activity</text>
  <line x1="24" y1="42" x2="{w-24}" y2="42" stroke="{t['border']}" stroke-opacity="0.7"/>
{''.join(cells_svg)}

  <line x1="{mx - 14}" y1="56" x2="{mx - 14}" y2="146" stroke="{t['border']}" stroke-opacity="0.7"/>
  <text x="{mx}" y="72" class="mono" font-size="22" font-weight="700" fill="{t['pink']}" filter="url(#neon)">{m['contributions']}</text>
  <text x="{mx + 62}" y="70" class="mono" font-size="10.5" fill="{t['text_muted']}">contributions</text>

  <text x="{mx}" y="108" class="mono" font-size="16" font-weight="700" fill="{t['text_strong']}">{m['longest_streak']}d</text>
  <text x="{mx + 62}" y="106" class="mono" font-size="10.5" fill="{t['text_muted']}">longest streak</text>

  <text x="{mx}" y="140" class="mono" font-size="16" font-weight="700" fill="{t['text_strong']}">{m['current_streak']}d</text>
  <text x="{mx + 62}" y="138" class="mono" font-size="10.5" fill="{t['text_muted']}">current streak</text>"""

    return svg_wrap(w, h, body, styles=styles, defs=glow_defs(t, mode))


def generate_projects_header(mode: str) -> str:
    t = THEMES[mode]
    w, h = 860, 44
    styles = f"    .mono {{ font-family: {FONT_MONO}; }}"
    body = f"""  <rect x="0.5" y="0.5" width="{w-1}" height="{h-1}" rx="10" fill="{t['card']}" stroke="{t['border']}"/>
  <rect x="24" y="17" width="9" height="9" rx="2" fill="{t['pink']}" filter="url(#neon)"/>
  <text x="41" y="26" class="mono" font-size="13" font-weight="700" fill="{t['text_strong']}">projects</text>
  <text x="116" y="26" class="mono" font-size="11.5" fill="{t['text_muted']}">gh repo list --pinned</text>
  <text x="{w - 24}" y="26" text-anchor="end" class="mono" font-size="11" fill="{t['pink']}">5 featured</text>"""
    return svg_wrap(w, h, body, styles=styles, defs=glow_defs(t, mode))


def generate_project_card(
    mode: str,
    width: int,
    name: str,
    badge: str,
    line1: str,
    line2: str,
    lang: str,
    tags: list[str],
    stars: str = "",
) -> str:
    t = THEMES[mode]
    h = 122
    styles = f"""    .mono {{ font-family: {FONT_MONO}; }}
    .sans {{ font-family: {FONT_SANS}; }}"""

    badge_w = len(badge) * 6.5 + 14
    meta_items = [lang] + tags
    meta_svg = []
    mx = 22
    # Language dot + name
    meta_svg.append(f'  <circle cx="{mx + 4}" cy="{h - 22}" r="4" fill="{t["pink"]}"/>')
    meta_svg.append(f'  <text x="{mx + 14}" y="{h - 18}" class="mono" font-size="11" font-weight="600" fill="{t["text_strong"]}">{escape(lang)}</text>')
    mx += 14 + len(lang) * 7 + 14
    for tg in tags:
        tw = len(tg) * 6.2 + 12
        meta_svg.append(
            f'  <rect x="{mx}" y="{h - 30}" width="{tw:.0f}" height="17" rx="4" fill="{t["card_alt"]}" stroke="{t["border"]}"/>'
        )
        meta_svg.append(
            f'  <text x="{mx + 6}" y="{h - 18.5}" class="mono" font-size="10" fill="{t["text_muted"]}">{escape(tg)}</text>'
        )
        mx += int(tw) + 7

    star_svg = (
        f'  <text x="{width - 20}" y="{h - 18}" text-anchor="end" class="mono" font-size="11.5" fill="{t["pink_bright"]}">★ {escape(stars)}</text>'
        if stars
        else ""
    )

    body = f"""  <rect x="0.5" y="0.5" width="{width - 1}" height="{h - 1}" rx="12" fill="{t['card']}" stroke="{t['border']}"/>
  <rect x="0.5" y="16" width="3" height="28" rx="1.5" fill="{t['pink']}" filter="url(#neon)"/>
  <text x="22" y="34" class="mono" font-size="14" font-weight="700" fill="{t['pink_bright'] if mode == 'dark' else t['pink']}">{escape(name)}</text>
  <rect x="{width - 20 - badge_w:.0f}" y="19" width="{badge_w:.0f}" height="19" rx="9.5" fill="{t['pink_subtle']}" stroke="{t['pink']}" stroke-opacity="0.55"/>
  <text x="{width - 20 - badge_w / 2:.1f}" y="32" text-anchor="middle" class="mono" font-size="10" fill="{t['pink']}">{escape(badge)}</text>
  <text x="22" y="59" class="sans" font-size="12.2" fill="{t['text']}">{escape(line1)}</text>
  <text x="22" y="77" class="sans" font-size="12.2" fill="{t['text_muted']}">{escape(line2)}</text>
{''.join(meta_svg)}
{star_svg}"""

    return svg_wrap(width, h, body, styles=styles, defs=glow_defs(t, mode))


def generate_social_pill(mode: str, label: str, handle: str, tag: str) -> str:
    t = THEMES[mode]
    w, h = 280, 56
    styles = f"""    .mono {{ font-family: {FONT_MONO}; }}
    .sans {{ font-family: {FONT_SANS}; }}"""
    body = f"""  <rect x="0.5" y="0.5" width="{w - 1}" height="{h - 1}" rx="10" fill="{t['card']}" stroke="{t['border']}"/>
  <rect x="14" y="15" width="26" height="26" rx="6" fill="{t['pink_subtle']}" stroke="{t['pink']}" stroke-opacity="0.65"/>
  <text x="27" y="32" text-anchor="middle" class="mono" font-size="11" font-weight="700" fill="{t['pink']}">{escape(tag)}</text>
  <text x="52" y="25" class="sans" font-size="12.5" font-weight="600" fill="{t['text_strong']}">{escape(label)}</text>
  <text x="52" y="42" class="mono" font-size="10.8" fill="{t['text_muted']}">{escape(handle)}</text>
  <text x="{w - 16}" y="33" text-anchor="end" class="mono" font-size="12" fill="{t['pink']}">-&gt;</text>"""
    return svg_wrap(w, h, body, styles=styles, defs=glow_defs(t, mode))


def generate_footer(mode: str) -> str:
    t = THEMES[mode]
    w, h = 860, 54
    now_str = datetime.now(timezone.utc).strftime("%Y-%m-%d")
    styles = f"""    .mono {{ font-family: {FONT_MONO}; }}
    .cursor {{ animation: blink 1.1s steps(1) infinite; }}
    @keyframes blink {{
      0%, 50% {{ opacity: 1; }}
      51%, 100% {{ opacity: 0; }}
    }}"""
    body = f"""  <rect x="0.5" y="0.5" width="{w-1}" height="{h-1}" rx="10" fill="{t['card']}" stroke="{t['border']}"/>
  <text x="22" y="24" class="mono" font-size="12" font-weight="700" fill="{t['pink']}">&gt;</text>
  <text x="36" y="24" class="mono" font-size="12" fill="{t['text_strong']}">git push origin main</text>
  <text x="22" y="42" class="mono" font-size="10.8" fill="{t['text_muted']}">Writing objects: 100% (ainoolau/ainoolau), done.  ·  synced {now_str}</text>
  <rect x="462" y="32" width="7" height="12" rx="1" fill="{t['pink']}" class="cursor"/>"""
    return svg_wrap(w, h, body, styles=styles, defs=glow_defs(t, mode))


def main() -> None:
    ASSETS.mkdir(parents=True, exist_ok=True)
    user = fetch_github_data()
    metrics = compute_metrics(user)

    projects = [
        ("proj-vezo", 424, "Vezo", "AI Residency", "Multimodal RAG & multi-agent routine assistant", "Qdrant, FastAPI, MLOps & installable Next.js PWA.", "Python", ["RAG", "Qdrant", "PWA"], "3"),
        ("proj-sonatlas", 424, "Sonatlas_nasa", "NASA Winner", "NASA Space Apps Challenge winning project", "Earth science precipitation data as interactive sound.", "TypeScript", ["NASA", "Sonification"], "4"),
        ("proj-mana", 424, "mana-e-dados", "SDD · PWA", "Offline-first open-source Flesh & Blood TCG app", "React 19, IndexedDB, Vitest & optional Supabase RLS.", "TypeScript", ["IndexedDB", "SDD"], ""),
        ("proj-bigbug", 424, "The-Big-Bug-Theory", "Caldeira", "Modular REST API — Java Track Final Project", "Java 21, Spring Boot 3, PostgreSQL & OpenAPI/Swagger.", "Java", ["Java 21", "Spring Boot"], "2"),
        ("proj-fakenews", 860, "Projeto-fake-news", "AI Challenge 1", "Browser extension and NLP / RAG pipeline for reflective fact-checking against disinformation", "Built during the AI Residency (UnB / Instituto Eldorado) to encourage critical analysis over binary labels.", "Python", ["NLP", "RAG", "Browser Ext"], ""),
    ]

    socials = [
        ("social-github", "GitHub", "github.com/ainoolau", "GH"),
        ("social-linkedin", "LinkedIn", "linkedin.com/in/ainoolaudev", "IN"),
        ("social-email", "Email", "hazeldp.dev@gmail.com", "@"),
    ]

    for mode in ("dark", "light"):
        (ASSETS / f"hero-{mode}.svg").write_text(generate_hero(mode), encoding="utf-8")
        (ASSETS / f"about-{mode}.svg").write_text(generate_about(mode), encoding="utf-8")
        (ASSETS / f"stack-{mode}.svg").write_text(generate_stack(mode), encoding="utf-8")
        (ASSETS / f"stats-{mode}.svg").write_text(generate_stats(mode, metrics), encoding="utf-8")
        (ASSETS / f"streak-{mode}.svg").write_text(generate_streak(mode, metrics), encoding="utf-8")
        (ASSETS / f"projects-header-{mode}.svg").write_text(generate_projects_header(mode), encoding="utf-8")
        for slug, width, name, badge, l1, l2, lang, tags, stars in projects:
            (ASSETS / f"{slug}-{mode}.svg").write_text(
                generate_project_card(mode, width, name, badge, l1, l2, lang, tags, stars),
                encoding="utf-8",
            )
        for slug, label, handle, tag in socials:
            (ASSETS / f"{slug}-{mode}.svg").write_text(
                generate_social_pill(mode, label, handle, tag),
                encoding="utf-8",
            )
        (ASSETS / f"footer-{mode}.svg").write_text(generate_footer(mode), encoding="utf-8")

    print(
        f"Generated all dark & light SVGs in {ASSETS} "
        f"(contribs={metrics['contributions']}, commits={metrics['commits']}, "
        f"prs={metrics['prs']}, issues={metrics['issues']}, stars={metrics['stars']}, "
        f"longest={metrics['longest_streak']}d, current={metrics['current_streak']}d)"
    )


if __name__ == "__main__":
    main()
