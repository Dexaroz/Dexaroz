"""Render GitHub's rolling contribution calendar in the profile palette."""

from datetime import date

from update_projects import fetch_user, safe


QUERY = """query($login: String!) {
  user(login: $login) {
    contributionsCollection {
      contributionCalendar {
        totalContributions
        weeks {
          contributionDays { date weekday contributionCount contributionLevel }
        }
      }
    }
  }
}"""
COLORS = dict(zip(
    ("NONE", "FIRST_QUARTILE", "SECOND_QUARTILE", "THIRD_QUARTILE", "FOURTH_QUARTILE"),
    ("#2b2521", "#643923", "#a9502b", "#ec7842", "#ffc08a"),
))
MONTHS = ("Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec")


def fetch(handle, token):
    return fetch_user(QUERY, {"login": handle}, token)["contributionsCollection"]["contributionCalendar"]


def render(calendar, handle):
    weeks = calendar["weeks"]
    days = [day for week in weeks for day in week["contributionDays"]]
    if not days:
        raise ValueError("No contribution dates returned; keeping the previous profile")
    first, last = (date.fromisoformat(days[i]["date"]) for i in (0, -1))
    period = f"{MONTHS[first.month - 1]} {first.year} - {MONTHS[last.month - 1]} {last.year}"
    # A rolling year can span 54 partial weeks. Keep every column inside the panel.
    step = min(15, 790 / len(weeks))
    cells, labels = [], []
    previous_month = None
    last_label_x = -100
    for column, week in enumerate(weeks):
        x = 65 + column * step
        for day in week["contributionDays"]:
            when = date.fromisoformat(day["date"])
            month = (when.year, when.month)
            if month != previous_month:
                if x - last_label_x >= 30:
                    labels.append(f'<text x="{x:g}" y="151" class="meta">{MONTHS[when.month - 1]}</text>')
                    last_label_x = x
                previous_month = month
            y = 164 + day["weekday"] * 15
            count = day["contributionCount"]
            effect = f' class="active-day" style="animation-delay:{-(column * .13 + day["weekday"] * .09):.2f}s"' if count else ""
            cells.append(f'<rect x="{x:g}" y="{y}" width="11" height="11" rx="2" fill="{COLORS[day["contributionLevel"]]}"{effect}><title>{when.isoformat()}: {count} contributions</title></rect>')
    legend = "".join(f'<rect x="{721 + i * 17}" y="305" width="11" height="11" rx="2" fill="{color}"/>' for i, color in enumerate(COLORS.values()))
    total = calendar["totalContributions"]
    return f'''<svg xmlns="http://www.w3.org/2000/svg" width="900" height="340" viewBox="0 0 900 340" role="img" aria-labelledby="title description">
  <title id="title">{safe(handle)} contribution activity</title>
  <desc id="description">{total:,} contributions from {first.isoformat()} to {last.isoformat()}. Daily activity over the last twelve months, from GitHub.</desc>
  <defs>
    <linearGradient id="activity-scan">
      <stop stop-color="#ffc08a" stop-opacity="0"/>
      <stop offset=".5" stop-color="#ffc08a" stop-opacity=".16"/>
      <stop offset="1" stop-color="#ffc08a" stop-opacity="0"/>
    </linearGradient>
    <clipPath id="calendar-clip"><rect x="64" y="163" width="792" height="103" rx="3"/></clipPath>
  </defs>
  <style>
    text {{ font-family: Consolas, monospace; }}
    .meta {{ font-size: 10px; fill: #d4b5a1; }}
    .label {{ font-size: 11px; fill: #ff9b6f; }}
    .muted {{ font-size: 11px; fill: #b59a87; }}
    .active-day {{ stroke: #ffc08a; stroke-width: .8; stroke-opacity: .12; animation: ember 5s ease-in-out infinite; }}
    .calendar-scan {{ opacity: 0; animation: scan 10s ease-in-out infinite; }}
    .terminal-cursor {{ animation: cursor 1.4s steps(1, end) infinite; }}
    @keyframes ember {{ 0%, 100% {{ stroke-opacity: .12; }} 50% {{ stroke-opacity: .65; }} }}
    @keyframes scan {{ 0% {{ transform: translateX(0); opacity: 0; }} 8% {{ opacity: 1; }} 65% {{ transform: translateX(920px); opacity: 1; }} 70%, 100% {{ transform: translateX(920px); opacity: 0; }} }}
    @keyframes cursor {{ 0%, 45% {{ opacity: .8; }} 46%, 100% {{ opacity: 0; }} }}
    @media (prefers-reduced-motion: reduce) {{
      .active-day, .calendar-scan, .terminal-cursor {{ animation: none; }}
      .calendar-scan {{ display: none; }}
    }}
  </style>
  <rect x=".5" y=".5" width="899" height="339" rx="18" fill="#1b1816" stroke="#715545"/>
  <text x="22" y="31" class="label" style="font-size:13px">ACTIVITY.LOG</text>
  <text x="160" y="31" class="meta" style="font-size:12px">~/contributions.sh --last-year</text>
  <path class="terminal-cursor" d="M375 33h7" stroke="#ff9b6f" stroke-width="2" aria-hidden="true"/>
  <text x="878" y="31" text-anchor="end" class="meta">@{safe(handle)}</text>
  <path d="M20 48H880 M20 284H880" stroke="#674d3f"/>
  <text x="28" y="88" style="font-family:Segoe UI, Arial, sans-serif" font-size="25" font-weight="700" fill="#fff8f2">A year of building.</text>
  <text x="29" y="113" class="meta" style="font-size:12px">Small steps. Useful software.</text>
  <text x="719" y="85" class="label">LAST 12 MONTHS</text>
  <text x="719" y="106" class="meta">{period}</text>
  {''.join(labels)}
  <text x="28" y="189" class="meta">Mon</text>
  <text x="28" y="219" class="meta">Wed</text>
  <text x="28" y="249" class="meta">Fri</text>
  {''.join(cells)}
  <g clip-path="url(#calendar-clip)" aria-hidden="true" pointer-events="none">
    <rect class="calendar-scan" x="-36" y="163" width="100" height="103" fill="url(#activity-scan)"/>
  </g>
  <text x="28" y="316" class="label">{safe(handle.upper())} / BUILD LOG</text>
  <text x="303" y="316" class="muted">{total:,} contributions</text>
  <text x="685" y="315" class="meta">Less</text>
  {legend}
  <text x="813" y="315" class="meta">More</text>
</svg>
'''
