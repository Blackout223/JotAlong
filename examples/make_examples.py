"""Make the notes and pictures in this folder with the real app.

    uv run python examples/make_examples.py model-free
    uv run python examples/make_examples.py ai --model qwen3.5:4b --vision-model qwen3.5:2b

The lessons are made up, so no real course is copied here. Everything after that is the app's own work, unedited.
"""

from __future__ import annotations

import argparse
import io
import shutil
import sys
import tempfile
from pathlib import Path

from lessoncairn_core.config import Config
from lessoncairn_core.models import Cue
from lessoncairn_core.pipeline import Pipeline
from lessoncairn_core.storage import Store
from PIL import Image, ImageDraw

HERE = Path(__file__).parent
sys.path.insert(0, str(HERE.parent / "tests" / "fixtures"))
import make_video  # noqa: E402
from lesson_script import SCRIPT, SLIDES  # noqa: E402

PODS = [
    ("pods", "In this lesson we're going to learn what containers and Pods are."),
    ("pods", "A container is a package that holds an application together with everything it needs to run."),
    ("pods", "A Pod is the smallest unit that you can deploy in Kubernetes, and it wraps one or more containers."),
    ("pods", "Containers in the same Pod share a network, so they can reach each other on localhost."),
    ("pods", "You should never create Pods directly in production, because nothing restarts them."),
    ("term0", "To see which Pods are running, we use kubectl get pods."),
]
INGRESS = [
    ("diagram", "In this lesson we're going to learn how traffic from the internet reaches our Pods."),
    ("diagram", "An Ingress is a set of rules that sends web traffic to the right Service."),
    (
        "diagram",
        "Users first reach the Ingress, the Ingress picks a Service, and the Service forwards the request to one of"
        " the Pods.",
    ),
    ("diagram", "A Service keeps the same address while Pods are replaced by a Deployment."),
    ("diagram", "Remember that an Ingress does nothing until an Ingress controller is installed."),
    (
        "diagram",
        "For example, an online shop can send the path slash cart to a different Service than the front page.",
    ),
    ("diagram", "So the Deployment keeps the Pods alive, the Service finds them, and the Ingress opens the door."),
]
EKS = [
    ("eks", "In this lesson we're going to learn how to run containers on AWS with EKS."),
    ("eks", "EKS is a managed service that runs the Kubernetes control plane for you."),
    ("eks", "A Pod is the smallest unit that you can schedule on an EKS cluster."),
    ("script", "Let's put the steps into a small script, so that we can repeat them."),
    ("script", "The script connects kubectl to the cluster, applies the manifest and waits for the rollout."),
    ("script", "Always delete a test cluster when you are done, because you pay for every hour that it runs."),
]
SLIDES["term0"] = (
    "terminal",
    "",
    ["$ kubectl get pods", "NAME    READY   STATUS    AGE", "web-1   1/1     Running   8s"],
)
SLIDES["eks"] = ("slide", "Containers on AWS", ["EKS runs Kubernetes for you", "Pods run on worker nodes"])
SLIDES["script"] = (
    "editor",
    "deploy.sh",
    [
        "#!/bin/bash",
        "set -e",
        "aws eks update-kubeconfig --name shop",
        "kubectl apply -f deployment.yaml",
        "kubectl rollout status deployment/web",
    ],
)
LESSONS = [
    ("Kubernetes for Developers", 1, "Containers and Pods", PODS),
    ("Kubernetes for Developers", 2, "Deployments and Services", SCRIPT),
    ("Kubernetes for Developers", 3, "Ingress", INGRESS),
    ("AWS for Beginners", 1, "Containers on EKS", EKS),
]
BOXES = {
    "Users": (60, 310),
    "Ingress": (360, 310),
    "Service: web": (660, 310),
    "Pod 1": (1000, 170),
    "Pod 2": (1000, 450),
}
ARROWS = [(280, 355, 358, 355), (580, 355, 658, 355), (880, 340, 998, 215), (880, 370, 998, 495)]


def draw_diagram(path: Path) -> None:
    image = Image.new("RGB", (1280, 720), "white")
    pen = ImageDraw.Draw(image)
    for text, (x, y) in BOXES.items():
        pen.rounded_rectangle((x, y, x + 220, y + 90), 12, outline="#1a365d", width=4)
        pen.text((x + 25, y + 28), text, font=make_video.font("sans", 30), fill="#1a365d")
    for x1, y1, x2, y2 in ARROWS:
        pen.line((x1, y1, x2, y2), fill="#555", width=4)
        pen.polygon([(x2, y2), (x2 - 16, y2 - 9), (x2 - 16, y2 + 9)], fill="#555")
    image.save(path)


def watch(store: Store, pipeline: Pipeline, course: str, number: int, title: str, script: list) -> int:
    """Hand a lesson to the app the way the browser extension does."""
    slug = f"{course.split()[0].lower()}-{number}"
    url = f"https://course.example/{slug}"
    info = {"key": slug, "url": url, "title": title, "course": course, "number": number, "time_link": url + "?t={t}"}
    lesson = store.open_lesson(info)
    t, seen, cues = 0.0, set(), []
    for key, text in script:
        if key not in seen:
            seen.add(key)
            picture = store.home / "slide.png"
            draw_diagram(picture) if key == "diagram" else make_video.draw(key, picture)
            jpeg = io.BytesIO()
            Image.open(picture).save(jpeg, "JPEG", quality=85)
            pipeline.add_frame(lesson, t + 1, jpeg.getvalue(), "scene")
        length = max(3, len(text.split()) / 2.6)
        cues.append(Cue(t, t + length, text))
        t += length + 0.4
    store.add_cues(lesson, cues)
    store.add_watched(lesson, [(0, t)])
    return lesson


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("edition", choices=["model-free", "ai"])
    parser.add_argument("--model", default="qwen3.5:4b")
    parser.add_argument("--vision-model", default="")
    parser.add_argument("--home", type=Path, help="keep the app's data here, to open it in the dashboard")
    args = parser.parse_args()
    home = args.home or Path(tempfile.mkdtemp())
    home.mkdir(parents=True, exist_ok=True)
    notes = home / "notes"
    config = Config(home)
    config.update({"notes_dir": str(notes), "speech": "off", "engine": "rules"})
    config.update({"model": args.model, "vision_model": args.vision_model})
    store = Store(home)
    pipeline = Pipeline(store, config)
    for course, number, title, script in LESSONS:
        lesson = watch(store, pipeline, course, number, title, script)
        # One AI lesson and the AI course guide are enough to compare, and keep the wait short.
        config.update({"engine": "ai" if args.edition == "ai" and title == "Ingress" else "rules"})
        pipeline.request_note(lesson)
        pipeline.drain()
        print("wrote", title, flush=True)
    if args.edition == "ai":
        config.update({"engine": "ai"})
        pipeline.request_guide(store.course_of(lesson_of(store, "Ingress")))
        pipeline.drain()
    target = HERE / args.edition
    shutil.rmtree(target, ignore_errors=True)
    shutil.copytree(notes / "Courses", target)


def lesson_of(store: Store, title: str) -> int:
    return store.rows("SELECT id FROM lessons WHERE title = ?", title)[0]["id"]


if __name__ == "__main__":
    main()
