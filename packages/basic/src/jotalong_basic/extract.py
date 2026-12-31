"""Rules that find definitions, commands, code, examples and advice in what was said and shown."""

from __future__ import annotations

import ast
import json
import re
from collections.abc import Iterable
from dataclasses import dataclass, replace
from difflib import SequenceMatcher

from jotalong_core.media import layout_rows, layout_text
from jotalong_core.models import Code, Concept, Frame, Item
from jotalong_core.timeline import Sentence

from .files import READABLE, SURE, Row, View, join_views, quoted, screen_rows, shorten
from .text import clean_sentence, content_stems, find_tools, stem, words
from .vocabulary import COMMANDS, SCREEN_COMMANDS, STOPWORDS

# Definitions

_TERM = r"(?P<term>(?:(?:an?|the) )?[A-Za-z][\w+#./-]*(?: [A-Za-z][\w+#./-]*){0,3}?)"
_DEFINITIONS = [
    re.compile(rf"^{_TERM},? (?:which )?stands for (?P<body>.+)", re.I),
    re.compile(
        rf"^{_TERM} (?:is|are) (?:basically |simply |just |essentially |also )?"
        r"(?P<body>(?:an?|the|one of|called|defined as|used (?:to|for)|responsible for|anything|where|how|what) .+)",
        re.I,
    ),
    re.compile(
        rf"^{_TERM} (?P<body>(?:refers? to|means?|allows? (?:you|us)|lets? (?:you|us)|enables? (?:you|us)|"
        r"acts? as|consists? of|provides?|represents?|contains?|defines?|specif(?:y|ies)) .+)",
        re.I,
    ),
    re.compile(
        rf"^{_TERM} (?P<body>(?:opens?|asks?|limits?|creates?|keeps?|exposes?|controls?|runs?|stores?|manages?"
        r"|checks?|protects?|encrypts?|connects?|routes?|sits?|returns?|holds?|handles?) .+)",
        re.I,
    ),
    re.compile(
        r"^(?:this|that|it)(?:'s| is) (?:called|known as|what we call) (?P<term>[\w -]{3,40}),? (?P<body>.+)", re.I
    ),
]
# "Phishing is an attack that ..." explains a term even if the lesson says it once. "The door is ..." does not.
_CLASSIC = re.compile(r"^(?:an?|the|any|anything)(?: [\w-]+){0,5}? (?:that|which|who|where|in which) ", re.I)
_TERM_STARTS = frozenset({"least", "zero", "single"})  # least privilege, zero trust, single sign-on
_BAD_TERM = frozenset(
    """it this that there these those here what which who he she they we you i one ones thing things everything
something reason point idea goal problem question answer first second third next last way part name
command example case result other others difference both all each some most and but so because if when
where how why then following purpose time day word lot kind file output line value step advantage benefit""".split()
)


_ADDRESS = re.compile(r"\w\.(?:com|org|net|io|co|gov|edu|uk|dev|example)\b|@|//", re.I)
_ADVERB = re.compile(
    r" (?:fundamentally|really|actually|basically|simply|just|also|essentially|always|usually|then|now)$", re.I
)
# "... the TF, which is the term frequency": a definition inside a longer sentence.
_ASIDE = re.compile(
    r"\b(?:called|the|an?|using|use|as|and) (?P<term>[A-Za-z][\w+#./-]*(?: [A-Za-z][\w+#./-]*){0,2}),? which "
    r"(?P<body>(?:is (?:basically |simply |just |essentially )?(?:an?|the)|stands for|means) [^,]+)",
    re.I,
)
# "..., and a merge is a process that ...": the same, after a joining word.
_LATER = re.compile(
    r"(?:,|\b(?:and|but|so|because|where)) (?=an? [\w-]+(?: [\w-]+)? is (?:basically |simply |just )?an? )", re.I
)


