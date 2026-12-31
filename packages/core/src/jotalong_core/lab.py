"""Turns what a lesson did into a lab that somebody can repeat.

A lab is made from the note alone, by rules, so it exists without AI. It has the commands and files of the lesson in
their order, what the screen showed after each, and how to clean up. What the lesson did not show is never filled in:
missing files, values that belong to the instructor, and steps without a clean-up are named instead.

Nothing in a lab runs by itself. It is a page to follow, or a folder with a README and the files.
"""

from __future__ import annotations

import io
import re
import zipfile
from collections.abc import Iterable
from dataclasses import asdict, dataclass, field
from hashlib import sha256
from pathlib import Path
from typing import Any

from .effects import REMOVES, looks, programs, undo, verify
from .exporters.base import safe_name
from .models import Code, Lesson, Note
from .render import SOURCES, changes, code_block, esc, fence, inline_code, practice_text, stamp_link
from .risk import risks, warning
from .storage import Store, now

FILES = "files"  # the folder with the files of the lesson, where the commands are typed


@dataclass
class LabFile:
    name: str
    code: str
    guessed: str = ""  # why the file has this name, when the screen showed none


@dataclass
class Step:
    key: str  # stays the same when the note is written again, so that a tick stays too
    kind: str  # file | look | change
    title: str
    body: str  # Markdown
    code: str = ""
    topic: str = ""
    t: float | None = None


@dataclass
class Clean:
    key: str
    code: str = ""
    text: str = ""
    shown: bool = False  # the lesson showed this itself


@dataclass
class Missing:
    """A file that the commands use and that no screenshot of the lesson showed."""

    name: str
    lesson: int | None = None  # another lesson that showed a file with this name
    title: str = ""


@dataclass
class Lab:
    title: str
    needs: list[str] = field(default_factory=list)
    careful: list[str] = field(default_factory=list)
    yours: list[str] = field(default_factory=list)  # values that belong to the instructor
    missing: list[Missing] = field(default_factory=list)
    steps: list[Step] = field(default_factory=list)
    clean: list[Clean] = field(default_factory=list)
    unknown: list[str] = field(default_factory=list)  # commands that no clean-up is known for
    files: list[LabFile] = field(default_factory=list)
    packages: list[str] | None = None  # for the practice container. None when it cannot hold this lab
    no_container: str = ""  # why not
    costs: bool = False

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


# What a program is, how to see that it is there, and what it needs besides itself.
_CLUSTER = "a Kubernetes cluster for practice, for example a free one on your own computer with minikube or kind"
_NEEDS = {
    "kubectl": ("kubectl", "kubectl version --client", _CLUSTER),
    "helm": ("Helm", "helm version", _CLUSTER),
    "docker": ("Docker", "docker version", ""),
    "docker-compose": ("Docker Compose", "docker-compose --version", ""),
    "podman": ("Podman", "podman version", ""),
    "terraform": ("Terraform", "terraform version", "an account at the cloud that the files name"),
    "aws": ("the AWS command line", "aws --version", "an AWS account that you are signed in to, best one for practice"),
    "eksctl": ("eksctl", "eksctl version", "an AWS account that you are signed in to, best one for practice"),
    "az": ("the Azure command line", "az version", "an Azure account that you are signed in to"),
    "gcloud": ("the Google Cloud command line", "gcloud --version", "a Google Cloud account that you are signed in to"),
    "minikube": ("minikube", "minikube version", ""),
    "kind": ("kind", "kind version", ""),
    "git": ("Git", "git --version", ""),
    "ansible": ("Ansible", "ansible --version", "a machine of your own to set up"),
    "ansible-playbook": ("Ansible", "ansible --version", "a machine of your own to set up"),
    "nmap": ("Nmap", "nmap --version", "a machine of your own to scan"),
    "python": ("Python", "python --version", ""),
    "python3": ("Python", "python3 --version", ""),
    "node": ("Node.js", "node --version", ""),
    "npm": ("Node.js", "node --version", ""),
    "ollama": ("Ollama", "ollama --version", ""),
    "openssl": ("OpenSSL", "openssl version", ""),
}
_LINUX_ONLY = {"apt", "apt-get", "dnf", "yum", "systemctl", "ufw", "iptables", "useradd", "usermod", "journalctl"}
_ATTACKS = {"nmap", "hydra", "john", "hashcat", "gobuster", "msfconsole", "sqlmap", "nikto", "ffuf", "masscan"}

