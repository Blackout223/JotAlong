# Architecture

## Overview

A browser extension watches. A small program on the same computer does everything else.

```mermaid
flowchart LR
  subgraph Browser
    P[Video player] --> C[Content script<br/>captions, screenshots, position]
    T[Tab sound] --> O[Offscreen page<br/>cuts sound at pauses]
    C --> B[Service worker<br/>holds the access token]
  end
  subgraph Computer["JotAlong on 127.0.0.1"]
    B --> S[Capture API]
    O --> S
    S --> D[(SQLite<br/>and screenshots)]
    D --> W[Worker]
    W --> STT[Speech to text] --> D
    W --> OCR[OCR] --> D
    W --> E{Note engine}
    E --> R[Rules<br/>edition A]
    E --> A[Local model<br/>edition B]
    R --> M[Markdown]
    A --> M
    M --> X[Obsidian, Logseq,<br/>Joplin, files]
    D --> UI[Dashboard]
  end
```

### Nothing gets lost

| Between | What is kept, and where |
| --- | --- |
| The page and the service worker | At most 4 seconds of captions. The rest is handed over at once, also when the page closes |
| The service worker and the app | Everything the app could not take waits in IndexedDB, see `outbox.js`, and is sent again in order |
| The app and the notes | Sound, screenshots and queued notes are rows in the database, so a restart goes on with them |

Anything may arrive twice after an interruption. Captions, watched parts and sound that are already known are ignored.

### Why this shape

| Option | Verdict |
| --- | --- |
| Extension only | Simplest to install, but it cannot run Whisper, OCR or a model well, or write into an Obsidian vault |
| Desktop app only | Hears everything, but knows neither title, position, captions nor whether you skipped |
| **Extension and local program** | Each does what only it can do. The price is two things to install |

### Why these tools

| Choice | Instead of | Reason |
| --- | --- | --- |
| Python | Rust, Node | Whisper, Vosk and OCR are all at home there |
| FastAPI | Only the standard library | Checks every incoming message against a schema |
| SQLite | A server, IndexedDB | One file, full-text search included, survives crashes |
| Plain JavaScript | React, a bundler | The extension can be loaded and read as it is. The interface is four screens |
| Dashboard in the browser | Tauri, Electron | No second runtime, no signing. A Tauri wrapper can come later without changing anything else |

## The two editions

```mermaid
flowchart BT
  core["jotalong-core<br/>capture, storage, export, dashboard"]
  basic["jotalong-basic<br/><b>Version A</b>: rules"] --> core
  ai["jotalong-ai<br/><b>Version B</b>: models"] --> core
  ai -. "fallback, commands and code" .-> basic
```

Version A cannot contain AI by accident: the code is not installed. [test_editions.py](../../tests/test_editions.py) reads every import
to keep it that way. Version B builds on A for two reasons. When the model is unavailable you still get a note, and commands
are always taken from A's rules, never from the model.

### How version A writes a note

1. Merge caption sources, undo rolling captions, drop replays, keep what was watched, form sentences.
2. Split into topics where the vocabulary shifts, the speaker moves on ("next, let's…") or a new slide appears.
3. Read the points of each slide, with their depth. They lead the topic, because the instructor already wrote them as notes.
   Terms that a slide explains and the instructor says become key concepts.
4. Find definitions, examples and advice by sentence pattern, and commands and code by their form on screen.
5. Rank the other sentences by how central they are (TextRank) and keep a few per topic, each used once. What a slide already
   says is left out, and so is talk about the demo. When slides were shown, a sentence is kept only if it teaches something:
   it explains, advises or names a term. It goes below the slide point it is about.
6. Shorten what was kept: take out asides, "we can", "as we saw" and talk about the demo, and split a long sentence into a point
   and the point below it. A few fixed swaps keep the meaning ("in order to" becomes "to", "access to my email" becomes "access to your email"). When no rule fits, the sentence stays.

Apart from those swaps, every word is on a slide or was said, in that order. A test checks that.

**What it cannot do:** explain, rephrase, join an idea spread over several sentences, see the arrows of a diagram, or notice that the
instructor corrected themselves. It works best on structured teaching in English with punctuated captions. The sentence patterns
are English, so other languages get topics, commands and key terms, but few definitions or takeaways.

