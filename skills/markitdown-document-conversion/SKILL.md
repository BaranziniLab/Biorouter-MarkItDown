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

Use `convert_to_markdown` for formats Biorouter's built-in tools do not read:
PowerPoint (`.pptx`), EPUB, Outlook `.msg`, old Excel `.xls`, Jupyter notebooks,
ZIP archives (each file inside is converted), images and audio (their metadata),
YouTube pages (the transcript), RSS feeds and Wikipedia pages. For PDF, Word, Excel
and HTML the built-in Web & Documents tools usually serve as well.

## How to call it

- Pass `uri`: a local path (`~/Downloads/talk.pptx`), or a `file:`, `data:`,
  `http:` or `https:` URI. It is marked read only, so Biorouter runs it without
  asking.
- It refuses addresses on this machine (`localhost`, `127.0.0.1`) and link-local
  addresses. Do not try to reach local services through it.
- Audio gives metadata only unless the person has set
  `MARKITDOWN_AUDIO_TRANSCRIPTION=google`, which sends the audio to Google's Web
  Speech API. Never suggest turning it on for audio that may hold patient or
  other private information.
- Image EXIF metadata needs `exiftool` installed; without it an image gives little.
- Output is cut at 1,000,000 characters, and input over `MARKITDOWN_MAX_INPUT_MB`
  (100 by default) is refused. For a large archive, convert the files you need
  one at a time.
- Say which file or URL the text came from when you quote it.
