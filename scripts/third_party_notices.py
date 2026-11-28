"""Write THIRD-PARTY-NOTICES.md from every resolution of uv.lock.

    uv run python scripts/third_party_notices.py

The table lists every package uv.lock resolves, on any platform and Python
version, once for each version it resolves, and says where each is installed.
The packages come from `uv export --frozen`, which reads uv.lock without
changing it and gives each package the environment marker that installs it.
A package's licence is the one it declares: read from this environment when
the same version is installed here, and otherwise from PyPI's JSON API for that
version (https://pypi.org/pypi/<name>/<version>/json), so the script needs the
network for the packages only another platform or Python installs.

Until 0.3.1 the table was read from this machine's environment alone, and left
out what only Linux, Windows or another Python version installs.
"""

from __future__ import annotations

import json
import re
import shutil
import subprocess
import tomllib
import urllib.request
from importlib import metadata
from pathlib import Path
from typing import Any, Optional

from packaging.version import Version

ROOT = Path(__file__).resolve().parents[1]
SELF = "markitdownagent"
PYPI = "https://pypi.org/pypi/{name}/{version}/json"
EXPORT = ["export", "--frozen", "--no-hashes", "--no-emit-project", "--no-header", "--no-annotate", "--no-dev"]

# Plain words for the marker clauses uv.lock writes. A marker with a clause not
# listed here, or with "or" or parentheses, is shown as written.
CLAUSES = {
    "sys_platform == 'darwin'": "macOS",
    "sys_platform != 'darwin'": "every platform but macOS",
    "sys_platform == 'win32'": "Windows",
    "sys_platform != 'win32'": "every platform but Windows",
    "sys_platform == 'linux'": "Linux",
    "sys_platform == 'emscripten'": "Emscripten",
    "sys_platform != 'emscripten'": "every platform but Emscripten",
    "platform_machine == 'x86_64'": "x86_64",
    "platform_machine != 'x86_64'": "not x86_64",
    "platform_python_implementation != 'PyPy'": "CPython",
    "implementation_name != 'PyPy'": "CPython",
}
PYTHON_CLAUSE = re.compile(r"^python_(?:full_)?version (<|<=|>=|>|==) '([0-9.*]+)'$")
PYTHON_WORDS = {"<": "Python before {}", "<=": "Python {} or earlier", ">=": "Python {} or later", ">": "Python after {}", "==": "Python {}"}


def _normalise(name: str) -> str:
    return re.sub(r"[-_.]+", "-", name).lower()


def _markitdown_requirement() -> str:
    """The markitdown requirement exactly as pyproject.toml declares it."""

    project = tomllib.loads((ROOT / "pyproject.toml").read_text(encoding="utf-8"))["project"]
    return next(r for r in project["dependencies"] if r.startswith("markitdown["))


def _from_fields(expression: Optional[str], classifiers: list[str], licence: Optional[str]) -> str:
    """One licence string, from the License-Expression, the licence classifiers or the License field."""

    if expression and expression.strip():
        return expression.strip()
    named = [c.split("::")[-1].strip() for c in classifiers if c.startswith("License ::")]
    if named:
        return "; ".join(named)
    return " ".join((licence or "not declared").split())[:80] or "not declared"


def _licence(dist: metadata.Distribution) -> str:
    meta = dist.metadata
    return _from_fields(meta.get("License-Expression"), meta.get_all("Classifier") or [], meta.get("License"))


def installed() -> list[tuple[str, str, str]]:
    """(name, version, licence) for every package installed in this environment."""

    rows = {}
    for dist in metadata.distributions():
        name = dist.metadata["Name"]
        if name and _normalise(name) != SELF:
            rows[_normalise(name)] = (name, dist.version, _licence(dist))
    return [rows[k] for k in sorted(rows)]


