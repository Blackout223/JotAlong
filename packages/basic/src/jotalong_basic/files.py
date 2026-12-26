"""Puts a file back together from the screenshots that showed parts of it.

Each screenshot is one view of a file: rows of text, some of them blank or unreadable. A view that overlaps what is
known is laid over it, so scrolling makes the file longer and reading a line twice makes it more certain. Nothing is
ever filled in: a line that no screenshot showed stays out, and the reader is told.
"""

from __future__ import annotations

import re
import statistics
from collections.abc import Callable
from dataclasses import dataclass, field, replace
from difflib import SequenceMatcher

from jotalong_core.media import ScreenRow, layout_rows, side_by_side
from jotalong_core.models import Code, Frame, Revision

READABLE = 0.5  # text recognition below this is noise
SURE = 0.75  # and below this it is worth a look
BURST = 45  # seconds. Changes closer together than this are one change
MAX_BLANK = 3
MAX_REVISIONS = 4
MAX_DOUBTS = 5
# Letters that look alike on a screen. Two readings that only differ in these are one line, read twice.
_ALIKE = str.maketrans({"l": "1", "i": "1", "|": "1", "o": "0"})
_NUMBERED = re.compile(r"^(\s*)(\d{1,4})(?=\s|$)")
_BRACKETS = re.compile(r"[\s{}\[\](),;]*")


@dataclass
class Row:
    text: str  # without its indentation. Empty when the row is blank, or could not be read
    conf: float = 1.0
    unread: bool = False
    number: int | None = None  # the line number that the editor showed
    column: float = 0.0  # where the text begins. Not rounded, because each screenshot is a little off


@dataclass
class View:
    """What one screenshot shows of a file."""

    t: float
    lang: str
    name: str
    rows: list[Row]


def key(text: str) -> str:
    return re.sub(r"\s+", "", text).lower().translate(_ALIKE)


def _plain(text: str) -> str:
    return re.sub(r"\s+", "", text)


def screen_rows(frame: Frame) -> tuple[list[Row], bool]:
    """The rows of a screenshot with the blank ones between them, and whether an editor numbered them."""
    placed = layout_rows(frame.lines)
    if numbered := _numbered(placed):
        return numbered, True
    steps = [b.y - a.y for a, b in zip(placed, placed[1:], strict=False)]
    near = [s for s in steps if s > 0]
    # Half of the steps are at most one line high in any text that is not mostly blank.
    step = statistics.median_low(near) if near else 1
    out: list[Row] = []
    for i, row in enumerate(placed):
        if i:
            out += [Row("")] * min(MAX_BLANK, max(0, round(steps[i - 1] / step) - 1))
        unread = row.conf < READABLE
        out.append(Row("" if unread else row.text.strip(), row.conf, unread, column=row.parts[0][0]))
    return out, False


def _numbered(placed: list[ScreenRow]) -> list[Row]:
    """The rows between the first and the last line number, if numbers run down the side of the screen."""
    found = [(i, int(m[2])) for i, r in enumerate(placed) if (m := _NUMBERED.match(r.text))]
    chain: list[tuple[int, int]] = []
    for i, number in found:
        if not chain or 0 < number - chain[-1][1] <= (i - chain[-1][0]) + MAX_BLANK:
            chain.append((i, number))
        elif len(chain) < 3:
            chain = [(i, number)]
    if len(chain) < 4 or len(chain) < 0.6 * (chain[-1][0] - chain[0][0] + 1):
        return []
    margins = {_NUMBERED.match(placed[i].text).end() for i, _ in chain}  # type: ignore[union-attr]
    if max(margins) - min(margins) > 3:  # numbers in the text, not in a column of their own
        return []
    out: list[Row] = []
    for i, number in chain:
        while out and (out[-1].number or 0) < number - 1:
            out.append(Row("", unread=True, number=(out[-1].number or 0) + 1))
        text, column = _beside_number(placed[i])
        unread = bool(text) and placed[i].conf < READABLE
        out.append(Row("" if unread else text, placed[i].conf, unread, number, column))
    return out