# The practice container: programs that a small Linux image can hold, and the Ubuntu package of each.
IMAGE = "ubuntu:24.04"
_BUILT_IN = set(
    """ls cd mkdir rmdir rm cp mv cat grep awk sed chmod chown echo export source touch find xargs head tail wc sort
    uniq cut tr tee bash sh pwd whoami id env printenv useradd usermod groupadd passwd su tar gzip sleep date uname
    stat ln df du ps kill printf read exit apt apt-get test true diff sha256sum md5sum base64 hostname set""".split()
)
_PACKAGES = {
    "nmap": "nmap",
    "curl": "curl",
    "wget": "wget",
    "git": "git",
    "python": "python-is-python3",
    "python3": "python3",
    "pip": "python3-pip",
    "pip3": "python3-pip",
    "pytest": "python3-pytest",
    "node": "nodejs",
    "npm": "npm",
    "npx": "npm",
    "openssl": "openssl",
    "ssh": "openssh-client",
    "scp": "openssh-client",
    "ssh-keygen": "openssh-client",
    "dig": "bind9-dnsutils",
    "nslookup": "bind9-dnsutils",
    "jq": "jq",
    "ping": "iputils-ping",
    "traceroute": "traceroute",
    "ip": "iproute2",
    "ss": "iproute2",
    "ifconfig": "net-tools",
    "netstat": "net-tools",
    "gcc": "build-essential",
    "make": "build-essential",
    "java": "default-jdk-headless",
    "javac": "default-jdk-headless",
    "mvn": "maven",
    "go": "golang-go",
    "cargo": "cargo",
    "psql": "postgresql-client",
    "mysql": "mysql-client",
    "redis-cli": "redis-tools",
    "ansible": "ansible",
    "ansible-playbook": "ansible",
    "ansible-galaxy": "ansible",
    "ansible-vault": "ansible",
    "vim": "vim",
    "vi": "vim",
    "nano": "nano",
    "less": "less",
    "file": "file",
    "tmux": "tmux",
    "rsync": "rsync",
    "hydra": "hydra",
    "john": "john",
    "gobuster": "gobuster",
    "top": "procps",
    "free": "procps",
    "sudo": "sudo",
}
_BY_LANG = {"python": "python3", "javascript": "node", "java": "java", "go": "go"}

_ENDINGS = {
    "yaml": "yaml",
    "json": "json",
    "python": "py",
    "bash": "sh",
    "javascript": "js",
    "typescript": "ts",
    "hcl": "tf",
    "java": "java",
    "go": "go",
    "sql": "sql",
    "html": "html",
    "css": "css",
    "php": "php",
    "ruby": "rb",
    "rust": "rs",
    "powershell": "ps1",
    "ini": "ini",
    "toml": "toml",
    "xml": "xml",
    "nginx": "conf",
    "c": "c",
    "cpp": "cpp",
    "csharp": "cs",
}
_ENDS = (
    "ya?ml|json|py|sh|js|ts|tf|tfvars|java|go|sql|html|css|php|rb|rs|ps1|ini|toml|xml|conf|cfg|env|txt|csv|pem|key|crt"
)
_FILE = re.compile(rf"(?<![\w./:-])(?:file://)?((?:[\w-][\w.-]*/)*[\w-][\w.-]*\.(?:{_ENDS}))(?![\w/.:-])")

