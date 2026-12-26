"""Turns the Markdown that JotAlong writes into one HTML page that needs nothing else.

The same small dialect as `web/markdown.js`. Every character that came from a video is escaped, the page holds no
script, and its policy forbids any. So text on a screen in a lesson can never run when somebody opens the file.
"""

from __future__ import annotations

import base64
import re
from collections.abc import Callable
from html import escape

from .base import Finished

_INLINE = re.compile(
    r"\\([\\<\[\]*#>+.\-])|(`+)(.+?)\2|\*\*(.+?)\*\*|(?<![\w*])\*(?!\s)(.+?)(?<!\s)\*(?!\*)"
    r"|!\[([^\]]*)\]\(([^)\s]+)\)|\[((?:\\.|[^\]\\])+)\]\(([^)\s]+)\)"
)
_BLOCK = re.compile(r"#{1,6} |>|`{3}|\s*[-*] |\d+\. |\| ")
_LIST = re.compile(r"(\s*)(?:[-*]|\d+\.) (.*)")

Address = Callable[[str], str]


class Page:
    """`picture` and `link` turn an address in the Markdown into one for the page, or into nothing."""

    def __init__(self, picture: Address, link: Address) -> None:
        self.picture, self.link = picture, link

    def inline(self, text: str) -> str:
        out, at = [], 0
        while m := _INLINE.search(text, at):
            out.append(escape(text[at : m.start()]))
            escaped, _, code, bold, italic, alt, source, label, address = m.groups()
            if escaped:
                out.append(escape(escaped))
            elif code:
                out.append(f"<code>{escape(code)}</code>")
            elif bold:
                out.append(f"<strong>{self.inline(bold)}</strong>")
            elif italic:
                out.append(f"<em>{self.inline(italic)}</em>")
            elif source:
                found = self.picture(source)
                out.append(f'<img src="{escape(found)}" alt="{escape(alt)}">' if found else escape(alt))
            else:
                found = self.link(address)
                inner = self.inline(label)
                out.append(f'<a href="{escape(found)}">{inner}</a>' if found else inner)
            at = m.end()
        return "".join(out) + escape(text[at:])

    def render(self, source: str) -> str:
        lines, out, i = source.split("\n"), [], 0
        while i < len(lines):
            line = lines[i]
            if not line.strip():
                i += 1
            elif fence := re.match(r"(`{3,})", line):
                body = []
                i += 1
                while i < len(lines) and not lines[i].startswith(fence[1]):
                    body.append(lines[i])
                    i += 1
                i += 1
                out.append(f"<pre><code>{escape(chr(10).join(body))}</code></pre>")
            elif heading := re.match(r"(#{1,6})\s+(.*)", line):
                level = len(heading[1])
                out.append(f"<h{level}>{self.inline(heading[2])}</h{level}>")
                i += 1
            elif line.startswith(">"):
                body = []
                while i < len(lines) and lines[i].startswith(">"):
                    body.append(re.sub(r"^> ?", "", lines[i]))
                    i += 1
                out.append(self._box(body))
            elif line.startswith("| ") and i + 1 < len(lines) and re.fullmatch(r"\|( --- \|)+", lines[i + 1]):
                head = self._cells(line, "th")
                i += 2
                rows = []
                while i < len(lines) and lines[i].startswith("| "):
                    rows.append(self._cells(lines[i], "td"))
                    i += 1
                out.append(f"<table><thead>{head}</thead><tbody>{''.join(rows)}</tbody></table>")
            elif _LIST.match(line):
                items = []
                while i < len(lines) and (found := _LIST.match(lines[i])):
                    items.append((len(found[1]), found[2], bool(re.match(r"\s*\d", lines[i]))))
                    i += 1
                out.append(self._list(items))
            else:
                body = [line]
                i += 1
                while i < len(lines) and lines[i].strip() and not _BLOCK.match(lines[i]):
                    body.append(lines[i])
                    i += 1
                out.append(f"<p>{self.inline(' '.join(body))}</p>")
        return "\n".join(out)

    def _box(self, body: list[str]) -> str:
        callout = re.match(r"\[!(\w+)\]([-+]?) ?(.*)", body[0])
        if not callout:
            return f"<blockquote>{self.render(chr(10).join(body))}</blockquote>"
        title, inner = self.inline(callout[3]), self.render("\n".join(body[1:]))
        # What is folded on a screen is open on paper, so an answer is never lost there.
        return f'<aside class="{escape(callout[1])}"><p><strong>{title}</strong></p>{inner}</aside>'

    def _cells(self, row: str, tag: str) -> str:
        cells = re.split(r"(?<!\\)\|", row.strip()[1:-1])
        texts = [self.inline(c.strip().replace("\\|", "|")) for c in cells]
        return "<tr>" + "".join(f"<{tag}>{x}</{tag}>" for x in texts) + "</tr>"

    def _list(self, items: list[tuple[int, str, bool]]) -> str:
        """Nested by how far an item is moved in."""
        out, tag = [], "ol" if items[0][2] else "ul"
        level, i = items[0][0], 0
        while i < len(items):
            _, text, _ = items[i]
            i += 1
            inner = []
            while i < len(items) and items[i][0] > level:
                inner.append(items[i])
                i += 1
            out.append(f"<li>{self.inline(text)}{self._list(inner) if inner else ''}</li>")
        return f"<{tag}>{''.join(out)}</{tag}>"


