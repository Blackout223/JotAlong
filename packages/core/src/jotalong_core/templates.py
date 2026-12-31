"""Note templates: which sections a note has, in what order, and what they are called."""

from __future__ import annotations

import tomllib
from dataclasses import dataclass, field
from pathlib import Path

HEADINGS = {
    "overview": "Overview",
    "marked": "Moments you marked",
    "concepts": "Key concepts",
    "comparisons": "Side by side",
    "topics": "Lesson notes",
    "technical": "Technical notes",
    "examples": "Practical examples",
    "relations": "How the ideas connect",
    "takeaways": "Important takeaways",
    "questions": "Revision questions",
    "practice": "Practice",
    "flashcards": "Flashcards",
    "timestamps": "Video timestamps",
    "screenshots": "Screenshots",
    "transcript": "Transcript",
}


@dataclass
class Template:
    name: str
    description: str
    sections: list[str]
    headings: dict[str, str] = field(default_factory=dict)
    # Definitions, commands and files stand at the topic they belong to, and each topic is a section of its own.
    by_topic: bool = False

    def heading(self, section: str) -> str:
        return self.headings.get(section, HEADINGS[section])


BUILT_IN = {
    "study": Template(
        "study",
        "Everything, topic by topic: explanations with their commands and screenshots, then questions.",
        [
            "overview",
            "marked",
            "takeaways",
            "comparisons",
            "concepts",
            "topics",
            "technical",
            "examples",
            "questions",
            "practice",
            "relations",
            "timestamps",
            "screenshots",
        ],
        {
            "overview": "Summary",
            "takeaways": "Must remember",
            "technical": "Commands and code",
            "examples": "Examples",
            "questions": "Test yourself",
            "relations": "Related",
        },
        by_topic=True,
    ),
    "concise": Template(
        "concise",
        "One page: overview, concepts, commands and takeaways.",
        ["overview", "marked", "concepts", "comparisons", "technical", "takeaways", "practice"],
    ),
    "revision": Template(
        "revision",
        "For exam practice: takeaways, questions and flashcards first.",
        [
            "overview",
            "takeaways",
            "questions",
            "flashcards",
            "concepts",
            "comparisons",
            "technical",
            "practice",
            "timestamps",
        ],
    ),
}

# What the page beside the video shows while the lesson is still going on.
LIVE = Template("live", "", ["marked", "comparisons", "concepts", "topics", "technical"])


def load_templates(home: Path) -> dict[str, Template]:
    """Built-in templates plus any .toml file in the templates folder. A bad file is skipped."""
    found = dict(BUILT_IN)
    for path in sorted((home / "templates").glob("*.toml")):
        try:
            raw = tomllib.loads(path.read_text("utf-8"))
            sections = [s for s in raw["sections"] if s in HEADINGS]
            headings = {k: str(v) for k, v in raw.get("headings", {}).items() if k in HEADINGS}
        except (OSError, tomllib.TOMLDecodeError, KeyError, TypeError, AttributeError):
            continue
        if sections:
            found[path.stem] = Template(
                path.stem, str(raw.get("description", "")), sections, headings, raw.get("by_topic") is True
            )
    return found
