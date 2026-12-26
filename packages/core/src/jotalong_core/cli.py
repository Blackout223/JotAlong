"""Command line shared by both editions. Each edition passes in its own name and defaults."""

from __future__ import annotations

import argparse
import contextlib
import logging
import os
import shutil
import subprocess
import sys
import tempfile
import threading
import webbrowser
from pathlib import Path
from typing import Any

from . import __version__, backup, plugins, tools
from .config import Config, access_token, data_dir
from .models import Cue
from .net import HttpError, call
from .pipeline import Pipeline
from .startup import PORT, Startup
from .storage import Store
from .timeline import parse_subtitles


def run(prog: str, edition: str, defaults: dict[str, Any], allow_ai: bool) -> int:
    module = "jotalong_ai" if allow_ai else "jotalong_basic"  # what a shortcut starts
    parser = argparse.ArgumentParser(prog=prog, description="Study notes from the video courses you watch.")
    parser.add_argument("--version", action="version", version=f"{prog} {__version__}")
    parser.add_argument("--home", type=Path, help="where JotAlong keeps its data")
    early = argparse.ArgumentParser(add_help=False, allow_abbrev=False)
    early.add_argument("--home", type=Path)
    plugins.use_folder(early.parse_known_args()[0].home or data_dir())  # before the help names what is installed
    parser.add_argument("--debug", action="store_true", help="log more; may include text from your lessons")
    commands = parser.add_subparsers(dest="command")
    serve = commands.add_parser("start", help="start JotAlong and open the dashboard (the default)")
    serve.add_argument("--port", type=int, default=PORT)
    serve.add_argument("--no-browser", action="store_true")
    add = commands.add_parser("import", help="write a note from a video, audio or subtitle file you have")
    add.add_argument("file", type=Path)
    add.add_argument("--subtitles", type=Path, help="a .vtt or .srt file to use instead of speech to text")
    add.add_argument("--title")
    add.add_argument("--course", default="")
    add.add_argument("--number", type=int)
    practise = commands.add_parser("lab", help="write the commands and files of a lesson as a folder to practise in")
    practise.add_argument("lesson", help="its number in the address of the dashboard, or a part of its title")
    practise.add_argument("--to", type=Path, help="the new folder. It must not exist yet")
    commands.add_parser("backup", help="save everything in one file")
    back = commands.add_parser("restore", help="go back to a backup")
    back.add_argument("file", type=Path)
    commands.add_parser("doctor", help="show what is installed and what is missing")
    commands.add_parser("api", help="show the address and the key that a script needs")
    tools.add_parsers(commands)
    args = parser.parse_args()

    level = logging.DEBUG if args.debug else logging.WARNING
    logging.basicConfig(level=level, format="%(levelname)s %(message)s")
    home = args.home or data_dir()
    home.mkdir(parents=True, exist_ok=True)
    without_window(home)
    startup = Startup(module, _repeat(home), home, getattr(args, "port", PORT))
    if args.command in tools.COMMANDS:
        changes = args.command == "write" or args.command == "settings" and args.value is not None
        changes = changes or args.command == "plugins" and args.action != "list"
        if changes and is_running(home, PORT):
            print("JotAlong is running, so do this in the dashboard, or stop JotAlong first.", file=sys.stderr)
            return 1
        return tools.run(args, home, defaults, allow_ai, startup)
    if args.command == "api":
        print(f"Address  http://127.0.0.1:{PORT}/api\nKey      {access_token(home)}")
        print("Send the key as: Authorization: Bearer KEY. It opens all your notes, so keep it to yourself.")
        return 0
    if args.command == "import":
        return import_file(home, defaults, args, allow_ai)
    if args.command == "lab":
        return write_lab(home, defaults, args.lesson, args.to)
    if args.command == "backup":
        print(f"Saved {backup.create(home)}" if (home / backup.DATABASE).exists() else "There is nothing to save yet.")
        return 0
    if args.command == "restore":
        return restore(home, args.file)
    if args.command == "doctor":
        return doctor(home, defaults, allow_ai)
    return start(
        home, edition, defaults, getattr(args, "port", PORT), getattr(args, "no_browser", False), allow_ai, startup
    )


