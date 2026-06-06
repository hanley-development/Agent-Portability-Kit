from __future__ import annotations

import tempfile
import unittest
import warnings
import zipfile
from pathlib import Path

from agent_portability_kit.archives import ArchiveSafetyError, safe_extract_archive
from agent_portability_kit.packages import build_deterministic_zip, package_manifest


class PackageArchiveTests(unittest.TestCase):
    def test_zip_build_is_reproducible_and_manifest_has_hashes(self):
        files = {
            "skills/example/SKILL.md": b"---\nname: example\n---\n",
            "plugin.json": b'{"name":"example"}\n',
        }
        with tempfile.TemporaryDirectory() as td:
            first = Path(td) / "first.zip"
            second = Path(td) / "second.zip"
            build_deterministic_zip(files, first)
            build_deterministic_zip(dict(reversed(list(files.items()))), second)

            self.assertEqual(first.read_bytes(), second.read_bytes())
            manifest = package_manifest(files, package_format="codex-plugin")
            self.assertEqual(
                [entry["path"] for entry in manifest["files"]],
                ["plugin.json", "skills/example/SKILL.md"],
            )
            self.assertTrue(all(len(entry["sha256"]) == 64 for entry in manifest["files"]))

    def test_archive_rejects_traversal_before_writing(self):
        with tempfile.TemporaryDirectory() as td:
            archive = Path(td) / "unsafe.zip"
            with zipfile.ZipFile(archive, "w") as stream:
                stream.writestr("../outside.txt", "unsafe")
            output = Path(td) / "output"

            with self.assertRaisesRegex(ArchiveSafetyError, "unsafe path"):
                safe_extract_archive(archive, output)

            self.assertFalse((Path(td) / "outside.txt").exists())

    def test_archive_rejects_duplicate_normalized_paths(self):
        with tempfile.TemporaryDirectory() as td:
            archive = Path(td) / "duplicate.zip"
            with warnings.catch_warnings():
                warnings.simplefilter("ignore", UserWarning)
                with zipfile.ZipFile(archive, "w") as stream:
                    stream.writestr("folder/file.txt", "one")
                    stream.writestr("folder\\file.txt", "two")

            with self.assertRaisesRegex(ArchiveSafetyError, "duplicate"):
                safe_extract_archive(archive, Path(td) / "output")


if __name__ == "__main__":
    unittest.main()