def export_rows(text: str) -> list[tuple[str, str, str]]:
    """(name, version, marker) for each line of `uv export` output; the marker is "" when there is none."""

    rows = []
    for line in text.splitlines():
        line = line.strip()
        if not line or line.startswith(("#", "-")):
            continue
        requirement, _, marker = line.partition(";")
        name, separator, version = requirement.strip().partition("==")
        if not separator:
            raise SystemExit(f"third_party_notices: uv export gave an unpinned line: {line!r}")
        rows.append((name.strip(), version.strip(), marker.strip()))
    return rows


def where(marker: str) -> str:
    """Where a marker installs a package, in plain words."""

    if not marker:
        return "every platform"
    if " or " in marker or "(" in marker:
        return f"`{marker}`"
    words: list[str] = []
    for clause in (c.strip() for c in marker.split(" and ")):
        python = PYTHON_CLAUSE.match(clause)
        if python:
            phrase = PYTHON_WORDS[python.group(1)].format(python.group(2))
        elif clause in CLAUSES:
            phrase = CLAUSES[clause]
        else:
            return f"`{marker}`"
        if phrase not in words:
            words.append(phrase)
    return ", ".join(words)


def _from_pypi(name: str, version: str) -> tuple[str, str]:
    """(display name, licence) for one release, from PyPI's JSON API."""

    request = urllib.request.Request(PYPI.format(name=name, version=version), headers={"Accept": "application/json"})
    with urllib.request.urlopen(request, timeout=30) as response:  # noqa: S310 (fixed https URL)
        info: dict[str, Any] = json.load(response)["info"]
    return info.get("name") or name, _from_fields(info.get("license_expression"), info.get("classifiers") or [], info.get("license"))


def resolutions() -> list[tuple[str, str, str, str]]:
    """(name, version, licence, installed on) for every package and version uv.lock resolves."""

    uv = shutil.which("uv")
    if uv is None:
        raise SystemExit("third_party_notices: uv is not on PATH.")
    exported = subprocess.run([uv, *EXPORT], cwd=ROOT, capture_output=True, text=True, check=True, timeout=120).stdout
    here = {(_normalise(name), version): (name, licence) for name, version, licence in installed()}
    rows = []
    for name, version, marker in export_rows(exported):
        found = here.get((_normalise(name), version))
        display, licence = found if found else _from_pypi(name, version)
        rows.append((display, version, licence, where(marker)))
    return sorted(rows, key=lambda row: (_normalise(row[0]), Version(row[1])))


def main() -> int:
    lines = [
        "# Third-party notices",
        "",
        "MarkItDownAgent's bundle holds no third-party code apart from the error messages",
        "of `convert_to_markdown`, which are ported from Microsoft's markitdown-mcp 0.0.1a8",
        "(MIT, Copyright (c) Microsoft Corporation; `NOTICE` carries the licence text).",
        "`uv sync` installs the packages below from PyPI, pinned by `uv.lock`, into the",
        "extension's own environment. The table lists every package `uv.lock` resolves on",
        "any platform and Python version, once for each version it resolves, and",
        '"Installed on" says where that version is installed. The licence is the one each',
        "package declares.",
        "Microsoft MarkItDown is MIT (Copyright (c) Microsoft Corporation; `NOTICE` credits",
        "its people). It is installed as",
        f"`{_markitdown_requirement()}`,",
        "only the extras for the formats this extension documents. MarkItDown 0.1.9 includes",
        "`omml.py` and `latex_dict.py`, adapted from dwml (https://github.com/xiilei/dwml,",
        "Apache-2.0).",
        "",
        "| Package | Version | Licence | Installed on |",
        "| --- | --- | --- | --- |",
    ]
    rows = [f"| {name} | {version} | {licence} | {place} |" for name, version, licence, place in resolutions()]
    (ROOT / "THIRD-PARTY-NOTICES.md").write_text("\n".join(lines + rows) + "\n", encoding="utf-8")
    print(f"wrote THIRD-PARTY-NOTICES.md ({len(rows)} package versions)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