# "We refer to this as smishing, which is ..." and "..., known as vishing, or voice phishing, where ..."
_NAME = r"(?P<term>[A-Za-z][\w-]*(?: [A-Za-z][\w-]*){0,2}?)"
_NAMED = re.compile(
    r"\b(?:refer(?:red)? to|categori[sz]ed?|describe|known?|classif(?:y|ied)) (?:[\w' -]+? )?as (?:an? )?"
    rf"{_NAME}(?P<other>,? or (?:an? |the )?[\w -]{{3,40}})?,? (?:where|which (?:is|means)|when) (?P<body>.+)",
    re.I,
)
# "We also have composition, which is taking several characters and merging them."
_WE_HAVE = re.compile(rf"^(?:we|you) (?:also |then )?have {_NAME}, which is (?P<body>(?:an? |\w+ing ).+)", re.I)
# "We call this typosquatting." names what the sentence before it described.
_NAMES_LAST = re.compile(
    r"^(?:(?:this|that|it)(?:'s| is| would be) (?:called|known as|referred to as|what we call)"
    rf"|(?:we|people|you|they)(?:'d| would)? (?:also |often )?(?:call|refer to) (?:this|that|it)(?: as)?) (?:an? )?{_NAME}\.?$",
    re.I,
)


def _named(text: str, before: str) -> tuple[str, str] | None:
    """A term and its definition, when the sentence gives a name to what it describes."""
    if match := _NAMED.search(text):
        body = re.sub(r", which .*\bthis\b.*", "", match["body"].rstrip("."))
        term, definition = match["term"], f"{match['term']}{match['other'] or ''}: {body}"
    elif match := _WE_HAVE.match(text):
        term, definition = match["term"], f"{match['term']}: {match['body'].rstrip('.')}"
    elif (match := _NAMES_LAST.match(text)) and 7 <= len(before.split()) <= 45 and not before.endswith("?"):
        if re.match(r"(?:it|this|that|they|he|she|these|those)\b", before, re.I) or re.search(r"\b(?:I|my)\b", before):
            return None
        term, definition = match["term"], f"{match['term']}: {before.rstrip('.')}"
    else:
        return None
    tokens = [w.lower() for w in words(term)]
    if not tokens or any(t in STOPWORDS or t in _BAD_TERM for t in tokens) or len(definition.split()) < 6:
        return None
    return term[0].upper() + term[1:], definition[0].upper() + definition[1:]


def _clauses(text: str) -> list[str]:
    """The sentence, then any parts of it that could define a term by themselves."""
    out = [text]
    asides = [m for m in _ASIDE.finditer(text) if not re.search(r"\bthis\b", m["body"], re.I)]
    out += [f"{m['term']} {m['body']}".rstrip(".") + "." for m in asides]
    out += [text[m.end() :] for m in _LATER.finditer(text)]
    return out


