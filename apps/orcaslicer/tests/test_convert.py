"""Tests for convert/convert.py, run on the files tests/extract-upstream.sh took out of the pinned image.

    python3 -m unittest discover -s tests

They fail when the pinned upstream image lacks a file or folder the conversion edits, when an anchor no longer
matches, and when the conversion would carry on past a missing file instead of stopping.
"""

from __future__ import annotations

import os
import re
import shutil
import sys
import tempfile
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO = HERE.parent
UPSTREAM = HERE / ".upstream"
sys.path.insert(0, str(REPO / "convert"))
import convert  # noqa: E402

os.environ.setdefault("AHI_SKIP_FONTS", "1")  # the fonts come from the Dockerfile's fonts stage


_LOCAL: Path | None = None


def fresh_root() -> Path:
    """A converted-from-scratch copy of the upstream files, on local disk (one read of tests/.upstream)."""
    global _LOCAL
    if not UPSTREAM.is_dir():
        raise unittest.SkipTest("run tests/extract-upstream.sh first (tests/run.sh does)")
    if _LOCAL is None:
        _LOCAL = Path(tempfile.mkdtemp(prefix="ahi-orca-upstream-"))
        shutil.copytree(UPSTREAM, _LOCAL, dirs_exist_ok=True, symlinks=True)
    root = Path(tempfile.mkdtemp(prefix="ahi-orca-"))
    shutil.copytree(_LOCAL, root, dirs_exist_ok=True, symlinks=True)
    return root


class UpstreamHasEverything(unittest.TestCase):
    def test_every_edited_file_is_in_the_pinned_image(self):
        missing = [rel for rel in convert.EDITED if not (UPSTREAM / rel).is_file()]
        self.assertEqual(missing, [], "files convert.py edits are missing from the pinned image")

    def test_every_folder_added_to_is_in_the_pinned_image(self):
        missing = [rel for rel in convert.FOLDERS if not (UPSTREAM / rel).is_dir()]
        self.assertEqual(missing, [], "folders convert.py adds to are missing from the pinned image")


class Pins(unittest.TestCase):
    def test_dockerfile_defaults_match_upstream_env(self):
        env = dict(line.split("=", 1) for line in (REPO / "upstream.env").read_text().splitlines()
                   if line and not line.startswith("#"))
        docker = (REPO / "Dockerfile").read_text()
        keys = ["ORCASLICER_IMAGE", "ORCASLICER_VERSION", "ORCASLICER_DIGEST", "FONTSOURCE_VERSION"]
        keys += [key for key in env if key.startswith("ORCA_FORK_")]
        for key in keys:
            self.assertIn(f"ARG {key}={env[key]}\n", docker, key)


