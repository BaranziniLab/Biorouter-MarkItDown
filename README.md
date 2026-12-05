# MarkItDown for Biorouter

A Biorouter extension for MarkItDown.

Convert documents to Markdown with Microsoft
[MarkItDown](https://github.com/microsoft/markitdown) 0.1.9, for the formats
Biorouter's built-in tools do not read: PowerPoint, EPUB, Outlook `.msg`, old Excel
`.xls`, Jupyter notebooks, WAV metadata, and RSS. Word, PDF, Excel, HTML
(including Wikipedia pages), CSV, JSON and XML work too.

Current version: **0.3.4**

This is a Biorouter extension (a `.brxt` bundle). Install it from BAAM in Biorouter,
or from a file:

```bash
biorouter extension install dist/markitdownagent.brxt
```

## What changed in 0.3.4

Local documents require an explicitly approved directory. Each HTTP redirect
is resolved and checked before connecting directly to the checked address.
The tool caps local reads, downloads, data URIs and ZIP-based document
containers. Standalone ZIP and YouTube transcript conversion are disabled.
WAV metadata is read in process, and the tool skips image metadata and ExifTool.

## What changed in 0.3.3

The 0.3.3 release accepts the approved repository rename when checking upgrades
from 0.3.1. The v0.3.2 tag did not produce a release. The changes from that tag
include:

- **New repository name.** The repository is now `biorouter-markitdown`. The old
  address, `BaranziniLab/Biorouter-MarkItDown` (and `MarkItDownAgent` before it),
  still redirects. The manifest and the User-Agent header the server sends name the
  new address, and the header's product name is now `biorouter-markitdown`.
- **Product name.** This README calls the extension MarkItDown for Biorouter.
  The extension id (`markitdownagent`), the BAAM entry and the bundle file names
  are unchanged.
- **The notices check can fail.** The test that `THIRD-PARTY-NOTICES.md` lists no
  refused package kept the spaces around each table cell, so no row could ever match
  PyMuPDF or a removed speech or Azure package, and it passed whatever the table held.
  It now reads the Package column by its header with every cell stripped, and a new
  test feeds it a table holding PyMuPDF and SpeechRecognition and checks that it fails.
  The 0.3.1 table itself was right: it lists none of them.
- **exiftool covers audio too.** The server's instructions and the bundled skill said
  `exiftool` was needed for image EXIF metadata only. It supplies audio metadata as
  well, as this README already said.

## What changed in 0.3.1

0.3.1 leaves the server and every runtime package as they were. It completes the
credits and the licence table, and pins the build backend.

- **Credits.** `NOTICE` and this README now credit the GitHub account
  [lesyk](https://github.com/lesyk), whose commits wrote the table extraction and the
  list and memory fixes in MarkItDown 0.1.9's PDF converter, beside Adam Fourney, the
  listed author. 0.3.0 named Adam Fourney in `NOTICE` only.
- **Every platform in the licence table.** `THIRD-PARTY-NOTICES.md` was read from the
  macOS environment alone, so it left out what only another platform or Python version
  installs: colorama and pywin32 on Windows, onnxruntime 1.32.0 off macOS, numpy 2.4.6
  on Python 3.11, soupsieve 2.10 on Python before 3.11.5 and httpx2-jsfetch on
  Emscripten. It now lists every package `uv.lock` resolves, once for each version, with
  an "Installed on" column, and a test compares it with `uv.lock`.
- **Pinned build backend.** The project is built with `hatchling==1.33.0`, and
  `[tool.uv] build-constraint-dependencies` pins the packages hatchling needs, so an
  install no longer builds with whatever hatchling PyPI serves that day.

## What changed in 0.3.0

0.3.0 narrows what is installed and removes speech transcription.

- **Explicit extras.** MarkItDown is installed with only the extras for the formats
  below, in place of `markitdown[all]`. The `audio-transcription` extra
  (SpeechRecognition, pydub) and the two Azure extras (`az-doc-intel`,
  `az-content-understanding`: the Azure SDKs, azure-identity and msal) are no longer
  installed.
- **No speech transcription.** The `MARKITDOWN_AUDIO_TRANSCRIPTION` setting is gone.
  MarkItDown's transcription sent the whole recording, with a key shared by every
  SpeechRecognition user, to Google's Web Speech API (over plain HTTP in 0.1.9), outside
  every Biorouter privacy check. The 0.2.0 switch also covered only the extension's own
  server: the `markitdown` command in the same environment transcribed audio by
  default. Without the speech packages nothing in the environment can transcribe, and
  the server still refuses transcription as a second wall. Audio gives its metadata
  only. A setting left over from 0.2.0 does nothing.
- **No PyMuPDF.** PyMuPDF (AGPL) is not a dependency on any platform; a test reads the
  resolved `uv.lock` for it and for the removed packages.
- **Licence records.** The licence is stated as Apache-2.0 AND MIT, because the tool's
  error messages are ported from Microsoft's markitdown-mcp (MIT), and `NOTICE` now
  carries Microsoft's MIT licence text.

## What changed in 0.2.0

Version 0.1.0 planned conversions and ran a `markitdown` command that the bundle never
installed, so it converted nothing. 0.2.0 depends on `markitdown[all]` 0.1.9, pinned by
`uv.lock`, and offers one tool shaped like Microsoft's own markitdown-mcp server.

## What it installs

MarkItDown 0.1.9 is installed as
`markitdown[docx,outlook,pdf,pptx,xls,xlsx,youtube-transcription]==0.1.9`, pinned by
`uv.lock`. These are the only extras:

| Extra | Formats | Packages |
| --- | --- | --- |
| `pptx` | PowerPoint `.pptx` | python-pptx |
| `docx` | Word `.docx` | mammoth, lxml |
| `xlsx` | Excel `.xlsx` | pandas, openpyxl |
| `xls` | old Excel `.xls` | pandas, xlrd |
| `pdf` | PDF | pdfminer.six, pdfplumber |
| `outlook` | Outlook `.msg` | olefile |
| `youtube-transcription` | Installed for lock compatibility. Disabled in the tool. | youtube-transcript-api |

EPUB, Jupyter notebooks, HTML, RSS, CSV, JSON, XML and WAV metadata need no extra. Not installed: `audio-transcription` (speech sent to
Google), `az-doc-intel` and `az-content-understanding` (Azure cloud converters), and
PyMuPDF (AGPL).

## Tool

`convert_to_markdown(uri)` takes a local path, or a `file:`, `data:`, `http:` or
`https:` URI, and returns Markdown. It is marked read only, so Biorouter's Smart
approval runs it without asking.

## Input boundaries

- Local paths and file URIs require a directory listed in `MARKITDOWN_ALLOWED_ROOTS`.
  With the setting unset, local file reads are disabled. The tool refuses
  filesystem roots, the home directory and its parents as approved roots, as
  well as hidden paths and named credential directories. A file must resolve
  within an approved directory and be a regular file with one hard link.
- HTTP and HTTPS use direct connections to checked public unicast addresses.
  Every redirect is checked again, up to five redirects. HTTPS verifies the
  original hostname for each hop. The fetcher uses no proxy or ambient
  credentials and requests uncompressed HTTP bodies. Socket timeouts apply to
  individual connections and reads.
- The input limit applies to bytes read or downloaded and to the encoded and
  decoded data URI. DOCX, PPTX, XLSX and EPUB containers also share the
  expanded-byte limit and permit at most 2,048 ZIP members. Standalone ZIP
  archives are refused. Output is cut at 1,000,000 characters.
- The converter receives bounded bytes and format hints. This tool does not
  enable third-party plugins, YouTube transcripts, speech transcription,
  cloud converters or ExifTool. WAV metadata comes from Python's WAV reader.

## Requirements

Python 3.11 to 3.13 (uv provides one if needed). MarkItDown's file-type detection
needs ONNX Runtime, which publishes wheels for macOS 13 or later, Linux and Windows.
Local reads require POSIX directory handles and symlink protection. Public URLs
and data URIs remain available on other platforms.

## Settings

| Variable | Required | Secret | Purpose |
| --- | --- | --- | --- |
| `MARKITDOWN_ALLOWED_ROOTS` | no | no | Absolute paths to approved local document directories, separated by `:` on macOS and Linux. Set this in the extension's environment. |
| `MARKITDOWN_MAX_INPUT_MB` | no | no | Largest document to read or download, in MB (100) |
| `MARKITDOWN_LOG_LEVEL` | no | no | Logging level |

## Development

```bash
uv sync --locked
PYTHONPATH=src python3 -m unittest discover -s tests -p test_inputs.py -v
uv run python -m unittest discover -s tests -v   # includes pinned converter integration tests
uv run python scripts/third_party_notices.py      # after any uv lock; reads PyPI for packages not installed here
uv run python scripts/build_brxt.py --previous previous/markitdownagent.brxt
```

The release workflow publishes a pushed `vX.Y.Z` tag that equals the manifest version.

## Credits

- **MarkItDown** 0.1.9 (MIT, Copyright (c) Microsoft Corporation,
  [microsoft/markitdown](https://github.com/microsoft/markitdown)) is the converter this
  extension runs, as a dependency and a launched program. Adam Fourney is its listed
  author. Its PDF converter carries work by the GitHub account
  [lesyk](https://github.com/lesyk): aligned Markdown table extraction (commit
  `251dddcf`, #1499), partially numbered lists (`7fdaefb7`, #1525), wide tables
  (`c83de14a`, #1552) and the `page.close()` memory fix (`a6c8ac46`, #1612). lesyk also
  wrote MarkItDown's OCR plugin (`c6308dc8`, #1541), which this extension does not
  install because it requires PyMuPDF (AGPL).
- **markitdown-mcp** 0.0.1a8 (MIT, Copyright (c) Microsoft Corporation; listed author
  Adam Fourney): the error messages of `convert_to_markdown` are ported from it.
- **dwml** ([xiilei/dwml](https://github.com/xiilei/dwml), Apache-2.0): MarkItDown's
  `omml.py` and `latex_dict.py` are adapted from it.
- The wrapper is in-house: Baranzini Lab, University of California, San Francisco.

## Provenance and credits

Runs MarkItDown 0.1.9 by Microsoft Corporation (MIT); extension by the Baranzini Lab.

The program below does the work; the Baranzini Lab wrote the extension around it.

### Sources

| Source | Version or commit | Licence | Credit and people | Use and what |
| --- | --- | --- | --- | --- |
| [MarkItDown](https://github.com/microsoft/markitdown) | version 0.1.9 | MIT | Microsoft Corporation | installed as a dependency and launched at run time: Python dependency, installed when the extension first starts, with only the extras docx, outlook, pdf, pptx, xls, xlsx and youtube-transcription; the extension runs its registered stream converters |
| [markitdown-mcp](https://github.com/microsoft/markitdown) | version 0.0.1a8 | MIT | Microsoft Corporation | text copied: convert_to_markdown ports its error messages |
| [fastmcp](https://github.com/PrefectHQ/fastmcp) | version 4.2.4 | Apache-2.0 | Prefect | installed as a dependency: Python dependency (fastmcp\>=4.0,\<5, locked at 4.2.4): the MCP server framework the extension runs on |
| [requests](https://github.com/psf/requests) | version 2.34.2 | Apache-2.0 | Kenneth Reitz | installed as a dependency: Python dependency (requests\>=2.32,\<3, locked at 2.34.2): installed for the pinned MarkItDown dependency. The extension fetches public URLs with Python's HTTP client |
| [Pydantic](https://github.com/pydantic/pydantic) | version 2.13.4 | MIT | Pydantic Services Inc. and individual contributors | installed as a dependency: Python dependency: the Field descriptions of convert_to_markdown's arguments; FastMCP installs it |
| [MCP Python SDK](https://github.com/modelcontextprotocol/python-sdk) | version 2.3.0 | MIT | Anthropic, PBC | installed as a dependency: Python dependency: the MCP types (mcp.types) the tool's annotations are built from; FastMCP installs it |

Changes for Biorouter: Packaging only: the lab wrote MarkItDown for Biorouter (launcher, policy and packaging) around the program.

### Earlier versions

| Idea | Credit and people | What it shaped | Citation |
| --- | --- | --- | --- |
| [Scientific Agent Skills](https://github.com/K-Dense-AI/scientific-agent-skills) | K-Dense Inc. | the choice of service for version 0.1.0 followed K-Dense's skill list one for one (its markitdown skill) | Timothy Kassis, Vinayak Agarwal, Yuhuan He, Darshil Patel and Aubrey M. Brueckner. Scientific Agent Skills: A Library of Procedural Knowledge for Research Agents. arXiv:2609.00065 (2026). doi:10.48550/arXiv.2609.00065 |

### Contributors

- Wanjun Gu, Baranzini Lab, UCSF: author

The copyright lines and licences of the components above are in `NOTICE`.

Curated and organized by Wanjun Gu, Baranzini Lab, UCSF.

## License

Apache-2.0 AND MIT. MarkItDown for Biorouter's own code is Apache-2.0 (`LICENSE`). The error
messages of `convert_to_markdown` are ported from Microsoft's markitdown-mcp 0.0.1a8
(MIT, Copyright (c) Microsoft Corporation), and `NOTICE` carries that licence text.
MarkItDown itself is MIT; `THIRD-PARTY-NOTICES.md` lists every package `uv.lock`
installs, on every platform and Python version, and its licence.
