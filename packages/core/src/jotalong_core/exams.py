"""Compare the notes with the objectives of an exam, to show what is still missing.

This compares words. A match means that there is a note about the objective, not that the note covers all of it or
that somebody knows it. That is why each objective can also be ticked by hand.
"""

from __future__ import annotations

import re
from collections import Counter
from collections.abc import Iterable
from typing import Any

from .course import term_key
from .models import Lesson, Note

# The objectives in short words of our own, by the numbers of the official list.
SECURITY_PLUS = """
# General security concepts (12%)
1.1 Security controls: categories and types
1.2 Fundamental concepts: CIA, AAA, zero trust, physical security, deception
1.3 Change management and its effect on security
1.4 Cryptography: PKI, encryption, hashing, certificates
# Threats, vulnerabilities and mitigations (22%)
2.1 Threat actors and their motivations
2.2 Threat vectors and attack surfaces: phishing, social engineering
2.3 Types of vulnerabilities
2.4 Signs of malicious activity: malware, network, application and password attacks
2.5 Mitigation techniques: segmentation, hardening, least privilege
# Security architecture (18%)
3.1 Architecture models: cloud, on-premises, IoT, virtualization
3.2 Secure enterprise infrastructure: firewalls, VPN, network appliances
3.3 Data protection: data types, classification, states
3.4 Resilience and recovery: backups, high availability, power
# Security operations (28%)
4.1 Securing computing resources: baselines, wireless, mobile devices, application security
4.2 Asset management: hardware, software and data
4.3 Vulnerability management: scanning, analysis, remediation
4.4 Security alerting and monitoring: SIEM, SNMP, NetFlow
4.5 Enterprise capabilities: firewall rules, IDS, web filtering, DNS filtering, email security, EDR
4.6 Identity and access management: SSO, multifactor authentication, access controls
4.7 Automation and orchestration: scripting
4.8 Incident response: process, digital forensics
4.9 Data sources for an investigation: log data
# Security program management and oversight (20%)
5.1 Security governance: policies, standards, procedures
5.2 Risk management: risk analysis, register, business impact analysis
5.3 Third-party risk: vendor assessment, agreements
5.4 Compliance and privacy
5.5 Audits and assessments: penetration tests
5.6 Security awareness: phishing campaigns, user training
"""

CKA = """
# Troubleshooting (30%)
Troubleshoot clusters and nodes
Troubleshoot cluster components
Monitor cluster and application resource usage
Manage and evaluate container output streams
Troubleshoot services and networking
# Cluster architecture, installation and configuration (25%)
Manage role based access control (RBAC)
Prepare underlying infrastructure for installing a Kubernetes cluster
Create and manage Kubernetes clusters using kubeadm
Manage the lifecycle of Kubernetes clusters
Implement and configure a highly-available control plane
Use Helm and Kustomize to install cluster components
Understand extension interfaces (CNI, CSI, CRI, etc.)
Understand CRDs, install and configure operators
# Services and networking (20%)
Understand connectivity between Pods
Define and enforce Network Policies
Use ClusterIP, NodePort, LoadBalancer service types and endpoints
Use the Gateway API to manage Ingress traffic
Know how to use Ingress controllers and Ingress resources
Understand and use CoreDNS
# Workloads and scheduling (15%)
Understand application deployments and how to perform rolling update and rollbacks
Use ConfigMaps and Secrets to configure applications
Configure workload autoscaling
Understand the primitives used to create robust, self-healing, application deployments
Configure Pod admission and scheduling (limits, node affinity, etc.)
# Storage (10%)
Implement storage classes and dynamic volume provisioning
Configure volume types, access modes and reclaim policies
Manage persistent volumes and persistent volume claims
"""

BUILT_IN = {
    "security-plus": {
        "name": "CompTIA Security+ SY0-701",
        "source": "The objectives in short words of our own, by their official numbers. CompTIA has the full list.",
        "text": SECURITY_PLUS,
    },
    "cka": {
        "name": "Certified Kubernetes Administrator (CKA)",
        "source": "From the open CNCF curriculum, CC BY 4.0, as it was in December 2026.",
        "text": CKA,
    },
}

