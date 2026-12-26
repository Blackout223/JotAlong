"""Tells which commands only look, and finds the command that takes back what another command made.

These are fixed rules for well-known programs. A command that makes something and that no rule knows is reported, so
that nobody believes everything is cleaned up. Nothing here is ever run.
"""

from __future__ import annotations

import re
import shlex
from collections.abc import Callable
from dataclasses import dataclass


@dataclass
class Undo:
    code: str = ""  # the command, or nothing when only words can say what to do
    text: str = ""  # what to know about it


@dataclass
class _Call:
    """One command taken apart: `kubectl -n shop create secret generic key --from-literal=a=b`."""

    lead: list[str]  # sudo, or nothing
    program: str
    words: list[str]  # everything that is not an option or its value
    options: list[tuple[str, str]]  # name and value. The value is empty for a switch

    def value(self, *names: str) -> str:
        return next((v for n, v in self.options if n in names and v), "")

    def has(self, *names: str) -> bool:
        return any(n in names for n, _ in self.options)

    def kept(self, *names: str) -> list[str]:
        """The options that say where something is. They belong to the opposite command too."""
        return [x for n, v in self.options if n in names and v for x in (n, v)]

    def __call__(self, *parts: str, text: str = "") -> Undo:
        return Undo(shlex.join([*self.lead, self.program, *parts]), text)


# Switches that take no value, so that the word after them is not taken for one.
_SWITCHES = set(
    """-d --detach -it -ti -i -t --rm --privileged -P -g --global -D --save-dev -y --yes --assume-yes -q --quiet -r
    -R --recursive -p -v --verbose --force --wait --atomic --install --create-namespace --auto-approve --now -m -s -N
    --no-cache --upgrade -U --build --remove-orphans -it --system --dry-run --user -M -G""".split()
)
_VALUES = {  # letters that mean something else for these programs
    "docker": {"-p", "-v", "-m", "-u", "-e", "-w", "-t"},
    "podman": {"-p", "-v", "-m", "-u", "-e", "-w", "-t"},
    "minikube": {"-p"},
}


def _read(parts: list[str]) -> _Call | None:
    lead = []
    if parts and parts[0] == "sudo":
        lead, parts = ["sudo"], parts[1:]
    if not parts or parts[0].startswith("-") or "=" in parts[0]:
        return None
    program, rest = parts[0], parts[1:]
    words: list[str] = []
    options: list[tuple[str, str]] = []
    takes = _VALUES.get(program, set())
    n = 0
    while n < len(rest):
        part = rest[n]
        n += 1
        if not part.startswith("-") or part == "-":
            words.append(part)
            continue
        name, equals, value = part.partition("=")
        # `docker build -t name` gives a name, `docker run -t` asks for a terminal.
        switch = name in _SWITCHES and name not in takes or (name == "-t" and "build" not in words)
        if not equals and not switch and n < len(rest) and not rest[n].startswith("-"):
            value = rest[n]
            n += 1
        options.append((name, value))
    return _Call(lead, program, words, options)


_WHERE = ("-n", "--namespace", "--context")
_AWS_WHERE = ("--region", "--profile")
ONLY_IF_NEW = "Only if you did not have it before this lab."
CLUSTER = "This removes the whole practice cluster, so keep it if you use it for more than this lab."
_KINDS = {"service": 1, "svc": 1, "secret": 1}  # `create secret generic NAME` has one more word before the name


def _kubectl(c: _Call) -> Undo | None:
    verb, rest = c.words[0] if c.words else "", c.words[1:]
    if verb in ("apply", "create", "replace"):
        if c.has("--dry-run"):
            return Undo()
        files = [x for n, v in c.options if n in ("-f", "--filename", "-k", "--kustomize") and v for x in (n, v)]
        if files:
            return None if verb == "replace" else c("delete", *files, *c.kept(*_WHERE))
        if verb == "create" and rest:
            kind, names = rest[0], rest[1 + _KINDS.get(rest[0], 0) :]
            return c("delete", kind, names[0], *c.kept(*_WHERE)) if names else None
        return None
    if verb == "run" and rest:
        return Undo() if c.has("--rm") else c("delete", "pod", rest[0], *c.kept(*_WHERE))
    if verb == "expose" and rest:
        name = c.value("--name") or (rest[0].split("/")[1] if "/" in rest[0] else rest[1] if len(rest) > 1 else "")
        return c("delete", "service", name, *c.kept(*_WHERE)) if name else None
    if verb == "autoscale" and rest:
        name = rest[0].split("/")[1] if "/" in rest[0] else rest[1] if len(rest) > 1 else ""
        return c("delete", "hpa", name, *c.kept(*_WHERE)) if name else None
    if verb == "cordon" and rest:
        return c("uncordon", *rest)
    if verb == "taint" and len(rest) > 2 and not rest[2].endswith("-"):
        return c("taint", *rest[:2], f"{rest[2]}-")
    return None


