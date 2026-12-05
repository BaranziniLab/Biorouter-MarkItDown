"""Bound and confine all document reads before passing bytes to MarkItDown."""

from __future__ import annotations

import base64
import binascii
import http.client
import io
import ipaddress
import math
import os
import socket
import ssl
import stat
import zipfile
from email.message import Message
from pathlib import Path
from typing import BinaryIO, NamedTuple
from urllib.parse import quote, unquote, unquote_to_bytes, urljoin, urlsplit

MAX_INPUT_ENV = "MARKITDOWN_MAX_INPUT_MB"
ROOTS_ENV = "MARKITDOWN_ALLOWED_ROOTS"
MAX_REDIRECTS = 5
MAX_ARCHIVE_MEMBERS = 2048
CONNECT_TIMEOUT = 15
READ_TIMEOUT = 120
CHUNK_SIZE = 65536
FORBIDDEN_FOLDERS = {"aws", "credentials", "gnupg", "keychains", "ssh"}
ARCHIVE_MARKERS = {
    ".docx": {"[Content_Types].xml", "word/document.xml"},
    ".pptx": {"[Content_Types].xml", "ppt/presentation.xml"},
    ".xlsx": {"[Content_Types].xml", "xl/workbook.xml"},
    ".epub": {"mimetype", "META-INF/container.xml"},
}


class InputError(ValueError):
    """An error safe to report to the tool caller."""


class Document(NamedTuple):
    stream: io.BytesIO
    filename: str | None = None
    mimetype: str | None = None
    charset: str | None = None


def max_input_bytes() -> int:
    try:
        megabytes = float(os.environ.get(MAX_INPUT_ENV, "100"))
    except ValueError:
        megabytes = 100.0
    if not math.isfinite(megabytes):
        megabytes = 100.0
    whole_mb = int(max(megabytes, 1.0))
    fraction = max(megabytes, 1.0) - whole_mb
    return whole_mb * 1024 * 1024 + int(fraction * 1024 * 1024)


def _too_large() -> InputError:
    return InputError(f"The document exceeds the {MAX_INPUT_ENV} limit.")


def _bounded_read(source: BinaryIO, limit: int) -> io.BytesIO:
    result = io.BytesIO()
    while chunk := source.read(min(CHUNK_SIZE, limit - result.tell() + 1)):
        if len(chunk) + result.tell() > limit:
            raise _too_large()
        result.write(chunk)
    result.seek(0)
    return result


def _hidden_or_credential(path: Path) -> bool:
    return any(
        (part.startswith(".") and part not in (".", "..")) or part.casefold() in FORBIDDEN_FOLDERS
        for part in path.parts
    )


def _approved_roots() -> list[Path]:
    roots = []
    home = Path.home().resolve()
    for value in os.environ.get(ROOTS_ENV, "").split(os.pathsep):
        if not value:
            continue
        configured = Path(value).expanduser()
        if not configured.is_absolute() or _hidden_or_credential(configured):
            continue
        root = configured.resolve()
        if root != Path(root.anchor) and not home.is_relative_to(root) and not _hidden_or_credential(root):
            if root.is_dir():
                roots.append(root)
    return roots


def read_local(value: str, limit: int) -> Document:
    if os.open not in os.supports_dir_fd or not hasattr(os, "O_NOFOLLOW"):
        raise InputError("Local document reads require secure directory handles on this platform.")
    roots = _approved_roots()
    if not roots:
        raise InputError(f"Set {ROOTS_ENV} to approve a dedicated local document directory.")
    raw = Path(value).expanduser()
    path = raw.resolve()
    if _hidden_or_credential(raw) or _hidden_or_credential(path):
        raise InputError("Hidden files and credential directories are refused.")
    if not any(path != root and path.is_relative_to(root) for root in roots):
        raise InputError("The file is outside the approved document directories.")

    # Keep each directory open while resolving its child. No component of the
    # already approved canonical path may turn into a symlink before opening.
    directory_flags = os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW
    directory = os.open(path.anchor, directory_flags)
    try:
        for component in path.parts[1:-1]:
            child = os.open(component, directory_flags, dir_fd=directory)
            os.close(directory)
            directory = child
        descriptor = os.open(path.name, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK, dir_fd=directory)
        with os.fdopen(descriptor, "rb") as source:
            metadata = os.fstat(source.fileno())
            if not stat.S_ISREG(metadata.st_mode) or metadata.st_nlink != 1:
                raise InputError("The local document must be a regular file with one link.")
            if metadata.st_size > limit:
                raise _too_large()
            return Document(_bounded_read(source, limit), path.name)
    finally:
        os.close(directory)


def read_data(uri: str, limit: int) -> Document:
    if len(uri) > limit or len(uri.encode("utf-8")) > limit:
        raise _too_large()
    header, separator, encoded = uri[5:].partition(",")
    if not separator or len(header) > 1024:
        raise InputError("The data URI has an invalid header.")
    if header.lower().endswith(";base64"):
        header = header[:-7]
        try:
            content = base64.b64decode(unquote_to_bytes(encoded), validate=True)
        except (ValueError, binascii.Error):
            raise InputError("The data URI has invalid base64 content.") from None
    else:
        content = unquote_to_bytes(encoded)
    if len(content) > limit:
        raise _too_large()
    metadata = Message()
    metadata["Content-Type"] = header if header and not header.startswith(";") else "text/plain" + header
    return Document(io.BytesIO(content), mimetype=metadata.get_content_type(), charset=metadata.get_content_charset())


