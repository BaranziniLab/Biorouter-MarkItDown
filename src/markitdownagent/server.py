"""MarkItDownAgent: Microsoft MarkItDown 0.1.9 as one Biorouter tool.

The tool is shaped like Microsoft's own markitdown-mcp server
(``convert_to_markdown(uri)``, its error messages ported from markitdown-mcp
0.0.1a8, MIT; NOTICE carries the licence text) and runs on the markitdown
library installed with only the extras for the formats this extension
documents (pptx, docx, xlsx, xls, pdf, outlook and youtube-transcription), with
four changes for Biorouter:

* **Fetching stays off this machine's own services.** An http or https URI is
  fetched by hand, redirects included, and refused when its host resolves to a
  loopback, link-local (cloud metadata), unspecified or multicast address, so a
  document cannot steer the extension at a local service.
* **Audio stays here.** MarkItDown's speech transcription sends the recording
  to Google's Web Speech API, so its packages are not installed and the
  transcription function is replaced by a refusal as well. Audio gives its
  metadata only.
* **Plugins stay off.** Third-party MarkItDown plugins are never loaded.
* **Sizes are capped.** Input over MARKITDOWN_MAX_INPUT_MB (100 by default) is
  refused and output is cut at 1,000,000 characters, with a note.

A plain local path is accepted in place of a ``file:`` URI.
"""

from __future__ import annotations

import ipaddress
import logging
import os
import socket
from pathlib import Path
from typing import Annotated, Any, Optional
from urllib.parse import urljoin, urlparse

import markitdown.converters._audio_converter as _audio_converter
import mcp.types as mcp_types
import requests
from fastmcp import FastMCP
from fastmcp.exceptions import ToolError
from markitdown import FileConversionException, MarkItDown, UnsupportedFormatException
from markitdown._exceptions import MissingDependencyException
from pydantic import Field

from markitdownagent import __version__

LOG_LEVEL_ENV = "MARKITDOWN_LOG_LEVEL"
MAX_INPUT_ENV = "MARKITDOWN_MAX_INPUT_MB"
MAX_OUTPUT_CHARS = 1_000_000
MAX_REDIRECTS = 5
TIMEOUT = (15, 120)
USER_AGENT = f"MarkItDownAgent/{__version__} (Biorouter extension; https://github.com/BaranziniLab/MarkItDownAgent)"
logger = logging.getLogger("markitdownagent")

INSTRUCTIONS = (
    "MarkItDownAgent converts one document to Markdown with Microsoft MarkItDown. Use it for formats "
    "Biorouter's built-in tools do not read: PowerPoint (.pptx), EPUB, Outlook .msg, old Excel .xls, "
    "Jupyter notebooks, ZIP archives (each file inside is converted), images (metadata; EXIF needs "
    "exiftool installed), audio (metadata only; speech is never transcribed), YouTube pages "
    "(transcript), RSS and Wikipedia pages. For PDF, Word, Excel and HTML the "
    "built-in Web & Documents tools usually serve as well. Pass a local path or a file:, data:, "
    "http: or https: URI. Addresses on this machine and link-local addresses are refused."
)


def _never_transcribe(file_stream: Any, **kwargs: Any) -> str:
    """Refuse speech transcription, always.

    The dependency set already leaves MarkItDown without its speech packages
    (tests/test_dependency_set.py checks the lock and the environment). This
    refusal stays as a second wall, in case someone installs them into the
    extension's environment by hand.
    """

    raise MissingDependencyException("MarkItDownAgent does not transcribe speech")


# MarkItDown's AudioConverter skips transcription when this raises
# MissingDependencyException and keeps the metadata; tests/test_conversion.py
# pins that behaviour.
_audio_converter.transcribe_audio = _never_transcribe


def _max_input_bytes() -> int:
    try:
        megabytes = float(os.environ.get(MAX_INPUT_ENV, "100"))
    except ValueError:
        megabytes = 100.0
    return int(max(megabytes, 1.0) * 1024 * 1024)


def refused_address(address: str) -> Optional[str]:
    ip = ipaddress.ip_address(address.split("%", 1)[0])
    if ip.version == 6 and ip.ipv4_mapped:
        ip = ip.ipv4_mapped
    if ip.is_loopback:
        return "a loopback address on this machine"
    if ip.is_link_local:
        return "a link-local address (such as a cloud metadata service)"
    if ip.is_unspecified:
        return "an unspecified address"
    if ip.is_multicast:
        return "a multicast address"
    return None