def _docker(c: _Call) -> Undo | None:
    words = c.words[1:] if c.words[:1] in (["container"], ["image"]) else c.words
    verb, rest = words[0] if words else "", words[1:]
    if verb == "compose":
        verb, rest = rest[0] if rest else "", rest[1:]
        files = c.kept("-f", "--file")
        return c("compose", *files, "down") if verb in ("up", "create", "start") else None
    if verb in ("run", "create"):
        if c.has("--rm"):
            return Undo()
        if name := c.value("--name"):
            return c("rm", "-f", name)
        return Undo(text=f"Find it with `{c.program} ps -a`, then remove it with `{c.program} rm -f` and its name.")
    if verb == "build":
        name = c.value("-t", "--tag")
        return c("rmi", name) if name else Undo(text=f"The image has no name. Find it with `{c.program} images`.")
    if verb == "pull" and rest:
        return c("rmi", rest[0], text=ONLY_IF_NEW)
    if verb == "tag" and len(rest) > 1:
        return c("rmi", rest[1])
    if verb in ("volume", "network") and rest[:1] == ["create"]:
        return c(verb, "rm", rest[1]) if len(rest) > 1 else None
    if verb == "login":
        return c("logout", *rest[:1])
    return None


def _compose(c: _Call) -> Undo | None:
    return c(*c.kept("-f", "--file"), "down") if c.words[:1] in (["up"], ["create"], ["start"]) else None


def _terraform(c: _Call) -> Undo | None:
    files = [f"{n}={v}" for n, v in c.options if n in ("-var-file", "--var-file", "-var", "--var", "-chdir") and v]
    first = [x for x in files if x.startswith("-chdir")]
    if c.words[:1] == ["apply"]:
        return c(*first, "destroy", *(x for x in files if x not in first))
    return None


def _helm(c: _Call) -> Undo | None:
    verb, rest = c.words[0] if c.words else "", c.words[1:]
    if verb == "install" and len(rest) > 1 or verb == "upgrade" and c.has("--install", "-i") and rest:
        return c("uninstall", rest[0], *c.kept("-n", "--namespace", "--kube-context"))
    if verb == "repo" and rest[:1] == ["add"] and len(rest) > 1:
        return c("repo", "remove", rest[1], text=ONLY_IF_NEW)
    return None


def _minikube(c: _Call) -> Undo | None:
    if c.words[:1] == ["start"]:
        return c("delete", *c.kept("-p", "--profile"), text=CLUSTER)
    if c.words[:2] == ["addons", "enable"] and len(c.words) > 2:
        return c("addons", "disable", c.words[2])
    return None


def _kind(c: _Call) -> Undo | None:
    if c.words[:2] == ["create", "cluster"]:
        return c("delete", "cluster", *c.kept("--name", "-n"), text=CLUSTER)
    return None


def _eksctl(c: _Call) -> Undo | None:
    if c.words[:1] != ["create"] or len(c.words) < 2:
        return None
    where = c.kept("--name", "-n", "--cluster", "--region", "-r", "-f", "--config-file", "--profile", "-p")
    named = {"--name", "-n", "-f", "--config-file"} & set(where)
    return c("delete", c.words[1], *where) if named else None


# What `aws SERVICE create-THING` needs to find the thing again. Only where the two commands take the same option.
_AWS = {
    ("ec2", "key-pair"): "--key-name",
    ("ec2", "security-group"): "--group-name",
    ("iam", "user"): "--user-name",
    ("iam", "group"): "--group-name",
    ("iam", "role"): "--role-name",
    ("iam", "instance-profile"): "--instance-profile-name",
    ("eks", "cluster"): "--name",
    ("s3api", "bucket"): "--bucket",
    ("dynamodb", "table"): "--table-name",
    ("ecr", "repository"): "--repository-name",
    ("logs", "log-group"): "--log-group-name",
    ("lambda", "function"): "--function-name",
    ("cloudformation", "stack"): "--stack-name",
}


