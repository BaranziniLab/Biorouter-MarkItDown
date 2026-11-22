"""Write THIRD-PARTY-NOTICES.md from the packages installed by uv sync --locked.

    uv run python scripts/third_party_notices.py
"""

from __future__ import annotations

from importlib import metadata
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SELF = "markitdownagent"


def _licence(dist: metadata.Distribution) -> str:
    meta = dist.metadata
    expression = meta.get("License-Expression")
    if expression:
        return expression.strip()
    classifiers = [c.split("::")[-1].strip() for c in meta.get_all("Classifier") or [] if c.startswith("License ::")]
    if classifiers:
        return "; ".join(classifiers)
    return " ".join((meta.get("License") or "not declared").split())[:80]


def installed() -> list[tuple[str, str, str]]:
    rows = {}
    for dist in metadata.distributions():
        name = dist.metadata["Name"]
        if name and name.lower() != SELF:
            rows[name.lower()] = (name, dist.version, _licence(dist))
    return [rows[k] for k in sorted(rows)]


def main() -> int:
    lines = [
        "# Third-party notices",
        "",
        "MarkItDownAgent's bundle holds no third-party code. `uv sync` installs these",
        "packages from PyPI, pinned by `uv.lock`, into the extension's own environment.",
        "The licence is the one each package declares. Microsoft MarkItDown is MIT",
        "(Copyright (c) Microsoft Corporation). The error messages of `convert_to_markdown`",
        "are ported from Microsoft's markitdown-mcp 0.0.1a8 (MIT).",
        "",
        "| Package | Version | Licence |",
        "| --- | --- | --- |",
    ]
    lines += [f"| {name} | {version} | {licence} |" for name, version, licence in installed()]
    (ROOT / "THIRD-PARTY-NOTICES.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
    print(f"wrote THIRD-PARTY-NOTICES.md ({len(lines) - 10} packages)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