def find_concepts(
    sentences: list[Sentence], keywords: list[str], limit: int = 12, known: Iterable[str] = ()
) -> list[Concept]:
    """Sentences that define a term. A definition of a lesson keyword outranks any other.

    `known` holds terms that other lessons explained, so a second explanation is worth keeping too.
    """
    explained = {tuple(stem(w) for w in words(k)) for k in known}
    important = {tuple(stem(w) for w in words(k)) for k in keywords}
    important_words = {w for k in important for w in k}
    found: list[tuple[float, Concept]] = []
    for position, sentence in enumerate(sentences):
        whole = clean_sentence(sentence.text)
        before = clean_sentence(sentences[position - 1].text) if position else ""
        if named := _named(whole, before):
            found.append((3.0, Concept(named[0], Item(named[1], sentence.start))))
            continue
        for text in [] if whole.endswith("?") else _clauses(whole):
            if len(text.split()) < 5:
                continue
            for strength, pattern in zip((3, 2, 1.2, 0.3, 2), _DEFINITIONS, strict=True):
                match = pattern.match(text)
                if not match:
                    continue
                term = re.sub(r"^(?:an?|the) ", "", match["term"], flags=re.I)
                term = _ADVERB.sub("", term.strip(" ,"))
                tokens = [w.lower() for w in words(term)]
                if not tokens or tokens[0] in _BAD_TERM or len(match["body"].split()) < 3:
                    break
                if _ADDRESS.search(term) or re.search(r"\bI\b", text):
                    break
                if any(t in STOPWORDS - _TERM_STARTS for t in (tokens[0], tokens[-1])) and term not in find_tools(term):
                    break
                key = tuple(stem(w) for w in tokens)
                if key in important:
                    strength += 2
                elif important_words & set(key):
                    strength += 1
                elif key in explained:
                    strength += 0.5
                elif _CLASSIC.match(match["body"]) and not text.lower().startswith("the "):
                    pass
                elif not (find_tools(term) or term[:1].isupper() and term[1:] != term[1:].lower()):
                    strength -= 1
                if _deictic(text):
                    strength -= 1.5
                if strength >= 1.5:
                    shown = term if any(c.isupper() for c in term[1:]) else term[:1].upper() + term[1:]
                    found.append(
                        (
                            strength - position / len(sentences) * 0.5,
                            Concept(shown, Item(clean_sentence(text), sentence.start)),
                        )
                    )
                break
    best: dict[tuple[str, ...], tuple[float, Concept]] = {}
    for score, concept in found:
        key = tuple(stem(w) for w in words(concept.term))
        if key not in best or score > best[key][0]:
            best[key] = (score, concept)
    top = sorted(best.values(), key=lambda x: -x[0])[:limit]
    return sorted((c for _, c in top), key=lambda c: c.definition.t or 0)


_DEICTIC = re.compile(
    r"\b(?:as you can see|over here|right here|this one|that one|click|scroll|on (?:the|your|my) screen|down below"
    r"|up here|down here|this guy|on the (?:left|right))\b",
    re.I,
)
INTRO = re.compile(
    r"\b(?:in this (?:video|lesson|lecture|section|module|tutorial|course)|(?:today|here),? we(?:'|’)?(?:re| are|ll| will)"
    r"|we(?:'|’)?(?:re| are) going to (?:learn|talk|look|cover|discuss|see|build|explore|create)"
    r"|we(?:'|’)?(?:ll| will) (?:learn|talk about|look at|cover|discuss|explore|build)|you(?:'|’)?(?:ll| will) (?:learn|be able))\b",
    re.I,
)
_CHATTER = re.compile(
    r"\b(?:subscribe|like button|comment section|welcome (?:back|to)|see you (?:in|next|there)|thanks? (?:you )?for"
    r"|my name is|hit the bell|leave a (?:comment|review)|in the (?:next|previous) (?:video|lesson|lecture|section)"
    r"|pause the video|in the description|(?:our|my|the) (?:previous|next|last) (?:video|lesson)|sponsor|patreon|hello(?: and| everyone)|don't worry)\b",
    re.I,
)


def _deictic(text: str) -> bool:
    return bool(_DEICTIC.search(text))


# "Make sure you can do that", "I'm just going to call mine api": true at that moment, useless in notes.
_VAGUE = re.compile(
    r"\b(?:(?:do|did|doing|done|try|see|avoid|change|leave|run|call|put|use|like|with|about|of) (?:that|this|it)[.,]?$"
    r"|(?:do|avoid|change|leave|fix|skip) (?:that|this|it)\b|this here|that here|in here|(?:is|are|was) here\b"
    r"|I(?:'m| am) (?:just |now |actually |also )?(?:going|gonna|using|calling|doing|typing|not)|I(?:'ve| have) (?:already|got|just)"
    r"|I (?:just|don't|didn't|think|guess|want|wanted|already)\b|(?:we|you) (?:can )?(?:just )?see\b|let me\b"
    r"|(?:isn't|not) (?:too |particularly |that |really |very )*(?:important|necessary|relevant)|(?:let's|to) (?:just )?go ahead"
    r"|(?:we|you) (?:can )?(?:just )?go ahead|would typically|whoops|oops|sign up)\b",
    re.I,
)