def start(
    home: Path,
    edition: str,
    defaults: dict[str, Any],
    port: int,
    no_browser: bool,
    allow_ai: bool,
    startup: Startup,
) -> int:
    import socket

    import uvicorn

    from .server import create_app

    # The token travels in the fragment, which browsers never send to a server or put in a referrer.
    url = f"http://127.0.0.1:{port}/#token={access_token(home)}"
    with socket.socket() as probe:
        if probe.connect_ex(("127.0.0.1", port)) == 0:
            if is_running(home, port):  # the shortcut was used a second time
                print(f"JotAlong runs already. Dashboard:\n  {url}")
                if not no_browser:
                    webbrowser.open(url)
                return 0
            print(f"JotAlong, or another program, already uses port {port}. Dashboard: {url}")
            return 1
    print(
        f"JotAlong ({edition[0].lower() + edition[1:]}) is running. Dashboard:\n  {url}\nPress Ctrl+C to stop.",
        flush=True,
    )
    be_polite()
    if not no_browser:
        threading.Timer(1.0, webbrowser.open, [url]).start()
    app = create_app(home, edition, port, defaults, allow_ai, startup)
    server = uvicorn.Server(uvicorn.Config(app, host="127.0.0.1", port=port, log_level="warning", access_log=False))
    app.state.stop = lambda: setattr(server, "should_exit", True)
    with contextlib.suppress(OSError):
        startup.refresh()
    server.run()
    return 0


def is_running(home: Path, port: int) -> bool:
    try:
        headers = {"Authorization": f"Bearer {access_token(home)}"}
        return "edition" in call("GET", f"http://127.0.0.1:{port}/api/status", None, headers, 5)
    except (HttpError, OSError, ValueError, TypeError):
        return False


def _repeat(home: Path) -> list[str]:
    """The options that a shortcut needs to start the same JotAlong again."""
    usual = "JOTALONG_HOME" not in os.environ and home.resolve() == data_dir().resolve()
    return [] if usual else ["--home", str(home.resolve())]


def without_window(home: Path) -> None:
    """Started by a shortcut on Windows there is no window to write to, so what goes wrong is put in a file."""
    if sys.stdout is None:
        sys.stdout = open(os.devnull, "w", encoding="utf-8")  # noqa: SIM115
    if sys.stderr is None:
        sys.stderr = open(home / "jotalong.log", "w", encoding="utf-8", buffering=1)  # noqa: SIM115


def be_polite() -> None:
    """Let the video, and everything else in front of the person, go first when the processor is busy."""
    try:
        if sys.platform == "win32":
            import ctypes

            below_normal = 0x4000
            kernel = ctypes.windll.kernel32
            kernel.GetCurrentProcess.restype = ctypes.c_void_p
            kernel.SetPriorityClass(ctypes.c_void_p(kernel.GetCurrentProcess()), below_normal)
        else:
            os.nice(5)
    except (OSError, AttributeError):
        pass  # it only works less politely


def write_lab(home: Path, defaults: dict[str, Any], wanted: str, to: Path | None) -> int:
    from . import lab

    notes = Store(home).notes()
    found = [x for x in notes if str(x[0].id) == wanted] or [x for x in notes if wanted.lower() in x[0].title.lower()]
    if len(found) != 1:
        print("No lesson with a note fits that." if not found else "Several lessons fit that:", file=sys.stderr)
        for lesson, _ in found:
            print(f"  {lesson.id}  {lesson.title}", file=sys.stderr)
        return 2
    lesson, note = found[0]
    made = lab.build_lab(lesson, note, [x for x in notes if x[0].course == lesson.course])
    if not made:
        print("This lesson showed no commands and no files.", file=sys.stderr)
        return 1
    target = to or Path(lab.folder_name(lesson))
    try:
        lab.write(lab.folder(made, lesson, note, Config(home, defaults)["timestamps"]), target)
    except FileExistsError:
        print(f"{target} exists already, so nothing was written. Name another folder with --to.", file=sys.stderr)
        return 1
    print(f"{target / 'README.md'}")
    return 0


def restore(home: Path, file: Path) -> int:
    if not file.is_file():
        print(f"There is no file {file}", file=sys.stderr)
        return 2
    import socket

    with socket.socket() as probe:
        if probe.connect_ex(("127.0.0.1", PORT)) == 0:
            print("Close JotAlong first, because its files are in use.", file=sys.stderr)
            return 1
    try:
        backup.accept(home, file)
        backup.restore_waiting(home)
    except (backup.BackupError, OSError) as error:
        print(error, file=sys.stderr)
        return 1
    print(f"Done. What was there before is in {home / 'backups'}. Start JotAlong again to see your notes.")
    return 0


