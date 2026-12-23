# User guide

New here? Start with [How to run LessonCairn](../RUNNING.md). To see what you will get, look at the [examples](examples.md).

**Jump to:** [watch a lesson](#watch-a-lesson) · [videos without captions](#videos-without-captions) ·
[course guides](#course-guides-and-the-library) · [Obsidian](#use-obsidian) · [other apps](#other-apps) ·
[AI version](#set-up-the-ai-version) · [import a file](#import-a-file) · [problems](#when-something-is-wrong)

## Start LessonCairn

LessonCairn must be running while you watch.

| Version | Command, in the project folder |
| --- | --- |
| Model-free | `uv run --package lessoncairn-basic --extra ocr lessoncairn` |
| AI | `uv run --package lessoncairn-ai --extra ocr lessoncairn-ai` |

`--extra ocr` lets it read commands and code from the picture. Add `--extra whisper` for videos without captions.
Both versions use the same lessons and settings, so you can switch at any time.

## Watch a lesson

Play any video, for example on YouTube, Udemy or another learning platform. The toolbar button shows a green dot while notes are being taken. Click it to:

- **mark** the moment as important (`Alt+Shift+M`)
- take a **screenshot** (`Alt+Shift+S`)
- write a **note** of your own at this moment
- **pause** note-taking (`Alt+Shift+P`)

The note is written when the video ends, or three minutes after you stop watching. Videos shorter than 45 seconds are ignored.

**Turn captions on if the site has them.** They are more accurate than any speech recognition. On YouTube they must be visible.

### Videos without captions

1. Start LessonCairn with `--extra whisper`.
2. Play the video, click the LessonCairn button and choose **Listen to this tab**.

Browsers require that click for every tab. The first use downloads the speech model, about 150 MB for `base`.

## Course guides and the library

After the second lesson of a course, LessonCairn writes a **Course guide**. It joins all lessons: concepts, commands, files, diagrams,
takeaways and questions, each with its lesson and time. Open it in the list on the left, or find `Course guide` next to your
lesson notes. It is updated with every lesson. You can switch it off in the settings.

In the AI version, choose **Write again** on the course page to add an overview, themes and questions across lessons.

**Library** lists every concept, command and file from all your courses. The search box also looks through what was said and what
was on screen.

## Use Obsidian

1. In the dashboard, open **Settings** and set **Notes app** to **Obsidian**.
2. Enter the folder of your vault. LessonCairn suggests the vaults it finds.
3. Press **Save and test this destination**.

You get this, and can change it with **Name of each note**:

```
Courses/
  AWS Solutions Architect/
    Course guide.md
    Lesson 01 - Introduction.md
    Lesson 02 - IAM.md
    Attachments/
```

- The course guide links to each lesson note, and terms link to the lesson that explained them.
- Questions fold open, so you can test yourself.
- Course and tags become properties.
- No Obsidian plugin is needed.

**Your edits are safe.** Write below the last line of a note, and LessonCairn will never touch it. If you change the generated part,
LessonCairn leaves the whole note alone from then on, until you choose to replace it.

### Other apps

- **Joplin:** open Joplin's settings, choose **Web Clipper**, enable it and copy the token into LessonCairn.
- **Logseq:** choose your graph folder. Only graphs made of files work, not the new database graphs.
- **Notion:** import the Markdown folder there. Direct export is not built in.
- **Anki:** press **Anki cards** on a lesson, then use **File > Import** in Anki.

## Set up the AI version

1. Install [Ollama](https://ollama.com/download).
2. Download a model: `ollama pull qwen3.5:4b`. See [hardware](hardware.md) for which one fits your computer.
3. Start `lessoncairn-ai`, open **Settings** and press **Save and test the model**.

To describe diagrams too, enter the same model under **Model for describing screenshots**. Without a graphics card this adds
about a minute per picture.

LM Studio, llama.cpp and other servers work with **OpenAI-compatible server**. An online service works the same way, once you
tick **Allow an AI service outside this computer**. It may cost money, and your transcripts are sent to it.

### How to read an AI note

Text marked *(added by AI)* was not found in the lesson. "In simpler words" is always the model's own. The rest was checked against
the lesson word by word, which catches invented facts but not every misunderstanding. The timestamps let you check quickly.

## Import a file

```bash
uv run --package lessoncairn-basic --extra ocr lessoncairn import lecture.mp4 --course "Networking" --number 3
```

This needs `ffmpeg`. Subtitles with the same name beside the video are used automatically. A `.vtt` or `.srt` file works alone too.

## Delete things

**Delete** on a lesson removes its transcript, screenshots and note from LessonCairn. Exported notes stay in your notes app. To remove
everything, delete the folder shown at the end of the settings page.

## When something is wrong

| What you see | What to do |
| --- | --- |
| Red ! on the button | LessonCairn is not running, or the browser is not connected. Open the dashboard |
| "No captions" | Turn captions on in the player, or use **Listen to this tab** |
| No screenshots, or a warning about them | The site protects its picture. Notes from captions still work |
| A command has a wrong character | It was read from the picture, and `l`, `1`, `O` and `0` can be confused. Check it against the screenshot |
| Commands are missing | Start with `--extra ocr` |
| Wrong title or course | Open the lesson and choose **Details** |
| "There was not enough text" | The video had no captions and no sound was heard |
| The model takes very long | Choose a smaller one, such as `qwen3.5:2b` |

`lessoncairn doctor` lists what is installed and what is missing.