def is_vague(text: str) -> bool:
    """Does the line only make sense at the moment it is said?"""
    return bool(_VAGUE.search(text)) or len(set(content_stems(text))) < 3


def is_chatter(text: str) -> bool:
    return bool(_CHATTER.search(text))


# Examples and advice

_EXAMPLE = re.compile(
    r"\b(?:for example|for instance|let(?:'|’)?s (?:say|imagine|suppose|assume)|imagine|suppose|say you (?:have|want)"
    r"|in the real world|real[- ]world|in practice|a (?:good|common|typical|classic|simple) example|think of (?:it|this)"
    r"|such as when|use case|analogy)\b",
    re.I,
)
_ADVICE = [
    (
        3.0,
        re.compile(
            r"\b(?:best practices?|(?:always|never) (?!mind)\w+|(?:very|really|super|most) important|key takeaway"
            r"|on the exam|for the exam|exam tip|remember (?:that|this|,)|keep in mind|the key (?:point|thing|idea)"
            r"|don(?:'|’)?t forget|make sure (?:that )?(?:you|to))\b",
            re.I,
        ),
    ),
    (
        1.8,
        re.compile(
            r"\b(?:important(?:ly)?|you (?:should|must|have to|need to)|avoid|recommended?|by default|cannot|can only"
            r"|the (?:main|biggest) (?:difference|advantage|benefit|reason)|be careful|common mistake|rule of thumb"
            r"|to (?:recap|summari[sz]e)|in (?:summary|short)|note that|instead of)\b",
            re.I,
        ),
    ),
]


# "For example, this is the login page", "For instance, they could ...": clear only while you watch.
_ABOUT_ELSEWHERE = re.compile(
    r"^(?:for (?:example|instance),? )(?:this|that|here|they|he|she|it|these|those)\b|\bmy (?:last|first|own) \w+", re.I
)


def find_examples(sentences: list[Sentence], limit: int = 6) -> list[Item]:
    out: list[Item] = []
    i = 0
    while i < len(sentences) and len(out) < limit:
        text = sentences[i].text
        if _EXAMPLE.search(text) and not is_chatter(text):
            parts = [clean_sentence(text)]
            # A lead-in such as "Let's say you run a shop." needs the next sentence to make sense.
            if len(text.split()) < 16 and i + 1 < len(sentences):
                parts.append(clean_sentence(sentences[i + 1].text))
            whole = " ".join(parts)
            if len(whole.split()) >= 8 and not _deictic(whole) and not _ABOUT_ELSEWHERE.search(whole):
                out.append(Item(" ".join(parts), sentences[i].start))
                i += len(parts) - 1
        i += 1
    return out


def advice_score(text: str) -> float:
    return next((score for score, pattern in _ADVICE if pattern.search(text)), 0.0)


# Commands and code

_PROMPT = re.compile(
    r"^(?:\(\w[\w.-]*\)\s*)?(?:[\w.-]+@[\w.-]+[:\s]?\s?[~/\w.\-]*\s?[$#%>]|PS [A-Z]:[^>]*>|[~/][\w/.-]*\s?[$#]|[$❯➜>])\s*(?=\S)"
)
# In some terminal fonts "-l app=web" is read as "-1 app=web". No tool takes -1 before a key=value pair.
_ONE_FOR_L = re.compile(r"(?<=\s)-1(?=\s+[A-Za-z][\w./-]*=\S)")
# An option's gap can be read as an underscore: "apply_-f_file.yaml".
_GAP = re.compile(r"\s*_(?=--?[a-z])|(?<=[\s_]-[a-z])_(?=\w)")
_LANGS = {"python": "python", "python3": "python"}


def is_prompt(line: str) -> bool:
    """Does this line start with a shell prompt and hold something typed after it?"""
    line = line.strip()
    return _PROMPT.sub("", line) != line


def screen_command(line: str) -> str:
    """The command in a line of screen text, or an empty string. Two mistakes that text recognition makes are undone."""
    return _command(_ONE_FOR_L.sub("-l", _GAP.sub(" ", line.strip())))