def _aws(c: _Call) -> Undo | None:
    if len(c.words) < 2:
        return None
    service, action = c.words[:2]
    where = c.kept(*_AWS_WHERE)
    if service == "s3" and action == "mb" and len(c.words) > 2:
        return c("s3", "rb", c.words[2], *where, text="A bucket must be empty before it can be removed.")
    if action.startswith("create-") and (option := _AWS.get((service, action[7:]))) and (name := c.value(option)):
        return c(service, f"delete-{action[7:]}", option, name, *where)
    if (service, action) == ("cloudformation", "deploy") and (name := c.value("--stack-name")):
        return c(service, "delete-stack", "--stack-name", name, *where)
    if (service, action) == ("ec2", "run-instances"):
        return Undo(
            text="Find the instance with `aws ec2 describe-instances`, then end it with"
            " `aws ec2 terminate-instances --instance-ids` and its id. It costs money until then."
        )
    return None


def _az(c: _Call) -> Undo | None:
    if c.words[:2] == ["group", "create"] and (name := c.value("--name", "-n")):
        return c("group", "delete", "--name", name, text="This removes everything in the group.")
    return None


def _gcloud(c: _Call) -> Undo | None:
    if "create" in c.words[1:-1]:
        at = c.words.index("create")
        return c(*c.words[:at], "delete", c.words[at + 1], *c.kept("--zone", "--region", "--project"))
    return None


def _packages(c: _Call) -> Undo | None:
    if c.words[:1] != ["install"] or len(c.words) < 2:
        return None
    names = c.words[1:]
    if c.program == "npm":
        # Without -g it goes into the folder of the lab, and leaves with it.
        return c("uninstall", "-g", *names, text=ONLY_IF_NEW) if c.has("-g", "--global") else Undo()
    verb = "uninstall" if c.program in ("pip", "pip3", "brew") else "remove"
    return c(verb, *names, text=ONLY_IF_NEW)


def _systemctl(c: _Call) -> Undo | None:
    verb, rest = c.words[0] if c.words else "", c.words[1:]
    text = "Only if it was not running before this lab."
    if verb == "start" and rest:
        return c("stop", *rest, text=text)
    if verb == "enable" and rest:
        return c("disable", *(["--now"] if c.has("--now") else []), *rest, text=text)
    return None


def _ufw(c: _Call) -> Undo | None:
    if c.words[:1] in (["allow"], ["deny"], ["reject"], ["limit"]) and len(c.words) > 1:
        return c("delete", *c.words)
    if c.words[:1] == ["enable"]:
        return c("disable", text="Only if the firewall was off before this lab.")
    return None


def _user(opposite: str, home: str = "") -> Callable[[_Call], Undo | None]:
    """`home` is the option that removes the home folder too, for a command that made one."""

    def undo(c: _Call) -> Undo | None:
        name = c.words[-1] if c.words else ""
        more = [home] if home and c.has("-m") else []
        return Undo(shlex.join([*c.lead, opposite, *more, name])) if name else None

    return undo


def _in_folder(c: _Call) -> Undo | None:
    """Things made in the folder of the lab go when the folder is deleted."""
    outside = [w for w in c.words if re.match(r"/|~|\.\./|[A-Za-z]:\\", w)]
    return Undo(text=f"Delete `{outside[-1]}`, if the lab made it.") if outside else Undo()


def _ollama(c: _Call) -> Undo | None:
    return c("rm", c.words[1], text=ONLY_IF_NEW) if c.words[:1] == ["pull"] and len(c.words) > 1 else None


