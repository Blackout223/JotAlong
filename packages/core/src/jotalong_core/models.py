"""Plain data types passed between capture, note engines and exporters."""

from __future__ import annotations

from dataclasses import asdict, dataclass, field, fields
from typing import Any, Literal

# Where a piece of a note came from. The renderer labels everything that is not the source itself.
#   said    the instructor's words, cleaned and shortened by rules
#   screen  text read from the video picture
#   page    copied from a web page that was read
#   user    typed or marked by the person watching
#   ai      written by a model and backed by evidence in the lesson
#   extra   written by a model and NOT found in the lesson
Origin = Literal["said", "screen", "page", "user", "ai", "extra"]


@dataclass
class Cue:
    start: float
    end: float
    text: str
    source: str = "track"  # track | dom | speech | import | page


@dataclass
class Block:
    """One piece of a web page that was read, in reading order."""

    kind: str  # heading | text | item | code
    text: str
    t: float  # where it stands, in seconds of reading, so that it can be handled like the words of a video
    level: int = 0  # of a heading, or how deep an item sits
    lang: str = ""  # of code, when the page names one
    task: str = ""  # the name of the task that this belongs to, on a page that has tasks
    number: int = 0  # of that task


@dataclass
class OcrLine:
    text: str
    x: float
    y: float
    w: float
    h: float
    conf: float = 1.0


@dataclass
class Frame:
    id: int
    t: float
    path: str
    reason: str = "scene"  # scene | manual
    lines: list[OcrLine] = field(default_factory=list)
    text: str = ""


@dataclass
class Mark:
    id: int
    t: float
    kind: str  # important | note
    text: str = ""


@dataclass
class Lesson:
    id: int
    key: str
    url: str
    title: str
    course: str = ""
    number: int | None = None
    platform: str = "generic"
    duration: float | None = None
    language: str = "en"
    time_link: str = ""  # URL template holding {t}, or empty when the site has no deep links
    state: str = "watching"
    created: str = ""
    updated: str = ""
    teacher: str = ""
    reading: bool = False  # a web page that was read, not a video. Its times mean nothing to a person


@dataclass
class LessonData:
    """Everything known about one lesson. This is the only input a note engine gets."""

    lesson: Lesson
    cues: list[Cue]
    frames: list[Frame] = field(default_factory=list)
    marks: list[Mark] = field(default_factory=list)
    watched: list[tuple[float, float]] = field(default_factory=list)
    course_context: list[dict[str, Any]] = field(default_factory=list)  # earlier lessons of this course
    library: list[dict[str, Any]] = field(default_factory=list)  # lessons of other courses
    media: str = ""  # folder that the frame paths are relative to
    page: list[Block] = field(default_factory=list)  # what was read, when the lesson is a web page


@dataclass
class Item:
    text: str
    t: float | None = None
    origin: Origin = "said"
    level: int = 0  # how deep a point sits below the one before it
    term: str = ""  # what the point defines, printed in bold


@dataclass
class Concept:
    term: str
    definition: Item
    simpler: str = ""  # always labelled as added by AI


@dataclass
class Revision:
    """A file as it was until somebody changed it."""

    t: float  # when the change was seen
    code: str


@dataclass
class Code:
    code: str
    lang: str = ""
    t: float | None = None
    origin: Origin = "screen"
    explanation: str = ""  # always labelled as added by AI
    name: str = ""  # file name, when the screen showed one
    output: str = ""  # what the terminal printed after a command
    said: str = ""  # what the instructor said about a command, word for word
    said_at: float | None = None
    problem: str = ""  # why the text may be incomplete or misread
    original: str = ""  # what the screen reader returned, when a rule corrected it
    doubts: list[str] = field(default_factory=list)  # places that were hard to read, or read in two ways
    history: list[Revision] = field(default_factory=list)  # how a file looked before each change, oldest first
    joined: int = 0  # number of screenshots, when no single one showed the whole file


@dataclass
class Visual:
    """What a screenshot shows."""

    frame_id: int
    t: float
    kind: str  # terminal | code | diagram | slide | picture
    labels: list[str] = field(default_factory=list)  # text read from a diagram
    description: str = ""  # always labelled as written by AI
    links: list[list[str]] = field(default_factory=list)  # [from, label, to], as seen by an AI model