_YOURS = [
    (
        "an address on the instructor's network",
        re.compile(r"(?<![\d.])(?!0\.0\.0\.0|127\.|255\.)\d{1,3}(?:\.\d{1,3}){3}(?![\d.])"),
    ),
    ("an account number", re.compile(r"(?<![\w.-])\d{12}(?![\w.-])")),
    ("a bucket, whose name can exist only once in the world", re.compile(r"s3://[\w.-]+")),
    ("a machine and user of the instructor", re.compile(r"(?<!\S)[\w.-]+@[\w-]+(?:\.[\w-]+)+(?=[:\s]|$)")),
    ("a placeholder", re.compile(r"<[a-zA-Z][\w -]{1,40}>|\b(?:YOUR|MY)[_-][A-Z_-]+\b|\byour-[\w-]+")),
    (
        "an id that only the instructor's account has",
        re.compile(r"\b(?:ami|i|vpc|subnet|sg|vol|igw|rtb|eni)-[0-9a-f]{8,17}\b"),
    ),
]


def key(*parts: str) -> str:
    return sha256(re.sub(r"\s+", "", "|".join(parts)).lower().encode()).hexdigest()[:12]


def _flat(code: str) -> str:
    return re.sub(r"\s+", " ", code).strip()


# Files


def safe_path(name: str) -> str:
    """The name of a file inside the lab. A name from a video can never leave the folder."""
    parts = [safe_name(x) for x in re.split(r"[/\\]", name) if x.strip(" .") and not x.endswith(":")]
    # Dockerfile and .env keep the names that programs look for.
    if parts and re.fullmatch(r"\.[\w.-]+", last := re.split(r"[/\\]", name)[-1]):
        parts[-1] = last
    return "/".join(parts[-3:]) or "file"


def _files(note: Note) -> list[tuple[Code, LabFile]]:
    used = [m for c in note.commands for m in _FILE.findall(c.code)]
    named = {safe_path(c.name) for c in note.snippets if c.name}
    out: list[tuple[Code, LabFile]] = []
    taken: set[str] = set()
    for n, item in enumerate(note.snippets, 1):
        ending = _ENDINGS.get(item.lang, "txt")
        guessed = ""
        if item.name:
            name = safe_path(item.name)
        elif item.lang == "dockerfile":
            name = "Dockerfile"
            guessed = "The screen showed no name for this file."
        else:
            alike = "|".join(("ya?ml",) if ending == "yaml" else (ending,))
            paths = dict.fromkeys(map(safe_path, used))
            free = [x for x in paths if re.search(rf"\.(?:{alike})$", x) and x not in named]
            alone = sum(not s.name and s.lang == item.lang for s in note.snippets) == 1
            if len(free) == 1 and alone:
                name = free[0]
                guessed = (
                    f"The screen showed no name for this file. It is called {name} here because a command uses that."
                )
            else:
                name = f"snippet-{n}.{ending}"
                guessed = "The screen showed no name for this file, so JotAlong gave it one."
        plain, count = name, 1
        while name.lower() in taken:
            count += 1
            folder, slash, last = plain.rpartition("/")
            stem, dot, end = last.rpartition(".")
            name = f"{folder}{slash}{stem}-{count}{dot}{end}" if stem else f"{plain}-{count}"
        taken.add(name.lower())
        out.append((item, LabFile(name, item.code.rstrip() + "\n", guessed)))
    return out


def _file_check(file: LabFile, lang: str) -> str:
    """A command that reads a file and says whether it is well formed. It changes nothing."""
    name, code = file.name, file.code
    if re.search(r"\s", name):
        return ""
    if lang == "yaml" and re.search(r"^apiVersion:", code, re.M):
        return f"kubectl apply --dry-run=client -f {name}"
    if lang == "yaml" and re.search(r"^services:", code, re.M):
        return f"docker compose -f {name} config"
    if lang == "yaml" and re.search(r"^\s*-?\s*hosts:", code, re.M):
        return f"ansible-playbook --syntax-check {name}"
    return {
        "json": f"python3 -m json.tool {name}",
        "bash": f"bash -n {name}",
        "python": f"python3 -m py_compile {name}",
        "hcl": "terraform validate",
    }.get(lang, "")


