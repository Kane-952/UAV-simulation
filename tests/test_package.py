"""Public entry points, local navigation and scope of the private trial forms."""
import re
import os
from pathlib import Path
import unittest
from html.parser import HTMLParser
from urllib.parse import unquote, urlsplit

from qualification.common import ROOT, read_csv
from qualification.platforms import ROUTES, load
from qualification.trials import KEYS


class Links(HTMLParser):
    def __init__(self):
        super().__init__()
        self.files = []

    def handle_starttag(self, tag, attrs):
        for key, value in attrs:
            if key in ("href", "src"):
                self.files.append(value)


class PackageTests(unittest.TestCase):
    def local_file(self, file, ref):
        url = urlsplit(ref)
        if url.scheme == "https" or not url.path:
            return
        target = (file.parent / unquote(url.path)).resolve()
        self.assertFalse(url.scheme or url.netloc)
        self.assertIn(ROOT.resolve(), target.parents)
        self.assertTrue(target.is_file(), f"Missing {ref} in {file.name}")
        # Catch case mistakes on Windows before viewing the archive on Linux.
        lexical = Path(os.path.normpath(file.parent / unquote(url.path)))
        here = ROOT
        for part in lexical.relative_to(ROOT).parts:
            self.assertIn(part, {p.name for p in here.iterdir()})
            here = here / part

    def test_guides(self):
        base = [ROOT / name for name in ("README.md", "README.zh-CN.md", "SOURCES.md")]
        for name in ("docs", "program", "sourcing", "hardware"):
            base.extend((ROOT / name).glob("*.md"))
        for file in base:
            for ref in re.findall(r"\]\(([^)\n]+)\)", file.read_text(encoding="utf-8")):
                with self.subTest(file=file.name, ref=ref):
                    self.local_file(file, ref)

    def test_offline_entry(self):
        page = ROOT / "docs/index.html"
        links = Links()
        links.feed(page.read_text(encoding="utf-8"))
        self.assertIn("data.js", links.files)
        for path in links.files:
            self.assertFalse(urlsplit(path).scheme)
            self.local_file(page, path)
        code = (page.parent / "view.js").read_text(encoding="utf-8")
        for link in re.findall(r"link\('([^']+)',", code):
            self.local_file(ROOT / "README.md", link)

    def test_trial_plan(self):
        plan = read_csv(ROOT / "program/flight-plan.csv")
        self.assertEqual([r["id"] for r in plan], [f"G{n}" for n in range(7)])
        self.assertTrue(all(all(v.strip() for v in r.values()) for r in plan))
        self.assertEqual(set(plan[5]["scope"].split()), set(ROUTES) - {"D"})
        self.assertEqual(len(KEYS), len(set(KEYS)))
        self.assertTrue({"recording_sha256", "report_sha256", "log_sha256", "disposition"} <= set(KEYS))

    def test_supply_scope(self):
        parts = load()
        self.assertEqual(len(parts), 51)
        self.assertEqual({a["route"] for a in parts}, set(ROUTES))
        for row in parts:
            self.assertTrue(row["source"] == "Project allowance" or row["source"].startswith("https://"))
            self.assertTrue(row["item"] and row["label_zh"] and row["confirm"])