def as_read(line: str) -> str:
    """The same command without those corrections."""
    return _PROMPT.sub("", line.strip()).strip()


def _command(line: str) -> str:
    bare = _PROMPT.sub("", line).strip()
    prompted = bare != line
    parts = bare.split()
    if len(parts) < 2 and not (prompted and parts):
        return ""
    first = parts[0]
    if first == "sudo" and len(parts) > 1:
        first = parts[1]
    if first not in SCREEN_COMMANDS:
        return bare if re.match(r"\./[\w./-]+", first) else ""
    if prompted:
        return bare
    known = COMMANDS.get(first)
    following = parts[parts.index(first) + 1] if parts.index(first) + 1 < len(parts) else ""
    if known and following in known.split():
        return bare
    # Without a prompt or a known subcommand, ask for something a sentence would not have.
    return bare if re.search(r"\s--?\w|[/|=]|\.\w{1,4}\b", bare) and not bare.endswith(".") else ""


_RESOURCES = (
    r"pods?|deployments?|services?|svc|nodes?|namespaces?|secrets?|configmaps?|replicasets?|ingress|events"
    r"|containers?|images?|instances|buckets|users|status|undo|all"
)


def spoken_commands(sentence: Sentence) -> list[Code]:
    out = []
    tokens = re.findall(r"[\w./:=-]+", sentence.text.rstrip(".?!"))
    low = [t.lower() for t in tokens]
    for i, token in enumerate(low[:-1]):
        if token in COMMANDS and low[i + 1] in COMMANDS[token].split():
            parts = [token, low[i + 1]]
            # Follow on only while the words still look like arguments.
            for word in tokens[i + 2 : i + 7]:
                if word.lower() in STOPWORDS or not re.fullmatch(
                    r"-{1,2}[\w-]+|[\w-]+[./:=][\w./:=-]+|" + _RESOURCES, word
                ):
                    break
                parts.append(word)
            out.append(Code(" ".join(parts), "bash", sentence.start, "said"))
    return out


def find_commands(sentences: list[Sentence], frames: list[Frame], limit: int = 30) -> list[Code]:
    commands: list[Code] = []
    for frame in sorted(frames, key=lambda f: f.t):
        for line in frame.lines:
            if line.conf >= 0.6 and (text := screen_command(line.text)):
                read = as_read(line.text)
                doubts = ["This was hard to read."] if line.conf < SURE else []
                original = read if read != text else ""
                commands.append(Code(text, "bash", frame.t, "screen", original=original, doubts=doubts))
    commands = _with_output(_merge_typing(commands), frames)
    seen = [_squash(c.code) for c in commands]
    for sentence in sentences:
        for command in spoken_commands(sentence):
            flat = _squash(command.code)
            if not any(flat in s or s in flat for s in seen):
                seen.append(flat)
                commands.append(command)
    commands = sorted(commands[:limit], key=lambda c: c.t or 0)
    return [_with_words(c, sentences) for c in commands]


_EXPLAINS = re.compile(
    r"\b(?:shows?|lists?|creates?|tells?|gives?|lets?|starts?|stops?|runs?|removes?|deletes?|prints?|checks?|installs?|adds?"
    r"|downloads?|uploads?|sends?|opens?|returns?|scans?|finds?|applies|apply|updates?|changes?|makes?|builds?|copies"
    r"|connects?|means|will|so that|because|to (?:see|get|make|check|find|create|list))\b",
    re.I,
)