# Steps


def _unsure(item: Code) -> str:
    return " ".join(x for x in (item.problem, *item.doubts) if x)


def _file_step(item: Code, file: LabFile, topic: str) -> Step:
    out = [f"In the lab folder this is `{FILES}/{file.name}`."]
    if file.guessed:
        out.append(f"*{esc(file.guessed)}*")
    if careful := warning(item.code):
        out.append(f"**{careful}**")
    out.append(fence(item.code, item.lang))
    if unsure := _unsure(item):
        out.append(f"*Compare this with the video before you use it:* {esc(unsure)}")
    if item.history:
        out.append("The lesson changed this file on the way. You have the last version.")
        out += changes(item, times=False)
    if item.lang == "bash" and re.fullmatch(r"\S+", file.name):
        out.append(f"Read every line first. Then this runs it: `bash {file.name}`")
    if check := _file_check(file, item.lang):
        out.append(f"*Added by JotAlong.* This looks for typing mistakes and changes nothing: `{check}`")
    return Step(key("file", file.name), "file", f"Look at {file.name}", "\n\n".join(out), item.code, topic, item.t)


def _command_step(item: Code, lesson: Lesson, topic: str, check: str) -> Step:
    source = "" if item.origin in ("screen", "page") else f"{SOURCES.get(item.origin, 'From the lesson')}:"
    out = [code_block(item, source, times=False).replace("Output on screen:", "The lesson then showed:")]
    if check:
        out.append(f"*Added by JotAlong, because the lesson did not check it.* This shows the result: `{check}`")
    only = looks(item.code)
    first = item.code.split("\n")[0]
    title = f"{'Look with' if only else 'Run'} {inline_code(first if len(first) <= 60 else first[:57] + '...')}"
    return Step(key("run", item.code), "look" if only else "change", title, "\n\n".join(out), item.code, topic, item.t)


def _from_script(command: Code, scripts: list[Code]) -> bool:
    """A command that only stood in a script. The script is a step of its own."""
    lines = {_flat(x) for s in scripts if abs((s.t or 0) - (command.t or 0)) < 1 for x in s.code.split("\n")}
    return not command.output and _flat(command.code) in lines


def _split_clean_up(commands: list[Code]) -> tuple[list[Code], list[Code]]:
    """The commands of the lesson, and those at its end that only took things away again."""
    at = len(commands)
    for n in range(len(commands) - 1, -1, -1):
        code = commands[n].code
        if REMOVES.search(code):
            at = n
        elif not looks(code):
            break
    made = any(undo(c.code) != [] for c in commands[:at])
    return (commands[:at], commands[at:]) if made else (commands, [])


def _clean_up(commands: list[Code], scripts: list[Code], shown: list[Code]) -> tuple[list[Clean], list[str]]:
    """How to take everything back, the last thing first, and the commands that no rule knows how to take back."""
    out = [Clean(key("undo", c.code), c.code, "", True) for c in shown if REMOVES.search(c.code)]
    done = {_flat(c.code) for c in shown}
    unknown: list[str] = []
    made = [(c.t or 0, c.code) for c in commands]
    for script in scripts:
        made += [(script.t or 0, x.strip()) for x in script.code.split("\n") if x.strip() and x.strip()[0] != "#"]
    made = sorted(made, key=lambda x: x[0])
    for n, (_, code) in reversed(list(enumerate(made))):
        found = undo(code)
        if found is None:
            unknown.insert(0, code)
            continue
        later = {_flat(c) for _, c in made[n + 1 :]}
        for one in found:
            words = one.code or one.text
            if _flat(words) in done or _flat(one.code) in later:
                continue
            done.add(_flat(words))
            out.append(Clean(key("undo", words), one.code, one.text))
    return out, list(dict.fromkeys(unknown))


# The whole


