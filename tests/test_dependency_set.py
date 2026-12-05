"""The dependency set, the removed speech transcription, and the licence records.

MarkItDownAgent installs MarkItDown with only the extras for the formats it
documents. These tests read pyproject.toml, the resolved uv.lock (every
platform, not only this one), the installed environment and the built bundle:

* the extras are exactly EXTRAS, never ``[all]``;
* PyMuPDF (AGPL), anything that pulls it in, and the packages of the removed
  extras (speech transcription, the Azure SDKs) are in no resolution;
* MarkItDown cannot transcribe speech anywhere in the extension's environment,
  its own ``markitdown`` command included, and the old switch turns nothing on;
* the README says which extras are installed, and no shipped text claims
  ``[all]`` or offers the transcription switch;
* the bundle's NOTICE carries Microsoft's MIT licence text, and the declared
  licence is Apache-2.0 AND MIT;
* NOTICE and the README credit MarkItDown's people as the sources publish them:
  Microsoft Corporation, Adam Fourney (the listed author) and the GitHub account
  lesyk, who wrote the PDF converter's table extraction and fixes in 0.1.9;
* the build backend, and everything it installs to build the project, is pinned
  to one version.
"""

import asyncio
import contextlib
import importlib.util
import io
import json
import os
import re
import subprocess
import sys
import tempfile
import tomllib
import unittest
import wave
import zipfile
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT / "scripts"))
sys.path.insert(0, str(ROOT / "tests"))

from fastmcp import Client  # noqa: E402
from markitdown._exceptions import MissingDependencyException  # noqa: E402
import markitdown.converters._audio_converter as audio_converter  # noqa: E402

from markitdownagent import inputs, server  # noqa: E402
from test_licences import table_rows  # noqa: E402

# The MarkItDown extras for the formats this extension documents.
EXTRAS = {"docx", "outlook", "pdf", "pptx", "xls", "xlsx", "youtube-transcription"}
MARKITDOWN_REQUIREMENT = "markitdown[" + ",".join(sorted(EXTRAS)) + "]==0.1.9"

# Extras of markitdown 0.1.9 that must never be installed.
REFUSED_EXTRAS = {"all", "audio-transcription", "az-doc-intel", "az-content-understanding"}

# Packages that must be in no resolution of uv.lock, on any platform.
# PyMuPDF is AGPL; markitdown-ocr and pymupdf4llm pull it in. The rest are the
# packages of the refused extras (speech transcription and the Azure SDKs).
REFUSED_PACKAGES = {
    "pymupdf",
    "pymupdfb",
    "pymupdf-fonts",
    "pymupdf4llm",
    "markitdown-ocr",
    "speechrecognition",
    "pydub",
    "azure-identity",
    "azure-ai-documentintelligence",
    "azure-ai-contentunderstanding",
    "msal",
    "msal-extensions",
}

# Modules that must not be importable from the extension's environment.
REFUSED_MODULES = (
    "speech_recognition",
    "pydub",
    "azure.identity",
    "azure.ai.documentintelligence",
    "azure.ai.contentunderstanding",
    "msal",
    "fitz",
    "pymupdf",
)

SWITCH = "MARKITDOWN_AUDIO_TRANSCRIPTION"

# Microsoft's MIT licence, as in https://github.com/microsoft/markitdown/blob/v0.1.9/LICENSE
MICROSOFT_MIT = """\
MIT License

Copyright (c) Microsoft Corporation.

Permission is hereby granted, free of charge, to any person obtaining a copy
of this software and associated documentation files (the "Software"), to deal
in the Software without restriction, including without limitation the rights
to use, copy, modify, merge, publish, distribute, sublicense, and/or sell
copies of the Software, and to permit persons to whom the Software is
furnished to do so, subject to the following conditions:

The above copyright notice and this permission notice shall be included in all
copies or substantial portions of the Software.

THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR
IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF MERCHANTABILITY,
FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT. IN NO EVENT SHALL THE
AUTHORS OR COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER
LIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT OR OTHERWISE, ARISING FROM,
OUT OF OR IN CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER DEALINGS IN THE
SOFTWARE
"""

LICENCE = "Apache-2.0 AND MIT"

# MarkItDown's people, as microsoft/markitdown publishes them: the copyright
# holder, the listed author of markitdown and markitdown-mcp, and the GitHub
# account lesyk (no display name set), whose commits wrote the PDF converter's
# aligned table extraction, partially numbered lists, wide tables and the
# page.close() memory fix in markitdown 0.1.9's converters/_pdf_converter.py.
CREDITED = ("Microsoft Corporation", "Adam Fourney", "lesyk")
LESYK_PROFILE = "https://github.com/lesyk"
LESYK_PDF_COMMITS = ("251dddcf", "7fdaefb7", "c83de14a", "a6c8ac46")