def _with_words(command: Code, sentences: list[Sentence]) -> Code:
    """Add the sentence in which the instructor explains the command, if one is close to it."""
    if command.origin not in ("screen", "page") or command.t is None:
        return command
    program, *rest = [w for w in re.findall(r"[A-Za-z][\w-]+", command.code) if w != "sudo"] or [""]
    parts = {stem(w.lower()) for w in rest if len(w) > 2}
    best, chosen = 0.0, None
    for sentence in sentences:
        away = sentence.start - command.t
        text = clean_sentence(sentence.text)
        if not -45 <= away <= 25 or not 6 <= len(text.split()) <= 40 or text.endswith("?") or is_chatter(text):
            continue
        if INTRO.search(text):
            continue
        said = {stem(w) for w in words(text)}
        shared = len(parts & said)
        named = stem(program.lower()) in said
        if not _EXPLAINS.search(text) or not (shared >= 2 or named and (shared or not parts)):
            continue
        score = shared + named - abs(away) / 60 - 0.5 * is_vague(text)
        if score > best:
            best, chosen = score, Item(text, sentence.start)
    return replace(command, said=chosen.text, said_at=chosen.t) if chosen else command


MAX_OUTPUT = 15


def _with_output(commands: list[Code], frames: list[Frame]) -> list[Code]:
    """Add what the terminal printed below each command, up to the next prompt."""
    printed: dict[str, list[str]] = {}
    for frame in frames:
        current: str | None = None
        block: list[str] = []
        for line in [*layout_text([x for x in frame.lines if x.conf >= 0.5]), None]:
            if line is None or is_prompt(line):
                if current and len(block) > len(printed.get(current, [])):
                    printed[current] = block
                current = _squash(screen_command(line)) if line else None
                block = []
            elif current:
                block.append(line)
    out = []
    for command in commands:
        lines = printed.get(_squash(command.code), [])
        text = _dedent(lines[:MAX_OUTPUT]) if lines else ""
        if len(lines) > MAX_OUTPUT:
            text += f"\n... {len(lines) - MAX_OUTPUT} more lines in the screenshot"
        out.append(replace(command, output=text))
    return out


def _squash(text: str) -> str:
    return re.sub(r"\s+", "", text).lower()


def _merge_typing(commands: list[Code]) -> list[Code]:
    """A command is captured several times while it is typed. Keep the finished one, once."""
    out: list[Code] = []
    for command in commands:
        flat = _squash(command.code)
        for i, other in enumerate(out):
            old = _squash(other.code)
            if old == flat:
                if not command.doubts:  # read well this time
                    other.doubts = [d for d in other.doubts if d.startswith("Also")]
                _also_read(other, command)
                break
            if old.startswith(flat):
                break
            if flat.startswith(old) and (command.t or 0) - (other.t or 0) < 90:
                out[i] = replace(command, t=other.t)
                break
            # Same length and nearly equal: one OCR misreading, not two commands. Digits must agree.
            same_digits = re.findall(r"\d+", old) == re.findall(r"\d+", flat)
            if same_digits and len(flat) > 12 and SequenceMatcher(None, old, flat).ratio() > 0.94:
                _also_read(other, command)
                break
        else:
            out.append(command)
    for command in out:
        command.doubts = shorten(command.doubts)
    return out


def _also_read(kept: Code, other: Code) -> None:
    """Keep the second reading for the person to compare, because the rules cannot know which one is right."""
    doubt = f"Also read as {quoted(other.code)}."
    if re.sub(r"\s", "", kept.code) != re.sub(r"\s", "", other.code) and doubt not in kept.doubts:
        kept.doubts.append(doubt)


@dataclass
class _Kind:
    lang: str
    line: re.Pattern[str]