def _beside_number(row: ScreenRow) -> tuple[str, float]:
    """The code next to a line number, and where it begins."""
    (column, first), *rest = row.parts
    if first.isdigit():
        begin = rest[0][0] if rest else 0.0
        return side_by_side([(c - begin, x) for c, x in rest]), begin
    code = _NUMBERED.sub("", first)
    moved = column + len(first) - len(code.lstrip())
    return side_by_side([(0, code.strip()), *((c - moved, x) for c, x in rest)]), moved


@dataclass
class Line:
    readings: dict[str, float] = field(default_factory=dict)  # text and how sure the readings of it are, added up
    best: float = 0.0  # the surest single reading
    unread: bool = False
    columns: list[float] = field(default_factory=list)

    @classmethod
    def of(cls, row: Row) -> Line:
        line = cls(unread=row.unread)
        line.add(row)
        return line

    @property
    def column(self) -> float:
        return statistics.median(self.columns) if self.columns else 0.0

    @property
    def text(self) -> str:
        return max(self.readings, key=lambda x: self.readings[x]) if self.readings else ""

    def add(self, row: Row) -> None:
        if row.text:
            self.readings[row.text] = self.readings.get(row.text, 0) + row.conf
            self.best = max(self.best, row.conf)
            self.columns.append(row.column)