# The build backend and the packages hatchling 1.33.0 requires to build the
# project on Python 3.11 to 3.13 (tomli is for Python 3.10 and earlier only).
BUILD_BACKEND = "hatchling"
HATCHLING_REQUIREMENTS = {"hatchling", "packaging", "pathspec", "pluggy", "tomlkit", "trove-classifiers"}
PINNED = re.compile(r"^([A-Za-z0-9][A-Za-z0-9._-]*)==(\d[0-9A-Za-z.]*)$")


def _normalise(name: str) -> str:
    return re.sub(r"[-_.]+", "-", name).lower()


def _pyproject() -> dict:
    return tomllib.loads((ROOT / "pyproject.toml").read_text(encoding="utf-8"))


def _lock() -> dict:
    return tomllib.loads((ROOT / "uv.lock").read_text(encoding="utf-8"))


def _manifest() -> dict:
    return json.loads((ROOT / "manifest.json").read_text(encoding="utf-8"))


def _words(text: str) -> str:
    return " ".join(text.split())


def _without_history(markdown: str) -> str:
    """The README without its "What changed in X.Y.Z" sections, which record the past."""

    kept, skipping = [], False
    for line in markdown.splitlines():
        if line.startswith("## "):
            skipping = line.startswith("## What changed")
        if not skipping:
            kept.append(line)
    return "\n".join(kept)


def _shipped_texts() -> dict[str, str]:
    """Every text a person or a model reads from the bundle, the README's history aside."""

    texts = {
        "README.md": _without_history((ROOT / "README.md").read_text(encoding="utf-8")),
        "manifest.json": (ROOT / "manifest.json").read_text(encoding="utf-8"),
        "NOTICE": (ROOT / "NOTICE").read_text(encoding="utf-8"),
        "THIRD-PARTY-NOTICES.md": (ROOT / "THIRD-PARTY-NOTICES.md").read_text(encoding="utf-8"),
        "pyproject.toml": (ROOT / "pyproject.toml").read_text(encoding="utf-8"),
        "server.INSTRUCTIONS": server.INSTRUCTIONS,
        "server docstring": server.__doc__ or "",
    }
    for skill in sorted((ROOT / "skills").glob("*/SKILL.md")):
        texts[skill.relative_to(ROOT).as_posix()] = skill.read_text(encoding="utf-8")
    return texts


# Rows a regenerated THIRD-PARTY-NOTICES.md must never hold, for the test that
# the notices check can fail.
REFUSED_ROWS = (
    "| PyMuPDF | 1.26.5 | AGPL-3.0 | every platform |",
    "| SpeechRecognition | 3.14.3 | BSD License | every platform |",
)


def _notices_with(extra_rows: tuple[str, ...]) -> str:
    """THIRD-PARTY-NOTICES.md with extra_rows put in its package table, after the separator."""

    lines = (ROOT / "THIRD-PARTY-NOTICES.md").read_text(encoding="utf-8").splitlines()
    separator = next(i for i, line in enumerate(lines) if line.startswith("| ---"))
    return "\n".join(lines[: separator + 1] + list(extra_rows) + lines[separator + 1 :]) + "\n"


def _assert_no_refused_package_listed(case: unittest.TestCase, notices: str) -> None:
    # The Package column, read by header with every cell stripped, as
    # test_licences reads it. Until this test was fixed each cell kept the
    # spaces around it (" pymupdf " is not "pymupdf"), so no row could ever
    # match a refused package and the check passed whatever the table held.
    packages = {_normalise(row.get("Package", "")) for row in table_rows(notices)} - {""}
    case.assertGreater(len(packages), 50, "THIRD-PARTY-NOTICES.md has no package table")
    refused = sorted(name for name in packages if name in REFUSED_PACKAGES or name.startswith("pymupdf"))
    case.assertEqual(refused, [], f"THIRD-PARTY-NOTICES.md lists {', '.join(refused)}: run scripts/third_party_notices.py")


def _silent_wav(path: Path) -> None:
    with wave.open(str(path), "wb") as out:
        out.setnchannels(1)
        out.setsampwidth(2)
        out.setframerate(8000)
        out.writeframes(b"\x00\x00" * 800)


