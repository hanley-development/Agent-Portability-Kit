from __future__ import annotations

import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
JENKINSFILE = ROOT / "Jenkinsfile"
MANIFEST_SCRIPT = ROOT / "tools" / "build_release_integrity.py"


class JenkinsConfigurationTests(unittest.TestCase):
    def read_jenkinsfile(self) -> str:
        self.assertTrue(JENKINSFILE.is_file(), "Jenkinsfile must exist at the repository root")
        return JENKINSFILE.read_text(encoding="utf-8")

    def test_pipeline_defines_cross_platform_python_matrix(self):
        content = self.read_jenkinsfile()

        for platform in ("windows", "linux", "macos"):
            self.assertIn(f"'{platform}'", content)
        for version in ("3.11", "3.12", "3.13"):
            self.assertIn(f"'{version}'", content)
        self.assertIn('label "${PLATFORM} && python-${PYTHON_VERSION}"', content)
        self.assertIn("python -m compileall -q src tests tools", content)
        self.assertIn("python -m unittest discover -s tests -v", content)

    def test_release_integrity_is_opt_in_and_archived(self):
        content = self.read_jenkinsfile()

        self.assertIn("booleanParam(", content)
        self.assertIn("name: 'BUILD_RELEASE_INTEGRITY'", content)
        self.assertIn("defaultValue: false", content)
        self.assertIn("label 'linux && python-3.13'", content)
        self.assertIn("python tools/build_release_integrity.py", content)
        self.assertIn("archiveArtifacts", content)
        self.assertIn("release-integrity.json", content)

    def test_pipeline_has_no_install_publish_or_credentials_steps(self):
        content = self.read_jenkinsfile().lower()

        for forbidden in (
            "pip install",
            "uv add",
            "withcredentials",
            "credentials(",
            "twine",
            "publish",
            "curl ",
            "wget ",
        ):
            self.assertNotIn(forbidden, content)

    def test_github_action_workflows_are_removed(self):
        workflows = ROOT / ".github" / "workflows"

        self.assertFalse((workflows / "ci.yml").exists())
        self.assertFalse((workflows / "release-build.yml").exists())


class ReleaseIntegrityTests(unittest.TestCase):
    def run_manifest(self, root: Path, output: Path) -> subprocess.CompletedProcess[str]:
        return subprocess.run(
            [
                sys.executable,
                str(MANIFEST_SCRIPT),
                "--root",
                str(root),
                "--output",
                str(output),
            ],
            check=False,
            capture_output=True,
            text=True,
        )

    def test_manifest_is_deterministic_and_contains_only_file_metadata(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            (root / "nested").mkdir()
            (root / "nested" / "b.txt").write_text("bravo", encoding="utf-8")
            (root / "a.txt").write_text("secret-canary-value", encoding="utf-8")
            output = root / "release-integrity.json"

            first_run = self.run_manifest(root, output)
            first_bytes = output.read_bytes()
            second_run = self.run_manifest(root, output)
            second_bytes = output.read_bytes()

            self.assertEqual(first_run.returncode, 0, first_run.stderr)
            self.assertEqual(second_run.returncode, 0, second_run.stderr)
            self.assertEqual(first_bytes, second_bytes)
            self.assertTrue(first_bytes.endswith(b"\n"))
            self.assertNotIn(b"\r\n", first_bytes)

            payload = json.loads(output.read_text(encoding="utf-8"))
            self.assertEqual(
                [entry["path"] for entry in payload["files"]],
                ["a.txt", "nested/b.txt"],
            )
            self.assertTrue(
                all(set(entry) == {"path", "sha256", "size"} for entry in payload["files"])
            )
            self.assertNotIn("secret-canary-value", output.read_text(encoding="utf-8"))

    def test_manifest_excludes_generated_and_ignored_artifacts(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            included = root / "src" / "module.py"
            included.parent.mkdir()
            included.write_text("VALUE = 1\n", encoding="utf-8")

            excluded_files = (
                root / ".git" / "config",
                root / "__pycache__" / "module.pyc",
                root / ".venv" / "pyvenv.cfg",
                root / "build" / "artifact.txt",
                root / "dist" / "package.whl",
                root / ".agent-portability" / "plan.json",
                root / "bundle.zip",
                root / "bundle.tar",
                root / "bundle.tar.gz",
            )
            for path in excluded_files:
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_text("excluded", encoding="utf-8")

            output = root / "release-integrity.json"
            run = self.run_manifest(root, output)

            self.assertEqual(run.returncode, 0, run.stderr)
            payload = json.loads(output.read_text(encoding="utf-8"))
            self.assertEqual([entry["path"] for entry in payload["files"]], ["src/module.py"])


if __name__ == "__main__":
    unittest.main()
