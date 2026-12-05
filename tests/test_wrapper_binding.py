"""Exercise the first-party MCP tool binding with inert dependency modules."""

import importlib.util
import os
import sys
import unittest
from pathlib import Path
from types import ModuleType, SimpleNamespace
from unittest import mock

from markitdownagent import __version__, inputs

CONVERTERS = (
    "CsvConverter", "EpubConverter", "OutlookMsgConverter", "PdfConverter",
    "IpynbConverter", "PptxConverter", "XlsConverter", "XlsxConverter",
    "DocxConverter", "RssConverter", "HtmlConverter", "PlainTextConverter",
)


class FakeMCP:
    def __init__(self, **metadata):
        self.metadata = metadata
        self.tools = {}

    def tool(self, *, name, annotations):
        def register(function):
            self.tools[name] = function, annotations
            return function
        return register


def module(name, **attributes):
    result = ModuleType(name)
    vars(result).update(attributes)
    return result


def load_wrapper(constructor, tool_error, missing_dependency):
    audio = module("markitdown.converters._audio_converter")
    converters = module("markitdown.converters", _audio_converter=audio, **{
        name: type(name, (), {}) for name in CONVERTERS
    })
    mcp_types = module("mcp.types", ToolAnnotations=SimpleNamespace)
    exceptions = module("fastmcp.exceptions", ToolError=tool_error)
    stubs = {
        "fastmcp": module("fastmcp", FastMCP=FakeMCP, exceptions=exceptions),
        "fastmcp.exceptions": exceptions,
        "mcp": module("mcp", types=mcp_types),
        "mcp.types": mcp_types,
        "pydantic": module("pydantic", Field=SimpleNamespace),
        "markitdown": module(
            "markitdown", converters=converters, MarkItDown=constructor, StreamInfo=SimpleNamespace,
            FileConversionException=type("FileConversionException", (Exception,), {}),
            UnsupportedFormatException=type("UnsupportedFormatException", (Exception,), {}),
        ),
        "markitdown.converters": converters,
        "markitdown.converters._audio_converter": audio,
        "markitdown._exceptions": module("markitdown._exceptions", MissingDependencyException=missing_dependency),
    }
    source = Path(__file__).resolve().parents[1] / "src" / "markitdownagent" / "server.py"
    spec = importlib.util.spec_from_file_location("inert_markitdown_wrapper", source)
    wrapper = importlib.util.module_from_spec(spec)
    with mock.patch.dict(sys.modules, stubs):
        spec.loader.exec_module(wrapper)
    return wrapper, audio


class WrapperBinding(unittest.TestCase):
    def test_registered_tool_passes_a_bounded_stream_to_the_enabled_converters(self):
        tool_error = type("ToolError", (Exception,), {})
        missing_dependency = type("MissingDependencyException", (Exception,), {})

        def convert_stream(stream, *, stream_info, exiftool_path):
            self.assertEqual(stream.read(), b"fixture text")
            self.assertEqual(vars(stream_info), {"extension": None, "mimetype": "text/plain", "charset": "utf-8"})
            self.assertIsNone(exiftool_path)
            return SimpleNamespace(markdown="# Fixture")

        converter = mock.Mock()
        converter.convert_stream.side_effect = convert_stream
        constructor = mock.Mock(return_value=converter)
        wrapper, audio = load_wrapper(constructor, tool_error, missing_dependency)
        server = wrapper.create_server()
        self.assertEqual(server.metadata["name"], "MarkItDownAgent")
        self.assertEqual(server.metadata["version"], __version__)
        self.assertEqual(list(server.tools), ["convert_to_markdown"])
        tool, annotations = server.tools["convert_to_markdown"]
        self.assertTrue(annotations.readOnlyHint)
        self.assertFalse(annotations.destructiveHint)

        with mock.patch.dict(os.environ, {inputs.ROOTS_ENV: ""}):
            with self.assertRaisesRegex(tool_error, inputs.ROOTS_ENV):
                tool(uri="/fixture/example.txt")
        constructor.assert_not_called()

        self.assertEqual(tool(uri="data:text/plain;charset=utf-8,fixture%20text"), "# Fixture")
        constructor.assert_called_once()
        converter.convert_stream.assert_called_once()
        options = constructor.call_args.kwargs
        self.assertIs(options["enable_builtins"], False)
        self.assertIs(options["enable_plugins"], False)
        with self.assertRaisesRegex(RuntimeError, "network access is disabled"):
            options["requests_session"].get("https://fixture.example")
        with self.assertRaises(missing_dependency):
            audio.transcribe_audio(None)

        registrations = converter.register_converter.call_args_list
        self.assertEqual([type(call.args[0]).__name__ for call in registrations], list(CONVERTERS))
        self.assertEqual([call.kwargs for call in registrations[-2:]], [{"priority": 10}, {"priority": 10}])