def check_url(url: str) -> None:
    parsed = urlparse(url)
    if parsed.scheme not in ("http", "https") or not parsed.hostname:
        raise ToolError(f"Only http and https URLs can be fetched, not {url[:200]!r}.")
    try:
        infos = socket.getaddrinfo(parsed.hostname, parsed.port or (443 if parsed.scheme == "https" else 80))
    except socket.gaierror as error:
        raise ToolError(f"Could not resolve {parsed.hostname}: {error.strerror or error}.") from error
    for info in infos:
        reason = refused_address(info[4][0])
        if reason:
            raise ToolError(f"Refused: {parsed.hostname} resolves to {reason}. MarkItDownAgent fetches only other hosts.")


def fetch(url: str, session: requests.Session) -> requests.Response:
    """GET with every redirect checked by hand, and the declared size checked."""

    current = url
    for _ in range(MAX_REDIRECTS + 1):
        check_url(current)
        response = session.get(current, stream=True, allow_redirects=False, timeout=TIMEOUT)
        if response.is_redirect or response.is_permanent_redirect:
            location = response.headers.get("location")
            response.close()
            if not location:
                raise ToolError("The server sent a redirect with no location.")
            current = urljoin(current, location)
            continue
        response.raise_for_status()
        declared = response.headers.get("content-length")
        if declared and declared.isdigit() and int(declared) > _max_input_bytes():
            response.close()
            raise ToolError(f"The resource is {int(declared) // (1024 * 1024)} MB, over the {MAX_INPUT_ENV} limit.")
        return response
    raise ToolError(f"More than {MAX_REDIRECTS} redirects.")


def _session() -> requests.Session:
    session = requests.Session()
    session.trust_env = False  # no proxy or .netrc credentials from the environment
    session.headers.update(
        {"User-Agent": USER_AGENT, "Accept": "text/markdown, text/html;q=0.9, text/plain;q=0.8, */*;q=0.1"}
    )
    return session


def _local_path(uri: str) -> Optional[Path]:
    if uri.startswith("file:"):
        return None
    if "://" in uri or uri.startswith("data:"):
        return None
    return Path(os.path.expanduser(uri))


def convert(uri: str) -> str:
    uri = uri.strip()
    if not uri:
        raise ToolError("Give a local path or a file:, data:, http: or https: URI.")
    converter = MarkItDown(enable_plugins=False, requests_session=_session())
    try:
        path = _local_path(uri)
        if path is not None:
            if not path.is_file():
                raise ToolError(f"No file at {path}.")
            if path.stat().st_size > _max_input_bytes():
                raise ToolError(f"The file is over the {MAX_INPUT_ENV} limit.")
            result = converter.convert_local(str(path))
        elif urlparse(uri).scheme.lower() in ("http", "https"):
            response = fetch(uri, converter._requests_session)
            try:
                result = converter.convert_response(response)
            finally:
                response.close()
        else:
            if urlparse(uri).scheme.lower() == "file":
                from markitdown._uri_utils import file_uri_to_path

                _, file_path = file_uri_to_path(uri)
                if os.path.isfile(file_path) and os.path.getsize(file_path) > _max_input_bytes():
                    raise ToolError(f"The file is over the {MAX_INPUT_ENV} limit.")
            result = converter.convert_uri(uri)
    except ToolError:
        raise
    except UnsupportedFormatException as exc:
        raise ToolError(str(exc)) from exc
    except requests.exceptions.HTTPError as exc:
        status = exc.response.status_code if exc.response is not None else "unknown"
        raise ToolError(f"Fetching the resource failed with HTTP status {status}.") from exc
    except requests.exceptions.RequestException as exc:
        raise ToolError("Could not fetch the resource.") from exc
    except FileConversionException as exc:
        raise ToolError(f"File conversion failed: {str(exc)[:500]}") from exc
    except OSError as exc:
        detail = os.strerror(exc.errno) if exc.errno else "the resource could not be read"
        raise ToolError(f"Could not read the resource: {detail}.") from exc
    except ValueError as exc:
        raise ToolError(str(exc)) from exc
    markdown = result.markdown or ""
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
        uri: Annotated[str, Field(description="A local path, or a file:, data:, http: or https: URI")],
    ) -> str:
        """Convert one document (a local path, or a file:, data:, http: or https: URI) to Markdown.

        Reads PowerPoint, EPUB, Outlook .msg, Excel (.xlsx and .xls), Word, PDF, HTML, CSV,
        JSON, XML, Jupyter notebooks, ZIP archives, images and audio (metadata), YouTube,
        RSS and Wikipedia pages.
        """

        return convert(uri)

    return mcp


def main() -> None:
    level = os.getenv(LOG_LEVEL_ENV, "INFO").upper()
    logging.basicConfig(level=getattr(logging, level, logging.INFO))
    create_server().run(transport="stdio", show_banner=False)


if __name__ == "__main__":
    main()