_KINDS = [
    _Kind("dockerfile", re.compile(r"\s*(?:FROM|RUN|CMD|COPY|ADD|WORKDIR|EXPOSE|ENV|ENTRYPOINT|USER|ARG|VOLUME)\s+\S")),
    _Kind(
        "hcl",
        re.compile(
            r"\s*(?:(?:resource|provider|variable|module|output|data|terraform|locals)\b.*\{|[\w.]+\s*=\s*\S.*|\}\s*)$"
        ),
    ),
    _Kind(
        "python",
        re.compile(
            r"\s*(?:def \w+\(|class \w+|from [\w.]+ import|import \w+|if .+:$|elif .+:$|else:$|for .+ in .+:|while .+:$|return\b"
            r"|print\(|with .+:$|try:$|except\b.*:$|@\w+|[\w.\[\]'\"]+\s*[-+]?=\s*\S|[\w.]+\(.*\)?$|#)"
        ),
    ),
    _Kind(
        "javascript",
        re.compile(
            r"\s*(?:(?:const|let|var)\s+[\w{\[]|function\b|import .+ from|export\b|.*=>|.*[;{}]\s*$|return\b|//)"
        ),
    ),
    _Kind(
        "sql",
        re.compile(
            r"\s*(?:SELECT|FROM|WHERE|INSERT INTO|UPDATE|DELETE FROM|CREATE TABLE|JOIN|GROUP BY|ORDER BY|VALUES)\b"
        ),
    ),
    _Kind("json", re.compile(r'\s*(?:[{}\[\]],?|"[^"]*"\s*:\s*.+|"[^"]*",?)\s*$')),
    _Kind("yaml", re.compile(r"\s*(?:- )?[\w.\"'/-]+:(?:\s+\S.*)?$|\s*- \S+$|---$|\s*#")),
]
# One line that only this language has. It keeps prose and menus from being taken for code.
_PROOF = {
    "dockerfile": re.compile(r"^FROM \S+", re.M),
    "hcl": re.compile(r"^\s*(?:resource|provider|variable|module|output|data|terraform|locals)\b.*\{", re.M),
    "python": re.compile(r"^\s*(?:def \w+\(.*|class \w+.*:|from [\w.]+ import .+|import \w+.*|for .+ in .+:)$", re.M),
    "javascript": re.compile(r"^\s*(?:const|let|var|function)\s+[\w{\[]|=>", re.M),
    "sql": re.compile(r"^\s*(?:SELECT\b|INSERT INTO|CREATE TABLE|UPDATE \w+)", re.M),
    "json": re.compile(r'^\s*"[^"]+"\s*:', re.M),
    "yaml": re.compile(r"^\s*(?:- )?[\w-]+:(?:\s+[\w\"'/.-]+)?$", re.M),
}


_FILES = {
    "yaml": r"[\w.-]+\.ya?ml",
    "json": r"[\w.-]+\.json",
    "python": r"[\w.-]+\.py",
    "javascript": r"[\w.-]+\.(?:jsx?|tsx?|mjs)",
    "hcl": r"[\w.-]+\.(?:tf|hcl|tfvars)",
    "sql": r"[\w.-]+\.sql",
    "bash": r"[\w.-]+\.sh",
    "dockerfile": r"(?:[\w-]+\.)?Dockerfile(?:\.\w+)?",
}
_SHEBANG = re.compile(r"^\s*#!\s*/\S*(?:bin/|env )(?:ba|z|k|da)?sh\b")


def _file_name(lines: list[str], lang: str) -> str:
    """The file name in a tab or title bar, or in a command such as "cat deployment.yaml".

    Several names, as in a list of files, say nothing about which one is open.
    """
    name = _FILES.get(lang)
    if not name:
        return ""
    alone: list[str] = []
    for line in lines:
        if match := re.search(rf"\b(?:cat|vim?|nano|less|code) (?:\S*/)?({name})\b", line):
            return match[1]
        if match := re.fullmatch(rf"\W*(?:\S+ )?({name})\W*\w?", line.strip()):
            alone.append(match[1])
    return alone[0] if len(set(alone)) == 1 else ""


def _parse_yaml(code: str) -> None:
    import yaml  # comes with the ocr extra

    try:
        list(yaml.compose_all(code, Loader=yaml.SafeLoader))
    except yaml.YAMLError as error:
        raise ValueError(str(error)) from None


_PARSERS = {"json": ("JSON", json.loads), "python": ("Python", ast.parse), "yaml": ("YAML", _parse_yaml)}


def code_problem(code: str, lang: str) -> str:
    """Parse the code. What does not parse was cut off by the edge of the screen, or misread."""
    if lang not in _PARSERS:
        return ""
    label, parse = _PARSERS[lang]
    try:
        parse(code)
    except ImportError:
        return ""
    except (ValueError, SyntaxError):
        return f"This is not complete, valid {label}. The screen may show only part of it, or a character was misread."
    return ""


