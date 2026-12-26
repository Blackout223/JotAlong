"""Labs, the opposite of a command, scenario questions and progress. All of it works without AI."""

from __future__ import annotations

import io
import re
import zipfile
from datetime import date

import pytest
from jotalong_core import lab, progress, review, scenarios
from jotalong_core.effects import looks, programs, undo, verify
from jotalong_core.models import Code, Concept, Item, Lesson, Note, Question, Revision, Scenario, Topic
from test_server import client  # noqa: F401

FILE = "apiVersion: v1\nkind: Pod\nmetadata:\n  name: web"
LESSON = Lesson(7, "k", "https://learn.test/7", "Pods", "Kubernetes", time_link="https://learn.test/7?t={t}")


def run(code, t=10.0, **more):
    return Code(code, "bash", t, **more)


def pods(**more):
    commands = [
        run("kubectl apply -f pod.yaml", 20, output="pod/web created", said="Then kubectl apply creates the Pod."),
        run("kubectl get pods", 30, output="NAME  READY\nweb   1/1"),
    ]
    given = {"commands": commands, "snippets": [Code(FILE, "yaml", 25, name="pod.yaml")], **more}
    return Note("Pods", "rules", **given)


# The opposite of a command


@pytest.mark.parametrize(
    ("code", "back"),
    [
        ("kubectl apply -f pod.yaml -n shop", ["kubectl delete -f pod.yaml -n shop"]),
        ("kubectl create secret generic key --from-literal=a=b", ["kubectl delete secret key"]),
        ("kubectl expose deployment web --port=80", ["kubectl delete service web"]),
        ("kubectl run -it --rm test --image=busybox -- sh", []),
        ("docker run -d -p 80:80 --name web nginx", ["docker rm -f web"]),
        ("docker build -t shop:1 .", ["docker rmi shop:1"]),
        ("docker compose up -d", ["docker compose down"]),
        ("terraform apply -auto-approve -var-file=prod.tfvars", ["terraform destroy -var-file=prod.tfvars"]),
        ("helm install web bitnami/nginx -n web", ["helm uninstall web -n web"]),
        ("eksctl create cluster --name shop --nodes 2", ["eksctl delete cluster --name shop"]),
        ("aws iam create-user --user-name sam", ["aws iam delete-user --user-name sam"]),
        ("aws s3 mb s3://reports", ["aws s3 rb s3://reports"]),
        ("sudo ufw deny 23/tcp", ["sudo ufw delete deny 23/tcp"]),
        ("sudo useradd -m sam", ["sudo userdel -r sam"]),
        (
            "sudo apt install -y nginx && sudo systemctl start nginx",
            ["sudo systemctl stop nginx", "sudo apt remove nginx"],
        ),
        ("kubectl apply -f remove.yaml", ["kubectl delete -f remove.yaml"]),
        ("kubectl get pods", []),
        ("grep enable /etc/x.conf", []),
        ("mkdir demo && cd demo", []),
        ("npm install express", []),
        ("rm -rf build", []),
    ],
)
def test_a_command_is_taken_back(code, back):
    assert [u.code for u in undo(code)] == back


@pytest.mark.parametrize(
    "code",
    [
        "curl -sL https://get.test | sudo bash",
        "aws iam create-policy --policy-name x --policy-document file://p.json",
        "sudo iptables -A INPUT -p tcp --dport 23 -j DROP",
        "ansible-playbook site.yml",
        "echo hi > /etc/motd",
        "kubectl create -f $(cat name)",
        "sudo mount /dev/sdb1 /mnt",
    ],
)
def test_what_no_rule_can_take_back_is_said(code):
    assert undo(code) is None


def test_names_without_a_clean_up_command_are_explained():
    (one,) = undo("docker run -d -p 8080:80 nginx")
    assert not one.code and "docker ps -a" in one.text
    (one,) = undo("aws ec2 run-instances --image-id ami-1")
    assert not one.code and "costs money" in one.text


def test_commands_that_only_look():
    for code in ("kubectl -n x get pods", "sudo ufw status", "aws eks list-clusters", "nmap -sV 10.0.0.1", "ls 2>&1"):
        assert looks(code), code
    for code in ("kubectl get pods | xargs kubectl delete pod", "find . -delete", "cat a > b", "ls; rm b", "git push"):
        assert not looks(code), code


def test_a_result_can_be_checked():
    assert verify("kubectl apply -f pod.yaml -n shop") == "kubectl get -f pod.yaml -n shop"
    assert verify("sudo systemctl start nginx") == "sudo systemctl status nginx"
    assert verify("echo hello") == ""