class ScreenFile:
    def __init__(self, view: View) -> None:
        self.lang, self.name, self.first = view.lang, view.name, view.t
        self.lines = [Line.of(r) for r in view.rows]
        self.starts: list[int] = []  # what each view says about the number of the first line
        self.revisions: list[tuple[float, list[Line]]] = []  # what the file was until then
        self.changed_at = float("-inf")
        self.widest = len([r for r in view.rows if r.text])
        self.views = 1
        self._number(view.rows, 0)

    def _number(self, rows: list[Row], at: int) -> None:
        if rows and rows[0].number is not None:
            self.starts.append(rows[0].number - at)

    @property
    def start(self) -> int:
        """The editor's number for the first line, or 0 when it showed none."""
        return max(1, statistics.mode(self.starts)) if self.starts else 0

    def code(self, lines: list[Line] | None = None) -> str:
        lines = self.lines if lines is None else lines
        margin = min((x.column for x in lines if x.text), default=0)
        measured = [x.column - margin for x in lines if x.text]
        inside = [x for x in measured if x > 0.5]
        even = len(inside) >= 4 and sum(round(x) % 2 == 0 for x in inside) >= 0.75 * len(inside)

        def indent(measured: float) -> int:
            """Whole characters. One that falls between two of them follows the even steps of the other lines."""
            near = round(measured)
            if even and near % 2 and abs(measured - near) > 0.25:
                return near + (1 if measured > near else -1)
            return near

        return "\n".join(" " * indent(x.column - margin) + x.text if x.text else "" for x in lines)

    def history(self) -> list[Revision]:
        now = self.code()
        found = [Revision(t, self.code(lines)) for t, lines in self.revisions]
        return [x for x in found if _plain(x.code) != _plain(now)][-MAX_REVISIONS:]

    # Is it the same file?

    def _blocks(self, rows: list[Row]) -> tuple[list[int], list[int], SequenceMatcher]:
        mine = [i for i, x in enumerate(self.lines) if x.text]
        theirs = [i for i, x in enumerate(rows) if x.text]
        matcher = SequenceMatcher(
            None, [key(self.lines[i].text) for i in mine], [key(rows[i].text) for i in theirs], autojunk=False
        )
        return mine, theirs, matcher

    def shows(self, view: View) -> bool:
        """Is this view a part of this file, or the same file after a change?"""
        if view.lang != self.lang or self.name and view.name and self.name != view.name:
            return False
        if self.lang == "yaml" and _other_kind([x.text for x in self.lines], [r.text for r in view.rows]):
            return False
        mine, theirs, matcher = self._blocks(view.rows)
        blocks = [b for b in matcher.get_matching_blocks() if b.size]
        shared = sum(b.size for b in blocks)
        smaller = min(len(mine), len(theirs))
        if shared >= 0.6 * smaller:
            return True
        if self.name and self.name == view.name and shared >= max(2, 0.4 * smaller):
            return True
        # Scrolled: the end of one is the start of the other. The outermost row may be cut in half.
        for b in blocks:
            words = {matcher.b[j] for j in range(b.b, b.b + b.size) if len(matcher.b[j]) >= 6}
            down = b.a + b.size >= len(mine) - 1 and b.b <= 1
            up = b.a <= 1 and b.b + b.size >= len(theirs) - 1
            if (down or up) and b.size >= 3 and len(words) >= 2:
                return True
        return False

    # Lay a view over what is known

    def _in_line(self, rows: list[Row]) -> list[Row]:
        """The rows with the indentation that this file has. A view of the middle of a file starts further right."""
        mine, theirs, matcher = self._blocks(rows)
        moved = [
            self.lines[mine[b.a + n]].column - rows[theirs[b.b + n]].column
            for b in matcher.get_matching_blocks()
            for n in range(b.size)
        ]
        by = statistics.median(moved) if moved else 0.0
        return [replace(r, column=r.column + by) for r in rows]

    def add(self, view: View) -> None:
        self.views += 1
        self.widest = max(self.widest, len([r for r in view.rows if r.text]))
        self.name = self.name or view.name
        before = list(self.lines)
        rows = self._in_line(view.rows)
        old = self.lines
        mine, theirs, matcher = self._blocks(rows)
        steps = matcher.get_opcodes()
        out: list[Line] = []
        done = 0  # lines of `old` that are in `out`, or gone
        edited = numbered = False

        def lay(first: int, last: int, offset: int) -> None:
            """Lay rows over the lines at the same height. Rows above the first line or below the last are new."""
            nonlocal edited
            for n in range(first, last):
                place = n + offset
                if place < 0:
                    out.append(Line.of(rows[n]))
                elif place >= len(old):
                    old.append(Line.of(rows[n]))
                elif not old[place].text:
                    old[place] = Line.of(rows[n]) if rows[n].text else old[place]
                elif rows[n].text:
                    # The last line of a file is often seen while it is being typed.
                    typing = place == mine[-1] and key(rows[n].text).startswith(key(old[place].text))
                    old[place], change = _over(old[place], rows[n])
                    edited |= change and not typing

        for n, (what, a1, a2, b1, b2) in enumerate(steps):
            top, bottom = n == 0, n == len(steps) - 1
            if what == "equal":
                for a, b in zip(range(a1, a2), range(b1, b2), strict=True):
                    old[mine[a]].add(rows[theirs[b]])
                    out += old[done : mine[a]]
                    if not numbered:
                        self._number(rows, len(out) - theirs[b])
                        numbered = True
                    out.append(old[mine[a]])
                    done = mine[a] + 1
            elif top:
                lay(0, theirs[b2] if b2 > b1 else 0, mine[a2] - (theirs[b2] if b2 < len(theirs) else 0))
                self.starts = [x - len(out) for x in self.starts]
            elif bottom:
                lay(theirs[b1 - 1] + 1, len(rows), mine[a1 - 1] - theirs[b1 - 1])
            else:
                above, below = theirs[b1 - 1], theirs[b2]
                space = mine[a2] - mine[a1 - 1]
                if below - above == space:
                    lay(above + 1, below, mine[a1 - 1] - above)
                elif what != "delete" or below - above <= a2 - a1:  # with empty rows there, they were only not read
                    new = [Line.of(r) for r in rows[above + 1 : below]]
                    out += new
                    done = mine[a2]
                    edited |= what != "insert" or not all(_BRACKETS.fullmatch(x.text) for x in new)
        self.lines = out + old[done:]
        if edited and view.t - self.changed_at > BURST:
            self.revisions.append((view.t, before))
        if [x.text for x in before] != [x.text for x in self.lines]:
            self.changed_at = view.t

    def as_view(self) -> View:
        start = self.start
        rows = [
            Row(x.text, x.best or 1.0, x.unread, start + i if start else None, x.column)
            for i, x in enumerate(self.lines)
        ]
        return View(self.first, self.lang, self.name, rows)

    def doubts(self) -> list[str]:
        out = []
        for n, line in enumerate(self.lines, self.start or 1):
            text = line.text
            if not text:
                if line.unread:
                    out.append(f"Line {n} could not be read.")
                continue
            others = [
                x.strip()
                for x, weight in line.readings.items()
                if _plain(x) != _plain(text) and weight >= 0.34 * line.readings[text]
            ]
            if others:
                out.append(f"Line {n} was also read as {quoted(others[0])}.")
            elif line.best < SURE:
                out.append(f"Line {n} was hard to read.")
        return shorten(out)


