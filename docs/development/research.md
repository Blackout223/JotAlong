# Research

What we looked at before writing code, and what we decided because of it. Checked in December 2026.

## The reference project: davertor/take-notes

Version 1.11.0, MIT licence, about 7,000 lines of Python that use only the standard library.

**What it is.** Not an application. It is a *skill*: a set of instructions and scripts for a coding agent such as Claude
Code, Codex or Cursor. You paste a link, the agent fetches the source, writes HTML, and a script renders one page.

**How it works.** `SKILL.md` tells the agent which guide to follow for each kind of source. `yt-dlp` fetches captions. If
there are none, the audio goes to Parakeet on an Apple Silicon Mac, or to Groq, OpenRouter or OpenAI. The agent's own model
writes the note. `render.py` adds layout and themes, `gallery.py` builds an index, `export.py` writes Markdown and Anki.

| Worth adopting | What we did with it |
| --- | --- |
| "Explain, do not compress" as the writing rule | It is a rule in our prompts |
| Running it again updates the note instead of adding another | One id per lesson, in every destination |
| Refusing to write notes from only a title and description | A lesson with too little text gets no note, and says why |
| Note shapes as small files a person can add | Templates are small TOML files |
| Notes you own, as files on your disk | Markdown is the default destination |
| Reporting machine-translated or missing captions | Notes carry their own warnings |

| Limitation | Our answer |
| --- | --- |
| Works only when you call it, never while you watch | A browser extension that notices playback |
| Needs a link that `yt-dlp` can open, so no courses behind a login | Reads the player you are already signed in to |
| Needs a coding agent, whose model is normally a paid cloud service | Rules, or a local model |
| Ignores the picture, except for recipe posters | Screenshots and on-screen text, where commands really are |
| Local speech recognition only on Apple Silicon | Whisper or Vosk on any processor |
| English and Spanish output only | Follows the language of the lesson (AI edition) |
| Nothing checks the model's claims against the source | Each statement is compared with the lesson |

**Conclusion.** Good ideas about what a note should be, but an architecture for another problem. We adopted ideas and copied
no code.

## Existing alternatives

| Project | Licence and price | While you watch | Sites behind a login | Works without cloud AI | Reads the picture |
| --- | --- | --- | --- | --- | --- |
| [HoverNotes](https://chromewebstore.google.com/detail/obsidian-ai-video-notes-y/fhdmbhgpabjkadpaafomaabbdckofphm) | Proprietary, 20 free minutes | Yes | Yes | No, audio and screenshots go to its servers | Yes |
| [BiliNote](https://github.com/JefferyHcool/BiliNote) | MIT | No, converts links and files | No (Bilibili, YouTube, Douyin, Kuaishou, files) | Transcription yes, notes depend on the model you set up | Screenshots |
| [take-notes](https://github.com/davertor/take-notes) | MIT | No | No | No | No |
| [Meetily](https://openalternative.co/meetily), [Hyprnote](https://sourceforge.net/projects/hyprnote.mirror/) | Open source | Yes, for meetings | Any sound | Yes | No |
| Transcript exporters for one site | Mostly proprietary, free | No | One site each | They only copy the transcript | No |

HoverNotes is closest to the goal of this project, so the idea is proven. What we did not find is that experience as open
source, running locally, and usable without any AI. That gap is the reason for LessonCairn.

## Ways to capture a lesson

| Approach | Good | Bad | Decision |
| --- | --- | --- | --- |
| Text tracks of the HTML5 player | Exact text and times, no processing | Not on every site | **First choice** |
| Captions drawn on the page | Works for players with their own captions, such as YouTube | Captions must be switched on | **Second** |
| Sound of the browser tab | Works without captions | Chrome requires one click per tab, and transcribing costs processor time | **Third** |
| Frames copied from the player | Sharp, works in a background tab | Refused when the video comes from another domain without permission | **First choice for pictures** |
| Picture of the visible tab | Works when the above is refused | Only for the tab in front | **Fallback** |
| Desktop app recording system sound | Any program | Also records calls and music, and knows neither title nor position | Later, as a plugin |
| Downloading by URL with `yt-dlp` | Fast | Against the terms of several platforms, and no use behind a login | **No** |

### Limits we accept

- **Protected video (DRM).** Some courses deliver a black picture to anything but the screen. We detect that and keep going
  with captions. We do not try to get around it.
- **One click for sound.** Chrome only allows [tab capture](https://developer.chrome.com/docs/extensions/how-to/web-platform/screen-capture)
  after the person uses the extension on that tab. Automatic listening from the first second is not possible.
- **Firefox and Safari** have no tab capture, so the extension targets Chrome, Edge and Brave, version 116 or later.
- **Site redesigns.** Reading a title depends on a page's structure. If that breaks, the browser tab's title is used, and you
  can rename a lesson in the dashboard.

## Is "model-free" really free of models?

Mostly, and the exceptions deserve to be named. The model-free edition contains no language model, and nothing in it writes
a sentence. But two *optional* parts are trained recognisers: speech to text (Whisper, Vosk) and OCR (RapidOCR, and also
modern Tesseract). They turn sound or pixels into the words that were already there.

If you want no trained model of any kind, install the edition without its extras. It then uses captions, screenshots and
rules only.
