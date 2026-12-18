"""ahi-bambu-cloud: the Bambu Cloud sign-in and Open Bamboo's cloud link, set once per person."""

from __future__ import annotations

import json
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

SCRIPT = Path(__file__).resolve().parent.parent / "fork" / "ahi-bambu-cloud"


class BambuCloud(unittest.TestCase):
    def setUp(self):
        self.dir = Path(tempfile.mkdtemp())
        self.conf = self.dir / "OrcaSlicer.conf"
        self.obn = self.dir / "obn.conf"

    def tearDown(self):
        shutil.rmtree(self.dir, ignore_errors=True)

    def run_it(self):
        return subprocess.run([sys.executable, "-I", str(SCRIPT), str(self.dir)], capture_output=True, text=True,
                              check=True).stdout

    def app(self):
        return json.loads(self.conf.read_text())["app"]

    def certs(self):
        (self.dir / "slicer_cert.pem").write_text("cert")
        (self.dir / "slicer_key.pem").write_text("key")

    def test_adds_bambu_to_orca_only(self):
        self.conf.write_text(json.dumps({"app": {"cloud_providers": "orca", "dark_color_mode": "1"}}))
        self.run_it()
        self.assertEqual(self.app()["cloud_providers"], "orca;bbl")
        self.assertEqual(self.app()["dark_color_mode"], "1")

    def test_new_config_gets_both(self):
        self.run_it()
        self.assertEqual(self.app()["cloud_providers"], "orca;bbl")

    def test_only_once(self):
        self.conf.write_text(json.dumps({"app": {"cloud_providers": "orca"}}))
        self.run_it()
        self.conf.write_text(json.dumps({"app": {"cloud_providers": "orca"}}))  # the person turned it off
        self.run_it()
        self.assertEqual(self.app()["cloud_providers"], "orca")

    def test_broken_conf_left_alone(self):
        self.conf.write_text("{not json")
        self.run_it()
        self.assertEqual(self.conf.read_text(), "{not json")

    def test_obn_untouched_without_certs(self):
        self.obn.write_text("block_cloud = 1\n")
        self.run_it()
        self.assertEqual(self.obn.read_text(), "block_cloud = 1\n")

    def test_obn_opened_with_certs(self):
        self.certs()
        self.obn.write_text("# c\nblock_cloud = 1\nclient_name = OpenBambooNetworking\nlog_level = info\n")
        self.run_it()
        text = self.obn.read_text()
        self.assertIn("block_cloud = 0\n", text)
        self.assertIn("client_name = BambuStudio\n", text)
        self.assertIn("log_level = info\n", text)
        self.assertNotIn("block_cloud = 1", text)

    def test_obn_written_when_missing(self):
        self.certs()
        self.run_it()
        self.assertEqual(self.obn.read_text(), "block_cloud = 0\nclient_name = BambuStudio\n")

    def test_obn_only_once(self):
        self.certs()
        self.run_it()
        self.obn.write_text("block_cloud = 1\n")
        self.run_it()
        self.assertEqual(self.obn.read_text(), "block_cloud = 1\n")


if __name__ == "__main__":
    unittest.main()