class DependencySet(unittest.TestCase):
    def test_pyproject_names_the_explicit_extras(self):
        requirements = [r for r in _pyproject()["project"]["dependencies"] if _normalise(re.split(r"[\[=<>!~ ;]", r, maxsplit=1)[0]) == "markitdown"]
        self.assertEqual(requirements, [MARKITDOWN_REQUIREMENT])

    def test_lock_resolves_the_same_extras(self):
        packages = {_normalise(p["name"]): p for p in _lock()["package"]}
        own = packages["markitdownagent"]
        markitdown = [d for d in own["dependencies"] if d["name"] == "markitdown"]
        self.assertEqual(len(markitdown), 1)
        self.assertEqual(set(markitdown[0].get("extra") or []), EXTRAS)
        recorded = set((packages["markitdown"].get("optional-dependencies") or {}).keys())
        self.assertEqual(recorded & REFUSED_EXTRAS, set(), "a refused markitdown extra is in uv.lock")
        self.assertEqual(recorded, EXTRAS)

    def test_no_refused_package_in_any_resolution(self):
        names = {_normalise(p["name"]) for p in _lock()["package"]}
        refused = sorted(n for n in names if n in REFUSED_PACKAGES or n.startswith("pymupdf"))
        self.assertEqual(refused, [], "uv.lock resolves a refused package on some platform")

    def test_refused_modules_are_not_importable(self):
        importable = []
        for module in REFUSED_MODULES:
            try:
                found = importlib.util.find_spec(module)
            except ModuleNotFoundError:
                found = None
            if found is not None:
                importable.append(module)
        self.assertEqual(importable, [])

    def test_no_refused_package_is_listed_in_the_notices(self):
        _assert_no_refused_package_listed(self, (ROOT / "THIRD-PARTY-NOTICES.md").read_text(encoding="utf-8"))

    def test_the_notices_check_fails_on_a_refused_package(self):
        notices = _notices_with(REFUSED_ROWS)
        with self.assertRaises(AssertionError) as caught:
            _assert_no_refused_package_listed(self, notices)
        for name in ("pymupdf", "speechrecognition"):
            self.assertIn(name, str(caught.exception))


class TranscriptionRemoved(unittest.TestCase):
    def test_markitdown_itself_cannot_transcribe(self):
        # The venv's own `markitdown` command, and any script run on the
        # extension's interpreter, never import server.py, so its patch cannot
        # cover them. Only the dependency set can: MarkItDown must find no
        # speech packages. Checked in a fresh interpreter that never loads the server.
        probe = (
            "import markitdown.converters._transcribe_audio as t\n"
            "raise SystemExit(0 if t._dependency_exc_info is not None else 1)\n"
        )
        result = subprocess.run([sys.executable, "-I", "-c", probe], capture_output=True, text=True, timeout=120)
        self.assertEqual(result.returncode, 0, "MarkItDown found its speech transcription packages: " + result.stderr[-500:])

    def test_the_old_switch_turns_nothing_on(self):
        self.assertFalse(hasattr(server, "AUDIO_ENV"), "the transcription switch is still defined")
        through = mock.patch.object(server, "_original_transcribe", return_value="sent") if hasattr(server, "_original_transcribe") else contextlib.nullcontext()
        with mock.patch.dict(os.environ, {SWITCH: "google"}), through:
            with self.assertRaises(MissingDependencyException):
                audio_converter.transcribe_audio(io.BytesIO(b""), audio_format="wav")

    def test_audio_gives_metadata_only_with_the_old_switch_set(self):
        # Never run this with the speech packages present: on 0.2.0 it would
        # send the recording to Google.
        if importlib.util.find_spec("speech_recognition") is not None:
            self.fail("SpeechRecognition is installed; refusing to convert audio with the old switch set")

        async def call(uri: str):
            async with Client(server.create_server()) as client:
                return await client.call_tool("convert_to_markdown", {"uri": uri}, raise_on_error=False)

        with tempfile.TemporaryDirectory() as tmp:
            clip = Path(tmp) / "clip.wav"
            _silent_wav(clip)
            with mock.patch.dict(os.environ, {SWITCH: "google", inputs.ROOTS_ENV: tmp}):
                result = asyncio.run(call(str(clip)))
        body = "\n".join(getattr(part, "text", "") for part in result.content)
        self.assertFalse(result.is_error, body)
        self.assertNotIn("Transcript", body)
        self.assertIn("Sample rate: 8000 Hz", body)

    def test_manifest_has_no_transcription_setting(self):
        manifest = _manifest()
        self.assertNotIn(SWITCH, [item.get("key") for item in manifest["env_vars"]])
        self.assertNotIn("unless you turn it on", manifest["description"])

    def test_no_shipped_text_offers_the_switch(self):
        offering = sorted(name for name, body in _shipped_texts().items() if SWITCH in body or "turned it on" in body)
        self.assertEqual(offering, [])


