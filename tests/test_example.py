"""Check the example's HTML against the inputs used by the Luau generator."""

import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from html.parser import HTMLParser
from pathlib import Path


SKILL = Path(__file__).resolve().parents[1] / "roblox-ui-maker"


class Page(HTMLParser):
    def __init__(self, path):
        super().__init__()
        self.links = []
        self.groups = []
        self.targets = set()
        self.icons = set()
        self.feed(path.read_text(encoding="utf-8"))
        self.close()

    def handle_starttag(self, tag, attrs):
        attrs = dict(attrs)
        if tag == "a" and "href" in attrs:
            self.links.append(attrs["href"])
        if "grp" in attrs.get("class", "").split():
            self.groups.append(attrs["data-g"])
        if "data-opens" in attrs:
            self.targets.add(attrs["data-opens"])
        if tag == "img" and attrs.get("src", "").startswith("icons/"):
            self.icons.add(Path(attrs["src"]).stem)


class ExampleTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        tmp = tempfile.TemporaryDirectory()
        cls.addClassCleanup(tmp.cleanup)
        ui = Path(tmp.name) / "ui"
        shutil.copytree(SKILL / "templates" / "examples", ui, ignore=shutil.ignore_patterns("*.html"))
        shutil.copytree(SKILL / "styles", ui / "styles")
        subprocess.run(
            [sys.executable, "-X", "utf8", "build.py"], cwd=ui,
            env={**os.environ, "UI_STYLE": "stud"}, check=True,
        )
        cls.config = json.loads((ui / "rbx.json").read_text(encoding="utf-8"))
        cls.icons = json.loads((ui / "icons.json").read_text(encoding="utf-8"))
        cls.index = Page(ui / "index.html")
        cls.pages = {p.stem: Page(p) for p in ui.glob("*.html") if p.name != "index.html"}

    def test_gallery_links(self):
        self.assertIn("hud_phone", self.pages)
        self.assertCountEqual(self.index.links, [name + ".html" for name in self.pages])

    def test_export_groups(self):
        for screen in self.config["screens"]:
            page = screen["page"]
            self.assertIn(page, self.pages)
            for group in screen["groups"]:
                # gen.py also supports borrowing a group from another page.
                source, name = page, group
                if isinstance(group, dict):
                    source, name = group["page"], group["group"]
                with self.subTest(screen=screen["name"], page=source, group=name):
                    self.assertIn(source, self.pages)
                    self.assertEqual(self.pages[source].groups.count(name), 1)
        for page in self.config["templates"]:
            self.assertIn(page, self.pages)
            self.assertTrue(self.pages[page].groups, f"No templates in {page}.html")

    def test_button_targets(self):
        screens = {screen["name"] for screen in self.config["screens"]}
        self.assertIn("Shop", self.pages["hud"].targets)
        for name, page in self.pages.items():
            with self.subTest(page=name):
                missing = page.targets - screens
                self.assertFalse(missing, f"Unknown screens in {name}.html: {missing}")

    def test_icon_manifest(self):
        self.assertTrue(self.pages["hud"].icons)
        for name, page in self.pages.items():
            with self.subTest(page=name):
                missing = page.icons - self.icons.keys()
                self.assertFalse(missing, f"Missing from icons.json: {missing}")


if __name__ == "__main__":
    unittest.main()
