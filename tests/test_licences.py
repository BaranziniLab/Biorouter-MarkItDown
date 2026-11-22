"""Every installed dependency has a licence the BAAM rules accept, and is listed.

The rules refuse GPL, AGPL and LGPL, and any non-commercial or share-alike
licence. THIRD-PARTY-NOTICES.md lists each package with the licence it
declares; scripts/third_party_notices.py rewrites it after uv lock.
"""

import re
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

from third_party_notices import installed  # noqa: E402

REFUSED = re.compile(r"\b(A?GPL|LGPL|GNU (Affero |Lesser )?General Public|Non-?Commercial|\bNC\b|Share-?Alike|\bSA\b|CC-BY-NC|CC-BY-SA)", re.I)


class Licences(unittest.TestCase):
    def test_no_refused_licence(self):
        bad = [(name, version, licence) for name, version, licence in installed() if REFUSED.search(licence)]
        self.assertEqual(bad, [])

    def test_every_dependency_is_listed(self):
        notices = (ROOT / "THIRD-PARTY-NOTICES.md").read_text(encoding="utf-8")
        missing = [name for name, _, _ in installed() if f"| {name} |" not in notices]
        self.assertEqual(missing, [], "run scripts/third_party_notices.py")


if __name__ == "__main__":
    unittest.main()
