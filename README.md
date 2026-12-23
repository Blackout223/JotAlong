# AutoNotes

**Turning videos into notes.** Study notes that write themselves while you watch a course. Free, open source, and everything stays on your computer.

Play a lesson on Udemy, YouTube, KodeKloud, Coursera or almost any other site. AutoNotes follows along, and when the lesson ends
there is a structured note in Obsidian, Logseq, Joplin or a plain folder: key concepts, commands and code, examples,
takeaways, questions to test yourself, screenshots, and links back to the moment in the video.

![A note in the AutoNotes dashboard](docs/dashboard.png)

> **Status: 0.1, an early version.** It is tested in a real browser with test pages that copy how course sites work. It has not
> been tried on every site with a real account. If a title or a caption is wrong somewhere, please
> [open an issue](../../issues).

## Two editions

| | **AutoNotes** (model-free) | **AutoNotes AI** |
| --- | --- | --- |
| Writes with | Rules only | A language model on your computer |
| Text of the note | The instructor's own sentences, selected and sorted | Explained in new words, checked against the lesson |
| Commands and code | Copied from the screen | Copied from the screen, with an explanation |
| Good at | Speed, accuracy, old laptops | Understanding, questions, connections between ideas |
| Weak at | Explaining. It can only choose from what was said | Time. It can be subtly wrong, so AI additions are labelled |
| A 4-minute lesson takes | Seconds | Minutes without a graphics card |
| Extra download | None | 3 to 4 GB for the recommended model |

Both versions also link your lessons to each other, keep a **guide for every course**, and collect all concepts, commands and files
in a searchable library. See [the four core features](docs/core-features.md) for what rules can do and what needs AI.

If the model is unavailable, the AI edition writes the model-free note instead.

## Install

New to this? [How to run AutoNotes](RUNNING.md) explains every step.

1. Install [uv](https://docs.astral.sh/uv/getting-started/installation/). It brings Python with it.
2. Get this project and start it:

   ```bash
   git clone https://github.com/Blackout223/Autonotes autonotes
   cd autonotes
   uv run --package autonotes-basic --extra ocr autonotes
   ```

   Your dashboard opens in the browser.
3. In Chrome, Edge or Brave, open `chrome://extensions`, turn on **Developer mode**, choose **Load unpacked** and pick the
   `extension` folder.
4. Reload the dashboard and press **Connect**.

Now play a lesson. The [user guide](docs/user-guide.md) covers the AI edition, videos without captions, and Obsidian.

## Privacy

- No account, no telemetry, no server of ours.
- Sound is turned into text on your computer and then deleted.
- An AI service on the internet is possible but off. You have to allow it, and the settings say what is sent.
- AutoNotes reads what your browser is already showing you. It does not download videos, and it does not get around DRM or logins.

Notes are for your own study. Course content belongs to its makers, so check a platform's terms before you share notes.

## Documentation

| For users | For contributors |
| --- | --- |
| [User guide](docs/user-guide.md) | [Contributing](CONTRIBUTING.md) |
| [Hardware, speed and cost](docs/hardware.md) | [Architecture](docs/architecture.md) |
| [Roadmap](docs/roadmap.md) | [Plugins](docs/plugins.md) |
| | [Testing](docs/testing.md) |
| | [Requirements](docs/requirements.md), [research](docs/research.md), [licences](docs/licences.md) |

## Licence

[Apache 2.0](LICENSE)
