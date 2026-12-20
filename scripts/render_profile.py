"""Build the GitHub profile from profile.yml. Run with: python scripts/render_profile.py"""

import base64
import hashlib
import html
import os
import random
import re
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET
from pathlib import Path

import yaml

from update_projects import fetch, render as render_projects
from contributions import fetch as fetch_contributions, render as render_contributions


ROOT = Path(__file__).resolve().parents[1]
ASSETS = ROOT / "assets"
TEMPLATES = ROOT / "templates"
KINDS = ("header", "link-website", "link-linkedin", "terminal", "skills", "projects", "contributions", "open-source", "research-header", "research-link-website", "research-link-linkedin", "research-galton", "research-contributions", "research-open-source")
FADE_DELAY = {"header": 0, "link-website": .15, "link-linkedin": .25, "terminal": .4, "skills": .65, "projects": .9, "contributions": 1.1, "open-source": 1.3, "research-header": 0, "research-link-website": .15, "research-link-linkedin": .25, "research-contributions": 1.1, "research-open-source": 1.3}


def research_theme(svg):
    colors = {
        "#ff9b6f": "#C5FF41", "#ff9063": "#C5FF41", "#ff7846": "#A4DF2E", "#ff713e": "#A4DF2E", "#ff7140": "#A4DF2E",
        "#a9502b": "#70A425", "#ec7842": "#95CD32", "#ffc08a": "#C5FF41", "#ffd2a1": "#E2FF9B",
        "#643923": "#31531F", "#2b2521": "#252D20", "#715545": "#506C35", "#674d3f": "#425C30",
        "#655044": "#506C35", "#705342": "#506C35", "#30231e": "#25301E", "#201c19": "#1B2419", "#29221e": "#222C1F", "#241e1a": "#222C1F", "#251a15": "#192018",
        "#4a3025": "#344A25", "#ffeadb": "#EAF7D8", "#d8c7bd": "#D3E5BF", "#d4b5a1": "#BDD6A7",
        "#cfb7a7": "#BDD6A7", "#cdb6a6": "#BDD6A7", "#e6a36f": "#A9CF70", "#e2c9ad": "#D1E6AE", "#b59a87": "#A5BE91", "#e0cfc2": "#DDE9CE", "#fff8f2": "#F6FFE9",
        "#fff4eb": "#F6FFE9", "#1b1816": "#192018", "#1c1917": "#1B2419", "#2b221d": "#252D20",
        "#ffc49e": "#E2FF9B", "#caad9b": "#BDD6A7", "#c2a18e": "#A5BE91",
    }
    for old, new in colors.items():
        svg = svg.replace(old, new)
    return svg.replace("A year of building.", "A year of exploring.").replace("Small steps. Useful software.", "Questions, experiments, evidence.").replace("BUILD LOG", "RESEARCH LOG")


def escaped(value):
    return html.escape(str(value), quote=True)


def template(name, **values):
    result = (TEMPLATES / f"{name}.svg").read_text(encoding="utf-8")
    for key, value in values.items():
        result = result.replace("{{" + key + "}}", escaped(value) if key not in {"AVATAR", "ASCII", "SKILLS_CONTENT", "SCANLINE", "DESCRIPTION"} else value)
    if "{{" in result:
        raise ValueError(f"Unfilled placeholder in {name}.svg")
    ET.fromstring(result)
    return result


def fade(svg, delay):
    """Animate an image on load; leave it visible when animation is unsupported."""
    anchor = next((tag for tag in ("</defs>", "</style>", "</desc>", "</title>") if tag in svg), None)
    if not anchor:
        raise ValueError("SVG has no metadata boundary")
    start = svg.index(anchor) + len(anchor)
    end = svg.rindex("</svg>")
    style = f'''\n  <style>
    @keyframes panel-fade {{ from {{ opacity: 0; }} to {{ opacity: 1; }} }}
    .panel-fade {{ animation: panel-fade .65s ease-out {delay:g}s both; }}
    @media (prefers-reduced-motion: reduce) {{ .panel-fade {{ animation: none; }} }}
  </style>
  <g class="panel-fade">'''
    result = svg[:start] + style + svg[start:end] + "\n  </g>\n" + svg[end:]
    ET.fromstring(result)
    return result


def valid_url(value):
    parsed = urllib.parse.urlparse(value)
    if parsed.scheme != "https" or not parsed.netloc or parsed.username or parsed.password:
        raise ValueError(f"Expected a public HTTPS URL: {value}")
    return parsed.netloc.removeprefix("www.") + parsed.path.rstrip("/")


