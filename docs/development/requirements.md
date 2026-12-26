# Requirements

Status: ✅ works and is tested, 🟡 works with the limit described, ⬜ not built yet.

## Functional

| | Requirement | Status |
| --- | --- | --- |
| F1 | Notice when a lesson starts, pauses, resumes, jumps or ends | ✅ |
| F2 | Work in players embedded from another site | ✅ |
| F3 | Read captions from text tracks and from the page | ✅ |
| F4 | Turn sound into text when there are no captions | 🟡 one click per tab |
| F5 | Take a screenshot when the picture changes, without duplicates | ✅ |
| F6 | Read commands, code and configuration from the picture | 🟡 needs the `ocr` extra |
| F7 | Cover only the parts that were watched | ✅ |
| F8 | Write structured notes without AI | ✅ |
| F9 | Write notes with a local model, and label what the lesson did not say | ✅ |
| F10 | Revision questions, flashcards, Anki export | ✅ |
| F11 | Link terms between the lessons of a course, and between courses | ✅ by name |
| F12 | Tell terminals, code, slides and diagrams apart. Describe and redraw diagrams with a local vision model | 🟡 the model is slow without a graphics card, and needs checking |
| F13 | Export to Markdown, Obsidian, Logseq and Joplin without duplicates | 🟡 Joplin is tested against a stand-in for its API |
| F14 | Never overwrite what the person edited | ✅ |
| F15 | Mark moments, add notes and take screenshots while watching | ✅ |
| F16 | Search all notes, transcripts, code and text on screen, and browse them in a library | ✅ |
| F17 | Import video, audio and subtitle files | ✅ |
| F20 | Write a guide for a whole course, and keep it up to date | ✅ |
| F21 | Keep command output, file names and scripts, and point out code that does not parse | ✅ |
| F22 | Answer questions from several lessons, compare instructors, and show what to learn first | ✅ |
| F23 | Show video, notes, transcript, screenshots and code of a lesson on one page | 🟡 on YouTube and with files; other sites do not allow it |
| F18 | Export to Notion | ⬜ needs an account and a cloud service, so it is left to a plugin |
| F19 | One-click installer for people who do not use a terminal | ⬜ see the [roadmap](../roadmap.md) |

## Non-functional

| | Requirement | How it is met |
| --- | --- | --- |
| N1 | No account, subscription, telemetry or required cloud service | There is no code for any of them |
| N2 | Nothing leaves the computer without permission | One module opens connections, and a test enforces that. An outside AI service needs a yes for each course |
| N3 | The editions stay separate | Separate packages, and a test reads their imports |
| N4 | A crash loses nothing | Waiting work is stored in the database, and the extension resends until confirmed |
| N5 | Watching is not disturbed | The page does one small comparison per second, and only while a lesson plays |
| N6 | Windows, macOS and Linux | Python and Chromium only. Tests run on all three, browser tests on Linux |
| N7 | A new site, engine or export needs no change to the core | Entry points, see [plugins](plugins.md) |
