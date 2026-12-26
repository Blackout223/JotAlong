"""The glossary over all courses, the concept map, learning paths, and explanations that differ."""

import pytest
from jotalong_core.knowledge import _differs, build_knowledge
from jotalong_core.models import Comparison, Concept, Item, Lesson, Note, Relation, Topic
from test_server import client  # noqa: F401


def note(n: int, course: str, teacher: str = "", points=(), **terms) -> tuple[Lesson, Note]:
    where = Lesson(
        n, f"k{n}", "https://x.test", f"Lesson {n}", course, teacher=teacher, time_link="https://x.test?t={t}"
    )
    made = Note(f"Lesson {n}", "rules")
    made.concepts = [
        Concept(k.replace("_", " "), Item(v, 10.0 * i, "said")) for i, (k, v) in enumerate(terms.items(), 1)
    ]
    made.topics = [Topic("Topic", 0, 99, points=[Item(p, 50) for p in points])]
    return where, made


COURSE = [
    note(1, "Kubernetes", "Ana", Container="A container is a package that holds an application.",
         Pod="A Pod is the smallest unit, and it wraps one or more containers."),
    note(2, "Kubernetes", "Ana", Deployment="A Deployment is a controller that keeps Pods running."),
    note(3, "Kubernetes", "Ana", Service="A Service is a stable address in front of a group of Pods."),
]  # fmt: skip


def test_a_path_leads_through_what_a_term_rests_on():
    terms = build_knowledge(COURSE)["terms"]
    assert terms["deployment"]["path"] == ["container", "pod", "deployment"]
    assert terms["pod"]["uses"] == ["container"] and terms["pod"]["used_by"] == ["deployment", "service"]


def test_the_same_word_in_another_course_is_something_else():
    nmap = note(4, "Security", Nmap="Nmap is a tool that shows which services answer and which pods are green.")
    terms = build_knowledge([*COURSE, nmap])["terms"]
    assert terms["nmap"]["uses"] == [], "a service that answers is not a Kubernetes Service"
    eks = note(5, "AWS", EKS="EKS is a managed control plane that runs your Pod and your Deployment.")
    assert build_knowledge([*COURSE, eks])["terms"]["eks"]["uses"] == ["pod", "deployment"], "written like the names"


def test_what_a_course_explains_later_is_related_and_not_a_foundation():
    early = note(1, "Kubernetes", Pod="A Pod is the smallest unit, and later a Deployment creates it.")
    late = note(2, "Kubernetes", Deployment="A Deployment is a controller that creates each Pod.")
    terms = build_knowledge([early, late])["terms"]
    assert terms["pod"]["uses"] == [] and terms["pod"]["path"] == ["pod"]
    assert terms["deployment"]["uses"] == ["pod"]


def test_terms_that_explain_each_other_never_make_a_circle():
    one = note(1, "C", Key="A key opens a lock and a door.", Lock="A lock needs a key and a door.",
               Door="A door has a lock and a key.")  # fmt: skip
    terms = build_knowledge([one])["terms"]
    for key, term in terms.items():
        assert term["path"][-1] == key and len(term["path"]) == len(set(term["path"]))
        for step in term["path"]:
            before = term["path"][: term["path"].index(step)]
            assert set(terms[step]["uses"]) <= set(before)


def test_a_course_begun_first_comes_first_whatever_its_name():
    aws = note(9, "AWS", "Tom", Pod="A Pod is the smallest unit that you can schedule on a cluster.")
    pod = build_knowledge([aws, *COURSE])["terms"]["pod"]
    assert [e["teacher"] for e in pod["explained"]] == ["Ana", "Tom"]
    assert pod["explained"][1]["link"] == "https://x.test?t=10"


def test_comparisons_and_what_a_model_saw_connect_terms():
    where, made = note(1, "C", NodePort="It opens a port.", LoadBalancer="It asks the cloud.")
    made.comparisons = [Comparison(["NodePort", "LoadBalancer", "Unknown"])]
    made.relations = [Relation("NodePort", "is simpler than", "LoadBalancer", "ai"), Relation("X", "is", "NodePort")]
    terms = build_knowledge([(where, made)])["terms"]
    assert terms["nodeport"]["related"] == ["loadbalancer"]
    link = {"from": "nodeport", "relation": "is simpler than", "to": "loadbalancer"}
    assert terms["nodeport"]["relations"] == terms["loadbalancer"]["relations"] == [link]


def test_what_a_model_added_is_no_foundation():
    where, made = note(1, "C", Pod="A Pod is a unit.", Job="A Job runs a Pod.")
    made.concepts[1].definition.origin = "extra"
    assert build_knowledge([(where, made)])["terms"]["job"]["uses"] == []


def test_names_that_no_lesson_explains():
    said = ["The API stores it in etcd.", "Every call goes to the API first.", "RBAC is a way to give rights."]
    more = ["We turn RBAC on.", "It is OK.", "It is OK again.", "Use MFA.", "Always use MFA."]
    one = note(1, "C", points=[*said, *more], Multi_factor_authentication="A login with a second proof.")
    found = build_knowledge([one])["unexplained"]
    assert [(u["term"], u["uses"]) for u in found] == [("API", 2)], "RBAC is explained, and MFA is a known term"


@pytest.mark.parametrize(
    ("a", "b", "expected"),
    [
        ("A security group is a stateful firewall.", "A security group is a stateless firewall.", "stateful"),
        ("SSH listens on port 22 by default.", "SSH uses port 2222 by default here.", "port 2222"),
        ("It hides a message for 30 seconds by default.", "By default the message is hidden for 60 seconds.", "60 sec"),
        ("A Pod can hold more than one container.", "A Pod cannot hold more than one container.", "not"),
        ("Keep three copies of your backup.", "Keep five copies of your backup.", "3 copies"),
        # The same in other words, more detail, or another subject
        ("A Pod is the smallest unit you can deploy.", "A Pod wraps one or more containers.", ""),
        ("Nmap scans the first 1000 ports.", "Nmap shows which ports are open.", ""),
        ("Least privilege gives only what is needed.", "Least privilege is not giving everyone admin rights.", ""),
        ("Phishing asks for passwords.", "Phishing asks for passwords by email.", ""),
        ("Use port 22 for the server.", "Use port 443 to open the website in a browser.", ""),
    ],
)
def test_explanations_that_differ(a, b, expected):
    found = _differs(a, b, {"security", "group", "ssh", "pod", "nmap", "phishing", "least", "privilege"})
    assert expected in found if expected else found == ""


def test_a_disagreement_shows_both_places_and_judges_neither():
    one = note(1, "A", "Ana", Retention="Retention is 4 days by default for each message.")
    two = note(2, "B", "Tom", Retention="Retention is 14 days by default for each message.")
    found = build_knowledge([one, two])["terms"]["retention"]["disagree"]
    assert [(d["a"]["teacher"], d["b"]["teacher"], d["what"]) for d in found] == [
        ("Ana", "Tom", "“4 days” and “14 days”")
    ]
    same = note(1, "A", Retention="Retention is 4 days by default.", points=["Retention is 14 days by default."])
    assert build_knowledge([same])["terms"]["retention"]["disagree"] == [], "one lesson does not argue with itself"


def test_nothing_yet(client):  # noqa: F811
    assert client.get("/api/knowledge").json() == {"terms": {}, "unexplained": []}
