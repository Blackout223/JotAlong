# Testing

| Group | Covers | Needs |
| --- | --- | --- |
| `test_timeline` | Rolling captions, replays, gaps, sentences, subtitle files | |
| `test_rules_engine` | Notes of the model-free edition, commands, code | |
| `test_ai_engine` | Invented statements, broken answers, missing model, permission for external services | A fake model |
| `test_course` | Links between lessons, course guides, library, kinds of screenshots, upgrading an old database | |
| `test_ai_course` | What a model adds to guides and diagrams, and that inventions are dropped | A fake model |
| `test_ollama` | A note from a real local model | Ollama |
| `test_media` | Duplicate and black pictures, reading slides, terminals and YAML | OCR for part of it |
| `test_server` | API, token, pausing, deleting, crash recovery | |
| `test_exporters` | Folder structure, duplicates, edits, every destination | A stand-in for Joplin |
| `test_editions` | The model-free edition cannot reach a model or the network | |
| `tests/extension` | Cutting sound, naming lessons | Node |
| `test_browser` | The whole path, see below | Chromium, ffmpeg, espeak-ng |

## The browser tests

They load the real extension into Chromium, play a real video, and look at the note that comes out. The lesson is our own: a script
spoken by a speech synthesiser over slides, an editor and a terminal. They cover:

- a lesson from start to end, including the exported file and the dashboard
- pausing, jumping and watching only a part
- a player embedded from another site
- the next lesson on a page that does not reload
- captions drawn by the player instead of text tracks
- a server that is away for a while
- links back to a moment
- recording the sound of a tab

## What is not covered

- **Real course sites.** They need accounts, change without notice, and may not be automated. Try them by hand before a release.
- **Real Joplin, Logseq and Obsidian.** Files and API calls are checked against their documentation.
- **Whisper with its real model.** The tests use a stand-in. Import a video without captions to try the real one.
- **Brave, and screen reading or speech in every font and voice.**
- **The click that allows recording.** Browsers do not let a test make it, so a switch replaces it.
- **Whether a note is good.** Tests catch lost terms and invented facts. Reading notes is still needed.
