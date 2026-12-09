#!/usr/bin/env python3
"""Generate the self-hosted SVG assets for the profile README.

No third-party services at render time: every image is committed to this repo,
so the profile can never show a broken card because someone else's free tier
went down. Run locally with GITHUB_TOKEN=$(gh auth token), or let the
Action in .github/workflows/assets.yml refresh it daily.
"""
from __future__ import annotations

import json
import os
import sys
import urllib.error
import urllib.request
from pathlib import Path
from xml.sax.saxutils import escape

API = "https://api.github.com/graphql"
ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "assets"

MONO = "ui-monospace, 'SF Mono', 'Cascadia Mono', 'Segoe UI Mono', Consolas, monospace"
SANS = "-apple-system, BlinkMacSystemFont, 'Segoe UI', Inter, Helvetica, Arial, sans-serif"

THEMES = {
    "dark": dict(
        bg="#0d1117", panel="#11161d", border="#2a313c", text="#e6edf3",
        muted="#8b949e", faint="#6e7681", grid="#1d2430", track="#21262d",
        a1="#22d3ee", a2="#818cf8", a3="#e879f9",
    ),
    "light": dict(
        bg="#ffffff", panel="#f6f8fa", border="#d8dee4", text="#1f2328",
        muted="#59636e", faint="#818b98", grid="#e8ecf1", track="#e4e8ed",
        a1="#0891b2", a2="#5b5bd6", a3="#be36c9",
    ),
}

# Languages that are noise in a byte-weighted breakdown (generated/vendored).
LANG_SKIP = {"Batchfile", "Makefile", "Dockerfile", "Shell", "PowerShell"}

QUERY = """
query($cursor: String) {
  viewer {
    login
    followers { totalCount }
    contributionsCollection {
      totalPullRequestContributions
      totalRepositoryContributions
      contributionCalendar {
        weeks { contributionDays { contributionCount } }
      }
    }
    repositories(first: 100, after: $cursor, ownerAffiliations: OWNER, isFork: false) {
      totalCount
      pageInfo { hasNextPage endCursor }
      nodes {
        name
        stargazerCount
        isPrivate
        primaryLanguage { name color }
      }
    }
  }
}
"""


def gql(token: str, cursor: str | None) -> dict:
    body = json.dumps({"query": QUERY, "variables": {"cursor": cursor}}).encode()
    req = urllib.request.Request(
        API, data=body,
        headers={
            "Authorization": f"bearer {token}",
            "Content-Type": "application/json",
            "User-Agent": "profile-asset-generator",
        },
    )
    with urllib.request.urlopen(req, timeout=60) as resp:
        payload = json.load(resp)
    if "errors" in payload:
        raise SystemExit("GitHub API error: " + json.dumps(payload["errors"])[:500])
    return payload["data"]["viewer"]


def collect(token: str) -> dict:
    cursor, repos, viewer = None, [], None
    while True:
        viewer = gql(token, cursor)
        page = viewer["repositories"]
        repos.extend(page["nodes"])
        if not page["pageInfo"]["hasNextPage"]:
            break
        cursor = page["pageInfo"]["endCursor"]

    # Count projects per primary language rather than weighting by bytes: a
    # single committed bundle would otherwise drown out everything else.
    counts: dict[str, int] = {}
    colors: dict[str, str] = {}
    for repo in repos:
        lang = repo["primaryLanguage"]
        if not lang or lang["name"] in LANG_SKIP:
            continue
        counts[lang["name"]] = counts.get(lang["name"], 0) + 1
        colors[lang["name"]] = lang["color"] or "#8b949e"

    contrib = viewer["contributionsCollection"]
    days = [
        day["contributionCount"]
        for week in contrib["contributionCalendar"]["weeks"]
        for day in week["contributionDays"]
    ]

    return dict(
        login=viewer["login"],
        repos=viewer["repositories"]["totalCount"],
        public=sum(1 for r in repos if not r["isPrivate"]),
        stars=sum(r["stargazerCount"] for r in repos),
        followers=viewer["followers"]["totalCount"],
        active_days=sum(1 for c in days if c > 0),
        prs=contrib["totalPullRequestContributions"],
        new_repos=contrib["totalRepositoryContributions"],
        langs=sorted(counts.items(), key=lambda kv: (-kv[1], kv[0])),
        colors=colors,
    )


