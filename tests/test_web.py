"""One Wikipedia page (MarkItDown's Wikipedia converter) through the real server over stdio. Set BRXT_OFFLINE=1 to skip."""

import os
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from mcp_stdio import McpStdio, clean_env, text_of  # noqa: E402


@unittest.skipIf(os.environ.get("BRXT_OFFLINE") == "1", "BRXT_OFFLINE=1")
class Web(unittest.TestCase):
    def test_public_page(self):
        with tempfile.TemporaryDirectory() as tmp:
            with McpStdio([sys.executable, "-m", "markitdownagent"], env=clean_env(), cwd=tmp, timeout=180) as client:
                page = client.call_tool("convert_to_markdown", {"uri": "https://en.wikipedia.org/wiki/Myelin"})
                local = client.call_tool("convert_to_markdown", {"uri": "http://127.0.0.1:1/"})
        self.assertFalse(page.get("isError"), text_of(page))
        self.assertIn("Myelin", text_of(page))
        self.assertIn("axon", text_of(page).lower())
        self.assertTrue(local.get("isError"))


if __name__ == "__main__":
    unittest.main()
