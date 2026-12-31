# Plugins

A plugin adds a notes app, a kind of document, a file format, a speech engine, a text reader, a way to write notes or an AI service.
It is a small Python package, and JotAlong itself does not change. This page is all you need to write one.

- [Make one in five minutes](#make-one-in-five-minutes)
- [Settings of your own](#settings-of-your-own)
- [What each kind has to offer](#what-each-kind-has-to-offer)
- [What you can read from a note](#what-you-can-read-from-a-note)
- [Rules](#rules)
- [A video site](#a-video-site) and [a note template](#a-note-template), which need no package

## Make one in five minutes

This one adds a list of words as a document, and plain text as a file format. The two files are also in
[examples/plugin](../../examples/plugin).

**1. Make a folder with a file `pyproject.toml`.** The two `entry-points` parts tell JotAlong what the package adds:
the name on the left, and `file:Class` on the right.

```toml
[project]
name = "jotalong-wordlist"
version = "1.0.0"
description = "A list of words as a document, and plain text as a file format, for JotAlong"
requires-python = ">=3.11"

[project.entry-points."jotalong.documents"]
wordlist = "jotalong_wordlist:WordList"

[project.entry-points."jotalong.formats"]
text = "jotalong_wordlist:PlainText"

[build-system]
requires = ["hatchling"]
build-backend = "hatchling.build"

[tool.hatch.build.targets.wheel]
include = ["jotalong_wordlist.py"]
```

Do not list `jotalong-core` as a dependency: JotAlong is there already. Other packages can be listed, and are installed with yours.

**2. Put the code next to it, as `jotalong_wordlist.py`.**

```python
"""An example plugin for JotAlong: a kind of document and a file format, each with a setting of its own."""

import re
import textwrap

from jotalong_core.documents import Chapter
from jotalong_core.plugins import Setting


class WordList:
    name = "wordlist"
    label = "Word list"
    description = "Every term of the course from A to Z, with a chapter for each letter."
    settings_fields = [Setting("lessons", "Name the lesson that explains each word", True)]

    def __init__(self, settings):
        self.lessons = settings["own"]["lessons"]

    def build(self, course):
        words = {}
        for lesson, note in course.notes:
            for concept in note.concepts:
                words.setdefault(concept.term, (concept.definition, lesson))  # the first lesson explains it best
        letters = {}
        for word in sorted(words, key=str.lower):
            meaning, lesson = words[word]
            line = f"- **{word}**: {meaning.text}"
            if self.lessons:
                line += f" ({course.link(lesson, meaning.t)})"
            letters.setdefault(word[0].upper(), []).append(line)
        return [Chapter(f"letter:{letter}", letter, "\n".join(lines)) for letter, lines in letters.items()]


class PlainText:
    name = "text"
    label = "Plain text"
    suffix = ".txt"
    settings_fields = [Setting("width", "Letters on each line", 80, help="0 does not break lines.")]

    def __init__(self, settings):
        self.width = settings["own"]["width"]

    @staticmethod
    def available():
        return True, ""

    def write(self, document, target):
        text = re.sub(r"!\[[^\]]*\]\([^)]*\)", "", document.markdown)  # no pictures
        text = re.sub(r"\[([^\]]*)\]\([^)]*\)", r"\1", text).replace("**", "")  # links without their address
        if self.width:
            text = "\n".join(textwrap.fill(line, self.width) for line in text.split("\n"))
        target.write_text(text, encoding="utf-8")
```

**3. Add it.** Stop JotAlong first. Use the start file, with these words after it:

| | |
| --- | --- |
| Windows | `& "./Start on Windows.bat" plugins add C:\path\to\folder` |
| Mac and Linux | `./start-on-linux.sh plugins add /path/to/folder` |

It answers with what it found, or with the mistake that kept it from loading:

```text
Added: jotalong-wordlist
  Word list (documents.wordlist)
  Plain text (formats.text)
```

**4. Use it.** Start JotAlong. The word list is in the Documents of every course, plain text is among the file formats, and both have
their settings under Plugins on the settings page. It works in a terminal too: `document "Cloud Security" wordlist --as text`.

After a change in your code, use `plugins add` again. `plugins remove jotalong-wordlist` takes it out, and leaves the packages it needed.

Plugins are kept in the folder `plugins` of the data folder, so they stay when JotAlong is updated. They are not part of a backup.
`plugins add` also takes a name on pypi.org, a `.whl` file, or an address such as `git+https://github.com/you/your-plugin`.

## Settings of your own

List them in `settings_fields`. The page is made from it, and a value of the wrong type is refused.

```python
from jotalong_core.plugins import Setting

settings_fields = [
    Setting("folder", "Folder", ""),  # text
    Setting("width", "Letters on each line", 80, help="0 is no limit."),  # a whole number
    Setting("pictures", "Add pictures", True),  # a tick box
    Setting("size", "Paper", "A4", choices=["A4", "Letter"]),  # a list
    Setting("key", "Key", "", secret=True),  # hidden, and never in a backup
]
```

Your class is made with `settings`. `settings["own"]` holds your values, or the defaults. The rest are the settings of JotAlong, such as
`settings["timestamps"]`; read them, but do not change them.

## What each kind has to offer

Every class has a `name` (the same as its entry point) and is made with `settings`, unless the table says something else.
`label` is what the person reads. `check()` and `available()` answer `(True, "")` or `(False, "what the person should do")`.

| Entry point group | Adds | What the class has |
| --- | --- | --- |
| `jotalong.documents` | A kind of document | `label`, `description`, `build(course)` gives a list of `Chapter` |
| `jotalong.formats` | A file format | `label`, `suffix`, static `available()`, `write(document, target)` |
| `jotalong.exporters` | A notes app | `label`, made with `(settings, home)`, `check()`, `export(bundle, force)` gives a `Result` |
| `jotalong.transcribers` | A speech engine | static `available()`, `transcribe(wav_path, language)` gives a list of `Cue` |
| `jotalong.ocr` | A text reader | static `available()`, `read(image_path)` gives a list of `OcrLine`. Made without settings when it has no `settings_fields` |
| `jotalong.engines` | A way to write notes | `label`, `uses_ai`, `generate(data, progress)` gives a `Note`, optional `course(guide)` |
| `jotalong.providers` | An AI service, With AI only | `check()`, `ask(system, prompt, schema, image, model)` gives the answer: text, or a `dict` when there is a `schema` |

### A kind of document

`build` gets a [Course](../../packages/core/src/jotalong_core/documents/base.py) and gives `Chapter(key, title, text)` in the order of the document.

- `course.notes` is a list of `(lesson, note)`. `course.guide` is the course joined: each term, command and file once.
- `course.link(lesson, t)` writes a link to a lesson, with the time when the person wants times.
- `course.read(lesson.id)` gives the transcript and the screenshots. `![](frame:12)` puts screenshot 12 in the text.
- `text` is Markdown whose own headings start at `###`.

The person can edit and renew each chapter by itself. So **a `key` must stay the same** when the document is written again, and
**the same notes must give the same text**: no date of today, and no random order. If not, every chapter looks out of date.

### A file format

`write` gets a `Finished` document and the file to write. `document.markdown` is all of it as text, and `document.chapters` the parts.
`document.pictures` has the screenshots as files by number, and `document.files` the scripts of the course by name.
Raise `ExportError("...")` from `jotalong_core.exporters.base` when it cannot be written. The person reads that text.

### A notes app that uses files

`MarkdownExporter` handles names, duplicates, screenshots and the changes of the person. You choose the place and the dialect.

```python
from pathlib import Path

from jotalong_core.exporters.markdown import MarkdownExporter


class ZettlrExporter(MarkdownExporter):
    name = "zettlr"
    label = "Zettlr"

    def root(self) -> Path:
        return Path.home() / "Zettlr"
```

For an app that has no files, write `export` yourself. [joplin.py](../../packages/core/src/jotalong_core/exporters/joplin.py) is an example.
The `Result` has a `status`: `written`, `unchanged`, or `kept` when the person changed the note there and `force` is false.

### Speech and text on the screen

`transcribe` gets a WAV file (16 bits, mono) and gives `Cue(start, end, text, "speech")` with times in seconds from the start of that file.
`read` gives `OcrLine(text, x, y, w, h, conf)`: pixels from the top left, and `conf` from 0 to 1. With `preference = 5` on the class
yours is chosen before a built-in one when the setting is Automatic.

### A way to write notes

`generate` gets everything about one lesson as `LessonData` and gives a `Note`. The easiest way is to let the rules write it, and change what you want:

```python
from jotalong_basic.engine import RulesEngine


class ShortEngine(RulesEngine):
    name = "three-points"
    label = "Three points"

    def generate(self, data, progress=None):
        note = super().generate(data, progress)
        note.takeaways = note.takeaways[:3]
        return note
```

`uses_ai` must be true when a language model is used. Such engines are never offered in Without AI.

## What you can read from a note

| Part | Holds |
| --- | --- |
| `note.concepts` | `term`, and `definition` with `text` and `t` |
| `note.topics` | `title`, `start`, `end`, `points` and `frame_ids` |
| `note.commands`, `note.snippets` | `code`, `lang`, `name`, `output`, `said`, `problem` (why it may be misread) and `t` |
| `note.takeaways`, `note.examples` | `text` and `t` |
| `note.questions`, `note.flashcards` | `question`, `answer` and `t` |
| `note.visuals` | `frame_id`, `kind` and `labels` |
| `lesson` | `id`, `title`, `course`, `number`, `teacher`, `url`, `duration` |

`t` is a time in the video, in seconds, or `None`. Many parts have an `origin`: `said`, `screen`, `user`, `ai` or `extra` (by a model, and not in the
lesson). Show the last two as such. [models.py](../../packages/core/src/jotalong_core/models.py) has every field.

## Rules

- A plugin that sends lessons to another computer must say so in its `label`, and must not do so before the person chose it.
- Never run commands that were found in a video.
- Do not write text from lessons or keys into a log.
- Do not change a `problem` or a `doubt` of a command into certainty. They say that the text may be misread.

Within version 1, the classes and fields on this page stay as they are. New ones can be added. An error in a plugin does not stop JotAlong:
Plugins on the settings page shows what went wrong.

## A video site

Unknown sites already work through text tracks and the tab's title. A file in
[platforms/](../../extension/content/platforms) improves names, time links and captions drawn on the page. No other code changes:

1. Add `extension/content/platforms/example.js`:

   ```js
   "use strict";

   {
     const { text, withParam } = JotAlong.tools;

     JotAlong.addPlatform({
       name: "example",
       hosts: ["example.com"],
       lesson: (doc) => ({ title: text(doc, "h1.lesson"), course: text(doc, ".course-name") }),
       timeLink: (url) => withParam(url, "t"),
       captions: ".player-captions span",
     });
   }
   ```

2. List it in `extension/manifest.json`, below `content/platforms.js`. A test fails when it is missing there.
3. Add a test with an address and a title to `tests/extension/platforms.test.mjs`.

For lessons in words, `room(doc, url)` returns the name of the room on this page, or an empty text. Its tasks are found without further help.

[platforms.js](../../extension/content/platforms.js) explains every field. All but `name` and `hosts` are optional, and an error in one
never stops note-taking. Return an `id` only when the address names the video: it becomes part of the lesson's key, so changing it later
makes lessons that people already have start again.

## A note template

Put a `.toml` file in the `templates` folder of the data folder shown at the end of the settings page:

```toml
description = "For certification exams"
sections = ["takeaways", "questions", "concepts", "technical"]

[headings]
takeaways = "Exam points"
```

Sections: `overview`, `marked`, `concepts`, `comparisons`, `practice`, `topics`, `technical`, `examples`, `relations`, `takeaways`, `questions`,
`flashcards`, `timestamps`, `screenshots`, `transcript`.

With `by_topic = true` above `sections`, each topic becomes a section of its own, with its definitions, commands and files in it, as in
the `study` template. `concepts` and `technical` then hold only what belongs to no topic.
