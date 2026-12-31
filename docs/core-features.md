# The four core features

To see them at work, look at the [examples](examples.md). This page compares what each version can and cannot do.

JotAlong should turn videos into a knowledge base you can reuse, search and follow from one idea to the next. Four features carry
that. For each one, this page says what rules can do, what needs an AI model, and what neither can do.

**The dividing line.** Rules can find, copy, compare, sort and count. They cannot say what something *means*. So the version
without AI does all the collecting, linking and organising, and the version with AI adds explanations on top of the same result. If the
model is missing or fails, you still have everything in the "without AI" column.

## 1. Learning across lessons and courses

| | Without AI (rules) | With AI, you also get |
| --- | --- | --- |
| Terms in a course | "Pod was introduced in lesson 1", and which earlier terms a lesson relies on | Earlier definitions are given to the model, so it understands a lesson that builds on them |
| Terms between courses | "Pod is also explained in: AWS, EKS", with the explanations next to each other in the glossary | |
| Explanations that differ | Another number, a "not", or opposite words in two sentences that are otherwise alike | |
| What to learn first | A path through the terms that an explanation names | |
| A question over all lessons | The best parts, with lesson and time | An answer in full sentences, and parts that use other words than the question |
| How ideas connect | A definition that mentions another term "builds on" it | Relations in words: "Deployment replaces Pod" |
| The course as a whole | Lessons in order, with what each one covers | How the lessons build on each other, and the themes that run through them |

**Limits.** Terms are matched by name, ignoring plurals and hyphens. "SG" and "security group" stay separate. The same word can mean
something else in another course, so links between courses say only "also explained in", and one ordinary word never connects two courses on
the concept map. A contradiction told in other words is not noticed. The version with AI reads a shortened text of each
lesson for its course summary. The more lessons, the less of each it sees.

## 2. Understanding what is on screen

| | Without AI (rules) | With AI, you also get |
| --- | --- | --- |
| Kind of picture | Terminal, code, diagram, slide or picture, judged from where the text sits | |
| Terminal and code | Read as text, see feature 3 | One sentence on what each command does |
| Diagram | The screenshot. A search finds the words in it | What it shows, and its arrows redrawn as an editable Mermaid chart |
| Slide | Its title names the topic, and its points lead that part of the note, with their indentation | |

**Limits.** Rules read the labels of a diagram but cannot see its arrows. The version with AI can, and it makes mistakes. An arrow is kept
only when both of its ends are written in the picture and its label is not a third box, but the arrow itself can still be wrong.
That is why redrawn diagrams are marked and always sit next to the screenshot. Pictures are looked at only when you choose a vision model in the settings, and at most
four for each lesson.

## 3. Commands, scripts and configuration

This feature is done by rules in **both** versions. A model may explain a command, but it can never write or change one.

- Commands with the output that followed them, code with its indentation and file name, and whole shell scripts.
- Above a command stands what the instructor said about it, word for word, when they explained it within a minute. Revision questions about
  commands use that sentence as the answer.
- A command typed over several screenshots, or a file that grows through a course, is kept once, in its fullest version.
- A file that scrolls is joined where its screenshots overlap. Line numbers and blank lines are used to place each line. Parts that never
  overlap stay apart, and the note says so.
- When the instructor changes a file, the note keeps what it was before, and shows which lines were added and removed.
- A line that was read in two ways, badly or not at all is named. When a rule corrects a known reading mistake, the original stands beside it.
- Commands that delete, overwrite, cost money or weaken security carry a warning, from a fixed list.
- Each entry says where it was seen. A command that was only heard says so, because its spelling is a guess.
- JSON, Python and YAML are parsed. If that fails, the note says the code may be cut off or misread.
- Brackets missing around JSON are added when that makes the file whole, because a line with a single bracket is easily missed. The
  note says so. Nothing else in a file is ever added.
- The course guide sorts commands by program, and the library shows all of them over all courses.

**Limits.** Text is read from a picture, and `l`, `1`, `O` and `0` can be confused. A character that was misread the same way each time is
not noticed. Lines deleted at the very end of a file can stay in the note, because they look the same as lines below the edge of the
screen. A change smaller than a misread character counts as a second reading. Parsing finds broken code, not a wrong value. The list of
harmful commands cannot be complete.

## 4. Documentation from lessons and courses

| | Without AI (rules) | With AI, you also get |
| --- | --- | --- |
| Lesson | Summary, what to remember, topics with their definitions, commands and files, questions | Explained in new words, with simpler versions of hard ideas |
| Documents | Handbook, cheat sheet, configuration reference, troubleshooting guide, architecture, lab manual and revision notes, as HTML, PDF, Markdown or ZIP | The overview and themes of the course guide in the handbook |
| Course guide | Glossary, command reference, files, diagrams, takeaways, questions and tools, without repeats | Overview, themes, and questions that need several lessons |

The guide is written after the second lesson of a course and updated with every new one, in seconds. With AI, the updates
also use rules only. The model's part is kept, and the guide says which lessons it does not cover yet. Choose **Write again** on the
course page to renew it.

[Documents](user-guide.md#documents) are written only when you ask. Each chapter is renewed by itself, and one that you changed stays until you say otherwise.

**Limits.** The guide and the documents, except for the lesson chapters of the handbook, are built from what JotAlong found in each lesson, not from changes you made to a lesson note.

## What holds for all four

| Promise | How it is kept |
| --- | --- |
| Accuracy | Rules copy the slides and shorten the instructor's sentences, without adding statements. AI statements are compared with the lesson, and dropped when it does not back them. An explanation by the model itself can stay, without a label |
| Sources | Every concept, command, file and takeaway names its lesson and time |
| Original code | Copied by rules. A test checks that a model cannot change a command |
| Your edits | An edited note, guide or chapter is never replaced without asking. In your notes app, text below the last line is never touched |
| No AI in the version without AI | [test_editions.py](../tests/test_editions.py) checks that its code cannot reach a model |

The comparison with the lesson looks at words, names and numbers. It cannot catch a sentence that uses the right words to say
something wrong.
