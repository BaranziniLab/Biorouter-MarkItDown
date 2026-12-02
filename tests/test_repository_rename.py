"""Exercise the release check against the published repository identity."""

import importlib.util
import json
import tempfile
import unittest
import zipfile
from shutil import copyfile, copytree
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SPEC = importlib.util.spec_from_file_location("build_brxt", ROOT / "scripts" / "build_brxt.py")
builder = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(builder)

LEGACY_REPOSITORY = "https://github.com/BaranziniLab/MarkItDownAgent"
CURRENT_REPOSITORY = "https://github.com/BaranziniLab/biorouter-markitdown"
SKILL_PATH = "skills/markitdown-document-conversion/SKILL.md"


class RepositoryRename(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name)
        self.previous = self.root / "previous.brxt"
        for filename in (*builder.REQUIRED_FILES, *builder.OPTIONAL_FILES):
            if (ROOT / filename).is_file():
                copyfile(ROOT / filename, self.root / filename)
        for directory in ("src", "skills"):
            copytree(ROOT / directory, self.root / directory)
        (self.root / "tests").mkdir()
        copyfile(ROOT / "tests/expected_tools.json", self.root / "tests/expected_tools.json")
        self.version = json.loads((ROOT / "manifest.json").read_text())["version"]
        self.set_version("0.3.3")

    def set_version(self, version):
        for filename in ("manifest.json", "pyproject.toml", "uv.lock", "src/markitdownagent/__init__.py"):
            path = self.root / filename
            path.write_text(path.read_text().replace(f'"{self.version}"', f'"{version}"'))
        readme = self.root / "README.md"
        readme.write_text(readme.read_text().replace(
            f"Current version: **{self.version}**", f"Current version: **{version}**",
        ))
        self.version = version

    def check_previous(self, manifest, skill_paths=(SKILL_PATH,)):
        with zipfile.ZipFile(self.previous, "w") as archive:
            archive.writestr("manifest.json", json.dumps(manifest))
            for skill_path in skill_paths:
                archive.writestr(skill_path, "")
        builder.check(self.root, self.previous, probe=False)

    def test_accepts_the_published_identity_and_the_current_repository(self):
        for repository in (LEGACY_REPOSITORY, CURRENT_REPOSITORY):
            with self.subTest(repository=repository):
                self.check_previous({
                    "name": "markitdownagent", "version": "0.3.1", "repository": repository,
                })

    def test_rejects_other_repository_changes_and_previous_versions(self):
        previous = {"name": "markitdownagent", "version": "0.3.1", "repository": LEGACY_REPOSITORY}
        for change in (
            {"repository": "https://github.com/BaranziniLab/Biorouter-MarkItDown"},
            {"repository": "https://github.com/Someone/Else"},
            {"version": "0.3.0"},
            {"version": "0.3.2"},
            {"version": "0.3.1-rc1"},
            {"version": None},
        ):
            with self.subTest(change=change):
                with self.assertRaisesRegex(builder.Refused, "repository changed"):
                    self.check_previous(previous | change)
        del previous["version"]
        with self.assertRaisesRegex(builder.Refused, "repository changed"):
            self.check_previous(previous)

    def test_later_release_cannot_reuse_the_rename(self):
        self.set_version("0.3.4")
        with self.assertRaisesRegex(builder.Refused, "repository changed"):
            self.check_previous({
                "name": "markitdownagent", "version": "0.3.1", "repository": LEGACY_REPOSITORY,
            })

    def test_keeps_the_name_version_and_skill_guards(self):
        previous = {"name": "markitdownagent", "version": "0.3.1", "repository": LEGACY_REPOSITORY}
        with self.assertRaisesRegex(builder.Refused, "name changed"):
            self.check_previous(previous | {"name": "otheragent"})
        with self.assertRaisesRegex(builder.Refused, "does not move forward"):
            self.check_previous(previous | {"version": "0.3.3", "repository": CURRENT_REPOSITORY})
        with self.assertRaisesRegex(builder.Refused, "Keep every bundled skill path"):
            self.check_previous(previous, (SKILL_PATH, "skills/old-skill/SKILL.md"))
