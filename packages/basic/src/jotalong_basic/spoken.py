"""Makes automatic captions readable: gives names their capitals, and spots lines that were cut badly.

Only captions that came without punctuation or capitals need this. No word is ever added or replaced.
"""

from __future__ import annotations

import re
from functools import cache

from jotalong_core.models import Cue
from jotalong_core.punctuate import gap_scores, never_ends
from jotalong_core.timeline import Sentence

from .vocabulary import ACRONYMS, COMMANDS, TOOLS

# Names that are also everyday words, so a lower-case one may mean something else.
_EVERYDAY = {"vault", "helm", "angular", "puppet", "bash", "git", "tableau", "pandas", "podman", "snowflake", "express"}
# A sentence that starts like this lost its beginning.
_CUT_START = re.compile(
    r"^(?:is|are|was|were|be|been|can|could|would|should|will|may|might|must|has|had|does|did|meant|means|tends?|of"
    r"|than|like|creates?|demonstrates?|(?:if we|this) (?:if|on|in|where|case where)"
    r"|which|who|whose|that(?! (?:is|was|means|will|would|can|makes|gives|way))"
    r"|at(?! (?:the|a|this|first|least))|or|yet|together|upon"
    r"|having|being|what(?! (?:is|are|does|do|you|we)\b)|represents?|appears?|happens?|comes?|goes)\b",
    re.I,
)
_CUT_END = re.compile(
    r"\b(?:yet|however|like|at the time|and now|but now|and then|as well as|also|we"
    r"|really|well|see|something like)\.?$",
    re.I,
)
_COUNTING = re.compile(r"(?:\b\d+\s+){4}|(?:\b(?:one|two|three|four|five|six|seven|eight|nine|ten)\s+){4}", re.I)
_LONGEST = 30
_JOINS = frozenset("and but so because if when while once then i it can will would should is was has".split())


def is_lower_case(cues: list[Cue]) -> bool:
    """Did these captions come without capitals?"""
    found = [w for c in cues for w in c.text.split() if w[:1].isalpha() and w.split("'")[0].lower() != "i"]
    return bool(found) and sum(w[0].isupper() for w in found) / len(found) < 0.01


@cache
def _names() -> tuple[re.Pattern[str], dict[str, str]]:
    names = {}
    for entry in TOOLS.replace("\n", "").split(";"):
        names.update({n.strip().lower(): n.strip() for n in entry.split("|") if n.strip()})
    names.update({n.lower(): n for n in ACRONYMS.split()})
    names = {low: n for low, n in names.items() if low != n and low not in _EVERYDAY}
    longest_first = "|".join(re.escape(n) for n in sorted(names, key=len, reverse=True))
    return re.compile(rf"(?<![\w./=-])(?:{longest_first})(?![\w/=+#-]|\.\w)", re.I), names


def with_capitals(text: str) -> str:
    """Write "python" as "Python" and "api" as "API". What looks like a typed command stays as it is."""
    pattern, names = _names()

    def fix(match: re.Match[str]) -> str:
        low = match.group(0).lower()
        following = text[match.end() :].split()[:1]
        before = text[: match.start()].split()[-2:]
        typed = following and following[0].strip(".,") in COMMANDS.get(low, "").split()
        return match.group(0) if typed or "install" in before or "import" in before else names[low]

    return pattern.sub(fix, text)


# "..., you're sub-sampling right": a question to the listener, not a direction.
_ASKS = re.compile(r"(?<!\bthe)(?<!\byour)(?<!\bis)(?<!\bare)(?<!\bthat's)(?<!\bit's)(?<!\bto) right(?=\.?$)", re.I)


def without_right(sentences: list[Sentence]) -> list[Sentence]:
    return [Sentence(_ASKS.sub("", s.text), s.start, s.end) for s in sentences]


def name_things(sentences: list[Sentence]) -> list[Sentence]:
    return [Sentence(with_capitals(s.text), s.start, s.end) for s in sentences]


def reads_well(text: str) -> bool:
    """Can this line stand on its own, or was it cut in the wrong place?"""
    found = text.rstrip(".").split()
    if not found or len(found) > _LONGEST or _COUNTING.search(text):
        return False
    if any([w.lower() for w in found].count(tic) > 1 for tic in ("like", "right")):
        return False
    if _CUT_START.match(text) or _CUT_END.search(text) or never_ends(found[-1]):
        return False
    # A likely sentence end in the middle means that two sentences ran together. "..., and ..." is one sentence.
    gaps = zip(gap_scores(found)[3:-3], found[4:], strict=False)
    return all(score < -1.0 or after.lower() in _JOINS for score, after in gaps)