def _container(lab: Lab, note: Note, used: list[str] | None) -> None:
    """Decide whether a plain Linux container can hold this lab."""
    if used is None:
        lab.no_container = "JotAlong could not tell which programs the commands need."
        return
    used = [*used, *(p for c in note.snippets if (p := _BY_LANG.get(c.lang)))]
    if not used:
        lab.no_container = "This lab has files only, and nothing to run in a container."
        return
    if apart := [
        p for p in dict.fromkeys(used) if p not in _BUILT_IN and p not in _PACKAGES and not p.startswith("./")
    ]:
        names = " and ".join(f"`{x}`" for x in apart[:3])
        needs = "it needs" if len(apart) == 1 else "they need"
        lab.no_container = f"{names} cannot work in a small container, because {needs} more than a plain Linux system."
        return
    if any(re.search(r"\bsudo\b", c.code) for c in note.commands):
        used.append("sudo")
    lab.packages = sorted({_PACKAGES[p] for p in used if p in _PACKAGES})


def build_lab(lesson: Lesson, note: Note, course: Iterable[tuple[Lesson, Note]] = ()) -> Lab | None:
    """The lab of a lesson, or None when the lesson showed no commands and no files.

    `course` has the other lessons, because one of them may have shown a file that this one only uses.
    """
    if not note.commands and not note.snippets:
        return None
    lab = Lab(note.title or lesson.title)
    pairs = _files(note)
    lab.files = [f for _, f in pairs]
    scripts = [c for c in note.snippets if c.lang == "bash"]
    commands = [c for c in sorted(note.commands, key=lambda c: c.t or 0) if not _from_script(c, scripts)]
    commands, shown = _split_clean_up(commands)

    def topic(t: float | None) -> str:
        found = [x.title for x in note.topics if x.start <= (t or 0) + 0.5]
        return found[-1] if len(note.topics) > 1 and found else ""

    steps: list[Step] = []
    for n, item in enumerate(commands):
        code = item.code
        program = (programs(code) or [""])[0]
        seen = any(looks(c.code) and program in (programs(c.code) or []) for c in commands[n + 1 :])
        steps.append(_command_step(item, lesson, topic(item.t), "" if looks(code) or seen else verify(code)))
    for item, file in sorted(pairs, key=lambda p: p[0].t or 0):
        # A file has to be there before the first command that uses it, also when it was only shown later.
        uses = [i for i, s in enumerate(steps) if s.kind != "file" and file.name in _FILE.findall(s.code)]
        after = [i for i, s in enumerate(steps) if (s.t or 0) >= (item.t or 0)]
        steps.insert(min([*uses[:1], *after[:1], len(steps)]), _file_step(item, file, topic(item.t)))
    lab.steps = list({s.key: s for s in steps}.values())
    lab.clean, lab.unknown = _clean_up(commands, scripts, shown)

    everything = "\n".join(c.code for c in [*note.commands, *scripts])
    found = [programs(c.code) for c in [*note.commands, *scripts]]
    used = list(dict.fromkeys(p for x in found for p in x or []))
    _container(lab, note, None if any(x is None for x in found) else used)
    needs, extra = [], []
    for name, see, more in dict.fromkeys(_NEEDS[p] for p in used if p in _NEEDS):
        needs.append(f"{name.replace('the ', 'The ', 1)}: `{see}` shows whether you have it.")
        extra += [f"{more[0].upper() + more[1:]}."] if more else []
    if lab.packages is None and any(p in _LINUX_ONLY for p in used):
        extra.append("A Linux machine for practice, for example a virtual one. This lab changes the system itself.")
    lab.needs = [*needs, *dict.fromkeys(extra)]
    lab.costs = "can cost money" in risks(everything)
    if lab.costs:
        lab.careful.append("This can cost money. Look at the prices first, and do the clean-up on the same day.")
    if any(p in _ATTACKS for p in used):
        lab.careful.append("Use this only on systems that are yours, or that you have written permission to test.")
    if any(c.origin == "said" for c in note.commands):
        lab.careful.append("Some commands were only heard, not seen, so check their spelling.")

    for what, pattern in _YOURS:
        code = "\n".join(c.code for c in [*note.commands, *note.snippets])
        for value in list(dict.fromkeys(m[0] for m in pattern.finditer(code)))[:4]:
            lab.yours.append(f"`{value}` is {what}.")
    have = {f.name.lower() for f in lab.files}
    made = set(re.findall(r"(?:>|--?o(?:ut(?:put)?)?[= ]|-O|touch|nano|vim?)\s*([\w./-]+)", everything))
    for name in dict.fromkeys(x for c in [*commands, *scripts] for x in _FILE.findall(c.code)):
        if safe_path(name).lower() not in have and name not in made:
            other = next((x for x, n in course if x.id != lesson.id and any(s.name == name for s in n.snippets)), None)
            lab.missing.append(Missing(name, other.id, other.title) if other else Missing(name))
    return lab