### How version B writes a note

1. Topics from the same splitter, joined or cut to at most 900 words, which small models handle well.
2. One request per part. The answer must follow a JSON schema and name the lines behind each statement.
   The model gets the points of the slides as an outline, and is asked for short study notes instead of a report or transcript.
3. Check every statement: do its words, numbers and names occur in the lesson? If not, it is dropped, or
   stored as `extra`. The notes print no label for that. When the model skipped the points of a slide,
   it is asked once more to explain them. What it still can't explain is left out, and never copied from the screen. Takeaways that
   quote the transcript or only make sense in the video are left out too.
4. One request to tie the parts together: overview, takeaways, questions, relations.
5. Optionally, a vision model describes up to four pictures, diagrams first.

If a part fails twice, the rules fill that part. The check compares words, so it catches invented versions and facts, but **not**
a sentence that uses the right words to say something wrong. That is why AI notes say what they are.

### How a file is put together

[files.py](../../packages/basic/src/jotalong_basic/files.py) treats each screenshot as a view of a file: rows with their text, their column
and, when the editor shows them, their numbers.

1. **Same file?** The language and name must not differ, and most lines must be shared, or the end of one must be the start of the other.
2. **Lay the view over the file.** Shared lines anchor it. Rows above and below make the file longer. Between two anchors, a row at the same
   height is another reading of a line. When the height differs, lines were added or removed.
3. **Reading or change?** Text that differs only in letters that look alike is another reading, and the readings vote. Anything else is a
   change, and the file before it is kept. Changes within 45 seconds count as one, because people type slowly.
4. **Say what is uncertain.** Lines with a second reading, a weak one or none are named.

The files stay part of the structured note instead of a table of their own. That keeps the database as it is, and **Write again** builds them
anew from the stored screenshots. `made_with` in a note records which version of the rules did so.

A test hides random lines, changes letters and scrolls unevenly, and checks that every line in the result is a line of the real file.

### Short and full

The full note is stored as data. `condense.py` makes the short form from it when the note is printed: a term gets its meaning at the
slide point that names it, points over 20 words and lines that repeat a fact are left out, and each topic keeps one automatic
screenshot, plus its diagrams. Because nothing is thrown away, `POST /api/lessons/{id}/look` can switch a note without its engine.

### From lessons to a course

```mermaid
flowchart LR
  notes["Structured notes<br/>of all lessons"] --> build["build_guide<br/>rules, in the core"]
  others["Terms of<br/>other courses"] --> build
  build --> guide["Guide"]
  guide -. "AI edition, when asked" .-> model["Overview, themes,<br/>questions, relations"]
  model -. checked .-> guide
  guide --> markdown["Course guide.md"]
  notes --> library["Library and search"]
```

### From lessons to the glossary, the map and an answer

[knowledge.py](../../packages/core/src/jotalong_core/knowledge.py) builds the glossary and the concept map anew for each request, from the
structured notes. 68 terms of 60 long lessons take 0.03 seconds, so nothing has to be stored or kept up to date. A term rests on the terms that
its first explanation names. An edge that would make a circle, or lead to something that the course explains later, only counts as related.

[ask.py](../../packages/core/src/jotalong_core/ask.py) scores every point and sentence by the words it shares with a question. A part of another
lesson joins the answer when it fits at least 0.8 as well as the best one.

[meaning.py](../../packages/core/src/jotalong_core/meaning.py) stores one vector for each of these texts. Only the engine makes vectors, so
nothing of it runs without AI, and it refuses a service outside this computer. Models score very differently. So six everyday questions with
their answers show what related and unrelated look like for a model, and a part counts from a third of the way between them.

### From a lesson to a lab

[effects.py](../../packages/core/src/jotalong_core/effects.py) knows, for well-known programs, which commands only look and which command takes
another one back. It answers in three ways: a clean-up, nothing to clean up, or "no rule knows". The last is shown to the person, because a
silent gap would leave a cloud bill running. A line that it cannot take apart safely, for example with `$(...)`, counts as unknown.

[lab.py](../../packages/core/src/jotalong_core/lab.py) builds the lab anew from the structured note each time, so old notes have one too, and no
second copy can go out of date. Only ticks are stored, under a hash of the command, so they survive a note that is written again.
[scenarios.py](../../packages/core/src/jotalong_core/scenarios.py) does the same for questions. Those that a model wrote are kept in the note's
data and not in its text, so they also work for a note that somebody edited.

