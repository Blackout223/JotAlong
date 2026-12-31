# User guide

New here? Start with [How to run JotAlong](../RUNNING.md). To see what you will get, look at the [examples](examples.md).

**Jump to:** [watch a lesson](#watch-a-lesson) · [read a lesson](#take-notes-of-what-you-read) · [videos without captions](#videos-without-captions) ·
[shorter notes](#length-timestamps-and-screenshots) · [side by side](#notes-side-by-side) · [test yourself](#test-yourself) ·
[course guides](#course-guides-and-the-library) · [documents](#documents) · [Obsidian](#use-obsidian) · [other apps](#other-apps) ·
[with AI](#set-up-ai) · [import a file](#import-a-file) · [command line](#the-command-line) · [plugins](#plugins) · [problems](#when-something-is-wrong)

## Start JotAlong

JotAlong must be running while you watch. Open the project folder and start the file for your computer: **Start on Windows.bat**,
**Start on Mac.command** or `./start-on-linux.sh`. Type `1` for notes without AI or `2` for notes with AI. Both use the same lessons and
settings, so you can switch at any time.

To open it like any other program, or to start it with your computer, see [Without the window](../RUNNING.md#without-the-window).

You can also [start it with a command](../RUNNING.md#start-it-with-a-command-instead).

## Watch a lesson

Play any video, for example on YouTube, Udemy or another learning platform. The toolbar button shows a green dot while notes are being taken. Click it to:

- **mark** the moment as important (`Alt+Shift+M`)
- take a **screenshot** (`Alt+Shift+S`)
- write a **note** of your own at this moment
- **pause** note-taking (`Alt+Shift+P`). A pause lasts until you end it, also after a restart and while JotAlong is not running
- **never take notes** on a site. A lesson that is playing there ends, and what was taken so far stays until you delete it

The note is written when the video ends, or three minutes after you stop watching. Videos shorter than 45 seconds are ignored.

**Video calls are left alone.** JotAlong takes no notes of live video from other people or a camera, nor on the pages of Google Meet, Teams,
Zoom and similar sites. For a live class, click the button and choose **Take notes anyway**. Do that only when everybody in the call
agrees. A recording of a meeting is a video like any other. A call that a site sends as an ordinary video cannot be recognised, so
use **Never take notes on** for that site.

**Turn captions on if the site has them.** They are more accurate than any speech recognition. On YouTube they must be visible.

### Live notes beside the video

Click the JotAlong button and choose **Live notes beside the video**. The notes open in the side panel of the browser and grow while
you watch or read. The panel stays there when you click on the page or go to another tab, until you close it. While you watch a video, you can:

- press the **star** next to something that was just said, so that it ends up under **Moments you marked**
- press **Mark this moment**, or type a note of your own

These notes are written without AI, so they appear quickly. The final note is written at the end, with AI if you chose that, and then
takes their place in the panel.

### Live, Review and Complete

Every lesson shows where it is:

| | What happens |
| --- | --- |
| **Live** | You are watching. Captions, sound and screenshots come in, and the live notes grow |
| **Review** | The video ended, or you left it. What is still waiting is read, repeats are removed, and the note is written |
| **Complete** | The final note is ready and saved to your notes app |
| **No note** | Something went wrong. Open the lesson to see what |

### If something is interrupted

You don't have to start anything again.

- **JotAlong is not running.** The browser keeps what you watch, up to 300 MB, and hands it over when you start JotAlong.
- **The tab or the browser closes.** What was seen until then is kept.
- **JotAlong or the computer stops.** The next start goes on with what was not finished.

After a crash of the browser itself, the last 4 seconds of captions can be missing, or up to 28 seconds of sound when JotAlong was
listening. The note says so when a part is missing.

### Videos without captions

1. Start JotAlong and type `y` when it asks about videos without captions.
2. Play the video, click the JotAlong button and choose **Listen to this tab**.

Browsers require that click for every tab. The first use downloads the speech model, about 150 MB for `base`.

## Take notes of what you read

JotAlong can also take notes of a lesson in words, such as a room on TryHackMe or an article. Open the page, click the JotAlong
button and choose **Take notes of this room** or **Take notes of this page**.

- **A room is one note.** Its title is the name of the room, and each task is a section with the name of the task. When you come back another
  day, the tasks you open then are added to the same note. An article is one note too.
- **The layout is that of a video.** The headings inside a task name its parts. Commands and code are copied exactly, with what the terminal
  printed. There are no times, because a page has none.
- **Only what you open is read.** A task counts once it is open and on your screen for a few seconds. Pictures are kept when you scroll to
  them.
- **Answers are never read.** What you type stays out, and so do the questions with a box for an answer.
- The note is written when you leave the room, or half an hour after you last did something there. **Write the note now** does it at once. Tasks
  you open later are added. A note that you edited yourself is not replaced.

On TryHackMe the other rooms then start by themselves, until you choose **Stop taking notes here**. On every other site JotAlong only reads
the page where you asked for it. A pause and **Never take notes on this site** hold for pages too.

Keep notes of rooms to yourself. TryHackMe does not allow sharing answers, flags or step-by-step solutions of its active rooms.

## Length, timestamps and screenshots

Above every note are two switches:

- **Length.** *Short* tells every fact once, in few words, with the key terms in bold. *Full* keeps everything.
- **Timestamps.** Times in the video that you can click. They are off until you turn them on.

They change the note at once, also in your notes app, and nothing is lost: you can switch back at any time. No AI model is needed for it.

**Screenshots** are shown small, so that they do not push the text off the page. Click one to see it in full. In Obsidian, Joplin and
Logseq they are small too, and **Settings** has **Small**, **Medium** and **Original size**.

**Delete a screenshot** you don't need on the **Screenshots** tab of a lesson. It also leaves the note, and is not taken again. Text and code
read from it stay until you press **Write again**, and a copy that is already in your notes folder stays there.

**Too many screenshots, or too few?** In **Settings**, **How many screenshots** has *Few*, *Normal* and *Many*. *Many* helps when an
instructor scrolls through long files. **Least seconds between two screenshots** spaces them out. `Alt+Shift+S` always takes one.

To choose for every new note, open **Settings**. **Use this look for all my notes** changes the ones you already have. A note that you
edited is left alone.

## Commands and code

JotAlong never runs a command. It copies what was on screen, and tells you when to be careful:

| In the note | What it means |
| --- | --- |
| **Careful, this deletes data or resources.** | The command can delete, overwrite, cost money or make a system less secure. The list of such commands is fixed, so a command without this line can still do harm |
| *joined from 4 screenshots* | The instructor scrolled, so no single screenshot shows the whole file |
| *This is part 1 of 2 of this file* | No screenshot showed how the parts connect. The missing lines are not guessed |
| *Line 5 was also read as ...* | Two screenshots gave different characters. Compare them with the video |
| *Line 7 was hard to read* | The text was blurry or small |
| *Read from the screen as ..., and corrected* | A fixed rule undid a known reading mistake. You see both versions |
| **web.yaml changed at 12:30** | The instructor changed the file. Open the line to see what was added and removed |

Press **Copy** next to a block to copy it. When a note says that an earlier version of JotAlong wrote it, **Write again** reads the same
screenshots with the newer rules.

## Fix a misheard word

Captions and speech recognition get names wrong, such as "cube control" for `kubectl`. Open a lesson, choose **Transcript**, then
**Fix a misheard word**. Type what it says and what it should say, and press **Fix everywhere**.

It is corrected in every lesson, also in new ones, and the notes are brought up to date. Notes that you edited are left alone, and so is
code read from the screen. The list below the form shows your corrections. **Remove** brings the old words back.

**Similar things stand side by side.** When a lesson explains things that are alternatives, such as NodePort and LoadBalancer, the note
gets a small table under **Side by side**. With AI, the table compares them point by point, and an empty cell means that the lesson did
not say it. Without AI, it only puts the definitions next to each other, and only when the lesson contrasts them, lists them as types
of one thing, or their names share a word, such as symmetric and asymmetric encryption.

## Ask your notes

Open **Ask your notes** and type a question, such as "What is a Pod?". You can search all courses or only one.

**What your lessons say** is the answer. It has the best part, and what other lessons say that fits as well. Each part names its lesson, its
instructor and its time, and shows what was on screen. More parts stand below. If your lessons do not cover the question, JotAlong says so.

With AI, the model writes the answer in full sentences from those parts, and says which ones it used. It gets nothing else to work with,
and a sentence that your notes do not back is left out.

![The answer to What is a Pod, from two courses, each with its lesson and time](images/ask.png)

### Search by meaning (With AI)

Without this, a question finds the parts that share words with it. With it, "How do I stop somebody guessing my password?" also finds the
lesson on multi-factor authentication. To turn it on:

1. Run `ollama pull embeddinggemma`, a model of about 600 MB.
2. In **Settings**, type `embeddinggemma` at **Model for searching by meaning** and save.

JotAlong then prepares your lessons, which takes a few seconds for each. What was found this way says so. It only works with a model on
this computer, because all your transcripts go through it.

## Notes side by side

Open a lesson and press **Side by side**. Your notes are on the left, and the transcript, the screenshots and the code on the right. Click any time,
and each part shows what was said, on screen or typed at that moment. That way you can check a note without watching again.

There is no video on this page or in your notes, because the notes are there to replace it.

## Practise with a lab

Open a lesson and press **Practise**. If the lesson showed commands or files, you get them as steps, in the order of the lesson. This
works without AI.

![The lab of a lesson, with steps to tick off](images/lab.png)

- **Before you begin** lists the programs you need, and how to see whether you have them.
- **Change these to your own** lists values that belong to the instructor, such as addresses and account numbers.
- **Files that this lesson used and did not show** are named, never made up. If another lesson of the course showed one, you see which.
- Each step shows what the instructor said, the command, and what the screen showed after it, so you can compare.
- Tick a step when you have done it. Ticks stay when the note is written again.

**JotAlong runs nothing by itself.** You copy each command after reading it. Commands that delete things, cost money or weaken security
have a warning. What JotAlong adds to the lesson, such as a check for typing mistakes, says **Added by JotAlong**.

### Clean up

Below the steps is how to take everything back, the last thing first: `kubectl delete` for `kubectl apply`, `terraform destroy` for
`terraform apply`. If the lesson showed its own clean-up, you get that. The rest comes from fixed rules for well-known programs. A command
that no rule knows is listed, so that you know to look yourself.

### The lab folder

**Download the lab folder** gives a zip with a `README.md` to follow and the files of the lesson in the folder `files`. From a terminal:

```bash
uv run --package jotalong-basic jotalong lab "Deployments and Services" --to my-lab
```

Files hold exactly what was read from the screen. Where that is uncertain, the README says so.

### The practice container

When everything a lab needs fits in a small Linux, such as Nmap, Python, Git or OpenSSL, the folder also has a `Dockerfile` and a
`compose.yaml`. With [Docker](https://docs.docker.com/get-started/get-docker/) installed, type this in the lab folder:

```bash
docker compose run --rm lab
```

You are then in a Linux that has the programs and sees only the folder `files`. It can still reach your network and the internet, so scan
only what is yours. `docker compose down --rmi local` removes it.

Tools that need a cluster, a cloud account or a whole system, such as `kubectl`, `aws` and `systemctl`, get no container, and the page
says why.

### Practice task (With AI)

On the same page, **Practice task with AI** lets the model write a small task with steps and a way to see that it worked. It is also added
to the note under **Practice**. This takes a few minutes without a graphics card, and you can go on meanwhile.

- The task is the model's own idea, so it can be wrong. Commands that the lesson did not show are listed below it: check those first.
- Use only systems that are yours or that are made for practice.
- Press the button again for another task. Writing the note again keeps it. A note that you edited is not changed.

## Scenarios

Press **Practise**, then **Scenarios**, or **Scenarios** on a course. Each question puts you in a situation, and the answer comes right
after your choice, with its place in the lesson:

- The instructor says something. Which command belongs in the gap?
- The terminal shows this. Which command did you run?
- You ran this and want to take it back. How?
- What do you have to know before you run this?

![A scenario with four commands to choose from](images/scenario.png)

These are made from the commands in your notes, without AI, and need at least three different ones. Commands that were hard to read are left
out. With AI, **Write scenarios with AI** adds questions about anything the lesson taught. An answer that the lesson does not support is
thrown away. Then the model takes its own test, and a question that it gets wrong is thrown away too. The rest are marked as written by AI,
and can still be wrong.

## Test yourself

Press **Test yourself** on a lesson or a course. You see one question at a time, and look at the answer when you have said yours.
Questions you did not know come back until you do.

![One question of a course, with a button to show the answer](images/test-yourself.png)

### Daily review

Every question you answer comes back in **Daily review**, over all your lessons. One you knew returns after a day, then after 3, 7,
16, 35 and 90 days. One you did not know returns the next day. At most 15 new questions start each day.

Only your first answer to a question counts. Writing a note again can change its questions, and a changed question counts as new.

### Weak spots

**Weak spots** lists the questions you missed, grouped by topic, with a link to the lesson that explains each one. **Practise these**
asks only those. A question leaves the page when you know it twice in a row.

## See what an exam still needs

Open **Exams** and add one. CompTIA Security+ SY0-701 and the CKA are built in. For any other exam, choose **Another exam** and paste its
objectives, one on each line.

Each objective shows the lessons that are about it, or **No notes yet**. JotAlong compares words, so check the matches. Having a note does
not mean that you know it, so you tick an objective yourself when you do.

![An exam with the lessons found for each objective](images/exam.png)

### Take a mock exam

Press **Mock exam** on the page of an exam, choose a length and press **Start**. You get a definition and pick the term that fits, with
one minute for each question. At the end you see your score for each domain, and what to look at again. Terms you missed also appear
in **Weak spots**.

![A question of a mock exam with four answers and the time left](images/mock-exam.png)

The questions come from your own notes. They test what you have covered, and are not questions of the real exam. An exam needs lessons
with at least five key concepts first.

## Course guides and the library

A **course guide** is one extra note that joins all lessons of a course: concepts, commands, files, diagrams, takeaways and questions.
**It is optional, and you get none unless you ask for it.**

- **To look at one,** open **Whole course** in the list on the left and press **Write course guide**. It stays in JotAlong. **Save to notes
  app** adds it to your notes as a file.
- **To get one for every course,** open **Settings** and tick **Also add a Course guide to my notes**. From the second lesson on, a file
  called `Course guide` stands next to your lesson notes, and is updated with every lesson.

**You have a `Course guide` file that you don't want?** Versions before 0.5.1 added it by themselves. Delete the file in your notes app.
JotAlong does not bring it back unless you tick that setting.

With AI, choose **Write again** on the course page to add an overview, themes and questions across lessons.

**Library and glossary** lists every term, command and file from all your courses. The search box looks through your notes, what was said and
what was on screen. Press `/` to go to it.

### Glossary

Every term of all your courses, with each explanation and where it comes from. When several instructors explain a term, their words stand next
to each other. The list beside the filter shows only those, or only **Explanations that differ**.

JotAlong marks two explanations that say nearly the same, but with another number, with a "not" in only one, or with opposite words such as
*stateful* and *stateless*. It cannot know which one is right, and both can be, each in its own case. It also misses contradictions that are
told in other words.

The instructor of a YouTube video is its channel. Other sites name one only sometimes. Add or correct the name under **Details** on the lesson.

### Concept map

Choose a term to see:

- **Learn first:** the terms that its explanation names
- **Builds on it:** the terms that are explained with it
- **Learning path:** the lessons that lead to it, in order

The first page lists the terms that lead to most others, and names that your lessons use but never explain.

![The concept map of the term Pod, with a learning path below it](images/map.png)

The map comes from the words of the explanations. So a term without a connection may still have one that no lesson said in its explanation.

## Documents

**Documents** in the menu writes a document from all notes of a course, in seconds. It works without AI. Choose a course, then what you want:

| Document | What is in it |
| --- | --- |
| **Handbook** | The whole course as one book: an introduction, a chapter for each lesson, and a glossary |
| **Cheat sheet** | Every command of the course in one place, by program, with what it does |
| **Configuration reference** | Every configuration file and script in its fullest version, and what the lessons say about it |
| **Troubleshooting guide** | Problems and errors from the lessons, what was said to do, and how to check a result |
| **Architecture** | The diagrams of the course with the parts they name, and how the pieces belong together |
| **Lab manual** | The labs of all lessons in order, with what you need, checks and clean-up |
| **Revision notes** | For the evening before an exam: the main points, the terms and questions with answers, by lesson |

If the notes hold nothing for a document, JotAlong says so instead of writing an empty one.

![A handbook with its chapters](images/document.png)

**Change what you like.** Every chapter has **Edit**. JotAlong never replaces a chapter that you changed, unless you press **Write again from my
notes** and say yes.

**When your notes change,** the document says which chapters are behind:

- **Renew** writes that one chapter again. Nothing else changes.
- **Bring it up to date** renews all of them and adds chapters for new lessons. Chapters that you changed stay as they are.
- **Earlier versions** keeps the last 20 texts of a chapter, yours too, and goes back to any of them.

**Take it with you.** Choose a file format and press **Download**:

| Format | Good for |
| --- | --- |
| **Web page (HTML)** | One file with its pictures inside, for any browser |
| **PDF** | Printing. JotAlong lets Edge, Chrome, Brave or Chromium make it, in the background and without the internet |
| **Markdown** | Other programs, without pictures |
| **ZIP** | Markdown, web page, pictures, and the files of the course |

**Save to notes app** puts the document into your notes folder. **This never happens by itself.** On a lesson, **Save as PDF** makes a PDF of
that note alone.

## Use Obsidian

1. In the dashboard, open **Settings** and set **Notes app** to **Obsidian**.
2. Enter the main folder of your vault, the one Obsidian opens. JotAlong suggests the vaults it finds.
3. Press **Save and test this destination**. It shows where your next note goes.

If you entered a folder inside the vault, press **Use these settings** and JotAlong fills in the right ones.

From then on, every note goes into your vault by itself when it is written. There is nothing to copy or paste, and Obsidian can be
closed.

**Notes you wrote before this** are still in the old folder. After the test, **Save them there now** sends all of them. To send
one, open the lesson and press **Save to notes app**.

You get this:

```
Courses/
  AWS Solutions Architect/
    Lesson 01 - Introduction.md
    Lesson 02 - IAM.md
    Attachments/
```

**To choose another folder in the vault,** change **Name of each note**. A slash makes a folder, and missing folders are created:

| Name of each note | Example |
| --- | --- |
| `Courses/{course}/{lesson} - {title}` (standard) | `Courses/Professor Messer/Phishing.md` |
| `Study/Security+/{title}` | `Study/Security+/Phishing.md` |

Change **Folder for screenshots** to match, for example `Study/Security+/Attachments`. A folder without `{course}` in it receives the notes
of every course, and a course guide then has the course in its name. On YouTube, the course is the name of the playlist, or of the channel when you open a video by itself. On KodeKloud, it
comes from the address of the course.

**To use a folder you already have,** type its path inside the vault, exactly as Obsidian shows it, at the start of **Name of each note**.
The folder alone is enough: `Study/Security+` means the same as `Study/Security+/{title}`.

**Notes you already have are never changed.** If one has the same name, the new note gets `(2)` after its name. JotAlong cannot add to
an existing note. Link to the new note from yours instead, by typing `[[` and its name.

**New notes link to your own.** When a note in your vault is named after something in the lesson, such as `Phishing`, the new note lists it
under **Your own notes on this**, and Obsidian shows the link on your note too. The name must be the same, apart from capitals and a plural.
To turn this off, open **Settings** and untick **Link to my own notes**.

- A course guide, if you want one, links to each lesson note, and terms link to the lesson that explained them.
- Questions fold open, so you can test yourself.
- The file holds only your note. Properties that you add yourself are kept.
- No Obsidian plugin is needed.

**Your edits are safe.** Write under **My notes** at the end, and JotAlong will never touch it. If you change the part above it,
JotAlong leaves the whole note alone from then on, until you choose to replace it.

**You can move and rename notes in Obsidian.** JotAlong finds them again by their text. Only when you did both, moved a note and changed
the part above **My notes**, does writing it again make a new note in the usual folder. Yours stays as it is.

### Other apps

- **Joplin:** open Joplin's settings, choose **Web Clipper**, enable it and copy the token into JotAlong.
- **Logseq:** choose your graph folder. Only graphs made of files work, not the new database graphs.
- **Notion:** import the Markdown folder there. Direct export is not built in.
- **Anki:** press **Anki cards** on a lesson, then use **File > Import** in Anki.

## Set up AI

1. Install [Ollama](https://ollama.com/download).
2. Start JotAlong and type `2`. Open **Settings** and press **Show the models on this computer**.
3. Press **Download** next to a model. JotAlong tells you when one wants more memory than you have. See also [hardware](hardware.md).
4. When it is ready, press **Use**, then **Save and test the model**.

A download goes on when you close the page. **Stop** keeps what you have, and the next try goes on from there. **Remove** frees the space again.
`ollama pull qwen3.5:4b` in a terminal does the same.

To describe diagrams too, enter the same model under **Model for describing screenshots**. Without a graphics card this adds
about a minute per picture.

LM Studio, llama.cpp and other servers work with **OpenAI-compatible server**.

### An AI service on the internet

This is off. To use one, enter its address and tick **Allow an AI service outside this computer**. It may cost money.

**JotAlong then asks once for each course** before it sends anything of it. Until you answer, notes are written without AI. Press **Allow**, and
those notes are written again with AI. Press **Keep it on this computer**, and nothing of that course is sent, also not for an answer in **Ask your
notes**. You can change your answer on the page of the lesson or the course. Another service is asked about again.

The service gets the transcript and the text on screen, and screenshots if you chose a model for them. A course you allowed before cannot be
taken back from a service that already has it.

### How to read an AI note

A line below a point says why it matters or how it is done. "In simpler words" is always the model's own, and an explanation
can hold something that the lesson did not say. It carries no mark. Everything is compared with the lesson word by word, which catches most invented facts
but not every misunderstanding, so check what matters. The timestamps let you check quickly.

## Import a file

```bash
uv run --package jotalong-basic --extra ocr jotalong import lecture.mp4 --course "Networking" --number 3
```

This needs `ffmpeg`. Subtitles with the same name beside the video are used automatically. A `.vtt` or `.srt` file works alone too.

## The command line

Everything important also works in a terminal. Open one in the `jotalong` folder and put this before each command. With AI, use `jotalong-ai` in both places:

```bash
uv run --package jotalong-basic --extra ocr jotalong list
```

| Command | What it does |
| --- | --- |
| `list`, `list --course aws` | Your lessons with their numbers |
| `show 12`, `show phishing` | Prints a note. A part of the title is enough |
| `search security group` | Finds words in notes, transcripts, code and screens |
| `ask what is a pod` | The parts of your notes that answer it |
| `write 12` | Writes a note again |
| `export 12 --as pdf --to note.pdf` | A note as a file |
| `document "Cloud Security" handbook --as pdf` | A document about a course as a file. `--update` first renews what changed |
| `lab 12 --to folder` | The lab of a lesson as a folder |
| `import lecture.mp4` | Takes notes from a file |
| `settings`, `settings timestamps on` | Shows or changes settings |
| `models`, `models get qwen3.5:4b` | AI models: shows, downloads (`get`) and removes (`remove`) them |
| `plugins`, `plugins add folder` | Parts that are installed, and adding one |
| `check`, `check --repair` | Looks whether your data is whole |
| `backup`, `restore file.zip` | Saves everything, or goes back |
| `shortcut`, `shortcut --login` | Adds JotAlong to your programs, or starts it with the computer. `--remove` takes it out |
| `doctor`, `api` | What is missing, and the address and key for a script |

`list`, `search`, `ask`, `plugins`, `models` and `check` also take `--json`, for scripts. Its fields stay the same in every 1.x version. An existing file is
never overwritten. Commands that change something, such as `write`, ask you to stop JotAlong first.

Scripts can also use the [API](development/api.md).

## Plugins

A plugin adds a notes app, a kind of document, a file format or another part. **It is a program and can do all that you can do on this
computer, so add only what you trust.** Stop JotAlong, then:

```bash
uv run --package jotalong-basic --extra ocr jotalong plugins add C:\path\to\plugin
```

It is then listed under **Plugins** in the settings, with its own settings if it has any. `plugins remove its-name` takes it out. You can
[write one yourself](development/plugins.md) with a few lines of Python.

## Backups

**Settings** has **Save a backup**. It puts lessons, notes, screenshots and settings into one file, in the `backups` folder of the data
folder that is shown at the end of the settings page. Copy that file to another disk. Keys and passwords are left out.

**Go back to a backup** takes such a file. It is used when you start JotAlong the next time. What you had until then is moved to the
`backups` folder, not deleted. When an update changes the database, JotAlong saves a copy of the old one there first.

**Check my data,** below **Your data** in the settings, looks for damage, lost screenshots and notes that the search misses. It also shows how long the work takes
on your computer. It deletes nothing.

## Delete things

**Delete** on a lesson removes its transcript, screenshots and note from JotAlong. Exported notes and documents stay. To remove
everything, first untick both boxes under **Starting JotAlong**, then delete the folder shown at the end of the settings page.

## When something is wrong

| What you see | What to do |
| --- | --- |
| Red ! on the button | JotAlong is not running, or the browser is not connected. Click the button to see which. While it is not running, the browser keeps what you watch |
| "No captions" | Turn captions on in the player, or use **Listen to this tab** |
| "CC?" on the toolbar button, or a note that says no captions arrived for a part | Captions stopped during the video. Turn them on, keep the video's tab in view and play that part again |
| No screenshots, or a warning about them | The site protects its picture. Notes from captions still work |
| A command has a wrong character | It was read from the picture, and `l`, `1`, `O` and `0` can be confused. Check it against the screenshot |
| A file is cut in parts, or lines are missing | Set **How many screenshots** to *Many* in **Settings** and play that part again |
| Commands are missing | Start with `--extra ocr` |
| Wrong title or course | Open the lesson and choose **Details** |
| "There was not enough text" | The video had no captions and no sound was heard |
| The model takes very long | Choose a smaller one, such as `qwen3.5:2b` |

`jotalong doctor` lists what is installed and what is missing.