def close_json(code: str) -> str:
    """Add the brackets that are missing around JSON, or return nothing if that does not make it whole.

    Text recognition often skips a line that holds a single bracket. Nothing else is added or changed.
    """
    lines = code.split("\n")
    if code.lstrip()[:1] == '"':
        lines = ["{", *("  " + x for x in lines)]
    open_at: list[tuple[str, str]] = []
    for line in lines:
        margin = line[: len(line) - len(line.lstrip())]
        for mark in re.sub(r'"(?:\\.|[^"\\])*"', "", line):
            if mark in "{[":
                open_at.append(("}" if mark == "{" else "]", margin))
            elif mark in "}]" and (not open_at or open_at.pop()[0] != mark):
                return ""
    whole = "\n".join(lines + [margin + mark for mark, margin in reversed(open_at)])
    try:
        json.loads(whole)
    except ValueError:
        return ""
    return whole


def find_snippets(frames: list[Frame], limit: int = 8) -> list[Code]:
    """Files and blocks of code on screen. What several screenshots show of one file is joined."""
    views = [v for f in frames if (v := _view(f))]
    return join_views(views, _check)[:limit]


def _check(code: Code) -> None:
    code.problem = code_problem(code.code, code.lang)
    if code.problem and code.lang == "json" and (whole := close_json(code.code)):
        code.original, code.code = code.code, whole
        code.problem = "Brackets that could not be read from the screen were added. If the file goes on below, that part is missing."


def _view(frame: Frame) -> View | None:
    """The code on one screenshot, or nothing."""
    rows, numbered = screen_rows(frame)
    lines = [r.text for r in rows]
    around = [x.text for x in layout_rows([x for x in frame.lines if x.conf >= READABLE])]
    first = next((i for i, x in enumerate(lines) if _SHEBANG.match(x)), None)
    if first is not None and len([x for x in lines[first:] if x]) >= 3:
        return View(frame.t, "bash", _file_name(around, "bash"), _trim(rows[first:]))
    best: tuple[int, str, int, int] | None = None
    for kind in _KINDS:
        start, end, size = _longest_run(lines, kind.line)
        if size < 3 or not _PROOF[kind.lang].search("\n".join(lines[start:end])):
            continue
        if best is None or size > best[0]:
            best = (size, kind.lang, start, end)
    if best is None:
        return None
    size, lang, start, end = best
    # With line numbers down the side, all of it is the file, also the lines that look like nothing.
    if numbered and size >= 0.5 * len([x for x in lines if x]):
        start, end = 0, len(rows)
    return View(frame.t, lang, _file_name(around, lang), _trim(rows[start:end]))


def _trim(rows: list[Row]) -> list[Row]:
    filled = [i for i, r in enumerate(rows) if r.text]
    return rows[filled[0] : filled[-1] + 1]


def _longest_run(lines: list[str], pattern: re.Pattern[str]) -> tuple[int, int, int]:
    """Where the longest stretch of lines like this begins and ends, and how many lines it has. Blank ones may be in it."""
    best = (0, 0, 0)
    start = size = 0
    for i, line in enumerate(lines):
        if line.strip() and pattern.match(line) and not screen_command(line):
            start = i if not size else start
            size += 1
            best = max(best, (start, i + 1, size), key=lambda x: x[2])
        elif line.strip():
            size = 0
    return best


def _dedent(lines: list[str]) -> str:
    margin = min(len(x) - len(x.lstrip()) for x in lines)
    return "\n".join(x[margin:].rstrip() for x in lines)


def distinct(items: list[Item], threshold: float = 0.7) -> list[Item]:
    """Drop items that say the same thing as an earlier one."""
    out: list[Item] = []
    bags: list[set[str]] = []
    for item in items:
        bag = set(content_stems(item.text))
        if bag and any(len(bag & b) / min(len(bag), len(b)) > threshold for b in bags if b):
            continue
        out.append(item)
        bags.append(bag)
    return out