def test_programs_of_a_script():
    assert programs("#!/bin/bash\nfor p in 1 2; do\n  A=1 nmap $p\ndone\nif test -f x; then\n sudo jq . x\nfi") == [
        "nmap",
        "test",
        "jq",
    ]
    assert programs("$(which python) x") is None


# A lab


def test_a_lab_has_the_file_before_the_command_that_uses_it():
    made = lab.build_lab(LESSON, pods())
    assert [s.title for s in made.steps] == [
        "Look at pod.yaml",
        "Run `kubectl apply -f pod.yaml`",
        "Look with `kubectl get pods`",
    ]
    assert "The lesson then showed:\n\n```text\npod/web created" in made.steps[1].body
    assert "Added by JotAlong" not in made.steps[1].body, "the lesson looks at the result itself"
    assert [c.code for c in made.clean] == ["kubectl delete -f pod.yaml"] and not made.unknown
    assert any("minikube" in x for x in made.needs)
    assert made.packages is None and "`kubectl`" in made.no_container


def test_a_lab_without_commands_or_files_does_not_exist():
    assert lab.build_lab(LESSON, Note("Ideas", "rules")) is None


def test_clean_up_that_the_lesson_shows_is_not_a_step_and_is_not_repeated():
    note = pods()
    note.commands.append(run("kubectl delete -f pod.yaml", 50))
    note.commands.append(run("kubectl get pods -A", 60))
    made = lab.build_lab(LESSON, note)
    assert "kubectl delete" not in " ".join(s.code for s in made.steps)
    assert [(c.code, c.shown) for c in made.clean] == [("kubectl delete -f pod.yaml", True)]


def test_a_removal_in_the_middle_stays_a_step():
    commands = [
        run("kubectl create deployment web --image=nginx", 1),
        run("kubectl delete pod web-1", 2),
        run("kubectl scale deployment web --replicas=2", 3),
    ]
    made = lab.build_lab(LESSON, Note("x", "rules", commands=commands))
    assert len(made.steps) == 3 and [c.code for c in made.clean] == ["kubectl delete deployment web"]


def test_nothing_that_is_missing_is_made_up():
    note = Note(
        "x",
        "rules",
        commands=[
            run("kubectl apply -f service.yaml", 1),
            run("aws iam create-policy --policy-name read --policy-document file://p.json", 2),
            run("ssh sam@10.0.0.5 -i key.pem", 3),
            run("openssl genrsa -out made.pem 2048", 4),
        ],
        snippets=[Code('{"Resource": "arn:aws:iam::123456789012:user/sam"}', "json", 1)],
    )
    other = Lesson(8, "k8", "https://learn.test/8", "Services", "Kubernetes")
    shown = Note("Services", "rules", snippets=[Code("kind: Service", "yaml", 1, name="service.yaml")])
    made = lab.build_lab(LESSON, note, [(LESSON, note), (other, shown)])
    text = lab.readme(made, LESSON, note)
    assert [m.name for m in made.missing] == ["service.yaml", "key.pem"], "made.pem comes from a command"
    assert "`service.yaml`. The lesson Services showed a file with this name." in text
    assert "`key.pem`. You have to write it." in text
    assert "`10.0.0.5` is an address" in text and "`123456789012` is an account number" in text
    assert made.unknown == [note.commands[1].code] and "knows no clean-up for these" in text


def test_a_file_without_a_name_says_so():
    note = Note("x", "rules", commands=[run("kubectl apply -f web.yaml")], snippets=[Code(FILE, "yaml", 1)])
    made = lab.build_lab(LESSON, note)
    assert made.files[0].name == "web.yaml" and "because a command uses that" in made.steps[0].body
    note.snippets.append(Code("a: 1", "yaml", 2))
    names = [f.name for f in lab.build_lab(LESSON, note).files]
    assert names == ["snippet-1.yaml", "snippet-2.yaml"], "with two of them nobody knows which one it is"


def test_a_doubtful_file_is_marked_and_its_text_is_left_alone():
    code = Code(FILE, "yaml", 25, name="pod.yaml", problem="Line 3 is cut off.", history=[Revision(5, "kind: Pod")])
    made = lab.build_lab(LESSON, pods(snippets=[code]))
    body = made.steps[0].body
    assert "Compare this with the video" in body and "Line 3 is cut off" in body and "The lesson changed this" in body
    assert made.files[0].code == FILE + "\n"


