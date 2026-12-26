# Hardware, speed and cost

Without AI, JotAlong runs on almost any computer. With AI, it is comfortable with a graphics card, and slow but usable without one.

## What to use on your computer

| Your computer | Suggested setup |
|---|---|
| Up to 8 GB of memory, no graphics card | Without AI. If you want AI, `qwen3.5:2b`, with no model for describing screenshots |
| 16 GB of memory, no graphics card | `qwen3.5:4b`. Expect to come back to the note later |
| 16 GB of memory and a graphics card with 6 to 8 GB, or a recent Apple computer | `qwen3.5:4b` |
| Graphics card with 12 GB or more | `qwen3.5:9b`, or a larger model |

Under **Settings**, **Show the models on this computer** compares the memory of your computer with what a model wants, and downloads the one you choose.

These are recommendations based on the size of each model. Only the two smaller models were tried, and only without a graphics card.

## What was measured

Everything below ran on one Linux virtual machine: 4 processor cores (Intel Xeon, 2.8 GHz), 15 GB of memory, no graphics card. The lessons were short test videos made for this project, so treat the numbers as a rough guide.

### Without AI

| What | Result |
|---|---|
| Write a note for a 3:34 lesson that has captions, reading text from its screens | 12.5 seconds |
| The same lesson without captions, using Whisper `base` | 57 seconds |
| Most memory used, with captions | 364 MB |
| Most memory used, with Whisper | 589 MB |
| Memory while waiting | 56 MB |
| Processor use while waiting | About 0.3% of one core |
| Space for that lesson, with screenshots | About 0.5 MB |

The browser extension takes a small picture of the video now and then to notice a new slide. Its processor use was not measured.

### With AI, and no graphics card

| Model | Download | Lesson | Time |
|---|---|---|---|
| `qwen3.5:2b` | 1.9 GB | 2:34 | 3 min 15 s |
| `qwen3.5:4b` | 2.7 GB | 3:34, with four screenshots described by the 2B model | 19 min 18 s |

The 4B run shared the processor with other tests, so it was slower than it should be. It wrote 2.1 tokens (words or parts of words) a second while sharing, and 4.5 on its own. The 2B model wrote about 10 a second, and used 2.3 GB of memory.

The 4B download tried here holds only the part that handles text. `ollama pull qwen3.5:4b` may also bring the part that reads pictures, which makes it larger.

**Course guides.** With the 2B model, the AI part of a guide for three short lessons took about one minute on this machine. The part made by rules takes well under a second.

**Diagrams.** The 2B model describes a simple diagram well, but is not reliable at its arrows. For one test diagram, it named the arrows correctly in some runs and not in others. JotAlong leaves out arrows that cannot be right, so you may get only the description and the labels.

**Quality.** The 4B model explained ideas in its own words and kept the parts of the note distinct. The 2B model tended to join sentences from the transcript, call instructions "examples", and repeat the overview in the questions. If 4B is too slow, the version without AI is often a better choice than 2B.

### Speech to text

This is needed only when a video has no captions. Whisper `base` is a 145 MB download. It got the explanations right, but misheard some names: "kubectl" became "Cubectl", and "Kubernetes" once became "Cuban eats". The test voice was a synthetic one, so a real teacher may do better or worse. Choose `small` in the settings for better accuracy at a slower speed. Commands read from the screen are not affected.

## Making it faster

- Use captions when the video has them. They are quicker and more accurate than speech to text.
- Leave "Model for describing screenshots" empty. It adds a model call for every picture.
- Let notes be written while you do something else. Watching does not wait for them.

## Cost

| | Without AI | AI on your computer | AI from a paid provider |
|---|---|---|---|
| Software | Free | Free | Free |
| Account | None | None | Needed |
| Per lesson | Nothing | Electricity | The provider's price for the text sent |
| Leaves your computer | Nothing | Nothing | Transcript, and screenshots if you ask for descriptions |

**Electricity, estimated.** A computer that draws 100 watts for 20 minutes uses 0.033 kWh. At 0.30 per kWh, that is about 0.01 per lesson, in your currency.

**Paid providers.** Off unless you turn them on. To estimate the price of a lesson, count about 200 tokens for each minute of speech, plus the instructions and the note itself. Check your provider's current prices, because they change often.
