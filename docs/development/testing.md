# Testing

| Group | Covers | Needs |
| --- | --- | --- |
| `test_timeline` | Rolling captions, replays, gaps, sentences, subtitle files | |
| `test_rules_engine` | Notes of the model-free edition, commands, code | |
| `test_real_speech` | Captions without punctuation, vague remarks, what was said about a command | |
| `test_start_files` | The files to double-click. CI also runs each on its own system without uv | Linux or Mac |
| `test_files` | Files joined from screenshots, changes, doubtful places, that nothing is invented | |
| `test_safety` | Harmful commands, and text that could run in a notes app | |
| `test_ai_engine` | Invented statements, broken answers, missing model, permission for external services | A fake model |
| `test_course` | Links between lessons, course guides, library, kinds of screenshots, upgrading an old database | |
| `test_study` | Daily review and exams | |
| `test_study_more` | Comparison tables, questions to the notes, practice tasks, live notes | A fake model |
| `test_knowledge` | Glossary, concept map, learning paths, explanations that differ | |
| `test_lab` | Labs, clean-up, the practice container, scenarios, progress | |
| `test_consent` | That nothing of a course leaves before a yes, and what a no means | A fake model |
| `test_meaning` | Search by meaning, and that it stays on this computer | A fake model |
| `test_corrections` | Misheard words, weak spots, mock exams, the size of screenshots | |
| `test_recovery` | Live, Review and Complete, a killed app, backups, what arrives twice | |
| `test_documents` | Every kind of document, renewing one chapter while edits stay, versions, and that lesson text cannot run in a page | A browser for the PDF |
| `test_plugins` | The code in the plugin guide, taken from the page. The example is really installed, used and removed | uv |
| `test_ecosystem` | The API and its example, models, data check, shortcuts on the system it runs on, commands, starting and stopping | A stand-in for Ollama |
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
- a player embedded from another site, inside a web component, or built again in the middle of a lesson
- several videos on one page, and lessons open in two tabs
- the next lesson on a page that does not reload
- captions drawn by the player instead of text tracks
- an app that is not running for a while, also when the page or the whole browser closes meanwhile
- links back to a moment
- the learning page with an imported file, a file that is chosen there, and a page that answers like YouTube's player
- the glossary, the concept map, a question over two courses, and the question before a course is sent
- a lab with its ticks and its folder, scenarios, and the progress page
- a document with an edited chapter, a renewed one, an earlier version and a download
- the settings of a plugin, and the data check
- recording the sound of a tab

## Real speech

Made-up lessons are tidier than people. So the notes without AI were also tried on transcripts of recorded technical tutorials, from the
public dataset `jamescalam/youtube-transcriptions`. None of that text is in this project.

Many automatic captions have no punctuation, so JotAlong has to find where each sentence ends. To measure that, the punctuation was
removed from 60 videos that were not used to choose the rules, and compared with the original:

| | Ends that were right | Ends that were found | Both (F1) |
| --- | --- | --- | --- |
| Before | 41% | 23% | 0.29 |
| Now | 58% | 50% | 0.53 |

About half the ends are still missed. Most of those leave two sentences joined, which reads worse but loses nothing. The words were not
changed. A line that still looks badly cut, or holds two sentences run together, is left out of the notes. The transcript keeps it.
Real automatic captions also mishear words, which this does not measure.

## Search by meaning with real models

Tried by hand on the eight example lessons with 9 questions in other words than the lessons use, and 6 about something else. With
`embeddinggemma`, the best part scored 0.31 to 0.56 for the first group and 0.10 to 0.25 for the second. With `nomic-embed-text` it was 0.59 to 0.73
and 0.50 to 0.54, so it separates them less well. That is why `embeddinggemma` is the one we recommend. These are few questions on tidy lessons.

The rules for explanations that differ found no false difference in 60 real transcripts, which had two terms with more than one explanation. So
that says little about how often they are wrong.

## Labs in real containers

Tried by hand with Docker 29 on Linux: an image with every package that a practice container can have was built, so all their names exist in
Ubuntu 24.04. A lab with OpenSSL, `jq`, Python, a script and a new user was opened with the command from its README, every command worked, and
`docker compose down --rmi local` removed it. The clean-up commands are checked as text, not against real clusters or cloud accounts.

## Scenarios by a real model

`qwen3.5:4b` first wrote questions that did not fit their own answers in one of two lessons. Now it has to name the fact first, the lesson has to
support the fact and the answer, and the model has to pass its own test without knowing the answers. After that, all 8 questions on the same two
lessons had the right answer, though two of the answers were worded oddly. Each lesson took two to three minutes without a graphics card.

## Models and starting, by hand

A real Ollama downloaded a model of 105 MB from Hugging Face through the code behind the **Download** button, with its progress, and removed it again. Ollama's own library, where the suggested models are, could not be
reached from the test computer. A name that does not exist and a network that refuses give Ollama's own reason.

On Linux, the shortcut and the start with the computer were written, JotAlong was started twice and stopped with the button. On Windows and Mac, the tests write, read
and remove them, but nobody has logged in again or clicked the shortcut there yet.

## What is not covered

- **Clicking a shortcut, and logging in again, on Windows and Mac.**
- **Real course sites.** They need accounts, change without notice, and may not be automated. Try them by hand before a release.
- **Real Joplin, Logseq and Obsidian.** Files and API calls are checked against their documentation.
- **Whisper with its real model.** The tests use a stand-in. Import a video without captions to try the real one.
- **YouTube's own player on the learning page.** By hand, the real player loaded, took the start time and reported it back. It never
  played, because the test computer cannot reach YouTube's video servers, so a jump during playback was only tried with the stand-in.
- **Brave, and screen reading or speech in every font and voice.**
- **The click that allows recording.** Browsers do not let a test make it, so a switch replaces it.
- **Whether a note is good.** Tests catch lost terms and invented facts. Reading notes is still needed.
