import unittest
import xml.etree.ElementTree as ET
from datetime import date, timedelta
from unittest.mock import patch

from contributions import COLORS, fetch, render


def calendar_fixture():
    # Leap year plus partial first/last weeks: 54 columns, including Feb 29.
    start = date(2023, 12, 30)
    weeks = [{"contributionDays": []}]
    for i in range(367):
        when = start + timedelta(days=i)
        weekday = (when.weekday() + 1) % 7
        if weekday == 0:
            weeks.append({"contributionDays": []})
        weeks[-1]["contributionDays"].append({
            "date": when.isoformat(), "weekday": weekday,
            "contributionCount": i % 5, "contributionLevel": list(COLORS)[i % 5],
        })
    return {"totalContributions": sum(d["contributionCount"] for w in weeks for d in w["contributionDays"]), "weeks": weeks}


class ContributionsTests(unittest.TestCase):
    def test_calendar_keeps_dates_levels_and_partial_weeks(self):
        calendar = calendar_fixture()
        self.assertEqual(len(calendar["weeks"]), 54)
        svg = render(calendar, "A&B")
        root = ET.fromstring(svg)
        ns = {"s": "http://www.w3.org/2000/svg"}
        cells = [r for r in root.findall("s:rect", ns) if r.find("s:title", ns) is not None]
        self.assertEqual(len(cells), 367)
        self.assertEqual(float(cells[0].attrib["y"]), 254)
        self.assertLess(float(cells[-1].attrib["x"]) + 11, 880)
        self.assertIn("2024-02-29:", svg)
        self.assertIn("A&amp;B", svg)
        self.assertEqual({r.attrib["fill"] for r in cells}, set(COLORS.values()))

    def test_zero_activity_is_valid_but_missing_calendar_is_not(self):
        calendar = calendar_fixture()
        calendar["totalContributions"] = 0
        for week in calendar["weeks"]:
            for day in week["contributionDays"]:
                day.update(contributionCount=0, contributionLevel="NONE")
        self.assertIn("0 contributions", render(calendar, "Dexaroz"))
        with self.assertRaises(ValueError):
            render({"totalContributions": 0, "weeks": []}, "Dexaroz")

    def test_fetch_extracts_calendar(self):
        calendar = calendar_fixture()
        with patch("contributions.fetch_user", return_value={"contributionsCollection": {"contributionCalendar": calendar}}) as request:
            self.assertEqual(fetch("Dexaroz", "test-token"), calendar)
        self.assertEqual(request.call_args.args[1], {"login": "Dexaroz"})


if __name__ == "__main__":
    unittest.main()
