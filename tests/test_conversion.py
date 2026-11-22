"""Conversions and the guards, in process, with no network."""

import asyncio
import io
import os
import sys
import tempfile
import unittest
import zipfile
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from fastmcp import Client  # noqa: E402
from fastmcp.exceptions import ToolError  # noqa: E402
from markitdown._exceptions import MissingDependencyException  # noqa: E402
import markitdown.converters._audio_converter as audio_converter  # noqa: E402

from markitdownagent import server  # noqa: E402


def make_pptx(path: Path) -> None:
    from pptx import Presentation

    deck = Presentation()
    slide = deck.slides.add_slide(deck.slide_layouts[1])
    slide.shapes.title.text = "Remyelination trial readout"
    slide.placeholders[1].text = "Primary endpoint met in 42 of 60 participants"
    notes = slide.notes_slide.notes_text_frame
    notes.text = "Speaker note: mention the MRI substudy"
    deck.save(str(path))


async def call(uri: str):
    async with Client(server.create_server()) as client:
        return await client.call_tool("convert_to_markdown", {"uri": uri}, raise_on_error=False)


def text(result) -> str:
    return "\n".join(getattr(part, "text", "") for part in result.content)


class Conversions(unittest.TestCase):
    def test_pptx_fixture_converts(self):
        with tempfile.TemporaryDirectory() as tmp:
            deck = Path(tmp) / "readout.pptx"
            make_pptx(deck)
            by_path = asyncio.run(call(str(deck)))
            by_uri = asyncio.run(call(deck.as_uri()))
        for result in (by_path, by_uri):
            self.assertFalse(result.is_error, text(result))
            body = text(result)
            self.assertIn("Remyelination trial readout", body)
            self.assertIn("42 of 60 participants", body)
            self.assertIn("MRI substudy", body)

    def test_zip_converts_each_member(self):
        with tempfile.TemporaryDirectory() as tmp:
            archive = Path(tmp) / "bundle.zip"
            with zipfile.ZipFile(archive, "w") as z:
                z.writestr("table.csv", "gene,log2fc\nMBP,1.8\nPLP1,2.1\n")
                z.writestr("readme.txt", "Oligodendrocyte markers")
            result = asyncio.run(call(str(archive)))
        self.assertFalse(result.is_error, text(result))
        self.assertIn("PLP1", text(result))
        self.assertIn("Oligodendrocyte markers", text(result))

    def test_missing_file_is_an_error(self):
        result = asyncio.run(call("/nonexistent/definitely/missing.pptx"))
        self.assertTrue(result.is_error)
        self.assertIn("No file", text(result))

    def test_data_uri_converts(self):
        result = asyncio.run(call("data:text/csv;base64,YSxiCjEsMgo="))
        self.assertFalse(result.is_error, text(result))
        self.assertIn("| a | b |", text(result))


class Guards(unittest.TestCase):
    def test_local_and_link_local_addresses_are_refused(self):
        for address in ("127.0.0.1", "::1", "169.254.169.254", "fe80::1%lo0", "0.0.0.0", "::ffff:127.0.0.1", "224.0.0.1"):
            self.assertIsNotNone(server.refused_address(address), address)
        for address in ("8.8.8.8", "10.1.2.3", "2606:4700::1111"):
            self.assertIsNone(server.refused_address(address), address)

    def test_loopback_url_is_refused_before_any_request(self):
        result = asyncio.run(call("http://127.0.0.1:9/secret"))
        self.assertTrue(result.is_error)
        self.assertIn("loopback", text(result))
        result = asyncio.run(call("http://localhost:9/secret"))
        self.assertTrue(result.is_error)

    def test_a_redirect_to_loopback_is_refused(self):
        hop = mock.Mock(is_redirect=True, is_permanent_redirect=False, headers={"location": "http://127.0.0.1/admin"})
        session = mock.Mock()
        session.get.return_value = hop
        with mock.patch.object(server.socket, "getaddrinfo", side_effect=lambda host, port: [(0, 0, 0, "", ("93.184.216.34" if host == "public.example" else host, port))]):
            with self.assertRaises(ToolError) as caught:
                server.fetch("https://public.example/doc", session)
        self.assertIn("loopback", str(caught.exception))
        self.assertEqual(session.get.call_count, 1)

    def test_audio_transcription_is_off_unless_enabled(self):
        self.assertIs(audio_converter.transcribe_audio, server._transcribe_only_when_enabled)
        with mock.patch.dict(os.environ, {}, clear=False):
            os.environ.pop(server.AUDIO_ENV, None)
            with self.assertRaises(MissingDependencyException):
                audio_converter.transcribe_audio(io.BytesIO(b""), audio_format="wav")
        with mock.patch.dict(os.environ, {server.AUDIO_ENV: "google"}):
            with mock.patch.object(server, "_original_transcribe", return_value="hello") as original:
                self.assertEqual(audio_converter.transcribe_audio(io.BytesIO(b""), audio_format="wav"), "hello")
                original.assert_called_once()

    def test_input_size_cap(self):
        with tempfile.TemporaryDirectory() as tmp:
            big = Path(tmp) / "big.txt"
            big.write_bytes(b"x" * (2 * 1024 * 1024))
            with mock.patch.dict(os.environ, {server.MAX_INPUT_ENV: "1"}):
                result = asyncio.run(call(str(big)))
        self.assertTrue(result.is_error)
        self.assertIn("limit", text(result))

    def test_plugins_are_never_enabled(self):
        with mock.patch.object(server, "MarkItDown", wraps=server.MarkItDown) as constructor:
            asyncio.run(call("data:text/plain,hi"))
        self.assertFalse(constructor.call_args.kwargs["enable_plugins"])


if __name__ == "__main__":
    unittest.main()