# The folder


def readme(lab: Lab, lesson: Lesson, note: Note, times: bool = False, whole: bool = False) -> str:
    """The page of a lab. `whole` puts the files into the text, for a book that has no folder beside it."""
    out = [f"# Lab: {esc(lab.title)}"]
    source = (
        f"From the lesson [{esc(lesson.title)}]({lesson.url})" if lesson.url.startswith("http") else "From a lesson"
    )
    out.append(
        f"{source}{f' of {esc(lesson.course)}' if lesson.course else ''}. JotAlong made this from what the lesson"
        " showed and said. Nothing here runs by itself: you type or copy every command, after reading it."
    )
    out += [f"**{esc(x)}**" for x in lab.careful]
    out.append("## Before you begin")
    before = [*lab.needs]
    if whole:
        before.append("Make an empty folder and open a terminal in it. The steps say which files to save there.")
    elif lab.files:
        before.append(f"The files of the lesson are in the folder `{FILES}`. Open a terminal there.")
    else:
        before.append("Make an empty folder and open a terminal in it.")
    out.append("\n".join(f"- {x}" for x in before))
    if lab.yours:
        out.append("**Change these to your own,** in the commands and in the files:")
        out.append("\n".join(f"- {x}" for x in lab.yours))
    if lab.missing:
        out.append("**Missing:** the commands use files that this lesson did not show.")
        out.append("\n".join(f"- {missing_text(x)}" for x in lab.missing))
    if lab.packages is not None and not whole:
        out += [
            "### A safe place to try it",
            "With Docker, this opens a small Linux that has the programs of this lab and sees only the folder"
            f" `{FILES}`. Type it in the folder of this README. The first time takes a few minutes.",
            fence("docker compose run --rm lab", "bash"),
            "Type `exit` to leave. What you install inside is gone then, and your files stay.",
        ]
    out.append("## Steps")
    topic = ""
    for n, step in enumerate(lab.steps, 1):
        if step.topic and step.topic != topic:
            topic = step.topic
            out.append(f"### {esc(topic)}")
        when = f" ({stamp_link(lesson, step.t)})" if times and step.t is not None and not lesson.reading else ""
        body = step.body
        if whole:
            body = body.replace(f"In the lab folder this is `{FILES}/", "Save this as `")
        if step.kind == "file" and not whole:  # the file itself is in the folder
            body = body.replace(f"\n\n{fence(step.code, _lang(step, note))}", "", 1)
        out += [f"**Step {n}. {step.title}**{when}", body]
    if note.practice:
        out += ["## One more task", practice_text(note.practice)]
    out += ["## Clean up", clean_text(lab, whole)]
    return "\n\n".join(out) + "\n"


def missing_text(one: Missing) -> str:
    where = f"The lesson {esc(one.title)} showed a file with this name." if one.lesson else "You have to write it."
    return f"`{one.name}`. {where}"


def _lang(step: Step, note: Note) -> str:
    return next((c.lang for c in note.snippets if c.code == step.code), "")