_RULES: dict[str, Callable[[_Call], Undo | None]] = {
    "kubectl": _kubectl,
    "docker": _docker,
    "podman": _docker,
    "docker-compose": _compose,
    "terraform": _terraform,
    "helm": _helm,
    "minikube": _minikube,
    "kind": _kind,
    "eksctl": _eksctl,
    "aws": _aws,
    "az": _az,
    "gcloud": _gcloud,
    **dict.fromkeys(("npm", "pip", "pip3", "apt", "apt-get", "dnf", "yum", "brew"), _packages),
    "systemctl": _systemctl,
    "ufw": _ufw,
    "adduser": _user("deluser"),
    "groupadd": _user("groupdel"),
    "useradd": _user("userdel", "-r"),
    **dict.fromkeys(("mkdir", "touch", "cp"), _in_folder),
    "git": lambda c: _in_folder(c) if c.words[:1] == ["clone"] else None,
    "ollama": _ollama,
}
# Words that say a command makes or changes something. What has one of them and no rule is reported.
_MAKES = re.compile(
    r"(?:^|\s|-)(?:create|apply|install|add|start|up|enable|run|deploy|init|launch|import|set|put|attach|authorize"
    r"|register|upload|mount|-A|expose|scale|patch|useradd|chmod|chown|insert|mb|ansible-playbook)(?=[\s-]|$)"
    r"|\|\s*(?:sudo\s+)?(?:ba|z)?sh\b|>\s*[/~]|\btee\s",
    re.I,
)
# These have such a word too, and leave nothing that outlives the folder of the lab.
_HARMLESS = re.compile(
    r"^(?:sudo\s+)?(?:set\s+-|git\s+(?:init|add|remote|config)|terraform\s+(?:init|import)|npm\s+(?:init|run|start|(?:install|ci)(?!.*\s(?:-g|--global)\b))"
    r"|(?:cargo|go|dotnet|yarn|poetry|make|mvn|gradle|npx)\s|kubectl\s+(?:rollout|config|set|scale|patch)\s|echo\s"
    r"(?!.*>\s*[/~])|(?:chmod|chown)\s+(?:\S+\s+)+(?!/|~)[\w.-]+$)"
)
REMOVES = re.compile(
    r"(?:^|\s)(?:(?:delete|destroy|uninstall|remove|rm|rmi|rb|down|terminate|terminate-instances|purge|prune|userdel|deluser"
    r"|groupdel|logout|disable)(?=\s|$)|delete-\w)"
)


_MAKERS = re.compile(r"(?:sudo\s+)?(?:useradd|adduser|groupadd|docker|kubectl|ufw|mkdir|git\s+clone)\b")
_LOOKS = re.compile(
    r"^(?:sudo\s+)?(?:"
    r"kubectl\s+(?:-\S+\s+\S+\s+)*(?:get|describe|logs|top|explain|version|cluster-info|diff|api-resources"
    r"|rollout\s+(?:status|history)|config\s+(?:view|get-contexts|current-context)|auth\s+can-i)\b"
    r"|(?:docker|podman)\s+(?:ps|images|logs|inspect|version|info|stats|history|port|top"
    r"|(?:compose|container|image|volume|network)\s+(?:ps|ls|logs|inspect|config))\b"
    r"|terraform\s+(?:plan|validate|show|output|version|state\s+(?:list|show)|fmt\s+-check)\b"
    r"|helm\s+(?:list|ls|status|history|search|show|template|lint|version|get)\b"
    r"|git\s+(?:status|log|diff|show|branch$|remote\s+-v|blame)|journalctl\b|minikube\s+(?:status|ip|version)\b"
    r"|systemctl\s+(?:status|is-active|is-enabled|list-units)\b|ufw\s+(?:status|show)\b|crontab\s+-l\b"
    r"|aws\s+(?:-\S+\s+\S+\s+)*(?:s3\s+ls\b|[\w-]+\s+(?:describe|list|get)-)"
    r"|(?:az|gcloud)\s+(?:[\w-]+\s+)*(?:list|show|describe)\b|(?:npm|pip3?)\s+(?:list|ls|show|audit)\b"
    r"|(?:ls|cat|grep|head|tail|less|wc|ps|df|du|free|top|htop|ping|dig|nslookup|traceroute|ss|netstat|whoami|id|pwd"
    r"|uname|stat|file|which|env|history|hostname|uptime|nmap|find|Get-\w+)(?=\s|$)|\S+\s+(?:--version|-V|version)$)"
)
_ACTS = re.compile(
    r"\|\s*(?:sudo\s+)?(?:(?:ba|z)?sh|xargs|tee)\b|(?<![2&])>(?!&|\s*/dev/null)|&&|;|\n|\s-(?:delete|exec)\b"
)


