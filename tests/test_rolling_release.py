"""Silux is a rolling release: each version is the day it was published,
«AAAA.M.D», and «AAAA.M.D.N» for another release the same day. There are no
channels. The updater still reads the pruebas' «0.4.0rcN» to compare with
them, and only normal releases count."""

import datetime
import io
import json
import re
import unittest

from silux import __version__, render, updates


def release(tag: str, prerelease: bool = False, draft: bool = False) -> dict:
    base = f"https://github.com/rcv11x/silux/releases/download/{tag}/"
    return {"tag_name": tag, "draft": draft, "prerelease": prerelease,
            "html_url": f"https://github.com/rcv11x/silux/releases/tag/{tag}",
            "assets": [{"name": n, "browser_download_url": base + n}
                       for n in (updates.NORMAL, updates.COMPAT, updates.SUMS)]}


class TestTheVersion(unittest.TestCase):
    def test_a_day_with_no_leading_zeros(self):
        # The last prueba stays until the first date is published.
        if __version__ == "0.4.0rc14":
            self.skipTest("the prueba14 until the first release by date")
        match = re.fullmatch(r"(\d{4})\.([1-9]\d?)\.([1-9]\d?)(\.[1-9]\d*)?", __version__)
        self.assertIsNotNone(match, f"{__version__} isn't AAAA.M.D or AAAA.M.D.N")
        datetime.date(*(int(n) for n in match.groups()[:3]))

    def test_each_version_once(self):
        # A correction the same day takes a fourth number, never the same
        # version again.
        import pathlib
        changelog = (pathlib.Path(__file__).resolve().parent.parent / "CHANGELOG.md").read_text(
            encoding="utf-8")
        # With its code name or without: «## 2026.12.17 «Thompson» (…)».
        versions = re.findall(r"^## (\d{4}\.\d{1,2}\.\d{1,2}(?:\.\d+)?)(?: |$)", changelog,
                              re.MULTILINE)
        self.assertIn(__version__, versions)
        self.assertEqual(len(versions), len(set(versions)), versions)

    def test_shown_as_it_is(self):
        self.assertEqual(render.version("2026.11.28"), "2026.11.28")
        self.assertEqual(render.version("2026.12.5"), "2026.12.5")
        self.assertEqual(render.version("2026.12.6.1"), "2026.12.6.1")


def landing_on(tag: str):
    """`/releases/latest` as GitHub answers it, sent to `tag`'s page."""
    reply = io.BytesIO()
    reply.geturl = lambda: f"https://github.com/rcv11x/silux/releases/tag/{tag}"
    return lambda url, timeout: reply


class TestTheUpdater(unittest.TestCase):
    def test_a_date_is_ahead_of_every_prueba(self):
        found = updates.release_for_tag("2026.11.28")
        for running in ("0.4.0rc1", "0.4.0rc14", "0.3.0", "2026.11.27"):
            with self.subTest(running=running):
                self.assertTrue(updates.is_newer(found, running))
        self.assertFalse(updates.is_newer(found, "2026.11.28"))
        self.assertTrue(updates.is_current(found, "2026.11.28"))
        self.assertFalse(updates.is_newer(found, "2026.12.1"))

    def test_no_channels(self):
        self.assertFalse(hasattr(updates, "channel_for"))
        self.assertFalse(hasattr(updates, "CHANNELS"))

    def test_check_reads_the_tag_it_lands_on(self):
        found = updates.check(landing_on("2026.11.28"))
        self.assertEqual(found.version_text, "2026.11.28")
        self.assertEqual(set(found.assets), {updates.NORMAL, updates.COMPAT, updates.ARM, updates.SUMS})