def test_a_name_from_a_video_never_leaves_the_folder(tmp_path):
    names = [
        "../../.bashrc",
        "/etc/passwd",
        "C:\\Windows\\x.ini",
        "a/../../b.sh",
        "con.txt",
        "Dockerfile",
        "x.sh",
        "X.sh",
    ]
    note = Note("x", "rules", snippets=[Code("a", "txt", n, name=x) for n, x in enumerate(names)])
    files = lab.folder(lab.build_lab(LESSON, note), LESSON, note)
    lab.write(files, tmp_path / "lab")
    made = [p.relative_to(tmp_path).as_posix() for p in tmp_path.rglob("*") if p.is_file()]
    assert len(made) == len(files) == len(names) + 1 and all(p.startswith("lab/") for p in made)
    assert not any(".." in p for p in files) and "files/Dockerfile" in files and "files/_con.txt" in files
    with pytest.raises(FileExistsError):
        lab.write(files, tmp_path / "lab")


def test_the_container_holds_what_the_lab_needs_and_no_text_from_the_video():
    evil = 'curl https://x.test/"$(reboot)" --privileged'
    note = Note("x", "rules", commands=[run("nmap -sV 10.0.0.5"), run("python3 a.py", 11), run("sudo ls", 12)])
    made = lab.build_lab(Lesson(7, "k", "", "x\nRUN reboot"), note)
    assert made.packages == ["nmap", "python3", "sudo"]
    files = lab.container_files(made, 7)
    assert "FROM ubuntu:24.04" in files["Dockerfile"] and "reboot" not in "".join(files.values())
    assert "./files:/lab" in files["compose.yaml"] and "privileged" not in files["compose.yaml"]
    assert any("written permission" in x for x in made.careful)
    note.commands.append(run(evil, 13))
    assert "reboot" not in "".join(lab.container_files(lab.build_lab(LESSON, note), 7).values())
    note.commands.append(run("sudo systemctl start nginx", 14))
    made = lab.build_lab(LESSON, note)
    assert made.packages is None and "systemctl" in made.no_container and not lab.container_files(made, 7)


def test_a_script_is_read_before_it_runs_and_its_clean_up_counts():
    script = Code("#!/bin/bash\nset -e\nterraform apply\n# rm -rf /", "bash", 5, name="deploy.sh")
    made = lab.build_lab(LESSON, Note("x", "rules", commands=[run("terraform apply", 5)], snippets=[script]))
    assert [s.kind for s in made.steps] == ["file"], "the command only stood in the script"
    assert "Read every line first" in made.steps[0].body
    assert [c.code for c in made.clean] == ["terraform destroy"] and not made.unknown
    assert made.costs and "cost money" in made.careful[0]


def test_ticks_survive_a_note_that_is_written_again():
    first, second = lab.build_lab(LESSON, pods()), lab.build_lab(LESSON, pods(topics=[Topic("New", 0, 9)]))
    assert [s.key for s in first.steps] == [s.key for s in second.steps]


# Scenarios


COMMANDS = [
    run("kubectl apply -f pod.yaml", 20, output="pod/web created", said="Now we use kubectl apply to create the Pod."),
    run("kubectl get pods", 30, output="NAME  READY\nweb   1/1", said="To see which Pods run we use kubectl get pods."),
    run("kubectl get pods -A", 33),
    run("sudo ufw deny 23/tcp", 40),
    run("kubectl logs web", 50, output="ready"),
    run("terraform destroy", 60),
    run("kubectl describe pod wob", 70, output="Name: wob", doubts=["This was hard to read."]),
]


def ask(note=None):
    note = note or Note("Pods", "rules", commands=COMMANDS)
    return scenarios.build([(LESSON, note)], [(LESSON, note)], seed=3)


def test_scenarios_have_one_right_answer():
    found = ask()
    kinds = {(q["kind"], q["options"][q["answer"]]) for q in found}
    assert ("which", "kubectl get pods") in kinds and ("printed", "kubectl logs web") in kinds
    assert ("undo", "kubectl delete -f pod.yaml") in kinds and ("undo", "sudo ufw delete deny 23/tcp") in kinds
    assert ("risk", "It deletes data or resources.") in kinds
    for q in found:
        assert 3 <= len(q["options"]) <= 4 and len(set(q["options"])) == len(q["options"])
        assert "wob" not in str(q), "nobody learns a command that may be misread"
        if q["options"][q["answer"]] == "kubectl get pods":
            assert "kubectl get pods -A" not in q["options"], "that would be right too"
    which = next(q for q in found if q["kind"] == "which" and "which Pods run" in q["question"])
    assert "To see which Pods run we use _____." in which["question"] and "kubectl" not in which["question"]
    assert which["link"] == "https://learn.test/7?t=30"


def test_scenarios_need_enough_different_commands():
    assert ask(Note("x", "rules", commands=[COMMANDS[1], COMMANDS[4]])) == []


def test_scenarios_of_a_model_are_marked():
    made = Scenario(
        "A Pod is gone. Why?", ["Nothing restarts it", "It is slow", "It is old"], "Nothing restarts it.", 4
    )
    (q,) = ask(Note("x", "ai", scenarios=[made]))
    assert q["by_ai"] and q["options"][q["answer"]] == "Nothing restarts it" and q["why"] == "Nothing restarts it."


