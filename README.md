# JotAlong

**Study notes that write themselves while you watch a video or read a lesson.** Free, open source, and everything stays on your computer.

Play any video you want to learn from, for example on YouTube, Udemy or another learning platform. When it ends, a structured
note is waiting in Obsidian, Logseq, Joplin or a plain folder. It also takes notes of lessons in words, such as the tasks of a TryHackMe
room. **It works without AI, or with an AI model on your own
computer.**

![A lesson note with an overview and key concepts, each with a link to its moment in the video](docs/images/lesson-note.png)

**[Without AI or with AI?](#choose-without-ai-or-with-ai)** · **[See examples](docs/examples.md)** · **[Set it up](RUNNING.md)** · **[User guide](docs/user-guide.md)** · **[All documentation](docs/README.md)**

## What it does

| Feature | Example |
| --- | --- |
| **Connects your lessons.** A term links to the lesson that explained it, even in another course | [See it](docs/examples.md#1-lessons-that-know-about-each-other) |
| **Takes notes of what you read, too.** A room with all its tasks, or an article, becomes one note when you ask for it | [How it works](docs/user-guide.md#take-notes-of-what-you-read) |
| **Reads the screen.** It recognises terminals, code, slides and diagrams, and makes their text searchable | [See it](docs/examples.md#2-what-was-on-the-screen) |
| **Keeps commands and code exactly.** With the output, the file name and the time | [See it](docs/examples.md#3-commands-scripts-and-configuration) |
| **Sums up a whole course, if you want it.** One extra note with a glossary, command reference, takeaways and questions | [See it](docs/examples.md#4-a-guide-for-the-whole-course) |
| **Writes your documents.** A handbook, cheat sheet, lab manual and four more, as a web page, PDF, Markdown or ZIP | [See it](docs/examples.md#9-documents-for-a-course) |
| **Helps you remember.** Short notes, and questions that come back every few days | [How it works](docs/user-guide.md#daily-review) |
| **Answers your questions.** From several lessons at once, each part with its lesson and time | [See it](docs/examples.md#5-find-anything-again) |
| **Puts everything side by side.** Notes, transcript, screenshots and code on one page, at the same moment | [See it](docs/examples.md#6-everything-side-by-side) |
| **Compares your instructors.** One glossary over all courses, which points out where explanations differ | [See it](docs/examples.md#7-one-glossary-and-a-concept-map) |
| **Shows what to learn first.** A concept map, and a path of lessons to each term | [See it](docs/examples.md#7-one-glossary-and-a-concept-map) |
| **Turns a lesson into a lab.** Its commands and files as steps to repeat, with a clean-up, on a page or as a folder | [See it](docs/examples.md#8-a-lab-from-a-lesson) |
| **Puts you in a situation.** Which command, what printed this, how do you take it back, what can go wrong? | [How it works](docs/user-guide.md#scenarios) |
| **Shows notes beside the video.** Star something the moment you hear it | [How it works](docs/user-guide.md#live-notes-beside-the-video) |
| **Prepares you for an exam.** See which objectives your notes cover, and what is missing | [How it works](docs/user-guide.md#see-what-an-exam-still-needs) |

You can edit everything it writes. JotAlong never replaces your changes without asking.

## What it looks like

**See where a note comes from.** Click a time, and you see what was said and shown at that moment. You don't need the video for it:

![A note on the left, and the transcript, screenshots and code of the same moment on the right](docs/images/side-by-side.png)

**Ask your notes.** The answer comes from your own lessons, with the lesson, the time and what was on screen. This is without AI:

![The answer to What is a Pod, from two courses, each with its lesson and time](docs/images/ask.png)

**Turn a course into a handbook.** Edit any chapter. When your notes change, renew one chapter, and your edits in the others stay:

![A handbook in JotAlong: chapters, one of them edited, and buttons to renew, download and save](docs/images/document.png)

**Take it with you.** This is a page of the same handbook as a PDF:

![A page of the handbook as a PDF, with a screenshot, a command and its output](docs/images/document-pdf.png)

**See what to learn first.** The concept map shows what a term rests on, what builds on it, and which lessons lead there:

![The concept map of the term Pod, with a learning path below it](docs/images/map.png)

**Practise what the lesson did.** Every command and file becomes a step you can repeat and tick off. JotAlong runs none of it:

![The lab of a lesson: what you need, then steps with a file, commands and what the screen showed](docs/images/lab.png)

## Choose: without AI or with AI

JotAlong comes in two versions. Both take notes by themselves, and everything above works in both.

| | **Without AI** | **With AI** |
| --- | --- | --- |
| **Best for** | Most people, and any computer | A computer with a graphics card, or patience |
| **How it writes** | Fixed rules build the note from the instructor's slides and the key sentences, shortened into points | An AI model on your computer explains the lesson in new words |
| **What you also get** | | Simpler explanations, what each command does, descriptions of diagrams, tables that compare similar things, answers in full sentences, search by meaning, practice tasks, more scenarios, and an overview of each course |
| **A short lesson takes** | Seconds | Minutes without a graphics card |
| **You also need** | Nothing | [Ollama](https://ollama.com/download), which is free, and a model of about 3 GB |
| **Mistakes** | It can miss things, but it does not make up sentences | It can be subtly wrong, and it can add an explanation of its own |
| **Choose it with** | `1` in the start window | `2` in the start window |

**Not sure? Start without AI.** You can switch at any time, and your lessons and settings stay.

### What a note with AI looks like

Part of a note that the AI model wrote from a real YouTube video on phishing. Each point links to its moment in the video:

![A note with AI: three points about phishing in new words, with times, above the slide they belong to](docs/images/ai-note.png)

*The slide is from [Phishing, CompTIA Security+ SY0-701 2.2](https://www.youtube.com/watch?v=9SD6DRCKZFU) by Professor Messer,
© Messer Studios, LLC.*

[See the same lesson written both ways](docs/examples.md#what-ai-adds) · [Compare every feature](docs/core-features.md)

## Start in four steps

1. **Download** JotAlong with the green **Code** button above, then **Download ZIP**, and unzip it.
2. **Start it.** Double-click **Start on Windows.bat** or **Start on Mac.command**. On Linux, run `./start-on-linux.sh`. It asks
   whether you want notes without AI or with AI, and gets everything else.
3. **Add the extension.** In Chrome, Edge or Brave, open `chrome://extensions`, turn on **Developer mode**, choose **Load
   unpacked** and pick the `extension` folder.
4. **Connect.** Reload the dashboard and press **Connect**.

The [setup guide](RUNNING.md) explains each step, and what to do if your computer warns about the start file.

## Take your first notes

**From a video:** play it, for example on YouTube or Udemy, with its captions on. Notes begin by themselves, and the note is written when the
video ends or a few minutes after you stop.

**From a room or an article:**

1. Open the page, such as a TryHackMe room, and click the JotAlong button in the toolbar.
2. Choose **Take notes of this room**, or **Take notes of this page** on other sites.
3. Open a task and read it. The room becomes one note, and each task you open is a section with the name of the task.
4. Leave the room, and the note is written. **Write the note now** does it at once.

Both kinds of notes have the same layout. Tasks you never open and answers you type are not read.
[More about reading](docs/user-guide.md#take-notes-of-what-you-read)

## Update from an earlier version

1. Stop JotAlong, download the new ZIP, unzip it and start it from the new folder.
2. On `chrome://extensions`, remove the old extension and load the new `extension` folder.
3. Reload the dashboard and press **Connect**. Reload any lesson page that was open.

Your lessons, notes and settings stay. The first start updates your data and keeps a copy of it from before, because older versions cannot
open it afterwards. [More about updating](RUNNING.md#update-to-a-newer-version)

## Make it your own

- **Open it like any other program.** One tick in the settings adds JotAlong to your programs, another starts it with your computer.
- **Get AI models from the settings page.** It shows which ones suit the memory of your computer, and downloads one when you press the button.
- **Use it in a terminal or a script.** [Commands](docs/user-guide.md#the-command-line) for everything, and a [described API](docs/development/api.md).
- **Add what is missing.** A [plugin](docs/development/plugins.md) adds a notes app, a kind of document or a file format in one small file.

## Does the video need captions?

Captions give the best notes, so turn them on when a video has them. When it has none, JotAlong can listen to the video and turn the
sound into text on your computer. Type `y` when the start window asks about this, then
[follow these two steps](RUNNING.md#videos-without-captions).

## Privacy

- No account, no telemetry, and no server of ours.
- Sound is turned into text on your computer and then deleted.
- An online AI service is possible, but off until you allow it. JotAlong then still asks once for each course before it sends anything.
- A page is only read after you ask for it, and what you type on it is never kept.
- JotAlong keeps no video and plays none. Your notes hold text and screenshots, and a link back to the lesson.
- JotAlong never runs a command from a video. A lab is a page to follow, or a folder of files.
- JotAlong reads what your browser already shows you. It does not download videos or get around DRM or logins.

Notes are for your own study. Check a platform's terms before you share notes made from its courses. TryHackMe does not allow
sharing answers, flags or step-by-step solutions of its active rooms.

## Status

This is version 1.2. Its features are complete, and your notes and plugins keep working in every later 1.x version.

Automated tests run on Windows, Mac and Linux, and in a real browser with made-up course pages and a made-up room. It has not been tried on every site with a real
account, see [video sites](docs/platforms.md), and the start files are not signed, so your computer warns about them once.
[What the tests do not cover](docs/development/testing.md#what-is-not-covered) is written down. If something looks wrong, please [open an
issue](../../issues).

## Help and licence

Something not working? See [solving problems](docs/user-guide.md#when-something-is-wrong). Want to help? See
[contributing](CONTRIBUTING.md). Licensed under [Apache 2.0](LICENSE).