There is no button that runs a command, by choice. The text was read from a video, and can be misread or harmful.

### From a course to a document

```mermaid
flowchart LR
  notes["Structured notes"] --> kind["A kind of document<br/>kinds.py, or a plugin"]
  kind --> made["Chapters as JotAlong<br/>wrote them"]
  made --> shelf["shelf.py stores each chapter twice:<br/>as written, and as it is now"]
  person["Your edits"] --> shelf
  shelf --> format["A file format<br/>formats.py, or a plugin"]
  format --> file["HTML, PDF, Markdown, ZIP"]
```

Each chapter is stored as `made` and as `text`. When the two differ, the person changed it. When the same kind, run again on the notes of now, gives
something other than `made`, the chapter is behind. Nothing else has to be recorded, so nothing can disagree. That is also why a kind of document
must give the same text for the same notes. The document model is a list of chapters in Markdown, not a tree, because a chapter is what a person edits and renews.

**A PDF is printed by a browser that is already there,** with its own empty profile, no extensions and no network. A PDF library would add tens of
megabytes to every installation, and draw tables and code less well. The price: without Edge, Chrome, Brave or Chromium there is no PDF, and the HTML can be printed.

**Lesson and screenshot numbers are never used twice.** SQLite gives the number of a deleted row to the next one. An edited chapter could then
point to another lesson, so the table `numbers` remembers the highest one.

### Plugins, models and starting

[plugins.py](../../packages/core/src/jotalong_core/plugins.py) finds parts through Python entry points, the built-in ones too. Plugins that a person
adds go into the data folder, not into the environment, because `uv` removes what the project does not list when it starts JotAlong. The folder is last in
Python's search path, so a plugin cannot replace a part of JotAlong by its name. A plugin still runs with all rights of the person. A
sandbox in Python would only look like protection, so the settings page and the command say it plainly.

[models_here.py](../../packages/core/src/jotalong_core/models_here.py) asks Ollama to download and remove models. JotAlong downloads none itself.

[startup.py](../../packages/core/src/jotalong_core/startup.py) writes a shortcut and the start with the computer, for this user only: a `.lnk` file
and a `Run` value on Windows, an app folder and a launch agent on a Mac, `.desktop` files on Linux. There is no packed `.exe` or `.dmg`. Without a
paid signature the systems warn about those more strongly than about a readable start file, and they could not take plugins. `/api/stop` ends the
program, because without a window there is nothing to close.

### The dashboard

`web/app.js` chooses the page, `web/pages/` has one file for each, and `web/ui.js` has what they share. They are plain modules that the browser
loads as they are. No page plays a video: the notes are there to replace it.

[course.py](../../packages/core/src/jotalong_core/course.py) compares names and copies entries, so it is part of the core and works
with every engine. An engine with a `course` method may add to the guide afterwards. Its part is stored separately. That way a new
lesson updates the guide without another run of the model. [The four core features](../core-features.md) lists what each edition does.

## Database

```mermaid
erDiagram
  courses ||--o{ lessons : has
  lessons ||--o{ cues : "transcript, per source"
  lessons ||--o{ watched : "parts played"
  lessons ||--o{ frames : "screenshots and their text"
  lessons ||--o{ marks : "your notes and marks"
  lessons ||--o{ audio : "sound waiting for text"
  lessons ||--o| notes : "structured and as Markdown"
  lessons ||--o| course_memory : "summary and terms for later lessons"
  lessons ||--o{ exports : "where it went, and its hash"
  lessons ||--o{ practised : "ticked steps and answered scenarios"
  lessons ||--o{ vectors : "for the search by meaning"
  courses ||--o{ consents : "may it go to an AI service, for each service"
  courses ||--o| guides : "course guide, and the part written by AI"
  courses ||--o{ guide_exports : "where it went, and its hash"
  courses ||--o{ documents : "one of each kind"
  documents ||--o{ chapters : "as written, and as it is now"
  chapters ||--o{ chapter_versions : "the last 20 texts"
  documents ||--o{ document_exports : "where it went, and its hash"
```

