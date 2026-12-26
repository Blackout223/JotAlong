"""The commands for people who like a terminal, and for scripts. `cli.py` starts them.

They work on the stored data directly, so JotAlong does not have to run. With `--json` the answer is meant for a
program, and stays the same within version 1.
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

from . import ask, health, plugins
from .config import Config
from .documents.shelf import DocumentError, Shelf
from .exporters.base import ExportError, safe_name
from .models_here import Models
from .pipeline import NoteError, Pipeline
from .startup import LOGIN, MENU, Startup
from .storage import Store
from .timeline import stamp

LISTS = {"list", "search", "ask", "plugins", "models", "check"}  # these know --json


class Refused(Exception):
    """Printed as it is, and the command ends with 1."""


def add_parsers(commands: Any) -> None:
    def add(name: str, about: str) -> argparse.ArgumentParser:
        made = commands.add_parser(name, help=about, description=f"{about[0].upper()}{about[1:]}.")
        if name in LISTS:
            made.add_argument("--json", action="store_true", help="write the answer as JSON, for a script")
        return made

    lesson = "its number in the address of the dashboard, or a part of its title"
    course = "a part of the name of the course"
    formats = ", ".join(sorted(plugins.load("formats")))

    add("list", "show your lessons").add_argument("--course", default="", help=course)
    add("show", "print the note of a lesson as Markdown").add_argument("lesson", help=lesson)
    add("search", "find words in notes, transcripts, code and screens").add_argument("words", nargs="+")
    question = add("ask", "find the parts of your notes that answer a question")
    question.add_argument("question", nargs="+")
    question.add_argument("--course", default="", help=course)
    add("write", "write the note of a lesson again").add_argument("lesson", help=lesson)
    export = add("export", "write the note of a lesson into a file")
    export.add_argument("lesson", help=lesson)
    document = add("document", "write a document about a whole course into a file")
    document.add_argument("course", help=course)
    document.add_argument("kind", help=", ".join(sorted(plugins.load("documents"))))
    document.add_argument("--update", action="store_true", help="first renew the chapters whose notes changed")
    for one in (export, document):
        one.add_argument("--as", dest="format", default="html", help=f"one of: {formats}. The default is html")
        one.add_argument("--to", type=Path, help="the new file. It must not exist yet")
    setting = add("settings", "show the settings, or change one")
    setting.add_argument("key", nargs="?", help="for a plugin: group.name.key")
    setting.add_argument("value", nargs="?")
    plugin = add("plugins", "show every installed part, add a plugin or remove one")
    plugin.add_argument("action", nargs="?", choices=["list", "add", "remove"], default="list")
    plugin.add_argument("package", nargs="?", default="", help="a folder, a file, an address, or a name on pypi.org")
    model = add("models", "show the AI models on this computer, download one or remove one")
    model.add_argument("action", nargs="?", choices=["list", "get", "remove"], default="list")
    model.add_argument("name", nargs="?", default="")
    add("check", "look whether the stored data is whole").add_argument(
        "--repair", action="store_true", help="put right what can be put right without deleting anything"
    )
    short = add("shortcut", "add JotAlong to your programs, or start it with the computer")
    short.add_argument("--login", action="store_true", help="start with the computer, in the background")
    short.add_argument("--remove", action="store_true")


def run(args: argparse.Namespace, home: Path, defaults: dict[str, Any], allow_ai: bool, startup: Startup) -> int:
    here = Here(home, Config(home, defaults), allow_ai, startup)
    try:
        return COMMANDS[args.command](here, args) or 0
    except (Refused, NoteError, DocumentError, ExportError, plugins.PluginError) as error:
        print(error, file=sys.stderr)
        return 1
    except OSError as error:
        print(error.strerror or error, file=sys.stderr)
        return 1


class Here:
    def __init__(self, home: Path, config: Config, allow_ai: bool, startup: Startup) -> None:
        self.config, self.allow_ai, self.startup = config, allow_ai, startup
        self.store = Store(home)
        self.pipeline = Pipeline(self.store, config, allow_ai)

    def lesson(self, wanted: str) -> dict[str, Any]:
        rows = self.store.lessons()
        found = [x for x in rows if str(x["id"]) == wanted] or [x for x in rows if wanted.lower() in x["title"].lower()]
        return _only(found, "lesson", "title")

    def course(self, wanted: str) -> dict[str, Any]:
        rows = self.store.courses()
        found = [x for x in rows if x["name"].lower() == wanted.lower()]
        return _only(found or [x for x in rows if wanted.lower() in x["name"].lower()], "course", "name")


def _only(found: list[dict[str, Any]], what: str, name: str) -> dict[str, Any]:
    if len(found) == 1:
        return found[0]
    if not found:
        raise Refused(f"No {what} fits that.")
    raise Refused(f"Several {what}s fit that:\n" + "\n".join(f"  {x['id']}  {x[name]}" for x in found))


def _json(data: Any) -> None:
    print(json.dumps(data, indent=2, ensure_ascii=False))


def _list(here: Here, args: argparse.Namespace) -> None:
    keys = ("id", "course", "number", "title", "state", "platform", "updated")
    course = here.course(args.course)["name"] if args.course else None
    rows = [{k: x[k] for k in keys} for x in here.store.lessons() if course is None or x["course"] == course]
    rows.sort(key=lambda x: (x["course"] or "~", x["number"] is None, x["number"] or 0, x["id"]))
    if args.json:
        return _json(rows)
    last = None
    for row in rows:
        if row["course"] != last:
            last = row["course"]
            print(last or "Other lessons")
        number = f"{row['number']}. " if row["number"] is not None else ""
        print(f"  {row['id']:>4}  {number}{row['title']}" + ("" if row["state"] == "done" else f"  ({row['state']})"))
    if not rows:
        print("There are no lessons yet.")
    return None


def _show(here: Here, args: argparse.Namespace) -> None:
    note = here.store.note(here.lesson(args.lesson)["id"])
    if not note:
        raise Refused("This lesson has no note yet.")
    print(note["markdown"], end="")


def _search(here: Here, args: argparse.Namespace) -> None:
    found = here.store.find(" ".join(args.words))
    if args.json:
        return _json(found)
    for x in found:
        when = f" at {stamp(x['t'])}" if x.get("t") is not None else ""
        text = " ".join(str(x.get("snippet") or x.get("text") or "").replace("\x02", "").replace("\x03", "").split())
        print(f"{x['title']}{when}\n  {text}")
    if not found:
        print("Nothing found.")
    return None


def _ask(here: Here, args: argparse.Namespace) -> None:
    question = " ".join(args.question)
    parts, _ = here.pipeline.find(question, here.course(args.course)["id"] if args.course else None)
    found = ask.to_dicts(parts)
    if args.json:
        return _json(found)
    for x in found[:5]:
        when = f" at {stamp(x['t'])}" if x.get("t") is not None else ""
        print(f"{x['title']}{when}\n  {' '.join(x['text'].split())}")
    if not found:
        print("Your notes have nothing about this.")
    return None


def _write(here: Here, args: argparse.Namespace) -> int:
    lesson = here.lesson(args.lesson)
    if lesson.get("edited"):
        raise Refused("You edited this note. Write it again on its page in the dashboard, which asks you first.")
    here.pipeline.request_note(lesson["id"])
    here.pipeline.drain()
    row = here.store.rows("SELECT state, message FROM lessons WHERE id = ?", lesson["id"])[0]
    print(row["message"] or f"The note of {lesson['title']} is ready.")
    return 0 if row["state"] == "done" else 1


def _to_file(here: Here, made: Any, wanted: str, to: Path | None) -> None:
    if wanted not in plugins.load("formats"):
        raise Refused(f"There is no format called {wanted}. Choose one of: {', '.join(plugins.load('formats'))}")
    writer = plugins.create("formats", wanted, here.config.all())
    target = to or Path(f"{safe_name(made.title)}{writer.suffix}")
    if target.exists():
        raise Refused(f"{target} exists already, so nothing was written. Name another file with --to.")
    writer.write(made, target)
    print(target)


def _export(here: Here, args: argparse.Namespace) -> None:
    made = Shelf(here.store, here.config, here.allow_ai).lesson(here.lesson(args.lesson)["id"])
    _to_file(here, made, args.format, args.to)


def _document(here: Here, args: argparse.Namespace) -> None:
    shelf = Shelf(here.store, here.config, here.allow_ai)
    number = shelf.make(here.course(args.course)["id"], args.kind)
    if args.update:
        done = shelf.catch_up(number)
        if done["kept"]:
            print(f"Chapters you changed, and that stayed as they are: {done['kept']}", file=sys.stderr)
    elif any(c["state"] != "fresh" for c in shelf.view(number)["chapters"]):
        print("Your notes changed since this was written. Use --update to renew it.", file=sys.stderr)
    _to_file(here, shelf.finished(number), args.format, args.to)


def _settings(here: Here, args: argparse.Namespace) -> None:
    values = here.config.public()
    for plugin in plugins.overview(here.config.all()):
        values |= {f"{plugin['group']}.{plugin['name']}.{f['key']}": f["value"] for f in plugin["fields"]}
    if args.key is None:
        for key, value in values.items():
            print(f"{key} = {value}")
        return
    if args.key not in values:
        raise Refused(f"There is no setting called {args.key}.")
    if args.value is None:
        print(values[args.key])
        return
    value: Any = args.value
    known = values[args.key]
    if isinstance(known, bool):
        if value.lower() not in ("true", "false", "on", "off", "yes", "no"):
            raise Refused("Use on or off for this setting.")
        value = value.lower() in ("true", "on", "yes")
    elif isinstance(known, int):
        if not value.lstrip("-").isdigit():
            raise Refused("This setting is a number.")
        value = int(value)
    try:
        if "." in args.key:
            group, name, key = args.key.split(".", 2)
            here.config.update_plugin(group, name, {key: value})
        else:
            here.config.update({args.key: value})
    except ValueError as error:
        raise Refused(str(error)) from None
    print("Saved.")


def _plugins(here: Here, args: argparse.Namespace) -> None:
    if args.action != "list":
        if not args.package:
            raise Refused("Name the package of the plugin.")
        folder = plugins.use_folder(here.store.home)
        if args.action == "remove":
            plugins.remove(folder, args.package)
            print(f"{args.package} is removed.")
        else:
            print("A plugin is a program, and can do all that you can do on this computer.", file=sys.stderr)
            new = plugins.add(folder, args.package)
            print(f"Added: {', '.join(new)}" if new else "It is there already, in the newest version.")
            for p in plugins.overview(here.config.all()):
                if p["package"] in new:
                    print(f"  {p['label']} ({p['group']}.{p['name']}){'' if p['ready'] else ': ' + p['message']}")
        return None
    found = [p for p in plugins.overview(here.config.all()) if here.allow_ai or p["package"] != "jotalong-ai"]
    if args.json:
        return _json(found)
    for p in found:
        state = "ready" if p["ready"] else p["message"]
        print(f"{p['group'] + '.' + p['name']:<32} {p['package']} {p['version']}  {state}")
    return None


def _models(here: Here, args: argparse.Namespace) -> int | None:
    if not here.allow_ai:
        raise Refused("This is JotAlong without AI. Models belong to jotalong-ai.")
    models = Models(here.config)
    if args.action == "list":
        found = models.overview()
        if found["problem"]:
            raise Refused(found["problem"])
        if args.json:
            return _json(found["installed"])
        for x in found["installed"]:
            print(f"{x['name']:<30} {x['size'] / 1e9:.1f} GB")
        if not found["installed"]:
            print("No model is downloaded yet. For example: jotalong-ai models get qwen3.5:4b")
        return None
    if not args.name:
        raise Refused("Name a model, for example qwen3.5:4b.")
    if args.action == "remove":
        models.remove(args.name)
        print(f"{args.name} is removed.")
        return None
    return models.download_now(args.name)


def _check(here: Here, args: argparse.Namespace) -> int:
    if args.repair:
        print(f"Put back into the search: {health.repair(here.store)}", file=sys.stderr)
    found = health.check(here.store)
    if args.json:
        _json({"problems": found, "speed": health.speed(here.store)})
    else:
        print("\n".join(x["text"] for x in found) or "Everything is whole.")
        if any(x["repair"] for x in found):
            print("Use --repair to put the search right.")
        for x in health.speed(here.store):
            each = "" if x["for_each_minute"] is None else f", {x['for_each_minute']} s for each minute of video"
            print(f"{x['work']}: {x['seconds']} s{each}")
    return 1 if found else 0


def _shortcut(here: Here, args: argparse.Namespace) -> None:
    here.startup.set(LOGIN if args.login else MENU, not args.remove)
    print("Removed." if args.remove else "JotAlong starts with this computer now." if args.login else "Added.")


COMMANDS = {
    "list": _list,
    "show": _show,
    "search": _search,
    "ask": _ask,
    "write": _write,
    "export": _export,
    "document": _document,
    "settings": _settings,
    "plugins": _plugins,
    "models": _models,
    "check": _check,
    "shortcut": _shortcut,
}
