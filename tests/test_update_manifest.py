"""Offline checks for release manifest generation."""

from contextlib import redirect_stderr
import hashlib
import io
import os
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
import xml.etree.ElementTree as ET

import update_manifest


class UpdateManifestTests(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.addCleanup(os.chdir, os.getcwd())
        os.chdir(temporary.name)
        Path("manifest.xml").write_text(
            '<PoBVersion><Version number="1.2.3" /></PoBVersion>', encoding="utf-8",
        )

    def test_missing_config_does_not_overwrite_manifest(self):
        original = Path("manifest.xml").read_bytes()
        with self.assertRaises(FileNotFoundError):
            update_manifest.create_manifest(replace=True)
        self.assertEqual(Path("manifest.xml").read_bytes(), original)
        self.assertFalse(Path("manifest-updated.xml").exists())

    def test_empty_config_does_not_write_manifest(self):
        Path("manifest.cfg").write_text("# empty\n", encoding="utf-8")
        with self.assertRaisesRegex(ValueError, "at least one section"):
            update_manifest.create_manifest()
        self.assertFalse(Path("manifest-updated.xml").exists())

    def test_cli_reports_config_errors_with_nonzero_exit(self):
        stderr = io.StringIO()
        with patch("sys.argv", ["update_manifest.py"]), redirect_stderr(stderr):
            with self.assertRaises(SystemExit) as raised:
                update_manifest.cli()
        self.assertEqual(raised.exception.code, 1)
        self.assertIn("manifest.cfg", stderr.getvalue())
        self.assertFalse(Path("manifest-updated.xml").exists())

    def test_valid_config_preserves_normalized_hashes(self):
        Path("program").mkdir()
        Path("program/example.lua").write_bytes(b"one\ntwo\r\nthree\r")
        Path("manifest.cfg").write_text("[program]\npath = program\n", encoding="utf-8")
        update_manifest.create_manifest()
        root = ET.parse("manifest-updated.xml").getroot()
        self.assertEqual(root.find("Version").get("number"), "1.2.3")
        self.assertEqual(root.find("Source").get("part"), "program")
        file = root.find("File")
        self.assertEqual(file.get("name"), "example.lua")
        self.assertEqual(file.get("sha1"), hashlib.sha1(b"one\r\ntwo\r\nthree\r\n").hexdigest())


if __name__ == "__main__":
    unittest.main()
