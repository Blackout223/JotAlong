# How to run JotAlong

See [examples](docs/examples.md) of the notes it writes.

Setting up takes four steps, and you do them once. After that, you double-click one file and play a video or open a lesson to read.

The app is tested automatically on Windows, Mac and Linux. The browser steps have only been tested on Linux, with Chromium.

## First, choose: without AI or with AI

| | **Without AI** | **With AI** |
| --- | --- | --- |
| The note has | The instructor's own sentences, picked and sorted by fixed rules | Explanations in new words, written by an AI model on your computer |
| A short lesson takes | Seconds | Minutes without a graphics card |
| Extra to install | Nothing | Ollama and a model of about 3 GB, both free |

**Not sure? Choose without AI.** You can switch later and keep your lessons. The [examples](docs/examples.md#what-ai-adds) show the
difference.

## You need

- Windows, Mac or Linux
- Chrome, Edge or Brave. Firefox and Safari do not work
- An internet connection for the first start

You do not need to install Python. JotAlong does not run on a phone or tablet.

## Set up

### 1. Unzip JotAlong

Downloaded from GitHub, the folder is called `JotAlong-main`. This guide calls it the `jotalong` folder. Put it somewhere you will keep it, such as your Documents folder.

### 2. Start JotAlong

Open the `jotalong` folder and start the file for your computer:

| Computer | What to do |
| --- | --- |
| **Windows** | Double-click **Start on Windows.bat**. If Windows warns you, choose **More info**, then **Run anyway** |
| **Mac** | Double-click **Start on Mac.command**. If the Mac blocks it, open **System Settings**, then **Privacy & Security**, and press **Open Anyway** |
| **Linux** | Open a terminal in the folder and run `./start-on-linux.sh` |

The warnings appear because the files are not signed, which costs money. They are plain text, so you can read what they do.

The window asks up to three questions:

1. **Install uv?** Press Enter. `uv` is a free tool that downloads everything else.
2. **Without AI or with AI?** Type `1` or `2`. Next time, Enter repeats your choice.
3. **Listen to videos without captions?** Type `y` if you want that. It downloads about 250 MB more.

**For AI,** first install [Ollama](https://ollama.com/download) and open it. The window then offers to download a model, which needs more
than 8 GB of memory. [Hardware](docs/hardware.md) lists smaller ones, and the settings page can download them. When the dashboard opens, go to **Settings** and press
**Save and test the model**. To have diagrams described too, first enter the same model under **Model for describing
screenshots**.

The first start takes longer, because it downloads what it needs. When it is ready, the dashboard opens in your browser. If it
opens in another browser, copy the whole address from the window, including everything after `#token=`, into Chrome, Edge or Brave.

Leave the window open while you watch. Closing it stops JotAlong.

### 3. Add the browser extension

1. Open `chrome://extensions` in Chrome, `edge://extensions` in Edge, or `brave://extensions` in Brave.
2. Turn on **Developer mode**.
3. Choose **Load unpacked** and pick the `extension` folder inside the `jotalong` folder.

### 4. Connect it

Go back to the dashboard, reload the page and press **Connect**.

## Take notes

### Of a video

1. Play any video, for example on YouTube, Udemy or another learning platform, and turn its
   captions on. Videos shorter than 45 seconds are ignored.
2. Check that the JotAlong button in the toolbar has a green dot.
3. Watch. The note is written when the video ends, or three minutes after you stop.

### Of a room or an article

1. Open the page, such as a TryHackMe room, and click the JotAlong button.
2. Choose **Take notes of this room**, or **Take notes of this page** on other sites.
3. Open a task and read it. The button shows a green dot. Do the same with the next task.
4. The note is written when you leave the room. **Write the note now** does it at once.

The room is one note, and each task you opened is a section with its name. Come back another day, and new tasks are added to it. On TryHackMe the next room starts by itself, until you choose
**Stop taking notes here**. [More about reading](docs/user-guide.md#take-notes-of-what-you-read)

### Where the notes are

The note appears in the dashboard and in `Documents/JotAlong`. To send notes to Obsidian, open **Settings**, set **Notes app** to
**Obsidian**, enter the folder of your vault and press **Save and test this destination**. New notes then go there by themselves. To use a folder you already have, see
[Use Obsidian](docs/user-guide.md#use-obsidian).

## Next time

Start the same file again. To stop JotAlong, close its window or press `Ctrl+C` in it.

### Without the window

Open **Settings** in the dashboard and go to **Starting JotAlong**:

- **Add JotAlong to my programs** puts it in the Start menu on Windows, in the Applications folder of your user on a Mac, or among your programs on Linux.
  It then runs without a window. To stop it, press **Stop JotAlong** in the same place.
- **Start JotAlong with this computer** lets it wait in the background, so that you never have to think of it.

Both start the version, with or without AI, that you used last from the start file. They need the `jotalong` folder, so do not delete or move it. If you did,
start the file in its new place once, and they follow. **With AI, Ollama has to run too.** Its app usually starts with your computer.

## Update to a newer version

1. Close the JotAlong window, or press **Stop JotAlong** in the settings.
2. Download and unzip the new version, and start it from the new folder.
3. Open `chrome://extensions`, or `brave://extensions` in Brave. Remove the old extension and load the new `extension` folder.
4. Reload the dashboard and press **Connect**. Reload lesson pages that were open.

Your lessons, notes, settings and plugins stay. When a version changes how they are stored, the first start keeps a copy from before in the
`backups` folder of the data folder. An older JotAlong cannot open the updated data. A shortcut follows to the new folder when you start it there.

## If you used it as AutoNotes or LessonCairn

JotAlong had those names for a short time in December 2026. To move over:

1. Stop the old version with `Ctrl+C`.
2. Open `chrome://extensions`, or `brave://extensions` in Brave, and remove the old extension.
3. Follow the four steps above with the new folder.

Your lessons and settings carry over, and your notes stay in the folder they are in.

## Videos without captions

**Turn captions on when a video has them.** They give the best notes. Without them, JotAlong can listen instead:

1. Start JotAlong and type `y` when it asks about videos without captions.
2. Play the video, click the JotAlong button and choose **Listen to this tab**. The browser asks for that click in every tab.

The sound is turned into text on your computer and then deleted. This does not work on a Mac with an Intel processor, or with a macOS older
than 15. If you [start with a command](#start-it-with-a-command-instead), add `--extra whisper` after `--extra ocr`.

If a video has no captions and you do not listen, the note holds only what was on screen.

## Switch between without AI and with AI

Stop JotAlong, start it again, and type the other number. Both use the same lessons and settings. The bottom left corner of the
dashboard shows which one is running.

To write an old note again with the other version, open the lesson and press **Write again**.

## Start it with a command instead

Install [uv](https://docs.astral.sh/uv/getting-started/installation/), open a terminal in the `jotalong` folder, and run one of these:

```bash
# Without AI
uv run --package jotalong-basic --extra ocr jotalong

# With AI, after: ollama pull qwen3.5:4b
uv run --package jotalong-ai --extra ocr jotalong-ai
```

**On a Mac with an Intel processor, or with a macOS older than 15,** leave out `--extra ocr`. The start file does this by itself. To
read commands from the screen there, install [Homebrew](https://brew.sh) and run `brew install tesseract`.

## If something goes wrong

| What you see | What to do |
| --- | --- |
| The start window closes or shows an error | Start the file again. If the error stays, [report it](https://github.com/Blackout223/JotAlong/issues) with the last lines |
| "The package or workspace is not found" after a command | The terminal is in the wrong folder. It must be in the `jotalong` folder |
| "Open your notes in this browser" | Copy the whole address from the start window, including everything after `#token=`, and paste it into the box |
| A red ! on the JotAlong button | Start JotAlong, open the dashboard and press **Connect** |
| No button to take notes of a page | Reload the page once. The button is hidden while note-taking is paused, and on sites where you chose never to take notes |
| Notes of a room do not begin | Open a task and leave it on the screen for a few seconds |
| "No captions" | Turn captions on in the player, or use **Listen to this tab** |
| No screenshots | The site protects its picture. Notes from captions still work |

**In Brave,** if the button shows a red ! while JotAlong is running, or if no screenshots appear, click the lion icon on the
course page, turn Shields off for that site and reload it. This has not been tested in Brave itself yet.

Started without a window, JotAlong writes what goes wrong into `jotalong.log` in its data folder, on Windows.

To see what is installed and what is missing, run `uv run --package jotalong-basic --extra ocr jotalong doctor` in the `jotalong` folder.

The [user guide](docs/user-guide.md) covers everything else.