The schema is in [storage.py](../../packages/core/src/jotalong_core/storage.py). `search` is a full-text index over notes, transcripts, code and text on screen.
`timings` keeps how long the last 500 pieces of work took, for the
data check, and `numbers` the highest numbers given out. Lessons move through these states:

```mermaid
stateDiagram-v2
  [*] --> watching
  watching --> queued: ended, idle, or asked
  watching --> captured: automatic writing is off
  captured --> queued: asked
  queued --> processing
  processing --> done
  processing --> failed: too little text
  processing --> queued: restart after a crash
  done --> watching: played again
```

## Exporting without losing edits

Each exported file has an id in its properties and a line that ends the generated part. JotAlong remembers a hash of that part.

Notes in Obsidian have neither, because people do not want to see them. The hash alone tells where the generated part ends: it is the
start of the file that has this hash. A note that was moved is found by the same comparison, and stays where the person put it. If it
was also edited, it is not found, and a new file is written. The same happens when JotAlong's own data was deleted.

- Text below the line, extra properties and your own tags are always kept.
- If the hash no longer matches, you edited the note. It is left alone, and the dashboard offers to replace it, with a backup.
- A file you moved is found again by its id. A file that is not ours is never touched.

## Security

Any website can send requests to `127.0.0.1`, so being local is not protection by itself.

| Threat | Defence |
| --- | --- |
| A website calls the API | Every call needs a random token. No cross-origin permission is ever given |
| DNS rebinding | Requests with another `Host` are refused |
| A hacked page misuses the extension | Page scripts never see the token and can send only a short list of messages |
| A video call is recorded without anybody asking | Live streams and the pages of meetings are skipped until the person asks. Any site can be left out for good |
| A page is read without anybody asking, or an answer that somebody typed is kept | Reading starts with a click, and only on sites with rooms does it go on to other pages. Boxes to type in are skipped with their question |
| Captured text starts an Obsidian plugin | Inline code that Dataview would run loses its backticks. `<%`, which Templater runs, gets an invisible sign inside, and the note says so |
| Captured text contains HTML or links | Escaped in Markdown. The dashboard builds elements, never HTML, under a strict content policy |
| A title such as `../../x` | Names are cleaned, and a value can never add a folder |
| The model address is changed to another machine | Refused unless external AI is allowed. Redirects are not followed |
| A course goes to an AI service by accident | Asked once for each course and service, see [consent.py](../../packages/core/src/jotalong_core/consent.py). Until then the rules write the note. No answer counts as no |
| A website reads a file through JotAlong | Only screenshots are served, by number and with the token. The capture API takes no file addresses |
| A page of JotAlong loads something from another site | The content policy allows no frames, scripts or media from anywhere else |
| A website shows JotAlong inside itself | Refused. Only the live notes can be framed, and only by a browser extension |
| Commands of a video run by themselves | Nothing runs them. The lab folder has no script of JotAlong, and its container files hold only fixed text and package names from a list |
| A document as a web page contains text of a video | Everything is escaped, links other than web addresses are dropped, and the page itself forbids scripts and connections |
| A name of a model or a plugin holds an option for another program | Model names must match a pattern and go to Ollama as data. Only the command line adds plugins, never the API |
| Another program stops JotAlong or reads its keys | Every call needs the token. Secrets of plugins are hidden, and left out of backups |
| A file name from a video, such as `../.bashrc` | Cleaned, so every file stays inside the lab folder or the ZIP file. An existing folder is never written to |
| Lesson text gives the model orders | Prompts mark it as material, output must fit a schema, and the model has no tools |

## Folders

```
extension/            the browser extension, loaded as it is
  content/platforms.js  how lessons are named, for every site
  content/platforms/    one file for each site that needs more
  content/main.js       finds the player, and starts, switches and ends lessons
  content/session.js    one lesson being watched
  content/page.js       finds the tasks or the article of a page, and the text, code and pictures in them
  content/reading.js    one page being read, after the person asked for it
  panel.html            the live notes in the side panel of the browser
  outbox.js             keeps on disk what the app could not take
  background.js         talks to the app, and decides which tab takes a lesson that is open twice
packages/core/        shared: capture API, storage, OCR and speech plugins, exporters, dashboard
packages/basic/       Version A
packages/ai/          Version B
tests/                unit, API and browser tests
docs/
```