def clean_text(lab: Lab, whole: bool = False) -> str:
    out = []
    if lab.clean:
        out.append("Do this in order, the last thing first. The commands delete things, so read them.")
        for one in lab.clean:
            parts = [esc(one.text)] if one.text else []
            if one.shown:
                parts.insert(0, "The lesson showed this:")
            if one.code:
                parts.append(fence(one.code, "bash"))
            out.append("\n\n".join(parts))
    if lab.unknown:
        out.append("**JotAlong knows no clean-up for these.** Look at what they made, and take it back yourself:")
        out.append(fence("\n".join(lab.unknown), "bash"))
    if lab.packages is not None and not whole:
        out.append("If you used the container, this removes it:\n\n" + fence("docker compose down --rmi local", "bash"))
    if not lab.clean and not lab.unknown:
        out.append("The commands of this lesson only look at things, or work inside this folder.")
    out.append("At the end, delete the folder of this lab." if whole else "At the end, delete this folder.")
    return "\n\n".join(out)


def container_files(lab: Lab, lesson_id: int) -> dict[str, str]:
    """A Dockerfile and a Compose file. They hold only fixed text, and nothing that was read from a video."""
    if lab.packages is None:
        return {}
    install = ""
    if lab.packages:
        names = " \\\n        ".join(lab.packages)
        install = (
            "RUN apt-get update \\\n    && DEBIAN_FRONTEND=noninteractive \\\n"
            "        apt-get install -y --no-install-recommends \\\n"
            f"        ca-certificates \\\n        {names} \\\n    && rm -rf /var/lib/apt/lists/*\n"
        )
    return {
        "Dockerfile": "# The programs of this lab, in a small Linux. Made by JotAlong.\n"
        f"FROM {IMAGE}\n{install}WORKDIR /lab\n",
        "compose.yaml": (
            "# Open the lab:   docker compose run --rm lab\n"
            "# Remove it:      docker compose down --rmi local\n"
            f"name: jotalong-lab-{lesson_id}\n"
            "services:\n  lab:\n    build: .\n    command: bash\n    working_dir: /lab\n"
            f"    volumes:\n      - ./{FILES}:/lab\n"
        ),
    }


def folder(lab: Lab, lesson: Lesson, note: Note, times: bool = False) -> dict[str, str]:
    """Every file of the lab folder, by its path."""
    out = {"README.md": readme(lab, lesson, note, times), **container_files(lab, lesson.id)}
    return out | {f"{FILES}/{f.name}": f.code for f in lab.files}


def folder_name(lesson: Lesson) -> str:
    return safe_name(f"Lab {lesson.title}")


def as_zip(files: dict[str, str], name: str) -> bytes:
    made = io.BytesIO()
    with zipfile.ZipFile(made, "w", zipfile.ZIP_DEFLATED) as archive:
        for path, text in files.items():
            archive.writestr(f"{name}/{path}", text)
        if not any(p.startswith(f"{FILES}/") for p in files):
            archive.writestr(f"{name}/{FILES}/", "")  # the container looks at this folder
    return made.getvalue()


def write(files: dict[str, str], target: Path) -> None:
    """Write the folder. It must not exist yet, so nothing of anybody is ever replaced."""
    target.mkdir(parents=True)
    (target / FILES).mkdir()
    for path, text in files.items():
        file = target / path
        file.parent.mkdir(parents=True, exist_ok=True)
        file.write_text(text, "utf-8", newline="\n")


def tick(store: Store, lesson_id: int, key: str, done: bool) -> None:
    """Remember that a step of a lab was done."""
    if done:
        store.run("INSERT OR REPLACE INTO practised VALUES (?, 'step', ?, 1, ?)", lesson_id, key, now())
    else:
        store.run("DELETE FROM practised WHERE lesson_id = ? AND kind = 'step' AND key = ?", lesson_id, key)


def ticked(store: Store, lesson_id: int) -> list[str]:
    return [r["key"] for r in store.rows("SELECT key FROM practised WHERE lesson_id = ? AND kind = 'step'", lesson_id)]
