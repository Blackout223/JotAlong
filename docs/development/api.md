# The API

Scripts and other programs can read your notes and use everything the dashboard uses. The dashboard and the browser extension
work through the same calls. They reach JotAlong only from your own computer, while it is running.

## Get in

`jotalong api` (or `jotalong-ai api`) prints the address and your key:

```text
Address  http://127.0.0.1:47600/api
Key      ...
```

Send the key with every call, as `Authorization: Bearer KEY`. **It opens all your notes, so keep it out of scripts that you share.**
A call without it gets the answer 401. A web page on the internet cannot use the API, because JotAlong allows no other site to read its answers.

## An example

This prints the title of every lesson, and saves the note of the newest one that has a note as a PDF. It needs only Python.

```python
import json
import os
import urllib.request

ADDRESS = os.environ.get("JOTALONG_ADDRESS", "http://127.0.0.1:47600/api")
KEY = os.environ["JOTALONG_KEY"]


def get(path):
    request = urllib.request.Request(f"{ADDRESS}/{path}", headers={"Authorization": f"Bearer {KEY}"})
    with urllib.request.urlopen(request) as answer:
        return answer.read()


lessons = json.loads(get("lessons"))
for lesson in lessons:
    print(lesson["title"])
newest = next(x for x in lessons if x["state"] == "done")
with open("note.pdf", "wb") as file:
    file.write(get(f"lessons/{newest['id']}/file/pdf"))
```