STYLE = """
:root{color-scheme:light dark;--paper:light-dark(#fff,#161917);--ink:light-dark(#1d2421,#e8e6de);
--soft:light-dark(#5a645f,#a0a9a3);--line:light-dark(#dcd8cb,#333a35);--accent:light-dark(#1f5c4a,#7cc4a9);
--wash:light-dark(#f1f5f1,#22302a)}
*{box-sizing:border-box}
body{max-width:46rem;margin:0 auto;padding:3rem 1.25rem 6rem;background:var(--paper);color:var(--ink);
font:16px/1.6 system-ui,sans-serif;overflow-wrap:break-word}
h1{font-size:2.1rem;line-height:1.2}h2{margin:3.5rem 0 .8rem;font-size:1.55rem;line-height:1.25}
h3{margin:2rem 0 .5rem;font-size:1.2rem}h4{margin:1.5rem 0 .4rem;font-size:1.02rem}h5,h6{margin:1.2rem 0 .3rem;
font-size:1rem}
a{color:var(--accent)}img{display:block;max-width:100%;max-height:22rem;border:1px solid var(--line);border-radius:6px}
code{padding:1px 4px;border-radius:4px;background:var(--wash);font:.88em ui-monospace,Consolas,monospace}
pre{padding:.8rem 1rem;border:1px solid var(--line);border-radius:8px;background:var(--wash);
white-space:pre-wrap;line-height:1.5}
pre code{padding:0;background:none}
aside,blockquote{margin:.8rem 0;padding:.6rem 1rem;border-left:3px solid var(--accent);background:var(--wash)}
aside p,blockquote p{margin:.25rem 0}
table{width:100%;margin:1rem 0;border-collapse:collapse;font-size:.94rem}
th,td{padding:.45rem .7rem;border:1px solid var(--line);text-align:left;vertical-align:top;overflow-wrap:anywhere}
th{background:var(--wash)}nav ul{padding:0;list-style:none}nav li{margin:.2rem 0}
@media print{:root{color-scheme:light}body{max-width:none;padding:0;font-size:10.5pt}
section.chapter+section.chapter{break-before:page}h2,h3,h4,h5{break-after:avoid}img,aside,tr{break-inside:avoid}
a{color:inherit;text-decoration-color:var(--line)}}
@page{margin:18mm 17mm}
"""
POLICY = "default-src 'none'; img-src data:; style-src 'unsafe-inline'; base-uri 'none'; form-action 'none'"


def page(document: Finished) -> str:
    """The whole document as one file, with its pictures inside."""

    def picture(address: str) -> str:
        file = document.pictures.get(int(address[6:])) if re.fullmatch(r"frame:\d+", address) else None
        return f"data:image/jpeg;base64,{base64.b64encode(file.read_bytes()).decode()}" if file else ""

    ids = {c.key: f"c{n}" for n, c in enumerate(document.chapters, 1)}

    def link(address: str) -> str:
        if lesson := re.fullmatch(r"lesson:(\d+)", address):
            if chapter := ids.get(address):
                return f"#{chapter}"
            known = document.lessons.get(int(lesson[1]))
            return known.url if known and known.url.startswith(("http://", "https://")) else ""
        return address if re.match(r"https?://", address) else ""

    made = Page(picture, link)
    chapters = []
    for chapter in document.chapters:
        heading = f"<h2>{escape(chapter.title)}</h2>\n" if chapter.title else ""
        chapters.append(
            f'<section class="{"chapter" if heading else "note"}" id="{ids[chapter.key]}">\n'
            f"{heading}{made.render(chapter.text)}\n</section>"
        )
    contents = "".join(f'<li><a href="#{ids[c.key]}">{escape(c.title)}</a></li>' for c in document.chapters if c.title)
    title = escape(document.title)
    return (
        f'<!doctype html>\n<html lang="en">\n<head>\n<meta charset="utf-8">\n'
        f'<meta http-equiv="Content-Security-Policy" content="{POLICY}">\n'
        f'<meta name="viewport" content="width=device-width, initial-scale=1">\n<title>{title}</title>\n'
        f"<style>{STYLE}</style>\n</head>\n<body>\n<h1>{title}</h1>\n"
        + (f"<nav><ul>{contents}</ul></nav>\n" if contents else "")
        + "\n".join(chapters)
        + "\n</body>\n</html>\n"
    )
