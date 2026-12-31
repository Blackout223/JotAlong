# Roadmap

## Done in 0.1

Both versions, the Chromium extension, dashboard, four destinations, Anki cards, and import of local files.

## Done since

- [x] Course guides, a library over all courses, and links between lessons, see [the four core features](core-features.md)
- [x] [Examples](examples.md) of every feature
- [x] Screenshots sorted into terminals, code, slides and diagrams, with diagrams redrawn with AI
- [x] Files to double-click that install what is needed and start JotAlong
- [x] Better notes from automatic captions without punctuation, [measured on recorded tutorials](development/testing.md#real-speech)
- [x] Under each command, what the instructor said about it
- [x] Command output, file names, shell scripts, and a warning when code does not parse

## Done in 0.2, easier to remember

- [x] Notes built from the slides instead of the captions
- [x] A short form that tells every fact once, and a full form, switched without writing the note again
- [x] A switch for timestamps
- [x] A page to test yourself on a lesson or a course

## Done in 0.3, study for an exam

- [x] A daily review that brings questions back after longer and longer breaks
- [x] Exams: which objectives your notes cover, and what is missing
- [x] With AI: a short reason below a point, and names corrected that the model mixed up

## Done in 0.4, use what you learned

- [x] Similar things side by side in a table
- [x] Ask your notes, with links to the lessons, and an answer with AI
- [x] New notes in Obsidian link to notes that you already had
- [x] With AI: a practice task for a lesson
- [x] Live notes beside the video, with stars

## Done in 0.5, easier to read and practise

- [x] Small screenshots that you can enlarge, in the dashboard and in the notes app
- [x] Notes without timestamps, unless you turn them on
- [x] No extra Course guide file in your notes, unless you ask for it
- [x] Correct a misheard word once, in all lessons
- [x] Weak spots, and a timed mock exam from your own notes

## Done in 0.6, more reliable on video sites

- [x] [What works on each site](platforms.md), one file for each, and Vimeo
- [x] YouTube playlists are courses again, after YouTube changed its page
- [x] Several videos on one page, and the same lesson in two tabs, no longer mix
- [x] Players inside web components, and players that reload

## Done in 0.7, live notes that survive interruptions

- [x] Live, Review and Complete, on every lesson and in the window beside the video
- [x] The browser keeps what you watch while JotAlong is not running
- [x] Backups, and going back to one
- [x] Other programs go first when the computer is busy

## Done in 0.8, code you can trust

- [x] A file that scrolls is joined from its screenshots, and what was never shown is named
- [x] How a file changed during a lesson
- [x] Characters that are uncertain, and the original beside every correction
- [x] A warning on commands that delete, overwrite, cost money or weaken security
- [x] Fewer or more screenshots, and deleting one
- [x] Text from a video cannot start the Dataview or Templater plugins of Obsidian

## Done in 0.9, one body of knowledge

- [x] The learning page: video, notes, transcript, screenshots and code side by side
- [x] Answers from several lessons, with the lesson, the time and the screenshot, also without AI
- [x] Search by meaning, with a local model
- [x] A glossary over all courses that compares instructors, and marks explanations that differ
- [x] A concept map, what to learn first, and learning paths
- [x] A question for each course before it is sent to an AI service outside your computer

## Done in 0.10, practise what you learned

- [x] A lab from each lesson with commands or files, also without AI, on a page and as a folder
- [x] A clean-up for what a lab made, and a warning where no rule knows one
- [x] A practice container for labs that fit in a small Linux
- [x] Scenario questions, from the commands of the notes or written by a local model
- [x] A progress page that says what to do next

## Done in 1.0, documents and a platform to build on

- [x] Seven documents about a course: handbook, cheat sheet, configuration reference, troubleshooting guide, architecture, lab manual and revision notes
- [x] Renew one chapter while your edits in the others stay, and go back to earlier versions
- [x] Web page, PDF, Markdown and ZIP, for documents and for single notes
- [x] AI models downloaded and removed from the settings page
- [x] A shortcut, starting with the computer, and running without a window
- [x] Commands for everything, with answers that scripts can read
- [x] A described API that stays the same in every 1.x version
- [x] Plugins for documents and file formats, with settings of their own, that stay when JotAlong is updated
- [x] A check of the stored data, and how long the work takes on your computer

## Done in 1.1, notes without the video

- [x] The video player is gone from JotAlong. **Side by side** shows the notes next to the transcript, screenshots and code instead
- [x] No page of JotAlong loads anything from a video site any more. In the API, `study` no longer has the field `video`
- [x] Notes and course documents no longer link to the video at the top, and carry no "added by AI" labels (1.1.1)

## Done in 1.2, no page that counts you

- [x] The Progress page is gone, and so are the counts behind it. JotAlong writes notes. The ticks in a lab stay
- [x] In the API, `progress`, `scenarios` (sending an answer) and `exams/{id}/score` are gone

## Done after 1.2, lessons in words

- [x] Notes of what you read, such as the tasks of a TryHackMe room, in the layout of the video notes

## Next: easy to install

- [ ] Try every supported site with a signed-in account and correct its file in `platforms/`, TryHackMe rooms included
- [ ] Try the exporters against the real Joplin and Logseq apps
- [ ] Signed installers for Windows and macOS, so the computer does not warn about the start file. Signing costs money every year
- [ ] Extension in the Chrome Web Store

## Later

- [ ] Sentence patterns for more languages without AI
- [ ] Match abbreviations with their full names between lessons
- [ ] Take edits of a lesson note over into the course guide
- [ ] System sound as a source, for players outside the browser
- [ ] Logseq database graphs, once their format is stable
- [ ] Notion, as a separate plugin
- [ ] Firefox, for captions and screenshots only, as it has no tab capture

## Not planned

Accounts, a hosted service, telemetry, downloading videos, or getting around DRM.