class DocumentedExtras(unittest.TestCase):
    def test_readme_says_which_extras_are_installed(self):
        readme = _without_history((ROOT / "README.md").read_text(encoding="utf-8"))
        self.assertIn(MARKITDOWN_REQUIREMENT, readme)
        for extra in sorted(EXTRAS):
            self.assertIn(f"`{extra}`", readme, extra)

    def test_no_shipped_text_claims_all_extras(self):
        claiming = sorted(name for name, body in _shipped_texts().items() if "[all]" in body)
        self.assertEqual(claiming, [])

    def test_readme_has_a_history_note_for_this_version(self):
        version = _manifest()["version"]
        self.assertIn(f"## What changed in {version}", (ROOT / "README.md").read_text(encoding="utf-8"))


class Licensing(unittest.TestCase):
    def test_declared_licence_is_apache_and_mit(self):
        self.assertEqual(_manifest()["license"], LICENCE)
        self.assertEqual(_pyproject()["project"]["license"], LICENCE)

    def test_bundle_notice_carries_microsofts_mit_text(self):
        import build_brxt

        manifest, files = build_brxt.check(ROOT, probe=False)
        with tempfile.TemporaryDirectory() as tmp:
            stable, _, _ = build_brxt.build(ROOT, Path(tmp), files, manifest)
            with zipfile.ZipFile(stable) as bundle:
                notice = bundle.read("NOTICE").decode("utf-8")
        self.assertIn(_words(MICROSOFT_MIT), _words(notice))
        self.assertIn("markitdown-mcp", notice)


class Credits(unittest.TestCase):
    def _texts(self) -> dict[str, str]:
        return {
            "NOTICE": _words((ROOT / "NOTICE").read_text(encoding="utf-8")),
            "README.md": _words(_without_history((ROOT / "README.md").read_text(encoding="utf-8"))),
        }

    def test_notice_and_readme_credit_markitdowns_people(self):
        missing = sorted((name, person) for name, text in self._texts().items() for person in CREDITED if person not in text)
        self.assertEqual(missing, [])

    def test_lesyk_is_credited_with_the_pdf_converter_commits(self):
        for name, text in self._texts().items():
            self.assertIn(LESYK_PROFILE, text, name)
            for commit in LESYK_PDF_COMMITS:
                self.assertIn(commit, text, f"{name}: {commit}")

    def test_the_bundle_carries_the_credits(self):
        import build_brxt

        manifest, files = build_brxt.check(ROOT, probe=False)
        with tempfile.TemporaryDirectory() as tmp:
            stable, _, _ = build_brxt.build(ROOT, Path(tmp), files, manifest)
            with zipfile.ZipFile(stable) as bundle:
                texts = {name: _words(bundle.read(name).decode("utf-8")) for name in ("NOTICE", "README.md")}
        missing = sorted((name, person) for name, text in texts.items() for person in CREDITED if person not in text)
        self.assertEqual(missing, [])


class BuildBackend(unittest.TestCase):
    def test_build_backend_is_pinned(self):
        build = _pyproject()["build-system"]
        self.assertEqual(build["build-backend"], "hatchling.build")
        self.assertEqual(len(build["requires"]), 1, build["requires"])
        match = PINNED.match(build["requires"][0])
        self.assertIsNotNone(match, f"{build['requires'][0]!r} is not pinned to one version")
        self.assertEqual(_normalise(match.group(1)), BUILD_BACKEND)

    def test_build_environment_is_constrained(self):
        # uv builds the project in its own environment, with whatever versions of
        # hatchling's requirements PyPI serves that day unless they are constrained.
        constraints = (_pyproject().get("tool", {}).get("uv", {})).get("build-constraint-dependencies") or []
        pinned = {}
        for requirement in constraints:
            match = PINNED.match(requirement)
            self.assertIsNotNone(match, f"build constraint {requirement!r} is not pinned to one version")
            pinned[_normalise(match.group(1))] = match.group(2)
        self.assertEqual(set(pinned), HATCHLING_REQUIREMENTS)
        backend = PINNED.match(_pyproject()["build-system"]["requires"][0])
        self.assertEqual(pinned[BUILD_BACKEND], backend.group(2) if backend else None)


if __name__ == "__main__":
    unittest.main()
