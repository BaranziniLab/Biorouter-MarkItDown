# Third-party notices

MarkItDownAgent's bundle holds no third-party code apart from the error messages
of `convert_to_markdown`, which are ported from Microsoft's markitdown-mcp 0.0.1a8
(MIT, Copyright (c) Microsoft Corporation; `NOTICE` carries the licence text).
`uv sync` installs the packages below from PyPI, pinned by `uv.lock`, into the
extension's own environment. The table lists every package `uv.lock` resolves on
any platform and Python version, once for each version it resolves, and
"Installed on" says where that version is installed. The licence is the one each
package declares.
Microsoft MarkItDown is MIT (Copyright (c) Microsoft Corporation; `NOTICE` credits
its people). It is installed as
`markitdown[docx,outlook,pdf,pptx,xls,xlsx,youtube-transcription]==0.1.9`,
with the extension's pinned extras. The YouTube converter is disabled in the tool.
MarkItDown 0.1.9 includes
`omml.py` and `latex_dict.py`, adapted from dwml (https://github.com/xiilei/dwml,
Apache-2.0).

| Package | Version | Licence | Installed on |
| --- | --- | --- | --- |
| aiofile | 3.12.3 | Apache-2.0 | every platform |
| annotated-types | 0.7.0 | MIT License | every platform |
| anyio | 4.14.1 | MIT | every platform |
| attrs | 26.1.0 | MIT | every platform |
| Authlib | 1.9.10 | BSD License | every platform |
| beartype | 0.22.9 | MIT License | every platform |
| beautifulsoup4 | 4.15.0 | MIT License | every platform |
| cachetools | 7.1.4 | MIT | every platform |
| caio | 0.12.10 | Apache-2.0 | every platform |
| certifi | 2026.11.20 | Mozilla Public License 2.0 (MPL 2.0) | every platform |
| cffi | 2.0.0 | MIT | CPython |
| charset-normalizer | 3.5.2 | MIT | every platform |
| click | 8.4.2 | BSD-3-Clause | every platform |
| cobble | 0.1.4 | BSD License | every platform |
| colorama | 0.4.6 | BSD License | Windows |
| coloredlogs | 15.0.1 | MIT License | macOS |
| cryptography | 48.0.1 | Apache-2.0 OR BSD-3-Clause | every platform |
| cyclopts | 4.20.0 | Apache-2.0 | every platform |
| defusedxml | 0.7.1 | Python Software Foundation License | every platform |
| dnspython | 2.8.0 | ISC License (ISCL) | every platform |
| docstring_parser | 0.18.0 | MIT License | every platform |
| email-validator | 2.3.0 | The Unlicense (Unlicense) | every platform |
| et_xmlfile | 2.0.0 | MIT License | every platform |
| exceptiongroup | 1.3.1 | MIT License | every platform |
| fastmcp | 4.2.4 | Apache-2.0 | every platform |
| fastmcp-slim | 4.2.4 | Apache-2.0 | every platform |
| flatbuffers | 25.12.19 | Apache Software License | every platform |
| griffelib | 2.1.0 | ISC | every platform |
| h11 | 0.16.0 | MIT License | every platform |
| httpcore2 | 2.16.2 | BSD-3-Clause | every platform but Emscripten |
| httpx2 | 2.16.2 | BSD-3-Clause | every platform |
| httpx2-jsfetch | 1.0 | BSD-3-Clause | Python 3.12 or later, Emscripten |
| humanfriendly | 10.0 | MIT License | macOS |
| idna | 3.18 | BSD-3-Clause | every platform |
| joserfc | 1.8.0 | BSD License | every platform |
| jsonref | 1.1.0 | MIT | every platform |
| jsonschema | 4.26.0 | MIT | every platform |
| jsonschema-path | 0.5.0 | Apache Software License | every platform |
| jsonschema-specifications | 2025.9.1 | MIT | every platform |
| lxml | 6.1.3 | BSD-3-Clause | every platform |
| magika | 1.0.3 | Apache Software License | every platform |
| mammoth | 1.13.0 | BSD License | every platform |
| markdown-it-py | 4.2.0 | MIT License | every platform |
| markdownify | 1.2.4 | MIT License | every platform |
| markitdown | 0.1.9 | MIT | every platform |
| mcp | 2.3.0 | MIT License | every platform |
| mcp-types | 2.3.0 | MIT License | every platform |
| mdurl | 0.1.2 | MIT License | every platform |
| mpmath | 1.3.0 | BSD License | macOS |
| numpy | 2.4.6 | BSD-3-Clause AND 0BSD AND MIT AND Zlib AND CC0-1.0 | Python before 3.12 |
| numpy | 2.5.5 | BSD-3-Clause AND 0BSD AND MIT AND Zlib AND CC0-1.0 | Python 3.12 or later |
| olefile | 0.47 | BSD License | every platform |
| onnxruntime | 1.23.2 | MIT License | macOS |
| onnxruntime | 1.32.0 | MIT License | every platform but macOS |
| openapi-pydantic | 0.6.0 | MIT License | every platform |
| openpyxl | 3.1.5 | MIT License | every platform |
| opentelemetry-api | 1.45.2 | Apache-2.0 | every platform |
| packaging | 26.2 | Apache-2.0 OR BSD-2-Clause | every platform |
| pandas | 3.1.1 | BSD-3-Clause | every platform |
| pathable | 0.6.0 | Apache Software License | every platform |
| pdfminer.six | 20260107 | MIT | every platform |
| pdfplumber | 0.11.11 | MIT License | every platform |
| pillow | 13.0.0 | MIT-CMU | every platform |
| platformdirs | 4.10.0 | MIT | every platform |
| protobuf | 7.36.2 | 3-Clause BSD License | every platform |
| py-key-value-aio | 0.5.0 | Apache-2.0 | every platform |
| pycparser | 3.0 | BSD-3-Clause | CPython |
| pydantic | 2.13.4 | MIT | every platform |
| pydantic_core | 2.46.4 | MIT | every platform |
| pydantic-settings | 2.14.2 | MIT | every platform |
| Pygments | 2.20.0 | BSD-2-Clause | every platform |
| PyJWT | 2.13.0 | MIT | every platform |
| pypdfium2 | 5.15.2 | BSD-3-Clause, Apache-2.0, dependency licenses | every platform |
| pyperclip | 1.11.0 | BSD License | every platform |
| python-dateutil | 4.0.0 | BSD-3-Clause | every platform |
| python-dotenv | 1.2.2 | BSD-3-Clause | every platform |
| python-multipart | 0.0.32 | Apache-2.0 | every platform |
| python-pptx | 1.0.2 | MIT License | every platform |
| pywin32 | 312 | Python Software Foundation License | Windows |
| PyYAML | 6.0.3 | MIT License | every platform |
| referencing | 0.37.0 | MIT | every platform |
| requests | 2.34.2 | Apache Software License | every platform |
| rich | 15.0.0 | MIT License | every platform |
| rich-rst | 2.0.2 | MIT | every platform |
| rpds-py | 2026.6.3 | MIT | every platform |
| soupsieve | 2.10 | MIT | Python before 3.11.5 |
| soupsieve | 4.1.3 | MIT | Python 3.11.5 or later |
| sse-starlette | 3.4.5 | BSD-3-Clause | every platform |
| starlette | 1.3.1 | BSD-3-Clause | every platform |
| sympy | 1.14.0 | BSD License | macOS |
| truststore | 0.10.5 | MIT | every platform but Emscripten |
| typing_extensions | 4.15.0 | PSF-2.0 | every platform |
| typing-inspection | 0.4.2 | MIT | every platform |
| tzdata | 2026.6 | Apache-2.0 | every platform |
| uncalled-for | 0.6.2 | MIT | every platform |
| urllib3 | 2.8.0 | MIT | every platform |
| uvicorn | 0.49.0 | BSD-3-Clause | every platform |
| watchfiles | 1.2.0 | MIT License | every platform |
| websockets | 16.0 | BSD-3-Clause | every platform |
| xlrd | 2.0.2 | BSD License | every platform |
| xlsxwriter | 3.3.4 | BSD-2-Clause | every platform |
| youtube-transcript-api | 1.2.5 | MIT License | every platform |
