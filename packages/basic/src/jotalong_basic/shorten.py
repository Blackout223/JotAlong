"""Turn a spoken sentence into the line someone would write down.

Words are taken out: asides, talk about the video, "we can usually". The rest stays as it was said, except for
a few fixed swaps with the same meaning ("in order to" becomes "to"). When no rule fits, nothing changes.
"""

from __future__ import annotations

import re

_LONG = 22

_DOING = (
    r"(?=(?:check|use|create|add|set|run|choose|select|configure|define|combine|write|build|send|store|limit|block"
    r"|filter|test|verify|install|remove|restrict|monitor|encrypt|scan|open|copy|share|call|pass|put|apply|avoid)\b)"
)
_LOOKED = r"(?:noticed?|saw|see|seen|mentioned|said|discussed|talked about|know|learned|remember)"
_RULES: list[tuple[re.Pattern[str], str]] = [
    (re.compile(pattern, re.I), new)
    for pattern, new in [
        # Asides
        (r", (?:of course|in fact|obviously|actually|again), (?=(?:is|are|was|were|has|have|can|will)\b)", " "),
        (
            r", (?:in fact|of course|obviously|actually|again|by the way|if you will|so to speak"
            r"|as (?:I|we) (?:said|mentioned)),",
            ",",
        ),
        (r"\b(?:what(?:'s| is) (?:called|known as)|what we call|something called|a thing called) ", ""),
        (r"\bin order to\b", "to"),
        (r"\bwhether or not\b", "whether"),
        (r"\b(is|are) going to (?!an? |the |this |that |my |your |our |their )(?=[a-z]+ )", "will "),
        # What was done in the video, not what is true
        (
            r",? (?:but|and|so) (?:for the purposes? of|in (?:my|our) case|for this (?:demo|example|video))"
            r"\b[^.]*\b(?:I|I'm|we|my)\b[^.]*",
            "",
        ),
        (rf"^(?:as|like) (?:we|you|i)(?:'ve| have| can|'ll)? (?:just |already |also )?{_LOOKED}\b[^,]{{0,60}}, ", ""),
        (r"^if you (?:look|listen) (?:closely|carefully|at (?:this|it))[^,]{0,30}, ", ""),
        (r"^(?:what )?(?:we|you) can (?:also |clearly )?(?:see|notice) (?:here )?(?:is )?that ", ""),
        (r"^(?:the (?:idea|point|thing) (?:here )?is that|(?:remember|note|keep in mind)(?: that|,)) ", ""),
        (r"^(?:for those of you (?:that|who) [^,]{3,30}|in other words|like the title (?:already )?says), ", ""),
        (r"^(?:in )?here,? (?=(?:we|you|it|they)\b)", ""),
        (
            r"(?<!\b(?:from|with|over|into|like))(?<!\b(?:and|for))(?<!\b(?:in|on|at|to|up|is|or|of))"
            r"(?: right)? here(?=\.?$)",
            "",
        ),
        # Who does it
        (
            r"^(?:all|what|the (?:first|next|last|only|final) (?:thing|step|bit)) (?:that )?(?:we|you|I)"
            r"(?:'re| are|'ll| will)? (?:just |then |now |really )?"
            r"(?:going to |gonna |need to |want to |can |have to |like to )?"
            r"(?:do|doing)"
            r"(?: (?:here|now|next|first|then|with (?:this|that)))* is (?:we )?(?:just |to |going to )*(?=[a-z]{3,} )",
            "",
        ),
        (
            r"^((?:[^,]{3,40}, )?)we(?:'re| are)? (?:just |then |now |also |essentially |actually |basically )*"
            r"(?:going to|gonna|need to|want to|have to) (?:just |then |also |now )*"
            r"(?!be |have |get |see |look |do |talk |cover |learn |discuss |know |go |start )(?=[a-z]{3,} )",
            r"\1",
        ),
        (
            r"^(?:as a|it(?:'s| is) (?:always )?a|a) (?:good |general )?best practice,?(?: is)?,? (?:to )?"
            r"(?:(?:you|we) (?:should|would|want to|will) )?",
            "Best practice: ",
        ),
        (r"^(?:you|we) (?:should|would|want to|need to|must) (?=(?:always|never) )", ""),
        (rf"^(?:you|we) should {_DOING}", ""),
        (rf"^(?:you|we) can (?:also |usually |often |then |even |simply |easily )?{_DOING}", ""),
        (
            r"^(?:this|it|they|these)(?:'s|'re| is| are) ((?:(?:usually|often|commonly|typically|sometimes|mostly"
            r"|generally|always) )?(?!called|supposed|need|interest|excit|relat)("
            r"?:\w{3,}ed|done|made|given|found|sent|built|written"
            r"|known) (?:as|by|for|from|in|into|on|over|through|to|with|when|at|using|inside)\b)",
            r"\1",
        ),
    ]
]
# "Someone with access to my email could ...": true for the reader too.
_MINE = re.compile(r"\b(access to|from|into|in|through) my(?= (?:e-?mail|account|computer|phone|bank|data)\b)", re.I)
_WHAT_IF = re.compile(r"\b(?:could|can|might|would|if)\b", re.I)
_STRESS = re.compile(r"\b(?:obviously|actually|certainly|honestly|really|of course),? (?=\w)", re.I)
_NOT = re.compile(r"\b(?:not|never|no|cannot)\b|n't\b", re.I)  # "not really" is not the same as "not"
_LEAD_EXAMPLE = re.compile(r"^(?:and |so )?(?:for (?:example|instance)|as an example),? ", re.I)
_JOINT = re.compile(
    r", (?=(?:but(?! (?:also|rather))|so(?! (?:that|much|many))|because|otherwise|unless|although)\b)", re.I
)
_TAIL = re.compile(r", (?=(?:which|where)\b[^,]+$)", re.I)


def shorten(text: str, example: bool = False) -> str:
    """The sentence in note form. Without a full stop, unless it is more than one sentence."""
    out = _LEAD_EXAMPLE.sub("", text) if example else text
    for pattern, new in _RULES:
        out = pattern.sub(new, out)
    if _WHAT_IF.search(out) and not re.search(r"\bI\b", out):
        out = _MINE.sub(r"\1 your", out)
    if not _NOT.search(out):
        out = _STRESS.sub("", out)
    out = re.sub(r"\s+", " ", out).strip(" ,")
    if len(out.split()) < 4:
        out = text
    if out != text and re.match(r"[a-z]+(?:'[a-z]+)?(?:[ ,:]|$)", out):
        out = out[0].upper() + out[1:]
    return out[:-1] if out.endswith(".") and not re.search(r"[.?!] |\.\.\.$|\b[a-z]\.[a-z]\.$|etc\.$", out) else out


def split_long(text: str) -> list[str]:
    """A long sentence as a point and the point below it, cut at "but", "so" or "because". No word is lost."""
    found = text.split()
    if len(found) <= _LONG or re.search(r"[.?!] ", text):
        return [text]
    cuts = [m for p in (_JOINT, _TAIL) for m in p.finditer(text)]
    cuts = [m for m in cuts if len(text[: m.start()].split()) >= 6 and len(text[m.end() :].split()) >= 4]
    if not cuts:
        return [text]
    cut = min(cuts, key=lambda m: abs(m.start() - len(text) / 2))
    rest = text[cut.end() :]
    return [text[: cut.start()], rest[0].upper() + rest[1:]]
