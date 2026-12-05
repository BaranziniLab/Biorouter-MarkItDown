"""Conversions and the guards, in process, with no network."""

import asyncio
import io
import os
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from fastmcp import Client  # noqa: E402
from markitdown._exceptions import MissingDependencyException  # noqa: E402
import markitdown.converters._audio_converter as audio_converter  # noqa: E402

from markitdownagent import inputs, server  # noqa: E402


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
            with mock.patch.dict(os.environ, {inputs.ROOTS_ENV: tmp}):
                by_path = asyncio.run(call(str(deck)))
                by_uri = asyncio.run(call(deck.as_uri()))
        for result in (by_path, by_uri):
            self.assertFalse(result.is_error, text(result))
            body = text(result)
            self.assertIn("Remyelination trial readout", body)
            self.assertIn("42 of 60 participants", body)
            self.assertIn("MRI substudy", body)

    def test_missing_file_is_an_error(self):
        with tempfile.TemporaryDirectory() as tmp, mock.patch.dict(os.environ, {inputs.ROOTS_ENV: tmp}):
            result = asyncio.run(call(str(Path(tmp) / "missing.pptx")))
        self.assertTrue(result.is_error)
        self.assertIn("No file", text(result))

    def test_data_uri_converts(self):
        result = asyncio.run(call("data:text/csv;base64,YSxiCjEsMgo="))
        self.assertFalse(result.is_error, text(result))
        self.assertIn("| a | b |", text(result))


class Guards(unittest.TestCase):
    def test_audio_is_never_transcribed(self):
        # 0.3.0 removed the opt-in; tests/test_dependency_set.py checks that the
        # speech packages are not installed and that the old switch does nothing.
        self.assertIs(audio_converter.transcribe_audio, server._never_transcribe)
        with self.assertRaises(MissingDependencyException):
            audio_converter.transcribe_audio(io.BytesIO(b""), audio_format="wav")

    def test_input_size_cap(self):
        with tempfile.TemporaryDirectory() as tmp:
            big = Path(tmp) / "big.txt"
            big.write_bytes(b"x" * (2 * 1024 * 1024))
            with mock.patch.dict(os.environ, {inputs.MAX_INPUT_ENV: "1", inputs.ROOTS_ENV: tmp}):
                result = asyncio.run(call(str(big)))
        self.assertTrue(result.is_error)
        self.assertIn("limit", text(result))

    def test_plugins_are_never_enabled(self):
        with mock.patch.object(server, "MarkItDown", wraps=server.MarkItDown) as constructor:
            asyncio.run(call("data:text/plain,hi"))
        self.assertFalse(constructor.call_args.kwargs["enable_plugins"])


if __name__ == "__main__":
    unittest.main()
