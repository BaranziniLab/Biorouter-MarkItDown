---
name: markitdown-document-conversion
description: "How to call MarkItDownAgent's convert_to_markdown tool."
license: Apache-2.0
user-invocable: false
---

# Calling MarkItDownAgent

This skill says how to call the MarkItDownAgent extension's one tool. It converts a
document to Markdown so you can read it; what you then do with the text is the job
of the skill for that task.

## When to use it

Use `convert_to_markdown` for PowerPoint, EPUB, Outlook `.msg`, old Excel
`.xls`, Jupyter notebooks, WAV metadata and RSS. It also reads Word, PDF, Excel,
HTML, CSV, JSON and XML.

## How to call it

- Pass `uri` as a public HTTP(S) URL, a data URI, or a path or file URI inside
  a directory approved through `MARKITDOWN_ALLOWED_ROOTS`.
- Standalone ZIP and YouTube transcript conversion are disabled. To convert a
  file from a ZIP archive, ask the user to provide the individual document.
- Input and expanded document containers are capped at `MARKITDOWN_MAX_INPUT_MB`
  (100 by default). Output is cut at 1,000,000 characters.
- Identify the file or URL when quoting its text.
