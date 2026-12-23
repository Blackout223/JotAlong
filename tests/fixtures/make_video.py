"""Build the test lesson as a real video: spoken audio (espeak-ng), slides, and WebVTT captions."""

from __future__ import annotations

import subprocess
import sys
import wave
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

sys.path.insert(0, str(Path(__file__).parent))
from lesson_script import SCRIPT, SLIDES  # noqa: E402

FONTS = {  # Linux, Windows, Mac
    "mono": ("DejaVuSansMono.ttf", "consola.ttf", "Menlo.ttc"),
    "sans": ("DejaVuSans.ttf", "arial.ttf", "Arial.ttf"),
    "bold": ("DejaVuSans-Bold.ttf", "arialbd.ttf", "Arial Bold.ttf"),
}
SIZE = (1280, 720)


def font(style: str, size: int) -> ImageFont.FreeTypeFont:
    for name in FONTS[style]:
        try:
            return ImageFont.truetype(name, size)
        except OSError:
            continue
    raise OSError(f"None of these fonts is installed: {FONTS[style]}")


def draw(key: str, path: Path) -> None:
    kind, title, lines = SLIDES[key]
    dark = kind != "slide"
    image = Image.new("RGB", SIZE, "#1e1e2e" if dark else "white")
    pen = ImageDraw.Draw(image)
    if dark:
        mono = font("mono", 24)
        if title:
            pen.text((40, 16), title, font=mono, fill="#9399b2")
        for i, line in enumerate(lines):
            pen.text((40, 64 + i * 36), line, font=mono, fill="#cdd6f4")
    else:
        pen.text((80, 60), title, font=font("bold", 60), fill="#1a365d")
        for i, line in enumerate(lines):
            pen.text((110, 220 + i * 80), line, font=font("sans", 34), fill="#222")
    image.save(path)


def stamp(t: float) -> str:
    return f"{int(t // 3600):02d}:{int(t // 60 % 60):02d}:{t % 60:06.3f}"


def build(folder: Path) -> tuple[Path, Path]:
    folder.mkdir(parents=True, exist_ok=True)
    video, vtt = folder / "lesson.webm", folder / "lesson.vtt"
    if video.exists():
        return video, vtt
    t, cues, shots, sound = 0.0, ["WEBVTT\n"], [], bytearray()
    for i, (key, text) in enumerate(SCRIPT):
        wav = folder / f"{i}.wav"
        subprocess.run(["espeak-ng", "-s", "150", "-w", str(wav), text], check=True)
        with wave.open(str(wav)) as w:
            rate, frames = w.getframerate(), w.readframes(w.getnframes())
        wav.unlink()
        frames += b"\0\0" * int(rate * 0.35)
        length = len(frames) / 2 / rate
        cues.append(f"{stamp(t)} --> {stamp(t + length - 0.35)}\n{text}\n")
        if not shots or shots[-1][0] != key:
            shots.append([key, 0.0])
        shots[-1][1] += length
        sound += frames
        t += length
    vtt.write_text("\n".join(cues), "utf-8")
    with wave.open(str(folder / "all.wav"), "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(rate)
        w.writeframes(bytes(sound))
    listing = []
    for key, length in shots:
        draw(key, folder / f"{key}.png")
        listing.append(f"file '{key}.png'\nduration {length:.3f}")
    (folder / "slides.txt").write_text("\n".join(listing) + f"\nfile '{shots[-1][0]}.png'\n")
    subprocess.run(
        [
            "ffmpeg",
            "-v",
            "error",
            "-y",
            "-f",
            "concat",
            "-i",
            str(folder / "slides.txt"),
            "-i",
            str(folder / "all.wav"),
            "-vf",
            "fps=5,format=yuv420p",
            "-c:v",
            "libvpx",
            "-b:v",
            "600k",
            "-deadline",
            "realtime",
            "-cpu-used",
            "8",
            "-g",
            "10",
            "-c:a",
            "libopus",
            "-shortest",
            str(video),
        ],
        check=True,
    )
    return video, vtt


if __name__ == "__main__":
    print(*build(Path(sys.argv[1])))
