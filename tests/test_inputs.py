"""First-party input checks with synthetic files, sockets, and responses."""

import http.client
import io
import os
import socket
import ssl
import tempfile
import unittest
import zipfile
from email.message import Message
from pathlib import Path
from unittest import mock

from markitdownagent import inputs


def _address(ip, port=443):
    family = socket.AF_INET6 if ":" in ip else socket.AF_INET
    sockaddr = (ip, port, 0, 0) if family == socket.AF_INET6 else (ip, port)
    return family, socket.SOCK_STREAM, socket.IPPROTO_TCP, "", sockaddr


class Response(io.BytesIO):
    def __init__(self, body=b"", *, status=200, location=None, length=None):
        super().__init__(body)
        self.status = status
        self.length = length
        self.headers = Message()
        if location:
            self.headers["Location"] = location
        self.headers["Content-Type"] = "text/plain; charset=utf-8"

    def getheader(self, name):
        return self.headers.get(name)


class Inputs(unittest.TestCase):
    def test_local_read_needs_approval_and_checks_size(self):
        with tempfile.TemporaryDirectory() as approved:
            path = Path(approved) / "notes.txt"
            path.write_bytes(b"notes")
            with mock.patch.dict(os.environ, {inputs.ROOTS_ENV: ""}):
                with self.assertRaisesRegex(inputs.InputError, inputs.ROOTS_ENV):
                    inputs.read_local(str(path), 5)
            with mock.patch.dict(os.environ, {inputs.ROOTS_ENV: approved}):
                self.assertEqual(inputs.read_local(str(path), 5).stream.read(), b"notes")
                with self.assertRaisesRegex(inputs.InputError, "limit"):
                    inputs.read_local(str(path), 4)

    def test_local_read_stays_inside_root_and_skips_hidden_files(self):
        with tempfile.TemporaryDirectory() as approved, tempfile.TemporaryDirectory() as outside:
            public = Path(outside) / "notes.txt"
            public.write_text("notes")
            hidden = Path(approved) / ".private"
            hidden.write_text("private")
            link = Path(approved) / "shortcut.txt"
            link.symlink_to(public)
            with mock.patch.dict(os.environ, {inputs.ROOTS_ENV: approved}):
                for path in (public, link, hidden):
                    with self.subTest(path=path.name), self.assertRaises(inputs.InputError):
                        inputs.read_local(str(path), 1024)

    def test_rejects_broad_roots(self):
        for root in (Path.home(), Path("/")):
            with self.subTest(root=root), mock.patch.dict(os.environ, {inputs.ROOTS_ENV: str(root)}):
                self.assertEqual(inputs._approved_roots(), [])

    def test_data_can_decode_valid_base64_and_enforces_encoded_bytes(self):
        uri = "data:text/plain;base64,aGk="
        document = inputs.read_data(uri, len(uri))
        self.assertEqual(document.stream.read(), b"hi")
        self.assertEqual(document.mimetype, "text/plain")
        with self.assertRaisesRegex(inputs.InputError, "limit"):
            inputs.read_data(uri, len(uri) - 1)

    def test_checked_socket_and_tls_hostname_at_each_hop(self):
        first = _address("8.8.8.8")
        second = _address("2606:4700::1111")
        responses = [Response(status=302, location="https://next.example/report"), Response(b"notes")]
        with (
            mock.patch.object(socket, "getaddrinfo", side_effect=[[first], [second]]) as resolver,
            mock.patch.object(socket, "socket") as create_socket,
            mock.patch.object(ssl, "create_default_context") as tls,
            mock.patch.object(http.client, "HTTPConnection") as client,
        ):
            client.return_value.getresponse.side_effect = responses
            result = inputs.read_web("https://start.example/document", 1024, "fixture")
        self.assertEqual(result.stream.read(), b"notes")
        self.assertEqual([call.args[0] for call in resolver.call_args_list], ["start.example", "next.example"])
        self.assertEqual(create_socket.return_value.connect.call_args_list, [mock.call(first[4]), mock.call(second[4])])
        self.assertEqual(
            [call.kwargs["server_hostname"] for call in tls.return_value.wrap_socket.call_args_list],
            ["start.example", "next.example"],
        )
        self.assertEqual([call.args[1] for call in client.return_value.request.call_args_list], ["/document", "/report"])
        self.assertTrue(all(response.closed for response in responses))

    def test_local_redirect_is_refused_without_revealing_location(self):
        redirect = Response(status=302, location="https://private.example/fixture")
        with (
            mock.patch.object(socket, "getaddrinfo", side_effect=[[_address("8.8.8.8")], [_address("127.0.0.1")]]),
            mock.patch.object(inputs, "_connect") as connect,
            mock.patch.object(ssl, "create_default_context"),
            mock.patch.object(http.client, "HTTPConnection") as client,
        ):
            client.return_value.getresponse.return_value = redirect
            with self.assertRaisesRegex(inputs.InputError, "^The URL must resolve only to public unicast addresses\\.$"):
                inputs.read_web("https://start.example/document", 1024, "fixture")
        connect.assert_called_once()
        self.assertTrue(redirect.closed)

    def test_private_or_mixed_answers_are_refused(self):
        refused = ("10.0.0.1", "127.0.0.1", "169.254.1.1", "::ffff:127.0.0.1", "ff02::1")
        for address in refused:
            with self.subTest(address=address), mock.patch.object(
                socket, "getaddrinfo", return_value=[_address("8.8.8.8"), _address(address)]
            ):
                with self.assertRaises(inputs.InputError):
                    inputs._resolve("start.example", 443)

    def test_declared_and_actual_http_sizes_are_bounded(self):
        for length in (None, 5):
            with self.subTest(length=length):
                response = Response(b"notes", length=length)
                with (
                    mock.patch.object(inputs, "_resolve"),
                    mock.patch.object(inputs, "_connect"),
                    mock.patch.object(ssl, "create_default_context"),
                    mock.patch.object(http.client, "HTTPConnection") as client,
                ):
                    client.return_value.getresponse.return_value = response
                    with self.assertRaisesRegex(inputs.InputError, "limit"):
                        inputs.read_web("https://start.example/document", 4, "fixture")
                self.assertTrue(response.closed)

    def test_rejects_zip_and_caps_document_container_expansion(self):
        stream = io.BytesIO()
        with zipfile.ZipFile(stream, "w") as archive:
            archive.writestr("notes.txt", "notes")
        with self.assertRaisesRegex(inputs.InputError, "document containers"):
            inputs.check_archive(inputs.Document(stream, "notes.docx"), 1024)

        stream = io.BytesIO()
        with zipfile.ZipFile(stream, "w") as archive:
            archive.writestr("[Content_Types].xml", "types")
            archive.writestr("ppt/presentation.xml", "slides")
        self.assertEqual(inputs.check_archive(inputs.Document(stream), 1024), ".pptx")
        self.assertEqual(stream.tell(), 0)
        with self.assertRaisesRegex(inputs.InputError, "expanded"):
            inputs.check_archive(inputs.Document(stream), 5)
