# Plugins

Everything except a video site is a normal Python package that declares an *entry point*. Install it next to JotAlong and it
appears in the settings. No change to JotAlong is needed.

| Group | Adds | Interface |
| --- | --- | --- |
| `jotalong.exporters` | A notes app or format | `name`, `label`, `__init__(settings, home)`, `check()`, `export(bundle, force)` |
| `jotalong.transcribers` | A speech engine | `name`, `__init__(settings)`, static `available()`, `transcribe(wav_path, language)` |
| `jotalong.ocr` | A text reader | `name`, static `available()`, `read(image_path)` |
| `jotalong.engines` | A way to write notes | `name`, `label`, `uses_ai`, `__init__(settings)`, `generate(data, progress)`, optional `course(guide)` |
| `jotalong.providers` | An AI service (AI edition) | `name`, `__init__(settings)`, `check()`, `ask(system, prompt, schema, image, model)` |

`check()` and `available()` return `(True, "")` or `(False, "what the person should do")`.

## Example: a notes app that uses files

`FileExporter` already handles names, duplicates, screenshots and the person's edits. You choose the place and the dialect.

```python
# zettlr_jotalong.py
from pathlib import Path
from jotalong_core.exporters.markdown import MarkdownExporter


class ZettlrExporter(MarkdownExporter):
    name = "zettlr"
    label = "Zettlr"

    def root(self) -> Path:
        return Path.home() / "Zettlr"
```

```toml
# pyproject.toml
[project]
name = "jotalong-zettlr"
version = "0.1.0"
dependencies = ["jotalong-core"]

[project.entry-points."jotalong.exporters"]
zettlr = "zettlr_jotalong:ZettlrExporter"
```

Plugins cannot add their own settings yet. Until then, use environment variables.

A plugin that sends lessons to another computer must say so in its `label`.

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
