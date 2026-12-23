# How to run LessonCairn

See [examples](docs/examples.md) of the notes it writes.

Setting up takes four steps, and you do them once. After that, you start LessonCairn with one command and play a video.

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

You do not need to install Python. LessonCairn does not run on a phone or tablet.

## Set up

### 1. Install uv

`uv` is a free tool that downloads everything LessonCairn needs.

**Windows:** open **PowerShell** from the Start menu and run:

```powershell
powershell -ExecutionPolicy ByPass -c "irm https://astral.sh/uv/install.ps1 | iex"
```

**Mac or Linux:** open **Terminal** and run:

```bash
curl -LsSf https://astral.sh/uv/install.sh | sh
```

Then **close that window and open a new one**, so it finds `uv`.

### 2. Start LessonCairn

Unzip LessonCairn somewhere you will keep it, such as your Documents folder. In the window, type `cd` and a space, drag the
`lessoncairn` folder into the window, and press Enter. Use the folder that has `README.md` and `extension` inside it.

Now follow **one** of these.

#### Without AI

```bash
uv run --package lessoncairn-basic --extra ocr lessoncairn
```

#### With AI

1. Install [Ollama](https://ollama.com/download) and open it.
2. Download a model. This one needs more than 8 GB of memory. [Hardware](docs/hardware.md) lists smaller ones:

   ```bash
   ollama pull qwen3.5:4b
   ```

3. Start LessonCairn:

   ```bash
   uv run --package lessoncairn-ai --extra ocr lessoncairn-ai
   ```

4. When the dashboard opens, go to **Settings** and press **Save and test the model**. To have diagrams
   described too, first enter the same model under **Model for describing screenshots**.

#### Then, for both

The first start downloads what it needs, so it takes longer. When it is ready, the dashboard opens in your browser. If it opens in
another browser, copy the whole address from the window into Chrome, Edge or Brave.

**On a Mac with an Intel processor, or with a macOS older than 15,** leave out `--extra ocr`. To read commands from the screen there, install
[Homebrew](https://brew.sh) and run `brew install tesseract`.

Leave the window open while you watch. Closing it stops LessonCairn.

### 3. Add the browser extension

1. Open `chrome://extensions` in Chrome, `edge://extensions` in Edge, or `brave://extensions` in Brave.
2. Turn on **Developer mode**.
3. Choose **Load unpacked** and pick the `extension` folder inside the `lessoncairn` folder.

### 4. Connect it

Go back to the dashboard, reload the page and press **Connect**.

## Take notes

1. Play any video, for example on YouTube, Udemy or another learning platform, and turn its
   captions on. Videos shorter than 45 seconds are ignored.
2. Check that the LessonCairn button in the toolbar has a green dot.
3. Watch. The note is written when the video ends, or three minutes after you stop.

The note appears in the dashboard and in `Documents/LessonCairn`. To send notes to Obsidian, open **Settings**, set **Notes app** to
**Obsidian**, enter the folder of your vault and press **Save and test this destination**.

## Next time

Open a window, go to the folder as in step 2, and run the same command: `lessoncairn` is without AI, `lessoncairn-ai` is with AI. To stop LessonCairn, press `Ctrl+C`.

## If you used it as AutoNotes

LessonCairn was called AutoNotes until December 2026. To move over:

1. Stop the old version with `Ctrl+C`.
2. Open `chrome://extensions`, or `brave://extensions` in Brave, and remove the AutoNotes extension.
3. Follow the four steps above with the new folder.

Your lessons and settings carry over, and your notes stay in the folder they are in.

## Videos without captions

Start LessonCairn with this command instead. **Without AI:**

```bash
uv run --package lessoncairn-basic --extra ocr --extra whisper lessoncairn
```

**With AI:**

```bash
uv run --package lessoncairn-ai --extra ocr --extra whisper lessoncairn-ai
```

Play the video, click the LessonCairn button and choose **Listen to this tab**. The first use downloads a speech model of about
150 MB. This does not work on a Mac with an Intel processor.

## Switch between without AI and with AI

Stop LessonCairn with `Ctrl+C`, then start the other one with its command from [step 2](#2-start-lessoncairn). Both use the same
lessons and settings. The bottom left corner of the dashboard shows which one is running.

To write an old note again with the other version, open the lesson and press **Write again**.

## If something goes wrong

| What you see | What to do |
| --- | --- |
| `uv` is not recognised, or not found | Close the window, open a new one and try again |
| An error that the package or workspace is not found | You are in the wrong folder. Repeat the `cd` part of step 2 |
| A red ! on the LessonCairn button | Start LessonCairn, open the dashboard and press **Connect** |
| "No captions" | Turn captions on in the player, or use **Listen to this tab** |
| No screenshots | The site protects its picture. Notes from captions still work |

**In Brave,** if the button shows a red ! while LessonCairn is running, or if no screenshots appear, click the lion icon on the
course page, turn Shields off for that site and reload it. This has not been tested in Brave itself yet.

To see what is installed and what is missing, run `uv run --package lessoncairn-basic --extra ocr lessoncairn doctor`.

The [user guide](docs/user-guide.md) covers everything else.