def human(n: int) -> str:
    if n >= 10000:
        return f"{n/1000:.0f}k"
    if n >= 1000:
        return f"{n/1000:.1f}k".replace(".0k", "k")
    return str(n)


# --------------------------------------------------------------------------- #
# Header banner
# --------------------------------------------------------------------------- #

NAME = "JOEL KIPPER"
ROLE = "Software Developer  ·  Wolfsburg, Germany  ·  @LHIND"
CMD = "$ cargo run --release   # rust · typescript · c++ · godot · unreal"

# (height, peak, duration, offset) for the activity visualiser on the right.
BARS = [
    (18, 46, 3.1), (34, 12, 2.4), (10, 38, 3.6), (44, 20, 2.8), (22, 52, 3.3),
    (48, 16, 2.6), (14, 40, 3.8), (38, 24, 2.9), (26, 50, 3.4), (52, 18, 2.5),
    (16, 36, 3.7), (42, 22, 3.0), (20, 48, 2.7), (46, 14, 3.5),
]


def header_svg(t: dict) -> str:
    w, h = 1000, 230
    base = 182  # baseline the bars grow from
    text_len = round(len(CMD) * 8.1)
    cursor_x = 52 + text_len + 4

    bars = []
    for i, (lo, hi, dur) in enumerate(BARS):
        x = 752 + i * 14
        bars.append(
            f'<rect x="{x}" y="{base-lo}" width="7" height="{lo}" rx="3.5" fill="url(#accent)" opacity="0.9">'
            f'<animate attributeName="height" values="{lo};{hi};{lo}" dur="{dur}s" begin="-{i*0.19:.2f}s" repeatCount="indefinite" calcMode="spline" keySplines="0.4 0 0.2 1; 0.4 0 0.2 1" keyTimes="0;0.5;1"/>'
            f'<animate attributeName="y" values="{base-lo};{base-hi};{base-lo}" dur="{dur}s" begin="-{i*0.19:.2f}s" repeatCount="indefinite" calcMode="spline" keySplines="0.4 0 0.2 1; 0.4 0 0.2 1" keyTimes="0;0.5;1"/>'
            "</rect>"
        )

    return f"""<svg xmlns="http://www.w3.org/2000/svg" width="{w}" height="{h}" viewBox="0 0 {w} {h}" role="img" aria-label="{escape(NAME)} — {escape(ROLE)}">
  <title>{escape(NAME)} — {escape(ROLE)}</title>
  <defs>
    <linearGradient id="accent" x1="0" y1="0" x2="1" y2="0.3">
      <stop offset="0" stop-color="{t['a1']}">
        <animate attributeName="stop-color" values="{t['a1']};{t['a2']};{t['a3']};{t['a1']}" dur="12s" repeatCount="indefinite"/>
      </stop>
      <stop offset="0.5" stop-color="{t['a2']}">
        <animate attributeName="stop-color" values="{t['a2']};{t['a3']};{t['a1']};{t['a2']}" dur="12s" repeatCount="indefinite"/>
      </stop>
      <stop offset="1" stop-color="{t['a3']}">
        <animate attributeName="stop-color" values="{t['a3']};{t['a1']};{t['a2']};{t['a3']}" dur="12s" repeatCount="indefinite"/>
      </stop>
    </linearGradient>
    <pattern id="dots" width="22" height="22" patternUnits="userSpaceOnUse">
      <circle cx="1.5" cy="1.5" r="1.1" fill="{t['grid']}"/>
    </pattern>
    <linearGradient id="dotfade" x1="0" y1="0" x2="1" y2="0">
      <stop offset="0" stop-color="#fff" stop-opacity="0.15"/>
      <stop offset="0.55" stop-color="#fff" stop-opacity="0.75"/>
      <stop offset="1" stop-color="#fff" stop-opacity="0.15"/>
    </linearGradient>
    <mask id="dotmask"><rect width="{w}" height="{h}" fill="url(#dotfade)"/></mask>
    <clipPath id="typeclip">
      <rect x="50" y="160" width="{text_len+2}" height="26">
        <animate attributeName="width" values="0;0;{text_len+2}" keyTimes="0;0.25;1" dur="2.8s" fill="freeze"/>
      </rect>
    </clipPath>
    <clipPath id="card"><rect x="1" y="1" width="{w-2}" height="{h-2}" rx="16"/></clipPath>
  </defs>

  <rect x="0.75" y="0.75" width="{w-1.5}" height="{h-1.5}" rx="16" fill="{t['bg']}" stroke="{t['border']}" stroke-width="1.5"/>
  <g clip-path="url(#card)">
    <rect width="{w}" height="{h}" fill="url(#dots)" mask="url(#dotmask)"/>
    <rect x="0" y="0" width="{w}" height="3" fill="url(#accent)"/>
    {''.join(bars)}
  </g>

  <text x="52" y="86" font-family="{SANS}" font-size="46" font-weight="800" letter-spacing="1.5" fill="url(#accent)">{escape(NAME)}</text>
  <rect x="52" y="104" width="132" height="3" rx="1.5" fill="url(#accent)">
    <animate attributeName="width" values="0;0;132" dur="1.05s" fill="freeze" calcMode="spline" keySplines="0 0 1 1; 0.2 0 0 1" keyTimes="0;0.14;1"/>
  </rect>
  <text x="52" y="136" font-family="{SANS}" font-size="16" font-weight="500" fill="{t['muted']}">{escape(ROLE)}</text>

  <g clip-path="url(#typeclip)">
    <text x="52" y="178" font-family="{MONO}" font-size="13.5" fill="{t['faint']}"
          textLength="{text_len}" lengthAdjust="spacing">{escape(CMD)}</text>
  </g>
  <rect x="{cursor_x}" y="167" width="8" height="14" fill="{t['a2']}">
    <animate attributeName="x" values="52;52;{cursor_x}" keyTimes="0;0.25;1" dur="2.8s" fill="freeze"/>
    <animate attributeName="opacity" values="1;1;0;0;1" dur="1.1s" repeatCount="indefinite"/>
  </rect>

  <text x="{w-52}" y="40" text-anchor="end" font-family="{MONO}" font-size="12" fill="{t['faint']}">github.com/JoelKipper</text>
</svg>
"""


