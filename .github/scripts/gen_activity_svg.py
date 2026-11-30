import json
import os
import urllib.request
from datetime import datetime, timezone

OWNER = os.environ.get("GITHUB_REPOSITORY_OWNER", "naonwehx")
TOKEN = os.environ.get("GITHUB_TOKEN", "")
OUT_PATH = os.environ.get("OUT_PATH", "dist/activity-pulse.svg")

QUERY = """
query($login: String!) {
  user(login: $login) {
    contributionsCollection {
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

def fetch_days():
    req = urllib.request.Request(
        "https://api.github.com/graphql",
        data=json.dumps({"query": QUERY, "variables": {"login": OWNER}}).encode("utf-8"),
        method="POST",
    )
    req.add_header("Authorization", f"bearer {TOKEN}")
    req.add_header("Content-Type", "application/json")
    req.add_header("User-Agent", "activity-pulse-gen")
    with urllib.request.urlopen(req, timeout=20) as resp:
        data = json.loads(resp.read().decode("utf-8"))
    cal = data["data"]["user"]["contributionsCollection"]["contributionCalendar"]
    days = []
    for w in cal["weeks"]:
        for d in w["contributionDays"]:
            days.append((d["date"], int(d["contributionCount"])))
    return days[-30:], int(cal["totalContributions"])

def build_svg(days, total_year):
    width, height = 760, 210
    pad_l, pad_r, pad_t, pad_b = 44, 24, 52, 34
    plot_w = width - pad_l - pad_r
    plot_h = height - pad_t - pad_b

    counts = [c for _, c in days]
    max_c = max(counts) if counts else 1
    y_max = max(max_c, 4)
    total_30 = sum(counts)

    pts = []
    n = max(len(days) - 1, 1)
    for i, (dt, c) in enumerate(days):
        x = pad_l + (plot_w * i / n)
        y = pad_t + plot_h - (plot_h * (c / y_max))
        pts.append((x, y, dt, c))

    poly_pts = " ".join(f"{x:.1f},{y:.1f}" for x, y, _, _ in pts)
    base_y = pad_t + plot_h
    area_d = f"M{pts[0][0]:.1f},{base_y:.1f} " + " ".join(f"L{x:.1f},{y:.1f}" for x, y, _, _ in pts) + f" L{pts[-1][0]:.1f},{base_y:.1f} Z"

    # Horizontal gridlines (4 levels)
    grid_lines = []
    for step in range(4):
        frac = step / 3
        gy = pad_t + plot_h - plot_h * frac
        val = int(round(y_max * frac))
        grid_lines.append(
            f'<line x1="{pad_l}" y1="{gy:.1f}" x2="{width - pad_r}" y2="{gy:.1f}" stroke="#1f2937" stroke-width="0.9" stroke-dasharray="3,4"/>'
            f'<text x="{pad_l - 8}" y="{gy + 3.5:.1f}" text-anchor="end" fill="#71717a" font-family="ui-monospace,SFMono-Regular,Menlo,monospace" font-size="10">{val}</text>'
        )

    # X-axis date ticks (every 5 days + last)
    x_labels = []
    tick_indices = sorted(set(list(range(0, len(days), 5)) + [len(days) - 1]))
    for idx in tick_indices:
        x, _, dt, _ = pts[idx]
        lbl = dt[5:]  # MM-DD
        x_labels.append(
            f'<text x="{x:.1f}" y="{height - 12}" text-anchor="middle" fill="#71717a" font-family="ui-monospace,SFMono-Regular,Menlo,monospace" font-size="10">{lbl}</text>'
        )

    # Highlight non-zero points
    dots = []
    for x, y, dt, c in pts:
        if c > 0:
            r = 4.2 if c == max_c else 3.0
            fill = "#fee2e2" if c == max_c else "#fca5a5"
            dots.append(f'<circle cx="{x:.1f}" cy="{y:.1f}" r="{r}" fill="{fill}" stroke="#dc2626" stroke-width="1.6"/>')

    updated = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC")
    svg = f'''<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {width} {height}" width="100%" role="img" aria-label="{OWNER} Contribution Pulse">
  <defs>
    <linearGradient id="crimsonArea" x1="0" y1="0" x2="0" y2="1">
      <stop offset="0%" stop-color="#dc2626" stop-opacity="0.48"/>
      <stop offset="100%" stop-color="#dc2626" stop-opacity="0.02"/>
    </linearGradient>
    <filter id="glow" x="-10%" y="-20%" width="120%" height="140%">
      <feGaussianBlur stdDeviation="2.2" result="blur"/>
      <feMerge>
        <feMergeNode in="blur"/>
        <feMergeNode in="SourceGraphic"/>
      </feMerge>
    </filter>
  </defs>

  <rect x="1" y="1" width="{width - 2}" height="{height - 2}" rx="10" fill="#090b10" stroke="#521319" stroke-width="1.4"/>

  <!-- Header -->
  <text x="20" y="29" fill="#fca5a5" font-family="ui-monospace,SFMono-Regular,Menlo,monospace" font-size="13" font-weight="700" letter-spacing="0.8">&#9672; {OWNER}&#39;s Contribution Pulse</text>
  <text x="{width - 20}" y="29" text-anchor="end" fill="#a1a1aa" font-family="ui-monospace,SFMono-Regular,Menlo,monospace" font-size="11">30d: <tspan fill="#ef4444" font-weight="700">{total_30}</tspan> &#183; Year: <tspan fill="#fca5a5" font-weight="700">{total_year}</tspan></text>

  <!-- Grid -->
  {"".join(grid_lines)}
  <line x1="{pad_l}" y1="{base_y:.1f}" x2="{width - pad_r}" y2="{base_y:.1f}" stroke="#521319" stroke-width="1.2"/>

  <!-- Area & Crimson Line -->
  <path d="{area_d}" fill="url(#crimsonArea)"/>
  <polyline fill="none" stroke="#ef4444" stroke-width="2.4" stroke-linecap="round" stroke-linejoin="round" filter="url(#glow)" points="{poly_pts}"/>
  {"".join(dots)}

  <!-- Date Labels -->
  {"".join(x_labels)}

  <title>Updated {updated}</title>
</svg>
'''
    os.makedirs(os.path.dirname(OUT_PATH) or ".", exist_ok=True)
    with open(OUT_PATH, "w", encoding="utf-8") as f:
        f.write(svg)
    print(f"Generated {OUT_PATH} (30d={total_30}, year={total_year}, max_day={max_c})")

if __name__ == "__main__":
    days, total_year = fetch_days()
    build_svg(days, total_year)