class Conversion(unittest.TestCase):
    def setUp(self):
        self.root = fresh_root()

    def tearDown(self):
        shutil.rmtree(self.root, ignore_errors=True)

    def read(self, rel: str) -> str:
        return (self.root / rel).read_text(encoding="utf-8")

    def test_converts_the_pinned_image(self):
        convert.main(["convert.py", str(self.root)])
        index = self.read(f"{convert.DASHBOARD}/index.html")
        self.assertIn('href="./ahi/ahi-dashboard.css"', index)
        self.assertIn("<title>OrcaSlicer</title>", index)
        self.assertTrue((self.root / convert.DASHBOARD / "ahi/ahi-dashboard.css").is_file())
        # Selkies' own on-disk client stays as it was (init-selkies-config brands it for external hosts).
        self.assertNotIn("ahi-dashboard.css", self.read(f"{convert.DASHBOARD_SRC}/index.html"))
        # The copy keeps every file of Selkies' client.
        src = self.root / convert.DASHBOARD_SRC
        for path in src.rglob("*"):
            if path.is_file():
                self.assertTrue((self.root / convert.DASHBOARD / path.relative_to(src)).is_file(), path)
        self.assertTrue((self.root / "usr/share/themes/ArtisanHub/gtk-3.0/gtk.css").is_file())
        self.assertTrue((self.root / "usr/share/themes/ArtisanHub/gtk-4.0/gtk.css").is_file())
        self.assertFalse((self.root / "usr/share/themes/ArtisanHub/labwc").exists())
        self.assertIn("gtk-theme-name=ArtisanHub", self.read(convert.GTK_SETTINGS))
        dark = re.search(r"@media \(prefers-color-scheme: dark\).*?\}\s*\}", self.read(convert.GLOBAL_CSS), re.S).group(0)
        for name, value in convert.GLOBAL_DARK.items():
            self.assertRegex(dark, r"%s\s*:\s*%s;" % (re.escape(name), re.escape(value)))
        guide = self.read(convert.GUIDE_DARK)
        self.assertNotRegex(guide, r"(?i)#009688|#2D2D31")
        for rel in convert.FONT_FILES:
            self.assertIn(convert.FONT_NEW, self.read(rel))
        s6 = self.root / convert.S6
        self.assertTrue((s6 / "init-ahi-orca/run").is_file())
        self.assertEqual((s6 / "init-ahi-orca/type").read_text().strip(), "oneshot")
        self.assertTrue((s6 / "init-config-end/dependencies.d/init-ahi-orca").exists())
        self.assertTrue((s6 / "user/contents.d/init-ahi-orca").exists())
        for name in ("init-ahi-files", "init-ahi-dashboard"):
            self.assertTrue((s6 / f"{name}/run").is_file())
            self.assertEqual((s6 / f"{name}/type").read_text().strip(), "oneshot")
            self.assertTrue((s6 / f"init-config-end/dependencies.d/{name}").exists())
            self.assertTrue((s6 / f"user/contents.d/{name}").exists())
        self.assertTrue((s6 / "init-ahi-files/dependencies.d/init-ahi-orca").exists())
        # The page's manifest is written after Selkies brands its own copy.
        self.assertTrue((s6 / "init-ahi-dashboard/dependencies.d/init-selkies-config").exists())
        self.assertIn('"theme_color": "#172028"', self.read(f"{convert.S6}/init-ahi-dashboard/run"))
        # B49: the inbox watcher after the desktop (Selkies' session, which runs the bus); no bus of our own.
        self.assertEqual((s6 / "svc-ahi-inbox/type").read_text().strip(), "longrun")
        self.assertTrue((s6 / "user/contents.d/svc-ahi-inbox").exists())
        self.assertTrue(os.access(s6 / "svc-ahi-inbox/run", os.X_OK))
        self.assertTrue((s6 / "svc-ahi-inbox/dependencies.d/svc-selkies").exists())
        self.assertFalse((s6 / "svc-ahi-bus").exists())
        self.assertTrue(os.access(self.root / convert.SESSION_ENV, os.X_OK))
        self.assertIn("selkies-session-env.json", self.read(f"{convert.S6}/svc-ahi-inbox/run"))
        # Q9: OrcaSlicer starts through ahi-orca, from the autostart and from the inbox watcher.
        self.assertTrue(os.access(self.root / convert.ORCA_LAUNCHER, os.X_OK))
        for rel in convert.AUTOSTARTS:
            self.assertEqual(self.read(rel).strip(), "/usr/local/bin/ahi-orca")
        self.assertNotIn("/opt/orcaslicer/AppRun", self.read(f"{convert.S6}/svc-ahi-inbox/run"))
        self.assertIn('"single_instance": true', self.read(f"{convert.S6}/init-ahi-orca/run"))
        # Q8: web addresses open in Firefox through ahi-open-url, which stands in for the hardened desktop's xdg-open.
        for rel in (convert.OPENER, convert.XDG_OPEN, convert.FIREFOX, convert.SIGNINS):
            self.assertTrue(os.access(self.root / rel, os.X_OK), rel)
        self.assertIn("ahi-browser.desktop", self.read(convert.MIMEAPPS))
        self.assertIn("Exec=/usr/local/bin/ahi-open-url %u", self.read(convert.BROWSER_DESKTOP))
        import json
        policies = json.loads(self.read(convert.FIREFOX_POLICIES))["policies"]
        self.assertEqual(policies["WebsiteFilter"]["Block"], ["file:///*"])
        self.assertFalse(policies["PasswordManagerEnabled"])
        self.assertEqual((s6 / "init-ahi-browser/type").read_text().strip(), "oneshot")
        for dep in ("init-selkies-config", "init-ahi-orca"):
            self.assertTrue((s6 / f"init-ahi-browser/dependencies.d/{dep}").exists(), dep)
        self.assertTrue((s6 / "init-config-end/dependencies.d/init-ahi-browser").exists())
        self.assertTrue((s6 / "user/contents.d/init-ahi-browser").exists())
        # Q9: the farm's connection, taken before OrcaSlicer starts and when it closes.
        self.assertTrue(os.access(self.root / convert.FARM_CONNECT, os.X_OK))
        self.assertEqual((s6 / "init-ahi-farm/type").read_text().strip(), "oneshot")
        for dep in ("init-ahi-orca", "init-ahi-files"):
            self.assertTrue((s6 / f"init-ahi-farm/dependencies.d/{dep}").exists(), dep)
        self.assertTrue((s6 / "init-config-end/dependencies.d/init-ahi-farm").exists())
        self.assertTrue((s6 / "user/contents.d/init-ahi-farm").exists())
        inbox = self.read(f"{convert.S6}/svc-ahi-inbox/run")
        self.assertIn("ahi-farm-connect apply", inbox)
        self.assertNotIn(". /config/.config/ahi-farm/env", inbox)   # read as values, never run as root

    def test_the_light_values_are_left_alone(self):
        before = self.read(convert.GLOBAL_CSS)
        light = before.split("@media (prefers-color-scheme: dark)")[0]
        convert.main(["convert.py", str(self.root)])
        self.assertEqual(self.read(convert.GLOBAL_CSS).split("@media (prefers-color-scheme: dark)")[0], light)


