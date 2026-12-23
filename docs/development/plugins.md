# Plugins

Everything except a video site is a normal Python package that declares an *entry point*. Install it next to LessonCairn and it
appears in the settings. No change to LessonCairn is needed.

| Group | Adds | Interface |
| --- | --- | --- |
| `lessoncairn.exporters` | A notes app or format | `name`, `label`, `__init__(settings, home)`, `check()`, `export(bundle, force)` |
| `lessoncairn.transcribers` | A speech engine | `name`, `__init__(settings)`, static `available()`, `transcribe(wav_path, language)` |
| `lessoncairn.ocr` | A text reader | `name`, static `available()`, `read(image_path)` |
| `lessoncairn.engines` | A way to write notes | `name`, `label`, `uses_ai`, `__init__(settings)`, `generate(data, progress)`, optional `course(guide)` |
| `lessoncairn.providers` | An AI service (AI edition) | `name`, `__init__(settings)`, `check()`, `ask(system, prompt, schema, image, model)` |

`check()` and `available()` return `(True, "")` or `(False, "what the person should do")`.

## Example: a notes app that uses files

`FileExporter` already handles names, duplicates, screenshots and the person's edits. You choose the place and the dialect.

```python
# zettlr_lessoncairn.py
from pathlib import Path
from lessoncairn_core.exporters.markdown import MarkdownExporter


class ZettlrExporter(MarkdownExporter):
    name = "zettlr"
    label = "Zettlr"

    def root(self) -> Path:
        return Path.home() / "Zettlr"
```

```toml
# pyproject.toml
[project]
name = "lessoncairn-zettlr"
version = "0.1.0"
dependencies = ["lessoncairn-core"]

[project.entry-points."lessoncairn.exporters"]
zettlr = "zettlr_lessoncairn:ZettlrExporter"
```

Plugins cannot add their own settings yet. Until then, use environment variables.

A plugin that sends lessons to another computer must say so in its `label`.

## A video site

Unknown sites already work through text tracks and the tab's title. An entry in
[platforms.js](../../extension/content/platforms.js) improves names, time links and captions drawn on the page:

```js
{
  name: "example",
  hosts: ["example.com"],
  lesson: (doc) => ({ title: text(doc, "h1.lesson"), course: text(doc, ".course-name") }),
  timeLink: (url) => withParam(url, "t"),
  captions: ".player-captions span",
}
```

Every field is optional, and an error in one never stops note-taking.

## A note template

Put a `.toml` file in the `templates` folder of the data folder shown at the end of the settings page:

```toml
description = "For certification exams"
sections = ["takeaways", "questions", "concepts", "technical"]

[headings]
takeaways = "Exam points"
```

Sections: `overview`, `marked`, `concepts`, `topics`, `technical`, `examples`, `relations`, `takeaways`, `questions`,
`flashcards`, `timestamps`, `screenshots`, `transcript`.