class TestASecondReleaseTheSameDay(unittest.TestCase):
    def test_the_fourth_number_is_read(self):
        self.assertEqual(updates.parse_version("2026.12.6.1"), (2026, 12, 6, 1))
        self.assertEqual(updates.parse_version("2026.12.6"), (2026, 12, 6))
        found = updates.check(landing_on("2026.12.6.1"))
        self.assertEqual(found.version_text, "2026.12.6.1")
        self.assertEqual(found.tag, "2026.12.6.1")

    def test_it_sorts_between_its_day_and_the_next(self):
        order = [updates.release_for_tag(tag).order for tag in
                 ("2026.12.5", "2026.12.6", "2026.12.6.1", "2026.12.6.2", "2026.12.6.9",
                  "2026.12.6.10", "2026.12.7")]
        self.assertEqual(order, sorted(order))

    def test_who_is_offered_it(self):
        found = updates.release_for_tag("2026.12.6.1")
        for running in ("2026.12.6", "2026.12.5", "0.4.0rc14"):
            with self.subTest(running=running):
                self.assertTrue(updates.is_newer(found, running))
        self.assertFalse(updates.is_newer(found, "2026.12.6.1"))
        self.assertTrue(updates.is_current(found, "2026.12.6.1"))
        self.assertFalse(updates.is_current(found, "2026.12.6"))
        self.assertFalse(updates.is_newer(found, "2026.12.7"))
        self.assertFalse(updates.is_newer(updates.release_for_tag("2026.12.6"), "2026.12.6.1"))

    def test_from_2026_12_6_on_it_comes_straight(self):
        # A correction of a published version the same day: the published
        # 2026.12.6's updater, the first to read a fourth number, offers it
        # directly, and so does today's to whoever has the version it fixes.
        from tests.test_date_versions_on_old_updaters import load
        old = load("updates_2026_12_6.py", "2026.12.6")
        listing = json.dumps([release("2026.12.8.1"), release("2026.12.8")]).encode()
        found = old.check(lambda url, timeout: io.BytesIO(listing))
        self.assertEqual(found.tag, "2026.12.8.1")
        self.assertTrue(old.is_newer(found, "2026.12.6"))
        found = updates.check(landing_on("2026.12.8.1"))
        self.assertTrue(updates.is_newer(found, "2026.12.8"))

    def test_before_2026_12_6_in_two_steps(self):
        # 2026.12.5 skips the correction and takes the version it fixes;
        # from there, the correction.
        from tests.test_date_versions_on_old_updaters import load
        old = load("updates_2026_12_5.py", "2026.12.5")
        listing = json.dumps([release("2026.12.8.1"), release("2026.12.8")]).encode()
        first = old.check(lambda url, timeout: io.BytesIO(listing))
        self.assertEqual(first.tag, "2026.12.8")
        self.assertTrue(old.is_newer(first, "2026.12.5"))
        second = updates.check(landing_on("2026.12.8.1"))
        self.assertTrue(updates.is_newer(second, "2026.12.8"))

    def test_it_crosses_to_the_child_and_back(self):
        # The check runs in a child process and comes back as JSON.
        from dataclasses import asdict
        found = updates.release_for_tag("2026.12.6.1")
        back = updates._release_from(json.loads(json.dumps(asdict(found))))
        self.assertEqual(back, found)
        self.assertEqual(back.order, found.order)

    def test_the_published_updater_skips_it(self):
        # 2026.12.5 reads three numbers only: a fourth one reaches nobody
        # until a release that understands it is out.
        from tests.test_date_versions_on_old_updaters import load
        old = load("updates_2026_12_5.py", "2026.12.5")
        listing = json.dumps([release("2026.12.6.1"), release("2026.12.6")]).encode()
        found = old.check(lambda url, timeout: io.BytesIO(listing))
        self.assertEqual(found.tag, "2026.12.6")


class TestTheSettings(unittest.TestCase):
    def test_a_saved_channel_is_ignored(self):
        import os
        import tempfile
        from unittest import mock

        from silux import settings
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        with mock.patch.dict(os.environ, {"XDG_CONFIG_HOME": folder.name}):
            settings.config_dir().mkdir(parents=True)
            settings.config_path().write_text(json.dumps(
                {"update_channel": "stable", "check_updates_migrated": True,
                 "check_updates": False}), encoding="utf-8")
            loaded = settings.load()
            self.assertFalse(hasattr(loaded, "update_channel"))
            self.assertFalse(loaded.check_updates)
            settings.save(loaded)
            self.assertNotIn("update_channel", settings.config_path().read_text())

    def test_settings_has_no_channel_row(self):
        from silux.settings import Preferences
        from silux.ui.pages.settings import SettingsPage
        from tests import qt
        qt.app()
        page = SettingsPage(Preferences().normalized())
        self.addCleanup(page.deleteLater)
        self.assertFalse(hasattr(page, "update_channel"))


class TestTheVersionIsTheChangelogs(unittest.TestCase):
    """`__version__` is the CHANGELOG's newest dated version, in both
    languages. The publishing commit changes the two at once; one without
    the other builds an AppImage that calls itself another version, and the
    updater offers the release to whoever already has it, forever."""

    def test_the_newest_dated_heading(self):
        import pathlib

        root = pathlib.Path(__file__).resolve().parent.parent
        for name in ("CHANGELOG.md", "CHANGELOG.en.md"):
            headings = re.findall(r'(?m)^## (\d{4}\.\d+\.\d+(?:\.\d+)?)(?: [«"][^«»"]+[»"])? \(',
                                  (root / name).read_text(encoding="utf-8"))
            with self.subTest(changelog=name):
                self.assertTrue(headings)
                self.assertEqual(headings[0], __version__)


if __name__ == "__main__":
    unittest.main()