class StopsOnMissing(unittest.TestCase):
    def test_each_missing_file_stops_the_conversion(self):
        for rel in convert.EDITED:
            with self.subTest(rel=rel):
                root = fresh_root()
                try:
                    (root / rel).unlink()
                    with self.assertRaises(convert.ConvertError) as caught:
                        convert.main(["convert.py", str(root)])
                    self.assertIn(rel, str(caught.exception))
                finally:
                    shutil.rmtree(root, ignore_errors=True)

    def test_each_missing_folder_stops_the_conversion(self):
        for rel in convert.FOLDERS:
            with self.subTest(rel=rel):
                root = fresh_root()
                try:
                    shutil.rmtree(root / rel)
                    with self.assertRaises(convert.ConvertError):
                        convert.main(["convert.py", str(root)])
                finally:
                    shutil.rmtree(root, ignore_errors=True)

    def test_a_changed_anchor_stops_the_conversion(self):
        root = fresh_root()
        try:
            sheet = next((root / convert.DASHBOARD_SRC / "assets").glob("main-*.css"))
            sheet.write_text(sheet.read_text().replace(".theme-pill", ".mode-pill"))
            with self.assertRaises(convert.ConvertError) as caught:
                convert.main(["convert.py", str(root)])
            self.assertIn(".theme-pill", str(caught.exception))
        finally:
            shutil.rmtree(root, ignore_errors=True)


class OpenerOpensTheWebOnly(unittest.TestCase):
    """ahi-open-url hands http and https addresses to Firefox and refuses anything else."""

    def run_opener(self, url):
        import subprocess
        fake = Path(tempfile.mkdtemp(prefix="ahi-opener-"))
        opener = fake / "ahi-open-url"
        body = (REPO / "convert/files/browser/ahi-open-url").read_text().replace(
            "/usr/local/bin/ahi-firefox", str(fake / "firefox"))
        opener.write_text(body)
        (fake / "firefox").write_text('#!/bin/sh\necho "$@" > "$(dirname "$0")/opened"\n')
        os.chmod(opener, 0o755)
        os.chmod(fake / "firefox", 0o755)
        done = subprocess.run([str(opener), url], capture_output=True, text=True)
        opened = (fake / "opened").read_text().strip() if (fake / "opened").exists() else None
        shutil.rmtree(fake)
        return done.returncode, opened

    def test_web_addresses_open(self):
        for url in ("https://orcaslicer.com/login?x=1", "http://localhost:41172/callback"):
            self.assertEqual(self.run_opener(url), (0, f"--new-tab {url}"))

    def test_anything_else_is_refused(self):
        for url in ("file:///etc/passwd", "/config", "", "javascript:alert(1)", "-P", "--new-instance"):
            code, opened = self.run_opener(url)
            self.assertNotEqual(code, 0, url)
            self.assertIsNone(opened, url)



class SessionEnvironment(unittest.TestCase):
    """svc-ahi-inbox starts OrcaSlicer with the session's environment, read by ahi_session_env.py."""

    def run_reader(self, body):
        import subprocess
        d = Path(tempfile.mkdtemp(prefix="ahi-env-"))
        try:
            f = d / "selkies-session-env.json"
            f.write_text(body)
            done = subprocess.run([sys.executable, "-I", str(REPO / "convert/files/inbox/ahi_session_env.py"), str(f)],
                                  capture_output=True)
            return done.returncode, done.stdout
        finally:
            shutil.rmtree(d)

    def test_reads_the_session(self):
        code, out = self.run_reader('{"WAYLAND_DISPLAY": "wayland-0", "DBUS_SESSION_BUS_ADDRESS": "unix:path=/x/bus",'
                                    ' "PWD": "/run", "lower": "x", "N": 1}')
        self.assertEqual(code, 0)
        pairs = out.split(b"\0")
        self.assertIn(b"WAYLAND_DISPLAY", pairs)
        self.assertIn(b"unix:path=/x/bus", pairs)
        self.assertNotIn(b"PWD", pairs)
        self.assertNotIn(b"lower", pairs)
        self.assertNotIn(b"N", pairs)

    def test_refuses_what_is_not_an_object(self):
        for body in ("[]", "not json", ""):
            self.assertEqual(self.run_reader(body), (1, b""), body)


if __name__ == "__main__":
    unittest.main()
