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

from jotalong_core.config import Config
from jotalong_core.models import Cue
from jotalong_core.pipeline import Pipeline
from jotalong_core.storage import Store
from PIL import Image, ImageDraw

AI_LESSON = "Protecting a Web Application"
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
THREATS = [
    ("cia", "In this lesson we're going to learn the basic words of cyber security."),
    ("cia", "A vulnerability is a weakness in a system that an attacker can use."),
    ("cia", "A threat is anything that could use a vulnerability to cause harm."),
    ("cia", "Phishing is an attack that tricks people into giving away passwords or opening a harmful file."),
    ("cia", "For example, an email that looks like it comes from your bank can lead to a fake login page."),
    ("mfa", "Multi-factor authentication is a login that asks for a second proof, such as a code from your phone."),
    ("mfa", "Always turn on multi-factor authentication, because a stolen password alone is then not enough."),
    ("mfa", "Least privilege is the rule that every person and program gets only the access it needs."),
]
PORTS = [
    ("scan", "In this lesson we're going to learn how to find open ports on our own lab server with Nmap."),
    ("scan", "A port is a numbered door through which a program accepts network connections."),
    ("scan", "Nmap is a tool that shows which ports of a machine are open and which services answer."),
    ("scan", "You should never scan a machine without written permission, because it can be against the law."),
    ("nmap", "To see the services and their versions, we use nmap with the option sV."),
    (
        "nmap",
        "An old version can have a known vulnerability, and an open port that nobody needs is a vulnerability too.",
    ),
    ("ufw", "Now let's close the port for Telnet with the firewall and check the status."),
    ("ufw", "Telnet is an old protocol that sends passwords without encryption, so replace it with SSH."),
]
IAM = [
    ("iam", "In this lesson we're going to learn how to control access in the cloud with IAM."),
    ("iam", "IAM is the AWS service that decides who can do what in your account."),
    ("iam", "An IAM policy is a JSON document that lists the actions that are allowed or denied."),
    ("iam", "Least privilege is the rule that a policy allows only the actions that a job needs."),
    ("policy", "This policy lets a program read the files of one bucket and nothing else."),
    ("policy", "You should never use a star for both the action and the resource, because that allows everything."),
    ("whoami", "To check which identity you are using, run aws sts get-caller-identity."),
    ("whoami", "Always turn on multi-factor authentication for the root user."),
]
NETWORK = [
    ("cloudnet", "In this lesson we're going to learn how to protect a web application in the cloud."),
    ("cloudnet", "A WAF is a web application firewall that blocks harmful requests before they reach your servers."),
    ("cloudnet", "A security group is a virtual firewall that controls the traffic to and from a server."),
    (
        "cloudnet",
        "Users first reach the WAF, the WAF passes good requests to the web server, and only the web server"
        " can reach the database.",
    ),
    ("cloudnet", "You should never open a database to the whole internet, because attackers scan for it all day."),
    ("groups", "To find rules that are open to everyone, we use aws ec2 describe-security-groups with a filter."),
    ("groups", "For example, a rule for port 22 that is open to everyone lets anybody try to log in with SSH."),
]
SLIDES["cia"] = (
    "slide",
    "Threats and Vulnerabilities",
    ["Vulnerability: a weakness", "Threat: what could use it", "Phishing"],
)
SLIDES["mfa"] = ("slide", "Protecting Accounts", ["Multi-factor authentication", "Least privilege"])
SLIDES["scan"] = ("slide", "Open Ports", ["Every service listens on a port", "Scan only what you may scan"])
SLIDES["nmap"] = (
    "terminal",
    "",
    [
        "$ nmap -sV 192.168.56.10",
        "PORT     STATE  SERVICE  VERSION",
        "22/tcp   open   ssh      OpenSSH 9.6",
        "23/tcp   open   telnet   Linux telnetd",
        "443/tcp  open   https    nginx 1.27",
    ],
)
SLIDES["ufw"] = ("terminal", "", ["$ sudo ufw deny 23/tcp", "Rule added", "$ sudo ufw status", "Status: active"])
SLIDES["iam"] = ("slide", "Identity and Access", ["Who can do what", "Policies are JSON", "Least privilege"])
SLIDES["policy"] = (
    "editor",
    "read-reports.json",
    [
        "{",
        '  "Version": "2012-10-17",',
        '  "Statement": [',
        "    {",
        '      "Effect": "Allow",',
        '      "Action": "s3:GetObject",',
        '      "Resource": "arn:aws:s3:::reports/*"',
        "    }",
        "  ]",
        "}",
    ],
)
SLIDES["whoami"] = (
    "terminal",
    "",
    ["$ aws sts get-caller-identity --query Arn --output text", "arn:aws:iam::123456789012:user/sam"],
)
SLIDES["groups"] = (
    "terminal",
    "",
    [
        "$ aws ec2 describe-security-groups --filters Name=ip-permission.cidr,Values=0.0.0.0/0",
    ],
)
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
    ("Cyber Security Essentials", 1, "Threats and Protection", THREATS),
    ("Cyber Security Essentials", 2, "Finding Open Ports", PORTS),
    ("Cloud Security on AWS", 1, "Identity and Least Privilege", IAM),
    ("Cloud Security on AWS", 2, "Protecting a Web Application", NETWORK),
    ("Kubernetes for Developers", 1, "Containers and Pods", PODS),
    ("Kubernetes for Developers", 2, "Deployments and Services", SCRIPT),
    ("Kubernetes for Developers", 3, "Ingress", INGRESS),
    ("AWS for Beginners", 1, "Containers on EKS", EKS),
]
DIAGRAMS = {
    "cloudnet": (
        {"Users": (60, 310), "WAF": (360, 310), "Web server": (660, 310), "Database": (960, 310)},
        [(280, 355, 358, 355), (580, 355, 658, 355), (880, 355, 958, 355)],
    ),
}
BOXES = {
    "Users": (60, 310),
    "Ingress": (360, 310),
    "Service: web": (660, 310),
    "Pod 1": (1000, 170),
    "Pod 2": (1000, 450),
}
ARROWS = [(280, 355, 358, 355), (580, 355, 658, 355), (880, 340, 998, 215), (880, 370, 998, 495)]


