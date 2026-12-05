"""Convert bounded document streams with Microsoft MarkItDown 0.1.9."""

from __future__ import annotations

import http.client
import logging
import os
import wave
import zipfile
from typing import Annotated, Any
from urllib.parse import unquote, urlsplit

import markitdown.converters._audio_converter as _audio_converter
import mcp.types as mcp_types
from fastmcp import FastMCP
from fastmcp.exceptions import ToolError
from markitdown import FileConversionException, MarkItDown, StreamInfo, UnsupportedFormatException
from markitdown._exceptions import MissingDependencyException
from markitdown.converters import (
    CsvConverter,
    DocxConverter,
    EpubConverter,
    HtmlConverter,
    IpynbConverter,
    OutlookMsgConverter,
    PdfConverter,
    PlainTextConverter,
    PptxConverter,
    RssConverter,
    XlsConverter,
    XlsxConverter,
)
from pydantic import Field

from markitdownagent import __version__, inputs

LOG_LEVEL_ENV = "MARKITDOWN_LOG_LEVEL"
MAX_OUTPUT_CHARS = 1_000_000
USER_AGENT = f"biorouter-markitdown/{__version__} (Biorouter extension; https://github.com/BaranziniLab/biorouter-markitdown)"

INSTRUCTIONS = (
    "MarkItDownAgent converts one document to Markdown with Microsoft MarkItDown. "
    "Pass a public HTTP(S) URL, a data URI, or a path or file URI inside an approved directory. "
    "Supported formats include PowerPoint, EPUB, Outlook .msg, Excel, Word, PDF, HTML, "
    "CSV, JSON, XML, Jupyter notebooks, RSS, and Wikipedia pages as HTML. "
    "Audio conversion is limited to WAV metadata."
)


def _never_transcribe(file_stream: Any, **kwargs: Any) -> str:
    raise MissingDependencyException("MarkItDownAgent does not transcribe speech")


# Keep the transcription guard for code importing the wrapper and the dependency.
_audio_converter.transcribe_audio = _never_transcribe


class _OfflineSession:
    def get(self, *args: Any, **kwargs: Any) -> None:
        raise RuntimeError("Converter network access is disabled")


def _converter() -> MarkItDown:
    # Register only the stream converters used here. The default collection
    # includes an independent YouTube client and a recursive ZIP converter.
    converter = MarkItDown(enable_builtins=False, enable_plugins=False, requests_session=_OfflineSession())
    for converter_type in (
        CsvConverter, EpubConverter, OutlookMsgConverter, PdfConverter, IpynbConverter,
        PptxConverter, XlsConverter, XlsxConverter, DocxConverter, RssConverter,
    ):
        converter.register_converter(converter_type())
    converter.register_converter(HtmlConverter(), priority=10)
    converter.register_converter(PlainTextConverter(), priority=10)
    return converter


def convert(uri: str) -> str:
    limit = inputs.max_input_bytes()
    if len(uri) > limit:
        raise ToolError(f"The input exceeds the {inputs.MAX_INPUT_ENV} limit.")
    uri = uri.strip()
    if not uri:
        raise ToolError("Give a local path or a file:, data:, http: or https: URI.")
    try:
        parsed = urlsplit(uri)
        if parsed.scheme in ("http", "https"):
            document = inputs.read_web(uri, limit, USER_AGENT)
        elif parsed.scheme == "data":
            document = inputs.read_data(uri, limit)
        elif parsed.scheme == "file":
            if parsed.netloc.lower() not in ("", "localhost") or not parsed.path.startswith("/"):
                raise inputs.InputError("Use an absolute file URI for a local document.")
            if parsed.query or parsed.fragment:
                raise inputs.InputError("File URIs must contain only a local file path.")
            document = inputs.read_local(unquote(parsed.path, errors="strict"), limit)
        elif parsed.scheme:
            raise inputs.InputError("Use a local path or a file:, data:, http: or https: URI.")
        else:
            document = inputs.read_local(uri, limit)
        with document.stream:
            extension = inputs.check_archive(document, limit)
            mimetype = document.mimetype
            if extension in inputs.ARCHIVE_MARKERS:
                # Prefer the inspected container type over a URL or server hint.
                mimetype = None
            if extension == ".wav" or mimetype in ("audio/wav", "audio/x-wav"):
                with wave.open(document.stream, "rb") as audio:
                    markdown = (
                        f"Channels: {audio.getnchannels()}\n"
                        f"Sample rate: {audio.getframerate()} Hz\n"
                        f"Bits per sample: {audio.getsampwidth() * 8}"
                    )
            else:
                result = _converter().convert_stream(document.stream, stream_info=StreamInfo(
                    extension=extension, mimetype=mimetype, charset=document.charset,
                ), exiftool_path=None)
                markdown = result.markdown or ""
    except inputs.InputError as exc:
        raise ToolError(str(exc)) from None
    except UnsupportedFormatException:
        raise ToolError("The document format is unsupported.") from None
    except (FileConversionException, zipfile.BadZipFile, wave.Error, EOFError):
        raise ToolError("The document could not be converted.") from None
    except FileNotFoundError:
        raise ToolError("No file was found in the approved document directories.") from None
    except (OSError, http.client.HTTPException, ValueError, RuntimeError):
        raise ToolError("Could not read the resource.") from None
    if len(markdown) > MAX_OUTPUT_CHARS:
        markdown = markdown[:MAX_OUTPUT_CHARS] + f"\n\n[MarkItDownAgent: output cut at {MAX_OUTPUT_CHARS:,} characters.]"
    return markdown


def create_server() -> FastMCP:
    mcp = FastMCP(name="MarkItDownAgent", instructions=INSTRUCTIONS, version=__version__)

    @mcp.tool(
        name="convert_to_markdown",
        annotations=mcp_types.ToolAnnotations(
            title="Convert a document to Markdown",
            readOnlyHint=True,
            destructiveHint=False,
            idempotentHint=True,
            openWorldHint=True,
        ),
    )
    def convert_to_markdown(
        uri: Annotated[str, Field(description="An approved local path or file URI, a data URI, or a public HTTP(S) URL")],
    ) -> str:
        """Convert one document (a local path, or a file:, data:, http: or https: URI) to Markdown.

        Reads PowerPoint, EPUB, Outlook .msg, Excel (.xlsx and .xls), Word, PDF, HTML, CSV,
        JSON, XML, Jupyter notebooks, WAV metadata, RSS and Wikipedia pages as HTML.
        """

        return convert(uri)

    return mcp


def main() -> None:
    level = os.getenv(LOG_LEVEL_ENV, "INFO").upper()
    logging.basicConfig(level=getattr(logging, level, logging.INFO))
    create_server().run(transport="stdio", show_banner=False)


if __name__ == "__main__":
    main()