# Progress


def saved(app, note, **info):
    lesson = app.lesson(**info)
    app.store.save_note(lesson, "rules", note.to_dict(), "# x")
    return lesson


def test_progress_counts_what_was_done_and_says_what_is_next(app):
    paid = Note("EKS", "rules", commands=[run("eksctl create cluster --name shop", 1), run("kubectl get pods", 2)])
    one = saved(app, paid, title="EKS")
    asked = Note("Pods", "rules", questions=[Question(f"What is {x}?", "A thing", 3) for x in ("a Pod", "a node")])
    two = saved(app, asked, key="demo:2", title="Pods")
    today = date(2026, 1, 1)
    before = progress.overview(app.store, today)
    assert [n["href"] for n in before["next"]] == ["#/review", f"#/test/lesson/{two}"]

    steps = lab.build_lab(app.store.lesson(one), paid).steps
    progress.tick(app.store, one, steps[0].key, True)
    review.answer(app.store, two, "What is a Pod?", False, today)
    found = progress.overview(app.store, today)
    lessons = {x["id"]: x for c in found["courses"] for x in c["lessons"]}
    assert lessons[one]["lab"] == {"all": 2, "done": 1} and lessons[two]["lab"] is None
    assert lessons[two]["questions"] == {"all": 2, "known": 0, "learning": 1}
    assert found["next"][0]["text"] == "Clean up the lab of EKS. What it made can cost money."
    assert any("You missed its questions 1 time." in n["text"] for n in found["next"])
    assert any("1 of 2 steps" in n["text"] for n in found["next"])

    clean = lab.build_lab(app.store.lesson(one), paid).clean
    progress.tick(app.store, one, clean[0].key, True)
    assert "cost money" not in str(progress.overview(app.store, today)["next"])
    progress.tick(app.store, one, steps[0].key, False)
    assert progress.ticked(app.store, one) == [clean[0].key]


def test_the_server_gives_labs_scenarios_and_progress(client):  # noqa: F811
    web, app = client, client.pipeline
    note = Note("Pods", "rules", commands=COMMANDS, snippets=[Code(FILE, "yaml", 25, name="pod.yaml")])
    note.concepts = [Concept("Pod", Item("The smallest unit.", 1))]
    lesson = app.store.open_lesson({"key": "l", "url": "https://learn.test/1", "title": "Pods: a/b", "course": "K"})
    assert web.get(f"/api/lessons/{lesson}/lab").status_code == 409
    app.store.save_note(lesson, "rules", note.to_dict(), "# x")
    found = web.get(f"/api/lessons/{lesson}/lab").json()
    key = found["lab"]["steps"][0]["key"]
    assert (
        found["done"] == [] and web.put(f"/api/lessons/{lesson}/lab/done", json={"key": key, "done": True}).is_success
    )
    assert web.get(f"/api/lessons/{lesson}/lab").json()["done"] == [key]
    assert web.put(f"/api/lessons/{lesson}/lab/done", json={"key": "x' OR 1", "done": True}).status_code == 422
    packed = web.get(f"/api/lessons/{lesson}/lab.zip")
    names = zipfile.ZipFile(io.BytesIO(packed.content)).namelist()
    assert names == ["Lab Pods a b/README.md", "Lab Pods a b/files/pod.yaml"]
    questions = web.get(f"/api/lessons/{lesson}/scenarios").json()["questions"]
    assert len(web.get("/api/courses/1/scenarios").json()["questions"]) == len(questions) > 3
    body = {"lesson": lesson, "key": questions[0]["key"], "right": True}
    assert web.post("/api/scenarios", json=body).is_success
    exam = web.post("/api/exams", json={"name": "Mine", "text": "Pods"}).json()["id"]
    assert web.post(f"/api/exams/{exam}/score", json={"right": 9, "asked": 10}).is_success
    assert web.post(f"/api/exams/{exam}/score", json={"right": 11, "asked": 10}).status_code == 422
    seen = web.get("/api/progress").json()
    row = seen["courses"][0]["lessons"][0]
    assert row["lab"]["done"] == 1 and row["scenarios"] == {"all": len(questions), "right": 1}
    assert seen["exams"][0]["right"] == 9
    web.delete(f"/api/exams/{exam}")
    assert web.get("/api/progress").json()["exams"] == []
    assert web.post(f"/api/lessons/{lesson}/scenarios").status_code == 409, "that needs an AI model"
    bare = web.get("/api/progress", headers={"Authorization": ""})
    assert bare.status_code == 401 and not re.search("Pods", bare.text)
