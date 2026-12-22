"""Plain data types passed between capture, note engines and exporters."""

from __future__ import annotations

from dataclasses import asdict, dataclass, field
from typing import Any, Literal

# Where a piece of a note came from. The renderer labels everything that is not the source itself.
#   said    the instructor's words, lightly cleaned
#   screen  text read from the video picture
#   user    typed or marked by the person watching
#   ai      written by a model and backed by evidence in the lesson
#   extra   written by a model and NOT found in the lesson
Origin = Literal["said", "screen", "user", "ai", "extra"]


@dataclass
class Cue:
    start: float
    end: float
    text: str
    source: str = "track"  # track | dom | speech | import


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


@dataclass
class LessonData:
    """Everything known about one lesson. This is the only input a note engine gets."""

    lesson: Lesson
    cues: list[Cue]
    frames: list[Frame] = field(default_factory=list)
    marks: list[Mark] = field(default_factory=list)
    watched: list[tuple[float, float]] = field(default_factory=list)
    course_context: list[dict[str, Any]] = field(default_factory=list)
    media: str = ""  # folder that the frame paths are relative to


@dataclass
class Item:
    text: str
    t: float | None = None
    origin: Origin = "said"


@dataclass
class Concept:
    term: str
    definition: Item
    simpler: str = ""  # always labelled as added by AI


@dataclass
class Code:
    code: str
    lang: str = ""
    t: float | None = None
    origin: Origin = "screen"
    explanation: str = ""  # always labelled as added by AI


@dataclass
class Topic:
    title: str
    start: float
    end: float
    summary: Item | None = None
    points: list[Item] = field(default_factory=list)
    frame_ids: list[int] = field(default_factory=list)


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
class Note:
    title: str
    engine: str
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
    frame_notes: dict[int, str] = field(default_factory=dict)  # AI descriptions of screenshots
    keywords: list[str] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)
    memory: dict[str, Any] = field(default_factory=dict)  # kept for later lessons of the course

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)