def doctor(home: Path, defaults: dict[str, Any], allow_ai: bool) -> int:
    config = Config(home, defaults)
    print(f"Data folder    {home}\nNotes folder   {config.notes_dir}\nEngines        ", end="")
    print(", ".join(sorted(n for n, c in plugins.load("engines").items() if allow_ai or not c.uses_ai)))
    for group, title in (("transcribers", "Speech to text"), ("ocr", "Screen text")):
        for name, cls in sorted(plugins.load(group).items()):
            ok, message = cls.available()
            print(f"{title:<15}{name}: {'ready' if ok else message}")
    print(f"ffmpeg         {'found' if shutil.which('ffmpeg') else 'not found, needed only to import files'}")
    if allow_ai and config["provider"] in plugins.load("providers"):
        ok, message = plugins.create("providers", config["provider"], config.all()).check()
        print(f"AI model       {'ready' if ok else message}")
    return 0


def import_file(home: Path, defaults: dict[str, Any], args: argparse.Namespace, allow_ai: bool) -> int:
    file: Path = args.file
    if not file.is_file():
        print(f"There is no file {file}", file=sys.stderr)
        return 2
    store, config = Store(home), Config(home, defaults)
    pipeline = Pipeline(store, config, allow_ai)
    config._base["notes_scope"] = "full"
    lesson_id = store.open_lesson(
        {
            "key": f"file:{file.resolve()}",
            "url": file.resolve().as_uri(),
            "title": args.title or file.stem,
            "course": args.course,
            "number": args.number,
            "platform": "file",
            "language": config["language"],
        }
    )
    is_text = file.suffix.lower() in (".vtt", ".srt")
    subtitles = args.subtitles or (file if is_text else _beside(file))
    if subtitles:
        cues = parse_subtitles(subtitles.read_text("utf-8", errors="replace"))
        store.add_cues(lesson_id, cues)
    if not is_text:
        if not shutil.which("ffmpeg"):
            print("Install ffmpeg to import video or audio files.", file=sys.stderr)
            return 2
        with tempfile.TemporaryDirectory() as tmp:
            if not subtitles:
                _import_audio(file, Path(tmp), pipeline, store, lesson_id)
            _import_frames(file, Path(tmp), pipeline, lesson_id)
    pipeline.request_note(lesson_id)
    pipeline.drain()
    row = store.rows("SELECT state, message FROM lessons WHERE id = ?", lesson_id)[0]
    record = store.export_record(lesson_id, config["destination"])
    print(record["target"] if record and row["state"] == "done" else row["message"])
    if record and row["message"]:
        print(row["message"])
    return 0 if row["state"] == "done" else 1


def _beside(file: Path) -> Path | None:
    return next((p for s in (".vtt", ".srt", ".en.vtt", ".en.srt") if (p := file.with_suffix(s)).is_file()), None)


def _import_audio(file: Path, tmp: Path, pipeline: Pipeline, store: Store, lesson_id: int) -> None:
    engine = pipeline.transcriber()
    if engine is None:
        print("No subtitles and no speech engine, so only the screen text is used.", file=sys.stderr)
        return
    wav = tmp / "audio.wav"
    _ffmpeg(file, "-vn", "-ac", "1", "-ar", "16000", "-c:a", "pcm_s16le", str(wav))
    if wav.exists():
        try:
            cues = engine.transcribe(str(wav), store.lesson(lesson_id).language)
        except Exception as error:  # noqa: BLE001
            print(f"Speech recognition failed, so only the screen text is used: {error}", file=sys.stderr)
            return
        store.add_cues(lesson_id, [Cue(c.start, c.end, c.text, "speech") for c in cues])


def _import_frames(file: Path, tmp: Path, pipeline: Pipeline, lesson_id: int) -> None:
    step = 5
    picture = f"select='gte(t,selected_n*{step})',scale='min(1920,iw)':-2"
    _ffmpeg(file, "-an", "-vf", picture, "-fps_mode", "vfr", "-q:v", "3", str(tmp / "%06d.jpg"))
    for i, path in enumerate(sorted(tmp.glob("*.jpg"))):
        pipeline.add_frame(lesson_id, i * step, path.read_bytes(), "scene")


def _ffmpeg(file: Path, *args: str) -> None:
    subprocess.run(["ffmpeg", "-v", "error", "-nostdin", "-y", "-i", str(file), *args], check=False)