def looks(code: str) -> bool:
    """Does this command only show something?"""
    return bool(_LOOKS.match(code.strip())) and not _ACTS.search(code.strip())


def _calls(code: str) -> list[list[str]] | None:
    """The commands of a line, or None when it does more than a rule can follow."""
    code = re.sub(r"\\\n\s*", " ", code).strip()
    try:
        lexer = shlex.shlex(code.replace("\n", " ; "), posix=True, punctuation_chars=";&|<>()")
        lexer.whitespace_split = True
        lexer.commenters = "#"
        parts = list(lexer)
    except ValueError:
        return None
    out: list[list[str]] = [[]]
    for part in parts:
        if re.fullmatch(r"&&|;+", part):
            out.append([])
        elif re.fullmatch(r"[;&|<>()]+", part) or "$" in part or "`" in part:
            return None
        else:
            out[-1].append(part)
    return [x for x in out if x]


def undo(code: str) -> list[Undo] | None:
    """How to take back a command, last part first. None when it makes something and no rule knows how to undo it."""
    if looks(code) or not _MAKES.search(code) and not _MAKERS.match(code):
        return []
    if REMOVES.search(code) or _HARMLESS.search(code):
        return []
    calls = _calls(code)
    if calls is None:
        return None
    found: list[Undo] = []
    for parts in calls:
        call = _read(parts)
        rule = _RULES.get(call.program) if call else None
        one = rule(call) if rule and call else None
        if one is None:
            if _MAKES.search(" ".join(parts)):
                return None
            continue
        if one.code or one.text:
            found.insert(0, one)
    return found


def verify(code: str) -> str:
    """A command that only looks and shows whether another one did its work, or nothing."""
    calls = _calls(code)
    call = _read(calls[-1]) if calls else None
    if not call or not call.words:
        return ""
    verb = call.words[0]
    where = call.kept(*_WHERE)
    files = [x for n, v in call.options if n in ("-f", "--filename", "-k", "--kustomize") and v for x in (n, v)]
    found: Undo | None = None
    if call.program == "kubectl" and verb in ("apply", "create"):
        kind = call.words[1:2]
        found = call("get", *files, *where) if files else call("get", *kind, *where) if kind else None
    elif call.program == "kubectl" and verb in ("run", "expose"):
        found = call("get", "pods" if verb == "run" else "services", *where)
    elif call.program in ("docker", "podman") and verb in ("run", "build", "pull"):
        found = call("ps", *([] if call.has("-d", "--detach") else ["-a"])) if verb == "run" else call("images")
    elif call.program in ("docker", "podman") and call.words[:2] == ["compose", "up"]:
        found = call("compose", *call.kept("-f", "--file"), "ps")
    elif call.program == "terraform" and verb == "apply":
        found = call("show")
    elif call.program == "helm" and verb in ("install", "upgrade") and len(call.words) > 1:
        found = call("status", call.words[1], *call.kept("-n", "--namespace"))
    elif call.program == "systemctl" and verb in ("start", "restart", "enable") and len(call.words) > 1:
        found = call("status", call.words[1])
    elif call.program == "ufw":
        found = call("status")
    elif call.program == "aws" and call.words[:2] == ["s3", "mb"]:
        found = call("s3", "ls", *call.kept(*_AWS_WHERE))
    return found.code if found else ""


_SHELL = {"for", "done", "fi", "case", "esac", "function", "[", "[[", "}", ")", "break", "continue", "return", "local"}


def programs(code: str) -> list[str] | None:
    """The programs that a piece of shell starts, or None when that cannot be told."""
    out = []
    for line in re.split(r"&&|\|\|?|;|\n", re.sub(r"\\\n\s*", " ", code)):
        words = [w for w in line.split() if not re.fullmatch(r"\w+=\S*", w)]
        while words and words[0] in ("sudo", "then", "do", "else", "time", "!", "if", "while", "until", "{", "("):
            words = words[1:]
        if words and words[0] not in _SHELL and not re.match(r"#|\w+\(\)", words[0]):
            out.append(words[0])
    return list(dict.fromkeys(out)) if all(re.fullmatch(r"[\w./+-]+", x) for x in out) else None