def shorten(doubts: list[str]) -> list[str]:
    more = len(doubts) - MAX_DOUBTS
    return doubts if more <= 0 else [*doubts[:MAX_DOUBTS], f"{more} more places are uncertain."]


def quoted(text: str) -> str:
    return f"`{text.replace('`', chr(39))}`"


def _over(line: Line, row: Row) -> tuple[Line, bool]:
    """Lay another reading over a line. Returns the line to keep, and whether somebody changed it."""
    old, new = key(line.text), key(row.text)
    same_digits = re.findall(r"\d+", _plain(line.text)) == re.findall(r"\d+", _plain(row.text))
    if same_digits and old.startswith(new):
        return line, False  # seen while it was typed, or cut off at the edge
    if same_digits and min(line.best, row.conf) < 0.8 and SequenceMatcher(None, old, new).ratio() >= 0.85:
        line.add(row)
        return line, False
    return Line.of(row), True


def _other_kind(a: list[str], b: list[str]) -> bool:
    """Kubernetes files begin alike. Their kind tells them apart."""

    def kinds(lines: list[str]) -> set[str]:
        return {m[1] for x in lines if (m := re.match(r"\s*kind:\s*(\w+)", x))}

    one, two = kinds(a), kinds(b)
    return bool(one and two and not one & two)


def join_views(views: list[View], check: Callable[[Code], None]) -> list[Code]:
    """All files that were on screen, each once. `check` looks at the finished code, for example by parsing it."""
    files: list[ScreenFile] = []
    for view in sorted(views, key=lambda v: v.t):
        for file in files:
            if file.shows(view):
                file.add(view)
                _meet(files, file)
                break
        else:
            files.append(ScreenFile(view))
    files.sort(key=lambda f: f.first)
    out = []
    for file in files:
        parts = [f for f in files if file.name and (f.name, f.lang) == (file.name, file.lang)]
        code = Code(
            file.code(),
            file.lang,
            file.first,
            "screen",
            name=file.name,
            doubts=file.doubts(),
            history=file.history(),
            joined=file.views if len([x for x in file.lines if x.text]) > file.widest else 0,
        )
        check(code)
        if missing := _missing(file, parts):
            code.problem = missing
        out.append(code)
    return out


def _meet(files: list[ScreenFile], file: ScreenFile) -> None:
    """Two parts of a file become one when a later screenshot showed the lines between them."""
    for other in [f for f in files if f is not file]:
        first, second = (file, other) if file.first <= other.first else (other, file)
        if first.lines and first.shows(second.as_view()):
            views, widest = first.views + second.views, max(first.widest, second.widest)
            changed_at, revisions = max(first.changed_at, second.changed_at), list(first.revisions)
            first.add(second.as_view())
            first.views, first.widest, first.changed_at, first.revisions = views, widest, changed_at, revisions
            files.remove(second)
            return


def _missing(file: ScreenFile, parts: list[ScreenFile]) -> str:
    """Say which part of a file this is, when not all of it was shown."""
    if len(parts) > 1:
        ordered = sorted(parts, key=lambda f: (f.start, f.first))
        at = ordered.index(file)
        text = f"This is part {at + 1} of {len(parts)} of this file"
        if file.start:
            text += f", from line {file.start}"
        return f"{text}. No screenshot showed how the parts connect, so lines may be missing between them."
    if file.start > 1:
        return f"The screen showed this file from line {file.start}. What stands above that is missing."
    return ""
