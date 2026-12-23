"""Find where sentences end in captions that have no punctuation, as many automatic captions do.

Every gap between two words gets a score: how well the word before it ends a sentence, and how well the words
after it start one. The best set of gaps for the whole text is chosen, with a mild wish for sentences of a
normal length. The words and weights come from counting how sentences start and end in recorded tutorials.
"""

from __future__ import annotations

_SUBJECT = set(
    """i i'm i'll i've i'd we we're we'll we've you you're you'll you've it it's it'll he she they they're this that
that's these those there there's here here's what what's let's""".split()
)
# Words that nearly always lead on to another word, so no sentence ends with them.
_CLINGS = set(
    """a an the my your our its their his her every each some any another i we you're we're i'm they're he's she's it's
that's there's what's i've we've you've they've i'll we'll you'll it'll let's let and or but because if when while
whether which who whose than as of to for from with into by at about between through without within during using
like is are was were be been being am has had have does did can could will would should may might must very really
just also only quite simply actually basically super more most less kind sort bunch lot called want wants need gonna
going able trying where how why so not no don't doesn't didn't can't won't isn't aren't wasn't get
gets make makes give gives put keep whole entire actual certain different first second next last same other""".split()
)
_WEAK_CLINGS = {"in", "on", "do", "that", "this", "these", "those", "they", "he", "she", "you", "then", "again", "up"}
_ENDS = set(
    """cool right ok okay together else true itself yet fine sense here today yes works well simple time stuff results
yeah nice done before better happens there already anymore though correct possible them later now too it""".split()
)
_OPENERS = {
    "however": 4.0, "ok": 3.6, "so": 3.4, "okay": 3.2, "alright": 3.2, "yeah": 2.6, "oh": 2.4, "now": 2.4, "but": 2.2,
    "yes": 2.2, "and": 1.6, "let's": 1.6, "i'll": 1.6, "i'm": 1.4, "i've": 1.4, "remember": 1.2, "that's": 1.0,
    "it's": 1.0, "i": 1.0, "there's": 1.0, "let": 1.0, "we've": 0.8, "we'll": 0.8, "if": 0.8, "maybe": 0.8,
    "we're": 0.7, "once": 0.6, "they're": 0.6, "sometimes": 0.6, "today": 0.6, "first": 0.4, "what": 0.3, "we": 0.3,
    "when": 0.3, "this": 0.3, "there": 0.3, "you'll": 0.2, "to": -2.0, "of": -4.0, "than": -4.0, "or": -1.5,
}  # fmt: skip
_FRONT = {"so", "and", "but", "now", "okay", "ok", "then", "because"}
_AFTER_FRONT = _SUBJECT | {"if", "the", "in", "as", "now", "then", "when", "for", "to", "yeah", "therefore", "again"}
_PAIRS = {
    ("all", "right"): 3.8, ("thank", "you"): 2.8, ("for", "example"): 1.0, ("of", "course"): 1.0, ("you", "can"): 0.6,
    ("and", "then"): 1.0, ("so", "that"): -1.8, ("first", "of"): 1.5, ("in", "this"): 0.5, ("you", "should"): 1.0,
    ("make", "sure"): 1.0, ("don't", "forget"): 2.0, ("as", "you"): 0.6, ("by", "the"): 0.5, ("a", "lot"): -1.0,
}  # fmt: skip
_BASE = -1.2


def _gap(words: list[str], i: int) -> float:
    """How likely a sentence ends after word i."""
    before, after = words[i], words[i + 1]
    then = words[i + 2] if i + 2 < len(words) else ""
    score = _BASE + _OPENERS.get(after, -0.9)
    score += -3.5 if before in _CLINGS else -1.0 if before in _WEAK_CLINGS else 1.2 if before in _ENDS else 0.4
    if after in _FRONT:
        score += 1.0 if then in _AFTER_FRONT else -1.5
    return score + _PAIRS.get((after, then), 0.0)


def gap_scores(words: list[str]) -> list[float]:
    """For each gap between two words, how likely a sentence ends there. Above zero is likely."""
    plain = [w.lower().strip("\"'.,") for w in words]
    return [_gap(plain, i) for i in range(len(plain) - 1)]


def never_ends(word: str) -> bool:
    """Does this word always lead on to another one?"""
    return word.lower().strip("\"'.,") in _CLINGS


def _length(n: int) -> float:
    if n < 4:
        return -2.5
    if n > 28:
        return -0.12 * (n - 28)
    return 0.0


def sentence_ends(words: list[str], pauses: list[float], longest: int = 45) -> set[int]:
    """Positions of the words that end a sentence. `pauses` holds the silence after each word in seconds."""
    if not words:
        return set()
    plain = [w.lower().strip("\"'.,") for w in words]
    best = [0.0]
    back = [0]
    for end in range(1, len(words) + 1):
        gap = 0.0
        if end < len(words):
            gap = _gap(plain, end - 1) + (4.0 if pauses[end - 1] > 0.9 else 1.0 if pauses[end - 1] > 0.4 else 0.0)
        options = [(best[start] + _length(end - start), start) for start in range(max(0, end - longest), end)]
        value, start = max(options)
        best.append(value + gap)
        back.append(start)
    ends = set()
    at = len(words)
    while at:
        ends.add(at - 1)
        at = back[at]
    return ends
