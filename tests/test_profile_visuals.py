import importlib.util
from datetime import date, timedelta
from pathlib import Path
import tempfile
import unittest
import xml.etree.ElementTree as ET

path = Path(__file__).resolve().parents[1] / "scripts/render_profile_visuals.py"
spec = importlib.util.spec_from_file_location("render", path)
r = importlib.util.module_from_spec(spec)
spec.loader.exec_module(r)


def fixture_days():
    return {date(2025, 1, 1) + timedelta(days=i): i % 19 for i in range(365)}


class ProfileVisualTests(unittest.TestCase):
    def test_normalization_and_grid(self):
        days=fixture_days()
        weeks=[{"contributionDays":[{"date":d.isoformat(),"contributionCount":v} for d,v in days.items()]}]
        got=r.normalized_days(weeks)
        self.assertEqual(got,days)
        cols,grid=r.layout_days(got)
        self.assertIn(cols,(53,54))
        self.assertEqual(len(grid),365)
        self.assertEqual(sum(c for d,c in grid.values()),sum(days.values()))

    def test_invalid_calendar(self):
        with self.assertRaises(ValueError):
            r.normalized_days([])
        with self.assertRaises(ValueError):
            r.normalized_days([{"contributionDays":[{"date":"2025-01-01","contributionCount":-1}]}])
        with self.assertRaises(ValueError):
            r.normalized_days([{"contributionDays":[{"date":"2025-01-01","contributionCount":1},{"date":"2025-01-03","contributionCount":2}]}])

    def test_svg_outputs_and_real_labels(self):
        days=fixture_days()
        for svg in (r.header(),r.snake(days),r.calendar_3d(days),r.pending("Calendar")):
            ET.fromstring(svg)
        snake,calendar=r.snake(days),r.calendar_3d(days)
        self.assertIn("animateMotion",snake)
        self.assertIn(f"{sum(days.values()):,} contributions",calendar)
        self.assertNotIn("DEMO DATA",calendar)
        self.assertIn("DEMO DATA",r.calendar_3d(days,True))

    def test_empty_activity_not_inflated(self):
        days={date(2025,1,1)+timedelta(days=i):0 for i in range(365)}
        self.assertIn("0 contributions",r.calendar_3d(days))
        ET.fromstring(r.snake(days))

    def test_escape_and_repository_validation(self):
        repos={name:{"full_name":"Malay5974/"+name,"private":False,"description":"<script>& input","language":"TypeScript","stargazers_count":12,"forks_count":1} for name in r.REPOS}
        r.validate_repos(repos)
        svg=r.repository_card(next(iter(repos)),next(iter(repos.values())))
        ET.fromstring(svg)
        self.assertNotIn("<script>",svg)
        self.assertIn("&lt;script&gt;&amp;",svg)
        next(iter(repos.values()))["private"]=True
        with self.assertRaises(ValueError):
            r.validate_repos(repos)

    def test_save_is_repeatable(self):
        with tempfile.TemporaryDirectory() as d:
            path=Path(d)
            files={"header.svg":r.header()}
            r.save(path,files)
            mtime=(path/"header.svg").stat().st_mtime_ns
            r.save(path,files)
            self.assertEqual(mtime,(path/"header.svg").stat().st_mtime_ns)


if __name__=="__main__":
    unittest.main()