def _public_address(address: str) -> bool:
    ip = ipaddress.ip_address(address.split("%", 1)[0])
    if isinstance(ip, ipaddress.IPv6Address):
        if ip.ipv4_mapped:
            ip = ip.ipv4_mapped
        elif ip.sixtofour or ip.teredo:
            return False
    return ip.is_global and not ip.is_multicast and not ip.is_reserved


def _resolve(host: str, port: int) -> list[tuple]:
    addresses = socket.getaddrinfo(host, port, type=socket.SOCK_STREAM, proto=socket.IPPROTO_TCP)
    if not addresses or any(not _public_address(address[4][0]) for address in addresses):
        raise InputError("The URL must resolve only to public unicast addresses.")
    return addresses


def _connect(addresses: list[tuple]) -> socket.socket:
    for family, kind, protocol, _, sockaddr in addresses:
        connection = socket.socket(family, kind, protocol)
        try:
            connection.settimeout(CONNECT_TIMEOUT)
            connection.connect(sockaddr)
            connection.settimeout(READ_TIMEOUT)
            return connection
        except OSError:
            connection.close()
    raise InputError("Could not connect to the resource.")


def read_web(url: str, limit: int, user_agent: str) -> Document:
    for _ in range(MAX_REDIRECTS + 1):
        parsed = urlsplit(url)
        if parsed.scheme not in ("http", "https") or not parsed.hostname or parsed.username is not None:
            raise InputError("Use a public HTTP or HTTPS URL without credentials.")
        host = parsed.hostname.encode("idna").decode("ascii")
        secure = parsed.scheme == "https"
        port = parsed.port if parsed.port is not None else (443 if secure else 80)
        if not 1 <= port <= 65535 or "%" in host:
            raise InputError("The URL has an invalid host or port.")
        addresses = _resolve(host, port)
        target = quote(parsed.path or "/", safe="/%:@!$&'()*+,;=-._~")
        if parsed.query:
            target += "?" + quote(parsed.query, safe="/?%:@!$&'()*+,;=-._~")
        request = http.client.HTTPConnection(host, port)
        request.default_port = 443 if secure else 80
        request.auto_open = False  # The client must never choose its own connection.
        try:
            request.sock = _connect(addresses)
            if secure:
                request.sock = ssl.create_default_context().wrap_socket(request.sock, server_hostname=host)
            request.request("GET", target, headers={
                "User-Agent": user_agent,
                "Accept": "text/markdown, text/html;q=0.9, text/plain;q=0.8, */*;q=0.1",
                "Accept-Encoding": "identity",
                "Connection": "close",
            })
            with request.getresponse() as response:
                if response.status in (301, 302, 303, 307, 308):
                    location = response.getheader("Location")
                    if not location:
                        raise InputError("The server sent a redirect with no location.")
                    url = urljoin(url, location)
                    continue
                if not 200 <= response.status < 300:
                    raise InputError(f"Fetching the resource failed with HTTP status {response.status}.")
                encodings = response.headers.get_all("Content-Encoding", [])
                if any(encoding.strip().lower() != "identity" for encoding in encodings):
                    raise InputError("The server returned a compressed HTTP body. Use an uncompressed response.")
                if response.length is not None and response.length > limit:
                    raise _too_large()
                filename = response.headers.get_filename() or Path(unquote(parsed.path)).name
                return Document(
                    _bounded_read(response, limit), filename or None,
                    response.headers.get_content_type() if response.headers.get("Content-Type") else None,
                    response.headers.get_content_charset(),
                )
        finally:
            request.close()
    raise InputError(f"More than {MAX_REDIRECTS} redirects.")


def check_archive(document: Document, limit: int) -> str | None:
    extension = Path(document.filename or "").suffix.lower() or None
    # ZIP documents are allowed only for the container formats explicitly
    # handled by nonrecursive converters. Names are never extracted to disk.
    if not zipfile.is_zipfile(document.stream):
        document.stream.seek(0)
        if extension == ".zip" or document.mimetype in ("application/zip", "application/x-zip-compressed"):
            raise InputError("Standalone ZIP archives are unsupported.")
        return extension
    try:
        with zipfile.ZipFile(document.stream) as archive:
            members = archive.infolist()
            names = set(archive.namelist())
            if len(members) > MAX_ARCHIVE_MEMBERS or sum(member.file_size for member in members) > limit:
                raise InputError("The document container exceeds the expanded size or member limit.")
            matches = [suffix for suffix, markers in ARCHIVE_MARKERS.items() if markers <= names]
            if len(matches) != 1:
                raise InputError("Only DOCX, PPTX, XLSX and EPUB document containers are supported.")
            return matches[0]
    finally:
        document.stream.seek(0)
