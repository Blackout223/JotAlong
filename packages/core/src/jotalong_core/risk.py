"""Says when a command from a video can do harm. JotAlong never runs a command, but people copy them."""

from __future__ import annotations

import re

_CLOUD = r"\b(?:aws|gcloud|az|doctl|oci)\b"
_KINDS_OF_RISK = [
    (
        "deletes data or resources",
        [
            r"\brm\s+(?:-\S+\s+)*-\w*[rf]|\brm\s+--(?:recursive|force)|\brmdir\s+/s|\b(?:del|erase)\s+/|\bshred\b",
            r"\bRemove-Item\b.*-(?:Recurse|Force)|\bfind\b.*\s-delete\b|\btruncate\s+-s",
            r"\bkubectl\s+(?:\S+\s+)*?(?:delete|drain)(?=\s)|\bhelm\s+(?:uninstall|delete)\b|\beksctl\s+delete\b",
            r"\bterraform\s+(?:\S+\s+)*?destroy\b|\bterraform\s+apply\b.*-destroy|\bpulumi\s+destroy\b",
            r"\b(?:docker|podman)\s+(?:\w+\s+)?(?:rm|rmi|prune)\b|\bdocker[ -]compose\s+down\b.*\s(?:-v|--volumes)\b",
            rf"{_CLOUD}.*\s(?:delete|remove|terminate|purge)(?:-[\w-]+)?\b|\baws\s+s3\s+(?:rm|rb)\b|\baws\s+s3\s+sync\b.*--delete",
            r"\b(?:DROP\s+(?:TABLE|DATABASE|SCHEMA|INDEX|USER|VIEW)|TRUNCATE\s+TABLE|DELETE\s+FROM)\b",
            r"\bgit\s+clean\s+-\w*f|\bgit\s+branch\s+-D\b|\b(?:userdel|groupdel|deluser)\b|\bcrontab\s+-r\b",
            r"\bapt(?:-get)?\s+purge\b|\b(?:lv|vg|pv)remove\b",
        ],
    ),
    (
        "can wipe a disk",
        [
            r"\bmkfs\b|\bdd\s+.*\bof=/dev/|\b(?:fdisk|parted|wipefs)\s+(?!-l\b)\S|>\s*/dev/(?:sd|nvme|vd)|(?:^|\s)format\s+[A-Z]:(?=\s|$)"
        ],
    ),
    (
        "throws away changes that were not saved elsewhere",
        [
            r"\bgit\s+reset\s+.*--hard\b|\bgit\s+push\s+.*(?:--force\b|\s-f\b)|\bgit\s+(?:checkout|restore)\s+(?:--\s+)?\.(?:\s|$)"
        ],
    ),
    (
        "runs a program straight from the internet",
        [
            r"\b(?:curl|wget|iwr|irm)\b[^|]*\|\s*(?:sudo\s+)?(?:ba|z|da)?sh\b|\biex\b.*\b(?:irm|iwr|DownloadString)\b|\|\s*iex\b"
        ],
    ),
    (
        "makes the system less secure",
        [
            r"\bchmod\s+(?:-\S+\s+)*(?:0?777|a\+rwx)\b|\bchown\s+-\w*R|\bsetenforce\s+0\b|\bufw\s+disable\b",
            r"\biptables\s+(?:-F|--flush)\b|\bnetsh\s+advfirewall\b.*\boff\b|\bsystemctl\s+(?:stop|disable)\s+(?:firewalld|ufw)\b",
            r"\bSet-ExecutionPolicy\s+.*\b(?:Unrestricted|Bypass)\b|--privileged\b|\bauthorize-security-group-ingress\b.*\s0\.0\.0\.0/0",
        ],
    ),
    (
        "changes resources without asking first",
        [r"\bterraform\s+apply\b.*-auto-approve\b"],
    ),
    (
        "can cost money",
        [
            r"\bterraform\s+apply\b|\bpulumi\s+up\b|\beksctl\s+create\b|\baws\s+.*\b(?:run-instances|purchase-[\w-]+)",
            r"\baws\s+(?:eks|rds|ec2|elbv2|elb|redshift|emr|elasticache|opensearch|sagemaker|dynamodb)\s+create-"
            r"(?:cluster|nodegroup|db-\w+|nat-gateway|load-balancer|instance|volume|cache-cluster|endpoint|domain|table)",
            r"\bgcloud\s+.*\b(?:instances|clusters)\s+create\b|\baz\s+(?:vm|aks|vmss|sql\s+\w+)\s+create\b|\baws\s+cloudformation\s+(?:create-stack|deploy)\b",
        ],
    ),
    ("stops or restarts the computer", [r"^\s*(?:sudo\s+)?(?:shutdown|reboot|poweroff|halt|init\s+[06])\b"]),
]
_PATTERNS = [(what, re.compile("|".join(patterns), re.I | re.M)) for what, patterns in _KINDS_OF_RISK]
RISKS = [what for what, _ in _KINDS_OF_RISK]
_COMMENT = re.compile(r"^\s*(?:#|//|--\s).*$", re.M)


def risks(code: str) -> list[str]:
    """What the code can do that somebody should know before copying it. A comment does nothing."""
    code = _COMMENT.sub("", code)
    return [what for what, pattern in _PATTERNS if pattern.search(code)]


def warning(code: str) -> str:
    """One sentence, or nothing."""
    found = risks(code)
    if not found:
        return ""
    return f"Careful, this {found[0] if len(found) == 1 else ', '.join(found[:-1]) + ' and ' + found[-1]}."