_NUMBER = re.compile(r"^(?:objective |domain |task statement )?(\d{1,2}\.\d{1,2})\b[.:)]?\s*", re.I)
_NO_MEANING = frozenset(
    "a an and are as at by can etc for from given how in into is its of on or our own scenario that the their this to"
    " use used using various versus via vs with your apply analyze available common compare concept configure"
    " configuring contrast create define describe different enforce ensure evaluate explain following general"
    " given identify implement implementing importance know manage managing model other perform prepare process purpose"
    " related select signs summarize technique type understand understanding underlying what when which why".split()
)
_MUST = frozenset({"troubleshoot", "troubleshooting", "monitor"})  # without it, a lesson is about something else


def parse(text: str) -> list[dict[str, Any]]:
    """Objectives from a list that somebody pasted: one for each line, headings with # or numbers such as 2.0.

    When most of a list is numbered, as those of CompTIA are, a line without a number belongs to the one above it.
    """
    lines = [re.sub(r"^[\s\-–—*•·●○▪◦]+", "", line).strip() for line in text.splitlines()]
    lines = [x for x in lines if re.search(r"\w", x)]
    numbered = sum(bool(_NUMBER.match(x)) for x in lines) >= 4
    out: list[dict[str, Any]] = []
    section, seen = "", set()
    for line in lines:
        found = _NUMBER.match(line)
        heading = line.startswith("#") or found and found.group(1).endswith(".0")
        if heading or re.match(r"domain \d+\b", line, re.I):
            section = line.lstrip("# ").strip()
        elif found or not numbered:
            if line.lower() not in seen:
                seen.add(line.lower())
                out.append({"section": section, "text": line, "number": found.group(1) if found else "", "more": ""})
        elif out:
            out[-1]["more"] += f" {line}"
    return out


def _words(text: str) -> set[str]:
    return {w for w in term_key(text).split() if w not in _NO_MEANING and (len(w) > 1 or w.isdigit())}


def _about(lesson: Lesson, note: Note) -> tuple[set[str], set[str]]:
    """What a lesson is about: the words of its title, and those of its terms and topics."""

    def words(texts: Iterable[str]) -> set[str]:
        found = set()
        for text in texts:
            parts = term_key(text).split()
            found.update(parts, (a + b for a, b in zip(parts, parts[1:], strict=False)))  # "load balancer"
        return found

    names = [c.term for c in note.concepts] + [t.title for t in note.topics] + note.keywords[:12]
    return words([lesson.title]), words([lesson.title, *names])


def compare(objectives: list[dict[str, Any]], exam: str, lessons: list[tuple[Lesson, Note]]) -> list[list[Lesson]]:
    """For each objective the lessons that are about it, best first."""
    bags = [_words(_NUMBER.sub("", o["text"])) for o in objectives]
    named = [bag | _words(o["more"]) for bag, o in zip(bags, objectives, strict=True)]  # with the details below it
    common = Counter(w for bag in bags for w in bag)
    names = {w.lower() for w in re.findall(r"[\w+-]{4,}", exam) if re.search(r"\d|\+", w)}
    about = [(lesson, *_about(lesson, note)) for lesson, note in lessons]
    out = []
    for objective, bag, details in zip(objectives, bags, named, strict=True):
        found = []
        total = sum(1 / common[w] for w in bag)
        for lesson, title, words in about:
            where = f"{lesson.title} {lesson.course}".lower()
            number = objective["number"]
            if number and any(n in where for n in names) and re.search(r"(?<![\d.])\d{1,2}\.\d{1,2}(?![\d.])", where):
                # The teacher says which objective this lesson is for, so the words do not count.
                if re.search(rf"(?<![\d.]){re.escape(number)}(?![\d.])", where):
                    found.append((2.0, lesson))
                continue
            whole = _words(lesson.title)
            if whole and whole <= details and (len(whole) > 1 or common[min(whole)] < 3):
                found.append((1.5, lesson))  # such as "Phishing", which the objective names
                continue
            hits = bag & words
            if not hits or bag & _MUST - hits:
                continue
            score = sum(1 / common[w] for w in hits) / total
            in_title = len(bag & title)
            if score >= 0.6 and (len(hits) > 1 or len(bag) == 1) or in_title > 1 or in_title and score >= 0.34:
                found.append((score + in_title, lesson))
        out.append([lesson for _, lesson in sorted(found, key=lambda x: -x[0])])
    return out
