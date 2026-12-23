# How to run AutoNotes

Setting up takes four steps, and you do them once. After that, you start AutoNotes with one command and play your lesson.

The app is tested automatically on Windows, Mac and Linux. The browser steps have only been tested on Linux, with Chromium.

## You need

- Windows, Mac or Linux
- Chrome, Edge or Brave. Firefox and Safari do not work
- An internet connection for the first start

You do not need to install Python. AutoNotes does not run on a phone or tablet.

## Set up

### 1. Install uv

`uv` is a free tool that downloads everything AutoNotes needs.

**Windows:** open **PowerShell** from the Start menu and run:

```powershell
powershell -ExecutionPolicy ByPass -c "irm https://astral.sh/uv/install.ps1 | iex"
```

**Mac or Linux:** open **Terminal** and run:

```bash
curl -LsSf https://astral.sh/uv/install.sh | sh
```

Then **close that window and open a new one**, so it finds `uv`.

### 2. Start AutoNotes

Unzip AutoNotes somewhere you will keep it, such as your Documents folder. In the window, type `cd` and a space, drag the
`autonotes` folder into the window, and press Enter. Use the folder that has `README.md` and `extension` inside it.

Then run:

```bash
uv run --package autonotes-basic --extra ocr autonotes
```

The first start downloads what it needs, so it takes longer. When it is ready, the dashboard opens in your browser. If it opens in
another browser, copy the whole address from the window into Chrome, Edge or Brave.

**On a Mac with an Intel processor, or with a macOS older than 15,** leave out `--extra ocr`. To read commands from the screen there, install
[Homebrew](https://brew.sh) and run `brew install tesseract`.

Leave the window open while you watch. Closing it stops AutoNotes.

### 3. Add the browser extension

1. Open `chrome://extensions` in Chrome, `edge://extensions` in Edge, or `brave://extensions` in Brave.
2. Turn on **Developer mode**.
3. Choose **Load unpacked** and pick the `extension` folder inside the `autonotes` folder.

### 4. Connect it

Go back to the dashboard, reload the page and press **Connect**.

## Take notes

1. Play a lesson and turn its captions on. Videos shorter than 45 seconds are ignored.
2. Check that the AutoNotes button in the toolbar has a green dot.
3. Watch. The note is written when the video ends, or three minutes after you stop.

The note appears in the dashboard and in `Documents/AutoNotes`. To send notes to Obsidian, open **Settings**, set **Notes app** to
**Obsidian**, enter the folder of your vault and press **Save and test this destination**.

## Next time

Open a window, go to the folder as in step 2, and run the same command. To stop AutoNotes, press `Ctrl+C`.

## Videos without captions

Start AutoNotes with this command instead:

```bash
uv run --package autonotes-basic --extra ocr --extra whisper autonotes
```

Play the video, click the AutoNotes button and choose **Listen to this tab**. The first use downloads a speech model of about
150 MB. This does not work on a Mac with an Intel processor.

## The AI version

It explains lessons in its own words. Without a graphics card, one lesson can take many minutes. See
[hardware](docs/hardware.md) before you choose a model.

1. Install [Ollama](https://ollama.com/download) and open it.
2. Download a model:

   ```bash
   ollama pull qwen3.5:4b
   ```

3. If AutoNotes is running, stop it with `Ctrl+C`. Then start the AI version:

   ```bash
   uv run --package autonotes-ai --extra ocr autonotes-ai
   ```

4. In the dashboard, open **Settings** and press **Save and test the model**.

Both versions share the same lessons and settings, so you can switch at any time.

## If something goes wrong

| What you see | What to do |
| --- | --- |
| `uv` is not recognised, or not found | Close the window, open a new one and try again |
| An error that the package or workspace is not found | You are in the wrong folder. Repeat the `cd` part of step 2 |
| A red ! on the AutoNotes button | Start AutoNotes, open the dashboard and press **Connect** |
| "No captions" | Turn captions on in the player, or use **Listen to this tab** |
| No screenshots | The site protects its picture. Notes from captions still work |

**In Brave,** if the button shows a red ! while AutoNotes is running, or if no screenshots appear, click the lion icon on the
course page, turn Shields off for that site and reload it. This has not been tested in Brave itself yet.

To see what is installed and what is missing, run `uv run --package autonotes-basic --extra ocr autonotes doctor`.

The [user guide](docs/user-guide.md) covers everything else.