def ascii_svg(value):
    lines = value.splitlines()
    if len(lines) > 7 or any(len(line) > 43 for line in lines):
        raise ValueError("visual_map must fit within 7 lines of 43 characters")
    spans = "\n".join(f'    <tspan x="36" dy="{0 if i == 0 else 24}">{escaped(line)}</tspan>' for i, line in enumerate(lines))
    return f'<text x="36" y="116" xml:space="preserve" font-family="Consolas, monospace" font-size="15" fill="#ffeadb">\n{spans}\n  </text>'


def galton_board():
    """Simulate 28 fair left/right decisions at six peg rows per trial."""
    pegs = "\n".join(
        f'<circle cx="{213 + (column - row / 2) * 32:g}" cy="{125 + row * 24}" r="3.5" fill="#8EC838" stroke="#C5FF41" stroke-opacity=".55"/>'
        for row in range(6) for column in range(row + 1)
    )
    rng = random.Random(42)
    cycle, travel, interval = 17, 3.1, .42
    motion_end = travel / cycle
    counts = [0] * 7
    moving, settled = [], []
    for index in range(28):
        steps = [rng.getrandbits(1) for _ in range(6)]
        launch = index * interval
        points = ["M 213 105", "L 213 117"]
        rights = 0
        for row, step in enumerate(steps):
            peg_x = 213 + (rights - row / 2) * 32
            rights += step
            next_x = 213 + (rights - (row + 1) / 2) * 32
            direction = 1 if step else -1
            if row < 5:
                points.append(f"Q {peg_x + direction * 11:g} {129 + row * 24} {next_x:g} {141 + row * 24}")
            else:
                points.append(f"Q {peg_x + direction * 13:g} 263 {next_x:g} 297")
        bin_x = 117 + rights * 32
        slot = counts[rights]
        counts[rights] += 1
        settled_x = bin_x + (slot % 3 - 1) * 6.5
        settled_y = 299 - (slot // 3) * 6.5
        arrival = (launch + travel) / cycle
        moving.append(f'''<circle r="3.8" fill="#E7FFAD" class="moving-ball" visibility="hidden">
      <animateMotion path="{' '.join(points)}" dur="{cycle}s" begin="{launch:.2f}s" keyPoints="0;1;1" keyTimes="0;{motion_end:.5f};1" calcMode="linear" repeatCount="indefinite"/>
      <animate attributeName="visibility" values="visible;visible;hidden;hidden" keyTimes="0;{motion_end:.5f};{motion_end + .0001:.5f};1" calcMode="discrete" dur="{cycle}s" begin="{launch:.2f}s" repeatCount="indefinite"/>
    </circle>''')
        settled.append(f'''<circle cx="{settled_x:g}" cy="{settled_y:g}" r="3" fill="#C5FF41" opacity="0" class="settled-ball">
      <animate attributeName="opacity" values="0;0;1;1" keyTimes="0;{arrival:.5f};{arrival + .0001:.5f};1" dur="{cycle}s" repeatCount="indefinite"/>
    </circle>''')
    return f'''<style>@media (prefers-reduced-motion: reduce) {{ .moving-ball {{ display: none; }} .settled-ball {{ opacity: .8 !important; }} }}</style>
    <path d="M195 111V103H231V111" fill="none" stroke="#70A425"/>
    <circle cx="213" cy="105" r="4" fill="#E7FFAD"/>
    {pegs}
    <path d="M104 304H322M105 267V304M321 267V304" fill="none" stroke="#70A425"/>
    <path d="M137 268V304M169 268V304M201 268V304M233 268V304M265 268V304M297 268V304" stroke="#425C30"/>
    {' '.join(settled)}
    {' '.join(moving)}
    <text x="213" y="319" text-anchor="middle" font-family="Consolas, monospace" font-size="10" letter-spacing="1" fill="#BDD6A7">28 TRIALS · P(L)=P(R)=0.5</text>'''


def skill_icons(groups):
    entries = [tech for group in groups.values() for tech in group]
    ids = ",".join(tech["icon"] for tech in entries)
    cache = ASSETS / "skill-icons.svg"
    if cache.exists() and cache.read_text(encoding="utf-8").startswith(f"<!-- icons: {ids} -->\n"):
        svg = cache.read_text(encoding="utf-8").split("\n", 1)[1]
    else:
        url = "https://skillicons.dev/icons?" + urllib.parse.urlencode({"i": ids, "theme": "dark", "perline": len(entries)})
        with urllib.request.urlopen(url, timeout=30) as response:
            svg = response.read().decode("utf-8").strip()
        ET.fromstring(svg)
        cache.write_text(f"<!-- icons: {ids} -->\n{svg}\n", encoding="utf-8")
    svg = re.sub(r"(?m)^[ \t]+$", "", svg)
    icon = ET.fromstring(svg)
    icon.attrib.update(x="70", y="88", width="760", height="66")
    icon_svg = ET.tostring(icon, encoding="unicode")
    labels = {"languages": "LANGUAGES", "frontend": "FRONTEND", "backend": "BACKEND & APIs"}
    offset = 0
    total = len(entries)
    parts = [icon_svg]
    for key, group in groups.items():
        center = 70 + 760 * (offset + len(group) / 2) / total
        parts.append(f'<text x="{center:.1f}" y="182" text-anchor="middle" font-family="Segoe UI, Arial, sans-serif" font-size="11" font-weight="700" letter-spacing="1.5" fill="#d8c7bd">{escaped(labels[key])}</text>')
        offset += len(group)
        if offset < total:
            x = 70 + 760 * offset / total
            parts.append(f'<path d="M{x:.1f} 91v91" stroke="#765b4c" stroke-opacity=".55"/>')
    return "\n  ".join(parts)


def read_config():
    config = yaml.safe_load((ROOT / "profile.yml").read_text(encoding="utf-8"))
    profile, links, groups, projects = (config[key] for key in ("profile", "links", "technologies", "projects"))
    if not re.fullmatch(r"[A-Za-z0-9-]{1,39}", profile["handle"]):
        raise ValueError("Invalid GitHub handle")
    if list(groups) != ["languages", "frontend", "backend"] or not all(groups.values()):
        raise ValueError("technologies must have languages, frontend and backend lists")
    entries = [tech for group in groups.values() for tech in group]
    if len(entries) > 15 or any(not re.fullmatch(r"[a-z0-9]{1,20}", tech["icon"]) for tech in entries):
        raise ValueError("Use up to 15 valid Skill Icons IDs")
    if any(len(" · ".join(tech["name"] for tech in group)) > 34 for group in groups.values()):
        raise ValueError("A technology group is too long for the terminal panel")
    if projects["source"] != "pinned" or not 1 <= projects["count"] <= 6:
        raise ValueError("projects must use 1 to 6 pinned repositories")
    for url in links.values():
        valid_url(url)
    avatar = (ROOT / profile["avatar"]).resolve()
    if not avatar.is_relative_to(ASSETS.resolve()) or not avatar.is_file() or avatar.suffix.lower() not in {".jpg", ".jpeg", ".png"}:
        raise ValueError("avatar must be an existing JPG or PNG within assets/")
    return config, avatar


def build(config, avatar):
    profile, links, groups, projects = (config[key] for key in ("profile", "links", "technologies", "projects"))
    name, handle = profile["name"], profile["handle"]
    mime = "image/png" if avatar.suffix.lower() == ".png" else "image/jpeg"
    avatar_data = f"data:{mime};base64,{base64.b64encode(avatar.read_bytes()).decode()}"
    terminal_common = dict(NAME=name, HANDLE=handle, HANDLE_LOWER=handle.lower())
    scanline = '''  <rect x="18" y="66" width="864" height="28" fill="url(#scan)">
    <animate attributeName="y" values="66;291;66" dur="3s" repeatCount="indefinite"/>
  </rect>'''
    panels = {
        "header": template("header", NAME=name, HANDLE=handle, HANDLE_UPPER=handle.upper(), ROLE=profile["role"], AVATAR=avatar_data),
        "research-header": research_theme(template("header", NAME=name, HANDLE=handle, HANDLE_UPPER=handle.upper(), ROLE="AI Research | Machine Learning · Data Science · Evaluation", AVATAR=avatar_data)),
        "link-website": template("link-website", WEBSITE_DISPLAY=valid_url(links["website"])),
        "link-linkedin": template("link-linkedin", LINKEDIN_DISPLAY=valid_url(links["linkedin"])),
        "terminal": template("terminal", **terminal_common, DESCRIPTION=f"ASCII art and a summary of {escaped(name)}'s role and technologies.", SCANLINE=scanline, ASCII=ascii_svg(config["visual_map"]), VISUAL_LABEL="VISUAL.MAP", SYSTEM_LABEL="SYSTEM.INFO", TAGLINE="> " + profile["tagline"], TERMINAL_ROLE=profile["role"].split("|")[0].strip(), ROW1_LABEL="languages", ROW1_DOTS=".......", LANGUAGES=" · ".join(t["name"] for t in groups["languages"]), ROW2_LABEL="frontend", ROW2_DOTS="........", FRONTEND=" · ".join(t["name"] for t in groups["frontend"]), ROW3_LABEL="backend & APIs", ROW3_DOTS="..", BACKEND=" · ".join(t["name"] for t in groups["backend"])),
        "research-galton": research_theme(template("terminal", **terminal_common, DESCRIPTION="A Galton board simulates 28 fair left and right decisions across six peg rows. Balls collect in the corresponding bins beside research profile details.", SCANLINE="", ASCII=galton_board(), VISUAL_LABEL="EXPERIMENT.MAP", SYSTEM_LABEL="RESEARCH.INFO", TAGLINE="", TERMINAL_ROLE="AI Researcher", ROW1_LABEL="fields", ROW1_DOTS="...........", LANGUAGES="Machine Learning · Data Science", ROW2_LABEL="methods", ROW2_DOTS="..........", FRONTEND="Experiment design · Evaluation", ROW3_LABEL="practice", ROW3_DOTS=".........", BACKEND="Reproducibility · Error analysis")).replace("~ /profile", "~ /research"),
        "skills": template("skills", NAME=name, SKILLS_DESCRIPTION="Skill Icons for " + ", ".join(t["name"] for group in groups.values() for t in group) + ".", SKILLS_CONTENT=skill_icons(groups)),
    }
    panels["projects"] = render_projects(fetch(handle, projects["count"], os.environ["GITHUB_TOKEN"]), handle)
    panels["contributions"] = render_contributions(fetch_contributions(handle, os.environ["GITHUB_TOKEN"]), handle)
    panels["open-source"] = template("open-source")
    for kind in ("link-website", "link-linkedin", "contributions", "open-source"):
        panels[f"research-{kind}"] = research_theme(panels[kind])
    return {kind: svg if kind == "research-galton" else fade(svg, FADE_DELAY[kind]) for kind, svg in panels.items()}


def main():
    config, avatar = read_config()
    panels = build(config, avatar)
    paths = {}
    for kind, svg in panels.items():
        digest = hashlib.sha256(svg.encode()).hexdigest()[:12]
        path = ASSETS / f"{kind}-{digest}.svg"
        path.write_text(svg, encoding="utf-8")
        paths[kind] = path.relative_to(ROOT).as_posix()
    links = config["links"]
    handle = config["profile"]["handle"]
    software = f'''![{config["profile"]["name"]} — {handle}]({paths["header"]})

<p align="center">
  <a href="{html.escape(links["website"], quote=True)}"><img src="{paths["link-website"]}" alt="Website: {valid_url(links["website"])}" width="49.4%"></a>&nbsp;&nbsp;<a href="{html.escape(links["linkedin"], quote=True)}"><img src="{paths["link-linkedin"]}" alt="LinkedIn: {valid_url(links["linkedin"])}" width="49.4%"></a>
</p>

![Terminal profile with ASCII art and system information]({paths["terminal"]})

![Technology icons grouped by languages, frontend, and backend APIs]({paths["skills"]})

[![Pinned projects, generated from the public GitHub profile]({paths["projects"]})](https://github.com/{handle})

[![Contribution activity over the last twelve months]({paths["contributions"]})](https://github.com/{handle}?tab=overview)

![Open source projects: OpenResearch, OpenCode and Excalidraw]({paths["open-source"]})
'''
    research = f'''![{config["profile"]["name"]} — AI Research]({paths["research-header"]})

<p align="center">
  <a href="{html.escape(links["website"], quote=True)}"><img src="{paths["research-link-website"]}" alt="Website" width="49.4%"></a>&nbsp;&nbsp;<a href="{html.escape(links["linkedin"], quote=True)}"><img src="{paths["research-link-linkedin"]}" alt="LinkedIn" width="49.4%"></a>
</p>

![Galton board simulation of 28 trials beside AI research profile information]({paths["research-galton"]})

![AI research technologies and skills](assets/research-skills.svg)

![Publications](assets/publications.svg)

[![Contribution activity over the last twelve months]({paths["research-contributions"]})](https://github.com/{handle}?tab=overview)

![Open source projects: OpenResearch, OpenCode and Excalidraw]({paths["research-open-source"]})
'''
    readme = f'''<details name="profile-view">
<summary align="right">AI RESEARCH</summary>

{research}
</details>

<details name="profile-view" open>
<summary align="right">SOFTWARE ENGINEERING</summary>

{software}
</details>
'''
    (ROOT / "README.md").write_text(readme, encoding="utf-8")
    (ROOT / "research.md").write_text(research, encoding="utf-8")
    for kind in KINDS:
        for old in ASSETS.glob(f"{kind}-????????????.svg"):
            if old.relative_to(ROOT).as_posix() != paths[kind]:
                old.unlink()


if __name__ == "__main__":
    main()
