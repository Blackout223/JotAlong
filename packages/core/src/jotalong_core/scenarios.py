"""Questions that put somebody in a situation: which command, what printed this, how to take it back, what can go wrong.

They are made from the note by rules, so they exist without AI. Each has one right answer that the lesson, or a rule of
JotAlong, gives. The wrong ones are other commands from the notes. A model can add its own, see `Note.scenarios`.
"""

from __future__ import annotations

import random
import re
from collections.abc import Iterable
from dataclasses import dataclass
from typing import Any

from .effects import undo
from .lab import key
from .models import Code, Lesson, Note
from .render import address
from .risk import RISKS, risks

OPTIONS = 4
FEWEST = 3  # options. A choice of two is a guess
GAP = "_____"


@dataclass
class _Command:
    code: str
    program: str
    verb: str
    item: Code


def _command(item: Code) -> _Command:
    words = [w for w in item.code.split() if w != "sudo"]
    verb = next((w for w in words[1:] if not w.startswith("-")), "")
    return _Command(" ".join(item.code.split()), words[0] if words else "", verb, item)


def _hidden(said: str, code: str) -> str:
    """What the instructor said, with the command blanked out. Nothing when that leaves no question."""
    program, *rest = [w for w in code.lower().split() if w != "sudo"]
    parts = {w.strip("-") for x in rest for w in (x, *re.split(r"[=/:]", x))} | {program}
    out: list[str] = []
    for word in said.split():
        bare = word.strip(".,;:!?`\"'")
        if bare.lower() == program or out and out[-1].startswith(GAP) and bare.lower().strip("-") in parts:
            end = word[len(word.rstrip(".,;:!?")) :]
            if out and out[-1].startswith(GAP):
                out.pop()
            out.append(GAP + end)
        else:
            out.append(word)
    text = " ".join(out)
    if text.count(GAP) != 1 or len(text.split()) < 7 or code.lower() in text.lower():
        return ""
    return text


def _others(right: _Command, all_commands: list[_Command], chance: random.Random) -> list[str]:
    """Commands that are wrong for sure: they do something else, and neither is a part of the other."""
    found = {
        c.code: c
        for c in all_commands
        if (c.program, c.verb) != (right.program, right.verb)
        and c.code not in right.code
        and right.code not in c.code
        and len(c.code) <= 160
    }
    near = [x for x, c in found.items() if c.program == right.program]
    far = [x for x, c in found.items() if c.program != right.program]
    chance.shuffle(near)
    chance.shuffle(far)
    return (near + far)[: OPTIONS - 1]


def _sentence(words: list[str]) -> str:
    """The risks of a command as an answer."""
    text = words[0] if len(words) == 1 else f"{', '.join(words[:-1])} and {words[-1]}"
    return f"It {text}."


def build(
    lessons: Iterable[tuple[Lesson, Note]], library: Iterable[tuple[Lesson, Note]], seed: int | None = None
) -> list[dict[str, Any]]:
    """The questions of some lessons. `library` is every note, and only gives the wrong answers."""
    chance = random.Random(seed)  # noqa: S311 - it only shuffles answers
    # Nobody should learn a command that may be misread, not even as a wrong answer.
    sure = [c for _, note in library for c in note.commands if c.code.strip() and not c.problem and not c.doubts]
    everything = [_command(c) for c in sure]
    ways_back = {u.code for c in everything for u in undo(c.code) or [] if u.code}
    out: dict[str, dict[str, Any]] = {}

    def add(kind: str, item: Code, lesson: Lesson, question: str, right: str, wrong: list[str], **more: str) -> None:
        if len(wrong) < FEWEST - 1:
            return
        options = [right, *wrong[: OPTIONS - 1]]
        chance.shuffle(options)
        name = key(kind, item.code)
        link = address(lesson.time_link).replace("{t}", str(int(item.t))) if lesson.time_link and item.t else ""
        out.setdefault(
            f"{lesson.id}-{name}",
            {
                "key": name,
                "kind": kind,
                "question": question,
                "options": options,
                "answer": options.index(right),
                "why": "",
                "code": "",
                "by_ai": False,
                "lesson": lesson.id,
                "title": lesson.title,
                "course": lesson.course,
                "t": item.t,
                "link": link,
                **more,
            },
        )

    for lesson, note in lessons:
        printed = [c.output.strip() for c in note.commands]
        for item in note.commands:
            this = _command(item)
            if not this.program or len(this.code) > 160 or item.problem or item.doubts:
                continue
            if (said := _hidden(item.said, this.code)) and item.origin == "screen":
                ask = f"The instructor says: “{said}” Which command belongs in the gap?"
                add("which", item, lesson, ask, this.code, _others(this, everything, chance), why=item.explanation)
            output = item.output.strip()
            if output and printed.count(output) == 1 and this.code not in output:
                ask = "The terminal shows this. Which command did you run?"
                add("printed", item, lesson, ask, this.code, _others(this, everything, chance), code=output)
            back = undo(item.code) or []
            if len(back) == 1 and back[0].code:
                right = back[0].code
                verb = _command(Code(right))
                wrong = sorted(
                    x
                    for x in ways_back
                    if (o := _command(Code(x))) and (o.program, o.verb) != (verb.program, verb.verb)
                )
                chance.shuffle(wrong)
                wrong += [x for x in _others(this, everything, chance) if x != right and x not in wrong]
                ask = "You ran this in a lab and want to take it back. Which command does that?"
                add("undo", item, lesson, ask, right, wrong, code=this.code, why=back[0].text)
            if found := risks(item.code):
                wrong = [_sentence([x]) for x in RISKS if x not in found]
                chance.shuffle(wrong)
                add(
                    "risk",
                    item,
                    lesson,
                    "What do you have to know before you run this?",
                    _sentence(found),
                    wrong,
                    code=this.code,
                )
        for made in note.scenarios:
            item = Code(made.question, t=made.t)
            add("ai", item, lesson, made.question, made.options[0], made.options[1:], why=made.why)
            out[f"{lesson.id}-{key('ai', made.question)}"]["by_ai"] = True
    return list(out.values())
