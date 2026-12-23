# LessonCairn

**Study notes that write themselves while you watch a video.** Free, open source, and everything stays on your computer.

Play any video you want to learn from, for example on YouTube, Udemy or another learning platform. When it ends, a structured
note is waiting in Obsidian, Logseq, Joplin or a plain folder. **It works without AI, or with an AI model on your own
computer.**

![A lesson note with an overview and key concepts, each with a link to its moment in the video](docs/images/lesson-note.png)

**[Without AI or with AI?](#choose-without-ai-or-with-ai)** · **[See examples](docs/examples.md)** · **[Set it up](RUNNING.md)** · **[User guide](docs/user-guide.md)** · **[All documentation](docs/README.md)**

## What it does

| Feature | Example |
| --- | --- |
| **Connects your lessons.** A term links to the lesson that explained it, even in another course | [See it](docs/examples.md#1-lessons-that-know-about-each-other) |
| **Reads the screen.** It recognises terminals, code, slides and diagrams, and makes their text searchable | [See it](docs/examples.md#2-what-was-on-the-screen) |
| **Keeps commands and code exactly.** With the output, the file name and the time | [See it](docs/examples.md#3-commands-scripts-and-configuration) |
| **Writes a guide for every course.** Glossary, command reference, takeaways and revision questions in one place | [See it](docs/examples.md#4-a-guide-for-the-whole-course) |

You can edit everything it writes. LessonCairn never replaces your changes without asking.

## Choose: without AI or with AI

LessonCairn comes in two versions. Both take notes by themselves, and all four features above work in both.

| | **Without AI** | **With AI** |
| --- | --- | --- |
| **Best for** | Most people, and any computer | A computer with a graphics card, or patience |
| **How it writes** | Fixed rules pick and sort the instructor's own sentences | An AI model on your computer explains the lesson in new words |
| **What you also get** | | Simpler explanations, what each command does, descriptions of diagrams, and an overview of each course |
| **A short lesson takes** | Seconds | Minutes without a graphics card |
| **You also need** | Nothing | [Ollama](https://ollama.com/download), which is free, and a model of about 3 GB |
| **Mistakes** | It can miss things, but it does not make up sentences | It can be subtly wrong. What it adds is labelled |
| **Start it with** | `lessoncairn` | `lessoncairn-ai` |

**Not sure? Start without AI.** You can switch at any time, and your lessons and settings stay.

[See the same lesson written both ways](docs/examples.md#what-ai-adds) · [Compare every feature](docs/core-features.md)

## Start in four steps

The [setup guide](RUNNING.md) explains each step for Windows, Mac and Linux.

1. Install [uv](https://docs.astral.sh/uv/getting-started/installation/), and download LessonCairn:

   ```bash
   git clone https://github.com/Blackout223/Autonotes lessoncairn
   cd lessoncairn
   ```

2. Start the version you chose.

   **Without AI:**

   ```bash
   uv run --package lessoncairn-basic --extra ocr lessoncairn
   ```

   **With AI:** install [Ollama](https://ollama.com/download) first, then run:

   ```bash
   ollama pull qwen3.5:4b
   uv run --package lessoncairn-ai --extra ocr lessoncairn-ai
   ```

3. In Chrome, Edge or Brave, open `chrome://extensions`, turn on **Developer mode**, choose **Load unpacked** and pick the
   `extension` folder.
4. Reload the dashboard and press **Connect**. Then play a video, for example on YouTube or Udemy.

## Privacy

- No account, no telemetry, and no server of ours.
- Sound is turned into text on your computer and then deleted.
- An online AI service is possible, but off until you allow it.
- LessonCairn reads what your browser already shows you. It does not download videos or get around DRM or logins.

Notes are for your own study. Check a platform's terms before you share notes made from its courses.

## Status

This is version 0.1, an early version. Automated tests run on Windows, Mac and Linux, and in a real browser with made-up
course
pages. It has not been tried on every site with a real account. If something looks wrong, please [open an
issue](../../issues).

## Help and licence

Something not working? See [solving problems](docs/user-guide.md#when-something-is-wrong). Want to help? See
[contributing](CONTRIBUTING.md). Licensed under [Apache 2.0](LICENSE).
