import xml.etree.ElementTree as ET
from collections import Counter
from unittest.mock import patch

from update_projects import render
from render_profile import build, read_config


def demo():
    repo = {
        "name": "repo",
        "nameWithOwner": "Dexaroz/repo",
        "description": "Data <science> & AI",
        "stargazerCount": 3,
        "pushedAt": "2026-09-24T12:00:00Z",
        "primaryLanguage": {"name": "Python"},
        "repositoryTopics": {"nodes": [{"topic": {"name": "machine-learning"}}]},
    }
    svg = render([repo])
    ET.fromstring(svg)
    assert "Data &lt;science&gt; &amp; AI" in svg
    assert "★ 3" in svg and "1 pinned" in svg

    config, avatar = read_config()
    config["profile"]["name"] = "Another Person"
    config["profile"]["role"] = "Engineer & Researcher"
    config["links"]["website"] = "https://example.com/new"
    config["technologies"]["languages"][0]["name"] = "Kotlin"
    calendar = {"totalContributions": 3, "weeks": [{"contributionDays": [
        {"date": "2026-09-24", "weekday": 4, "contributionCount": 3, "contributionLevel": "FIRST_QUARTILE"}
    ]}]}
    with patch.dict("os.environ", {"GITHUB_TOKEN": "test"}), patch("render_profile.fetch", return_value=[repo]), patch("render_profile.fetch_contributions", return_value=calendar):
        panels = build(config, avatar)
    assert "Another Person" in panels["header"] and "Engineer &amp; Researcher" in panels["header"]
    assert "example.com/new" in panels["link-website"]
    assert "Kotlin" in panels["terminal"] and "Another Person" in panels["terminal"]
    board = ET.fromstring(panels["research-galton"])
    ns = "{http://www.w3.org/2000/svg}"
    assert board.attrib["viewBox"] == "0 0 900 346"
    assert "Machine Learning" in panels["research-galton"] and "#C5FF41" in panels["research-galton"]
    moving = board.findall(f".//{ns}circle[@class='moving-ball']")
    settled = board.findall(f".//{ns}circle[@class='settled-ball']")
    assert len(moving) == len(settled) == 28
    landings = Counter(int(ball.find(f"{ns}animateMotion").attrib["path"].split()[-2]) for ball in moving)
    deposits = Counter(117 + round((float(ball.attrib["cx"]) - 117) / 32) * 32 for ball in settled)
    assert landings == deposits
    assert all(ball.find(f"{ns}animateMotion").attrib["path"].count(" Q ") == 6 for ball in moving)
    assert len(board.findall(f".//{ns}circle")) >= 21
    assert "moving-ball { display: none; }" in panels["research-galton"]
    assert 'class="panel-fade"' not in panels["research-galton"]
    assert not any(rect.attrib.get("fill") == "url(#scan)" for rect in board.findall(f".//{ns}rect"))
    terminal = ET.fromstring(panels["terminal"])
    scan = {
        "attributeName": "y", "values": "66;291;66", "dur": "3s", "repeatCount": "indefinite"
    }
    assert terminal.find(f".//{ns}animate").attrib == scan
    assert not any(element.attrib == scan for element in board.findall(f".//{ns}animate"))
    assert "Dexaroz pinned projects" in panels["projects"]
    assert "3 contributions" in panels["contributions"]
    for kind, panel in panels.items():
        ET.fromstring(panel)
        assert "prefers-reduced-motion" in panel
        if kind != "research-galton":
            assert 'class="panel-fade"' in panel


if __name__ == "__main__":
    demo()
