# MarkItDownAgent

Convert documents to Markdown with Microsoft
[MarkItDown](https://github.com/microsoft/markitdown) 0.1.9, for the formats
Biorouter's built-in tools do not read: PowerPoint, EPUB, Outlook `.msg`, old Excel
`.xls`, Jupyter notebooks, ZIP archives, images and audio (metadata), YouTube
transcripts, RSS and Wikipedia pages. Word, PDF, Excel, HTML, CSV, JSON and XML
work too.

Current version: **0.2.0**

This is a Biorouter extension (a `.brxt` bundle). Install it from BAAM in Biorouter,
or from a file:

```bash
biorouter extension install dist/markitdownagent.brxt
```

## What changed in 0.2.0

Version 0.1.0 planned conversions and ran a `markitdown` command that the bundle never
installed, so it converted nothing. 0.2.0 depends on `markitdown[all]` 0.1.9, pinned by
`uv.lock`, and offers one tool shaped like Microsoft's own markitdown-mcp server.

## Tool

`convert_to_markdown(uri)` takes a local path, or a `file:`, `data:`, `http:` or
`https:` URI, and returns Markdown. It is marked read only, so Biorouter's Smart
approval runs it without asking.

## What it will not do

- **Reach this machine's services.** An `http` or `https` URI is fetched with every
  redirect checked by hand, and refused when its host resolves to a loopback,
  link-local (cloud metadata), unspecified or multicast address. Proxy settings and
  `.netrc` credentials from the environment are not used.
- **Send audio away by default.** MarkItDown transcribes speech by sending the audio
  to Google's Web Speech API. That stays off unless you set
  `MARKITDOWN_AUDIO_TRANSCRIPTION=google`; until then audio gives metadata only.
  Do not turn it on for recordings that may hold patient or other private information.
- **Load plugins.** Third-party MarkItDown plugins are never loaded.
- **Read without limit.** Input over `MARKITDOWN_MAX_INPUT_MB` (100 by default) is
  refused and output is cut at 1,000,000 characters.

Image and audio metadata come from `exiftool` when it is installed in a standard
location (or `EXIFTOOL_PATH` names it), as MarkItDown does on its own.

## Requirements

Python 3.11 to 3.13 (uv provides one if needed). MarkItDown's file-type detection
needs ONNX Runtime, which publishes wheels for macOS 13 or later, Linux and Windows.

## Settings

| Variable | Required | Secret | Purpose |
| --- | --- | --- | --- |
| `MARKITDOWN_AUDIO_TRANSCRIPTION` | no | no | `google` turns on speech transcription (sends audio to Google) |
| `MARKITDOWN_MAX_INPUT_MB` | no | no | Largest document to read or download, in MB (100) |
| `MARKITDOWN_LOG_LEVEL` | no | no | Logging level |

## Development

```bash
uv sync --locked
uv run python -m unittest discover -s tests -v   # BRXT_OFFLINE=1 skips the web test
uv run python scripts/third_party_notices.py      # after any uv lock
uv run python scripts/build_brxt.py --previous previous/markitdownagent.brxt
```

The release workflow publishes a pushed `vX.Y.Z` tag that equals the manifest version.

## License

Apache-2.0. MarkItDown is MIT; see `NOTICE` and `THIRD-PARTY-NOTICES.md`.