# --------------------------------------------------------------------------- #
# Stats card
# --------------------------------------------------------------------------- #

def stats_svg(t: dict, d: dict) -> str:
    w, h = 1000, 262
    pad = 52
    inner = w - 2 * pad

    tiles = [
        (human(d["repos"]), "REPOSITORIES", f"{d['public']} public"),
        (str(len(d["langs"])), "LANGUAGES", "shipped in"),
        (human(d["new_repos"]), "NEW PROJECTS", "last 12 months"),
        (human(d["active_days"]), "ACTIVE DAYS", "last 12 months"),
    ]
    step = inner / len(tiles)
    tile_svg = []
    for i, (value, label, sub) in enumerate(tiles):
        x = pad + i * step
        if i:
            tile_svg.append(
                f'<rect x="{x-24:.1f}" y="52" width="1" height="56" fill="{t["border"]}"/>'
            )
        tile_svg.append(
            f'<text x="{x:.1f}" y="92" font-family="{SANS}" font-size="38" font-weight="800" fill="url(#accent2)">{escape(value)}</text>'
            f'<text x="{x:.1f}" y="112" font-family="{MONO}" font-size="10.5" letter-spacing="1.3" fill="{t["muted"]}">{escape(label)}</text>'
            f'<text x="{x:.1f}" y="128" font-family="{MONO}" font-size="10" fill="{t["faint"]}">{escape(sub)}</text>'
        )

    # Project counts per primary language across every repo, private included.
    top = d["langs"][:7]
    total = sum(n for _, n in d["langs"]) or 1
    shown = sum(n for _, n in top)
    rows = [(name, n, n / total * 100, d["colors"][name]) for name, n in top]
    if total - shown > 0:
        rows.append(("Other", total - shown, (total - shown) / total * 100, t["faint"]))

    bar_y, bar_h = 176, 15
    segs, x = [], float(pad)
    for name, _n, pct, color in rows:
        seg_w = max(inner * pct / 100, 2.0)
        segs.append(
            f'<rect x="{x:.1f}" y="{bar_y}" width="{seg_w:.1f}" height="{bar_h}" fill="{color}">'
            f'<animate attributeName="height" values="0;0;{bar_h}" dur="{0.7+0.05*len(segs):.2f}s" fill="freeze" calcMode="spline" keySplines="0 0 1 1; 0.2 0 0 1" keyTimes="0;{0.05*len(segs)/(0.7+0.05*len(segs)):.3f};1"/>'
            f'<animate attributeName="y" values="{bar_y+bar_h};{bar_y+bar_h};{bar_y}" dur="{0.7+0.05*len(segs):.2f}s" fill="freeze" calcMode="spline" keySplines="0 0 1 1; 0.2 0 0 1" keyTimes="0;{0.05*len(segs)/(0.7+0.05*len(segs)):.3f};1"/>'
            "</rect>"
        )
        x += seg_w

    legend, cols = [], 4
    for i, (name, n, pct, color) in enumerate(rows):
        lx = pad + (i % cols) * (inner / cols)
        ly = 222 + (i // cols) * 22
        legend.append(
            f'<circle cx="{lx+5:.1f}" cy="{ly-4}" r="5" fill="{color}"/>'
            f'<text x="{lx+18:.1f}" y="{ly}" font-family="{SANS}" font-size="12.5" fill="{t["text"]}">{escape(name)}'
            f'<tspan fill="{t["faint"]}" font-family="{MONO}" font-size="11"> {n}</tspan></text>'
        )

    return f"""<svg xmlns="http://www.w3.org/2000/svg" width="{w}" height="{h}" viewBox="0 0 {w} {h}" role="img" aria-label="Repository and language breakdown for JoelKipper">
  <title>Language breakdown across all {d['repos']} repositories, private included</title>
  <defs>
    <linearGradient id="accent2" x1="0" y1="0" x2="1" y2="0">
      <stop offset="0" stop-color="{t['a1']}"/>
      <stop offset="1" stop-color="{t['a2']}"/>
    </linearGradient>
    <clipPath id="barclip"><rect x="{pad}" y="{bar_y}" width="{inner}" height="{bar_h}" rx="{bar_h/2}"/></clipPath>
  </defs>

  <rect x="0.75" y="0.75" width="{w-1.5}" height="{h-1.5}" rx="16" fill="{t['panel']}" stroke="{t['border']}" stroke-width="1.5"/>

  <text x="{pad}" y="34" font-family="{MONO}" font-size="11.5" letter-spacing="1.6" fill="{t['muted']}">AT A GLANCE</text>
  <text x="{w-pad}" y="34" text-anchor="end" font-family="{MONO}" font-size="11" fill="{t['faint']}">all {d['repos']} repos · private included</text>

  {''.join(tile_svg)}

  <rect x="{pad}" y="152" width="{inner}" height="1" fill="{t['border']}"/>
  <text x="{pad}" y="{bar_y-10}" font-family="{MONO}" font-size="11.5" letter-spacing="1.6" fill="{t['muted']}">PROJECTS BY PRIMARY LANGUAGE</text>
  <rect x="{pad}" y="{bar_y}" width="{inner}" height="{bar_h}" rx="{bar_h/2}" fill="{t['track']}"/>
  <g clip-path="url(#barclip)">{''.join(segs)}</g>
  {''.join(legend)}
</svg>
"""


def main() -> int:
    token = os.environ.get("GITHUB_TOKEN") or os.environ.get("GH_TOKEN")
    if not token:
        print("error: set GITHUB_TOKEN (locally: GITHUB_TOKEN=$(gh auth token))", file=sys.stderr)
        return 2

    data = collect(token)

    # In Actions the default GITHUB_TOKEN authenticates as the app bot, whose
    # `viewer` sees none of these repositories. Fail loudly rather than
    # committing a card full of zeroes.
    expected = os.environ.get("PROFILE_OWNER", "JoelKipper")
    if data["login"].lower() != expected.lower():
        print(f"error: token authenticates as '{data['login']}', expected '{expected}'. "
              "Use a personal access token (scopes: repo, read:user) as STATS_TOKEN.",
              file=sys.stderr)
        return 1

    OUT.mkdir(exist_ok=True)
    for name, theme in THEMES.items():
        (OUT / f"header-{name}.svg").write_text(header_svg(theme), encoding="utf-8")
        (OUT / f"stats-{name}.svg").write_text(stats_svg(theme, data), encoding="utf-8")

    print(f"repos={data['repos']} (public {data['public']})  stars={data['stars']}  "
          f"followers={data['followers']}  active_days={data['active_days']}  "
          f"prs={data['prs']}  new_repos={data['new_repos']}")
    print("languages: " + ", ".join(f"{n}x{c}" for n, c in data["langs"]))
    print(f"wrote 4 svgs to {OUT}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
