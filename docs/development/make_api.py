"""Writes the list of calls in api.md from the program itself: python docs/development/make_api.py"""

import re
import tempfile
from pathlib import Path

from jotalong_core.server import create_app

PAGE = Path(__file__).parent / "api.md"
START, END = "<!-- made by make_api.py -->\n", "<!-- end -->\n"
GROUPS = {
    "Lessons and notes": r"/lessons|/frames|/look|/save-missing",
    "Courses, documents and files": r"/courses|/documents|/chapters",
    "Find and learn": r"/(search|ask|library|knowledge|review|weak|scenarios|\{kind\}|exams|progress|corrections)",
    "Sending a video to JotAlong": r"/capture",
    "The program": r"/",
}


def kind_of(schema: dict, parts: dict) -> str:
    if ref := schema.get("$ref"):
        schema = parts[ref.rsplit("/", 1)[-1]]
    if options := schema.get("anyOf"):
        return " or ".join(dict.fromkeys(kind_of(x, parts) for x in options))
    if choices := schema.get("enum"):
        return " or ".join(f'"{x}"' for x in choices)
    if schema.get("type") == "array":
        inner = schema.get("items", {})
        return f"list of {{{fields(inner, parts)}}}" if "$ref" in inner else "list"
    return {"integer": "number", "boolean": "true or false", "string": "text"}.get(
        schema.get("type"), schema.get("type", "any")
    )


def fields(schema: dict, parts: dict) -> str:
    if ref := schema.get("$ref"):
        schema = parts[ref.rsplit("/", 1)[-1]]
    needed = schema.get("required", [])
    return ", ".join(
        f"`{name}`{'' if name in needed else '?'}: {kind_of(one, parts)}"
        for name, one in schema.get("properties", {}).items()
    )


def calls() -> str:
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as home:
        app = create_app(Path(home), "", 1)
        about = app.openapi()
        app.state.pipeline.store.db.close()
    parts = about["components"]["schemas"]
    groups: dict[str, list[str]] = {name: [] for name in GROUPS}
    for path, methods in about["paths"].items():
        group = next(name for name, pattern in GROUPS.items() if re.match(pattern, path.removeprefix("/api")))
        for method, one in methods.items():
            text = " ".join(one.get("description", "").split())
            asked = [
                f"`{p['name']}`{'' if p['required'] else '?'}: {kind_of(p['schema'], parts)}"
                for p in one.get("parameters", [])
                if p["in"] == "query"
            ]
            if asked:
                text += f"<br>In the address: {', '.join(asked)}"
            body = one.get("requestBody", {}).get("content", {}).get("application/json", {}).get("schema")
            if body and (sent := fields(body, parts)):
                text += f"<br>Send: {sent}"
            groups[group].append(f"| `{method.upper()} {path}` | {text.replace('|', chr(92) + '|')} |")
    return "\n".join(
        f"### {name}\n\n| Call | What it does |\n| --- | --- |\n" + "\n".join(rows) + "\n"
        for name, rows in groups.items()
    )


def page() -> str:
    before, _, rest = PAGE.read_text("utf-8").partition(START)
    return f"{before}{START}\n{calls()}\n{END}{rest.partition(END)[2]}"


if __name__ == "__main__":
    PAGE.write_text(page(), "utf-8", newline="\n")
