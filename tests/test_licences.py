"""Every dependency, on every platform, has a licence the BAAM rules accept, and is listed.

The rules refuse GPL, AGPL and LGPL, and any non-commercial or share-alike
licence. THIRD-PARTY-NOTICES.md lists every package uv.lock resolves, on any
platform and Python version, once for each version it resolves, with the
licence the package declares and where it is installed. Until 0.3.1 the table
was read from this machine's environment only, so the packages and versions
only Linux, Windows or another Python gets (pywin32, onnxruntime off macOS,
numpy on Python 3.11) were missing. scripts/third_party_notices.py rewrites it
after uv lock.
"""

import re
import shutil
import subprocess
import sys
import tomllib
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

from third_party_notices import installed  # noqa: E402

REFUSED = re.compile(r"\b(A?GPL|LGPL|GNU (Affero |Lesser )?General Public|Non-?Commercial|\bNC\b|Share-?Alike|\bSA\b|CC-BY-NC|CC-BY-SA)", re.I)
SELF = "markitdownagent"
REGENERATE = "run scripts/third_party_notices.py"


def _normalise(name: str) -> str:
    return re.sub(r"[-_.]+", "-", name).lower()


def table_rows(text: str | None = None) -> list[dict[str, str]]:
    """The package table of THIRD-PARTY-NOTICES.md (or of text), one dict per row, keyed by header.

    Every cell is stripped, and the header and separator rows are not rows.
    """

    if text is None:
        text = (ROOT / "THIRD-PARTY-NOTICES.md").read_text(encoding="utf-8")
    lines = [line for line in text.splitlines() if line.startswith("| ")]
    if len(lines) < 2:
        return []
    header = [cell.strip() for cell in lines[0].strip("|").split("|")]
    rows = []
    for line in lines[2:]:
        cells = [cell.strip() for cell in line.strip("|").split("|")]
        rows.append(dict(zip(header, cells)))
    return rows


def _listed() -> set[tuple[str, str]]:
    return {(_normalise(row["Package"]), row["Version"]) for row in table_rows()}


def _lock_resolutions() -> set[tuple[str, str]]:
    """Every (package, version) uv.lock resolves, on any platform or Python version."""

    lock = tomllib.loads((ROOT / "uv.lock").read_text(encoding="utf-8"))
    return {(_normalise(p["name"]), p["version"]) for p in lock["package"] if _normalise(p["name"]) != SELF}


class Licences(unittest.TestCase):
    def test_no_refused_licence_installed_here(self):
        bad = [(name, version, licence) for name, version, licence in installed() if REFUSED.search(licence)]
        self.assertEqual(bad, [])

    def test_no_refused_licence_in_any_resolution(self):
        rows = table_rows()
        self.assertTrue(rows, "THIRD-PARTY-NOTICES.md has no package table")
        bad = [(row["Package"], row["Version"], row["Licence"]) for row in rows if REFUSED.search(row.get("Licence", ""))]
        self.assertEqual(bad, [])

    def test_every_installed_package_is_listed(self):
        missing = sorted((_normalise(name), version) for name, version, _ in installed() if (_normalise(name), version) not in _listed())
        self.assertEqual(missing, [], REGENERATE)

    def test_every_lock_resolution_is_listed(self):
        # Each package at each version uv.lock resolves on any platform, not
        # only the ones this machine installs.
        missing = sorted(_lock_resolutions() - _listed())
        self.assertEqual(missing, [], REGENERATE)

    def test_no_row_is_left_from_an_older_lock(self):
        self.assertEqual(sorted(_listed() - _lock_resolutions()), [], REGENERATE)

    def test_installed_on_matches_the_lock(self):
        uv = shutil.which("uv")
        if uv is None:
            self.skipTest("uv is not on PATH")
        from third_party_notices import export_rows, where

        exported = subprocess.run(
            [uv, "export", "--frozen", "--no-hashes", "--no-emit-project", "--no-header", "--no-annotate", "--no-dev"],
            cwd=ROOT,
            capture_output=True,
            text=True,
            timeout=120,
            check=True,
        ).stdout
        expected = {(_normalise(name), version): where(marker) for name, version, marker in export_rows(exported)}
        listed = {(_normalise(row["Package"]), row["Version"]): row.get("Installed on") for row in table_rows()}
        self.assertEqual(listed, expected, REGENERATE)


if __name__ == "__main__":
    unittest.main()