DIAGRAMS["diagram"] = (BOXES, ARROWS)


def draw_diagram(key: str, path: Path) -> None:
    boxes, arrows = DIAGRAMS[key]
    image = Image.new("RGB", (1280, 720), "white")
    pen = ImageDraw.Draw(image)
    for text, (x, y) in boxes.items():
        pen.rounded_rectangle((x, y, x + 220, y + 90), 12, outline="#1a365d", width=4)
        pen.text((x + 25, y + 28), text, font=make_video.font("sans", 30), fill="#1a365d")
    for x1, y1, x2, y2 in arrows:
        pen.line((x1, y1, x2, y2), fill="#555", width=4)
        pen.polygon([(x2, y2), (x2 - 16, y2 - 9), (x2 - 16, y2 + 9)], fill="#555")
    image.save(path)


def watch(store: Store, pipeline: Pipeline, course: str, number: int, title: str, script: list) -> int:
    """Hand a lesson to the app the way the browser extension does."""
    slug = f"{course.lower().replace(' ', '-')}-{number}"
    url = f"https://course.example/{slug}"
    info = {"key": slug, "url": url, "title": title, "course": course, "number": number, "time_link": url + "?t={t}"}
    lesson = store.open_lesson(info)
    t, seen, cues = 0.0, set(), []
    for key, text in script:
        if key not in seen:
            seen.add(key)
            picture = store.home / "slide.png"
            draw_diagram(key, picture) if key in DIAGRAMS else make_video.draw(key, picture)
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
    config.update({"notes_dir": str(notes), "speech": "off", "engine": "rules", "timestamps": True})
    config.update({"course_guides": True})
    config.update({"model": args.model, "vision_model": args.vision_model})
    store = Store(home)
    pipeline = Pipeline(store, config)
    for course, number, title, script in LESSONS:
        lesson = watch(store, pipeline, course, number, title, script)
        # One AI lesson and the AI course guide are enough to compare, and keep the wait short.
        config.update({"engine": "ai" if args.edition == "ai" and title == AI_LESSON else "rules"})
        pipeline.request_note(lesson)
        pipeline.drain()
        print("wrote", title, flush=True)
    if args.edition == "ai":
        config.update({"engine": "ai"})
        pipeline.request_guide(store.course_of(lesson_of(store, AI_LESSON)))
        pipeline.drain()
    target = HERE / args.edition
    shutil.rmtree(target, ignore_errors=True)
    shutil.copytree(notes / "Courses", target)


def lesson_of(store: Store, title: str) -> int:
    return store.rows("SELECT id FROM lessons WHERE title = ?", title)[0]["id"]


if __name__ == "__main__":
    main()