@dataclass
class Topic:
    title: str
    start: float
    end: float
    summary: Item | None = None
    points: list[Item] = field(default_factory=list)
    frame_ids: list[int] = field(default_factory=list)
    task: str = ""  # the task of a room that this is a part of


@dataclass
class Question:
    question: str
    answer: str = ""
    t: float | None = None
    origin: Origin = "said"


@dataclass
class Relation:
    a: str
    relation: str
    b: str
    origin: Origin = "ai"


@dataclass
class Comparison:
    """Similar things next to each other. Without rows, the table shows what each one is."""

    things: list[str]
    rows: list[list[str]] = field(default_factory=list)  # [aspect, one value for each thing]


@dataclass
class Practice:
    """A task to do after the lesson. Only an AI model writes these, when the person asks for one."""

    title: str
    steps: list[str]
    check: str = ""  # how to see that it worked
    needs: str = ""
    clean_up: str = ""
    costs: bool = False
    unknown: list[str] = field(default_factory=list)  # commands that the lesson never showed


@dataclass
class Scenario:
    """A situation with a choice. Only an AI model writes these, when the person asks. The first option is right."""

    question: str
    options: list[str]
    why: str = ""
    t: float | None = None


@dataclass
class Note:
    title: str
    engine: str
    made_with: str = ""  # the version of JotAlong whose rules read this lesson
    overview: list[Item] = field(default_factory=list)
    concepts: list[Concept] = field(default_factory=list)
    topics: list[Topic] = field(default_factory=list)
    commands: list[Code] = field(default_factory=list)
    snippets: list[Code] = field(default_factory=list)
    tools: list[str] = field(default_factory=list)
    examples: list[Item] = field(default_factory=list)
    takeaways: list[Item] = field(default_factory=list)
    questions: list[Question] = field(default_factory=list)
    flashcards: list[Question] = field(default_factory=list)
    relations: list[Relation] = field(default_factory=list)
    comparisons: list[Comparison] = field(default_factory=list)
    practice: Practice | None = None
    scenarios: list[Scenario] = field(default_factory=list)
    visuals: list[Visual] = field(default_factory=list)
    keywords: list[str] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)
    memory: dict[str, Any] = field(default_factory=dict)  # kept for later lessons of the course

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> Note:
        """Read a stored note, also one that an older version wrote."""
        raw = {"title": "", "engine": "rules", **data}
        note = _build(cls, raw)
        note.overview, note.examples, note.takeaways = (
            [_build(Item, x) for x in raw.get(k, [])] for k in ("overview", "examples", "takeaways")
        )
        note.commands, note.snippets = ([_code(x) for x in raw.get(k, [])] for k in ("commands", "snippets"))
        note.questions, note.flashcards = (
            [_build(Question, x) for x in raw.get(k, [])] for k in ("questions", "flashcards")
        )
        note.concepts = [
            Concept(x["term"], _build(Item, x["definition"]), x.get("simpler", "")) for x in raw.get("concepts", [])
        ]
        note.relations = [_build(Relation, x) for x in raw.get("relations", [])]
        note.comparisons = [_build(Comparison, x) for x in raw.get("comparisons", [])]
        note.practice = _build(Practice, raw["practice"]) if raw.get("practice") else None
        note.scenarios = [_build(Scenario, x) for x in raw.get("scenarios", [])]
        note.visuals = [_build(Visual, x) for x in raw.get("visuals", [])]
        note.topics = [
            _build(
                Topic,
                {
                    **x,
                    "summary": _build(Item, x["summary"]) if x.get("summary") else None,
                    "points": [_build(Item, p) for p in x.get("points", [])],
                },
            )
            for x in raw.get("topics", [])
        ]
        return note


def _code(raw: dict[str, Any]) -> Code:
    code = _build(Code, raw)
    code.history = [_build(Revision, x) for x in raw.get("history", [])]
    return code


def _build(cls: Any, raw: dict[str, Any]) -> Any:
    known = {f.name for f in fields(cls)}
    return cls(**{k: v for k, v in raw.items() if k in known})