If you only want one of these things, a command may be enough: `jotalong list --json` or `jotalong export 12 --as pdf`.
See [The command line](../user-guide.md#the-command-line).

## What stays the same

Within version 1, a call that is listed here keeps its address, and the fields that it sends and answers with keep their meaning. New calls
and new fields can be added, so ignore fields that you do not know. The calls under "Sending a video to JotAlong" belong to the extension
of the same version, and may change with it.

## Answers and mistakes

Answers are JSON, unless the list says that a call gives a file. When something is wrong, `detail` says what, in words for the person.

| Number | Meaning |
| --- | --- |
| 401 | The key is missing or wrong |
| 404 | There is no such lesson, course or document |
| 409 | It cannot be done now, for example because a note does not exist yet or the person changed it |
| 422 | Something that was sent does not fit |

`GET /api/openapi.json` gives the list below as an OpenAPI description, which many tools can read.

## All calls

A question mark after a name means that you can leave it out.

<!-- made by make_api.py -->

### Lessons and notes

| Call | What it does |
| --- | --- |
| `GET /api/lessons` | All lessons, the newest first, without their text. |
| `GET /api/lessons/{lesson_id}` | One lesson with its note, transcript, screenshots and marks. `note.markdown` is the text of the note. |
| `PATCH /api/lessons/{lesson_id}` | Change the title, course, number or instructor of a lesson.<br>Send: `title`: text, `course`?: text, `number`?: number or null, `teacher`?: text or null |
| `DELETE /api/lessons/{lesson_id}` | Delete a lesson with its transcript and screenshots. Notes in the notes app stay. |
| `GET /api/lessons/{lesson_id}/study` | Everything of a lesson with its time, for the page that shows it all side by side. |
| `PUT /api/lessons/{lesson_id}/note` | Replace the text of a note with the person's own. It is not replaced again without asking.<br>Send: `markdown`: text |
| `POST /api/lessons/{lesson_id}/write` | Write the note again. This happens in the background, so ask for the lesson to see when it is done. |
| `POST /api/lessons/{lesson_id}/look` | Print one note short or full, with or without times. A note that the person changed loses the changes.<br>Send: `length`: "short" or "full", `timestamps`: true or false |
| `POST /api/look` | Give the notes that exist the length and timestamps chosen in the settings. |
| `POST /api/save-missing` | Send the notes to the notes app that are not there yet, such as those from before it was chosen. |
| `GET /api/lessons/{lesson_id}/draft` | The notes so far, while the lesson is still going on. |
| `DELETE /api/lessons/{lesson_id}/marks/{mark_id}` | Remove a mark. |
| `POST /api/lessons/{lesson_id}/practice` | Let the AI model add a practice task to a note. |
| `GET /api/lessons/{lesson_id}/lab` | What the lesson did, as steps to repeat. `lab` is null when it showed no commands and no files. |
| `PUT /api/lessons/{lesson_id}/lab/done` | Tick a step of a lab, or take the tick away. `key` is from the lab.<br>Send: `key`: text, `done`: true or false |
| `GET /api/lessons/{lesson_id}/lab.zip` | The lab of a lesson as a ZIP file. |
| `POST /api/lessons/{lesson_id}/scenarios` | Let the AI model write scenario questions for a lesson. |
| `POST /api/lessons/{lesson_id}/export` | Save the note of a lesson to the notes app. `status` is kept when the person changed that file.<br>In the address: `destination`?: text, `force`?: true or false |
| `GET /api/lessons/{lesson_id}/anki` | Flashcards of a lesson for Anki, as text with tabs. |
| `PUT /api/lessons/{lesson_id}/consent` | May the course of this lesson be sent to an outside AI service? Without a course, only the lesson.<br>Send: `allow`: true or false |
| `GET /api/lessons/{lesson_id}/file/{wanted}` | The note of a lesson as a file: html, pdf, markdown, zip, or a format that a plugin added. |
| `GET /api/frames/{frame_id}` | A screenshot, as JPEG. |
| `DELETE /api/frames/{frame_id}` | Delete a screenshot and take it out of its note. |

### Courses, documents and files

| Call | What it does |
| --- | --- |
| `GET /api/courses` | All courses with the number of their notes. |
| `GET /api/courses/{course_id}` | One course with its guide. |
| `PUT /api/courses/{course_id}/consent` | May this course be sent to the AI service outside this computer?<br>Send: `allow`: true or false |
| `POST /api/courses/{course_id}/guide` | Write the guide of a course again, in the background. |
| `PUT /api/courses/{course_id}/guide` | Replace the text of a guide with the person's own.<br>Send: `markdown`: text |
| `POST /api/courses/{course_id}/export` | Save the guide of a course to the notes app.<br>In the address: `destination`?: text, `force`?: true or false |
| `GET /api/documents` | The documents that exist, and the kinds and file formats that this installation knows. |
| `POST /api/documents` | Write a document from the notes of a course. One that exists already is only looked up.<br>Send: `course`: number, `kind`: text |
| `GET /api/documents/{document_id}` | All chapters. `state` is fresh, changed (the notes say something else by now) or gone. |
| `DELETE /api/documents/{document_id}` | Delete a document with all its chapters and their earlier versions. Files that were saved stay. |
| `POST /api/documents/{document_id}/update` | Renew the chapters whose notes changed, and add new ones. Chapters that the person changed stay.<br>In the address: `timestamps`?: true or false or null |
| `PUT /api/chapters/{chapter_id}` | Replace the text of a chapter with the person's own. The text of before is kept as an earlier version.<br>Send: `markdown`: text |
| `DELETE /api/chapters/{chapter_id}` | Take a chapter out of its document. |
| `POST /api/chapters/{chapter_id}/renew` | Write one chapter again from the notes. `replace` allows it for a chapter that the person changed.<br>In the address: `replace`?: true or false |
| `GET /api/chapters/{chapter_id}/versions` | Earlier texts of a chapter, the newest first. |
| `POST /api/chapters/{chapter_id}/versions/{version_id}` | Go back to an earlier text of a chapter. The text of now is kept as an earlier version. |
| `POST /api/documents/{document_id}/export` | Save a document to the notes app. This never happens by itself.<br>In the address: `destination`?: text, `force`?: true or false |
| `GET /api/documents/{document_id}/file/{wanted}` | The document as a file: html, pdf, markdown, zip, or a format that a plugin added. |

### Find and learn

| Call | What it does |
| --- | --- |
| `GET /api/{kind}/{number}/scenarios` | Scenario questions of a lesson or a course. `kind` is lessons or courses. |
| `POST /api/ask` | The parts of all notes that are closest to a question, and an answer by the AI model when asked for. `best` are the parts that answer without a model. `kept` names the courses that an AI service outside this computer did not get to read.<br>Send: `question`: text, `course`?: number or null, `answer`?: true or false |
| `GET /api/{kind}/{number}/questions` | The questions of a lesson or a whole course that have an answer. |
| `GET /api/review` | The questions that are due today, over all lessons. |
| `POST /api/review` | Remember whether the answer to a question was known. `back` says when it returns.<br>Send: `lesson`: number, `question`: text, `known`: true or false |
| `GET /api/weak` | The questions that were missed most often. |
| `GET /api/corrections` | The misheard words that are corrected everywhere. |
| `POST /api/corrections` | Correct a word in all lessons. Notes that the person changed are left alone.<br>Send: `wrong`: text, `right`: text |
| `DELETE /api/corrections/{number}` | Take a correction back. |
| `GET /api/exams` | The exams, and the ones whose objectives are built in. |
| `POST /api/exams` | Add a built-in exam, or one with its objectives as text, one on each line.<br>Send: `built_in`?: text, `name`?: text, `text`?: text |
| `GET /api/exams/{exam_id}` | The objectives of an exam, with the lessons that cover each. |
| `DELETE /api/exams/{exam_id}` | Delete an exam. |
| `GET /api/exams/{exam_id}/mock` | Questions for a mock exam.<br>In the address: `count`?: number |
| `PUT /api/exams/{exam_id}/done` | Tick an objective, or take the tick away.<br>Send: `objective`: text, `done`: true or false |
| `GET /api/library` | Every concept, command and file from every lesson, each with the places it comes from. |
| `GET /api/knowledge` | The terms of all courses, who explained them, and what each one rests on. |
| `GET /api/search` | Find words in notes, transcripts, code and the text of screenshots.<br>In the address: `q`: text |

### Sending a video to JotAlong

| Call | What it does |
| --- | --- |
| `POST /api/capture/lesson` | Say which lesson is playing. The same `key` always gives the same lesson.<br>Send: `key`: text, `url`: text, `title`: text, `course`?: text, `number`?: number or null, `teacher`?: text, `platform`?: text, `duration`?: number or null, `language`?: text, `reading`?: true or false, `several_videos`?: true or false, `time_link`?: text |
| `POST /api/capture/{lesson_id}/cues` | Add captions with their times. A line that is there already is not added twice.<br>Send: `source`: "track" or "dom", `cues`: list of {`start`: number, `end`: number, `text`: text} |
| `POST /api/capture/{lesson_id}/page` | Say what a web page says, in reading order. `t` is any rising number. This replaces what it said before. With the `number` of a task it only replaces that task, and `t` has to rise from task to task too.<br>Send: `blocks`: list of {`kind`: "heading" or "text" or "item" or "code", `text`: text, `t`: number, `level`?: number, `lang`?: text}, `task`?: text, `number`?: number |
| `POST /api/capture/{lesson_id}/progress` | Say which parts were played, in seconds. This also shows that the video still goes on.<br>Send: `ranges`: list |
| `POST /api/capture/{lesson_id}/frame` | Add a screenshot at the time `t`. The body is a JPEG or PNG file. A picture like the last one is not kept.<br>In the address: `t`: number, `reason`?: "scene" or "manual" |
| `POST /api/capture/{lesson_id}/audio` | Add a piece of sound that starts at `t`. The body is a WAV file (16 bits, mono), deleted once it is text.<br>In the address: `t`: number, `rate`?: number |
| `POST /api/capture/{lesson_id}/mark` | Mark a moment as important, or add a note of your own to it.<br>Send: `t`: number, `kind`: "important" or "note", `text`?: text |
| `POST /api/capture/{lesson_id}/finish` | The video has ended, so its note can be written. |

### The program

| Call | What it does |
| --- | --- |
| `GET /api/status` | What JotAlong is doing now, and what is installed. |
| `GET /api/report` | A text for a report of a problem. It holds nothing from lessons. |
| `POST /api/pause` | Stop or go on taking notes, for all videos. A pause lasts until it is ended, also after a restart.<br>Send: `paused`: true or false |
| `GET /api/settings` | All settings. Keys and passwords are hidden. |
| `PUT /api/settings` | Change the settings that are sent, and leave the others. |
| `POST /api/backup` | Save a backup into the data folder. |
| `POST /api/restore` | Take a backup. It replaces what is here when JotAlong starts the next time. |
| `GET /api/plugins` | Everything that is installed as a plugin, the built-in parts included, with the settings it adds. |
| `PUT /api/plugins/{group}/{name}` | Change the settings that a plugin added, by their keys. |
| `GET /api/models` | The AI models on this computer, which ones JotAlong suggests, and how a download is going. |
| `POST /api/models` | Let Ollama download a model. It can be several gigabytes, so this only follows a click.<br>Send: `name`: text |
| `POST /api/models/stop` | Stop the download. Ollama keeps what it has, and goes on from there next time. |
| `DELETE /api/models/{name}` | Delete a model from this computer. Other programs that use Ollama lose it too. |
| `GET /api/health` | Problems in the stored data, and how long the work takes on this computer. |
| `POST /api/health/repair` | Put right what can be put right without deleting anything. |
| `GET /api/startup` | Whether there is a shortcut, whether JotAlong starts with the computer, and whether `stop` works. |
| `PUT /api/startup/{what}` | Add or remove the shortcut (menu), or the start with the computer (login).<br>Send: `on`: true or false |
| `POST /api/stop` | End JotAlong. Work that is not finished goes on when it is started again. |
| `POST /api/check/{group}` | Try the current settings, so a mistake shows up here and not after an hour of video. |

<!-- end -->
