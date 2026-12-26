"""Files that are put back together from several screenshots, and what the note says about them."""

import json
import random

import pytest
from jotalong_basic.extract import find_commands, find_snippets
from jotalong_core.models import Frame, Note, OcrLine
from jotalong_core.render import code_block

PROGRAM = """import json
import logging
from pathlib import Path

LIMIT = 40
REGION = "eu-west-2"

def load(path):
    data = json.loads(Path(path).read_text())
    for item in data:
        item["seen"] = True
    return data

def save(path, data):
    text = json.dumps(data)
    Path(path).write_text(text)
    return len(text)

class Store:
    def __init__(self, path):
        self.path = path
        self.items = load(path)

    def add(self, item):
        self.items.append(item)
        save(self.path, self.items)

    def count(self):
        return len(self.items)

store = Store("items.json")
print(store.count())""".split("\n")
WEB = """apiVersion: apps/v1
kind: Deployment
metadata:
  name: web
spec:
  replicas: 1
  template:
    spec:
      containers:
        - name: web
          image: nginx:1.25""".split("\n")


def shot(t, lines, first=0, tab="", conf=0.96, numbers=False, skip=()):
    """A screenshot of an editor, as text recognition returns it: boxes, and nothing where a line is blank."""
    boxes = [OcrLine(tab, 100, 10, len(tab) * 8, 16, 0.97)] if tab else []
    for i, line in enumerate(lines):
        y = 100 + i * 30
        if numbers:
            number = str(first + i + 1)
            boxes.append(OcrLine(number, 80 - 10 * len(number), y, 10 * len(number), 20, 0.95))
        text = line.strip()
        if text and i not in skip:
            sure = conf.get(i, 0.96) if isinstance(conf, dict) else conf
            boxes.append(OcrLine(text, 120 + 10 * (len(line) - len(line.lstrip())), y, len(text) * 10, 20, sure))
    return Frame(int(t * 10), t, "", lines=boxes)


@pytest.mark.parametrize("numbers", [False, True])
def test_a_file_that_scrolls_is_joined_with_its_blank_lines(numbers):
    frames = [shot(10 + p, PROGRAM[p : p + 12], p, "store.py", numbers=numbers) for p in (0, 6, 13, 20)]
    [code] = find_snippets(frames)
    assert code.code == "\n".join(PROGRAM)
    assert (code.name, code.joined, code.doubts, code.history, code.problem) == ("store.py", 4, [], [], "")


@pytest.mark.parametrize("numbers", [False, True])
def test_nothing_is_ever_invented(numbers):
    """Lines go missing, letters are misread, and the scrolling is uneven. Each line must still be one of the file."""
    alike = str.maketrans("l", "1")
    real = [x.strip().translate(alike) for x in PROGRAM]
    for seed in range(40):
        rnd = random.Random(seed)
        at, frames = 0, []
        while True:
            seen = [x.replace("l", "1", 1) if x and rnd.random() < 0.1 else x for x in PROGRAM[at : at + 12]]
            lost = [i for i in range(12) if rnd.random() < 0.1]
            frames.append(shot(10 + 20 * len(frames), seen, at, numbers=numbers, skip=lost))
            if at + 12 >= len(PROGRAM):
                break
            at = min(len(PROGRAM) - 12, at + rnd.randint(1, 7))
        for code in find_snippets(frames):
            rest = iter(real)
            for line in (x.strip().translate(alike) for x in code.code.split("\n") if x.strip()):
                assert line in rest, (seed, line)  # in the order of the file


def test_parts_that_do_not_meet_stay_apart():
    first, last = shot(10, PROGRAM[:10], 0, "store.py"), shot(20, PROGRAM[20:], 20, "store.py")
    top, bottom = find_snippets([first, last])
    assert top.code == "\n".join(PROGRAM[:10])
    assert "part 1 of 2" in top.problem and "part 2 of 2" in bottom.problem
    assert "lines may be missing" in bottom.problem
    between = shot(30, PROGRAM[6:24], 6, "store.py")
    [whole] = find_snippets([first, last, between])
    assert whole.code == "\n".join(PROGRAM)


def test_line_numbers_tell_that_the_beginning_is_missing():
    [code] = find_snippets([shot(10, PROGRAM[13:25], 13, numbers=True)])
    assert "from line 14" in code.problem


def test_changes_are_kept_and_shown():
    more = [x.replace("replicas: 1", "replicas: 3") for x in WEB]
    wider = more[:6] + ["  selector:", "    app: web"] + more[6:]
    [code] = find_snippets([shot(5, WEB[:8]), shot(12, WEB), shot(100, more), shot(200, wider)])
    assert code.code == "\n".join(wider)
    assert [(x.t, x.code) for x in code.history] == [(100, "\n".join(WEB)), (200, "\n".join(more))]
    text = code_block(code, "Read from the screen:")
    assert "> [!note]- The file changed at 01:40: 1 line added, 1 removed" in text
    assert "> -  replicas: 1\n> +  replicas: 3" in text
    again = Note.from_dict(json.loads(json.dumps(Note("T", "rules", snippets=[code]).to_dict())))
    assert again.snippets == [code]


def test_typing_is_not_a_change():
    frames = [shot(5 + 6 * n, [*WEB[:n], WEB[n][:-2]]) for n in range(4, len(WEB))]
    [code] = find_snippets([*frames, shot(90, WEB)])
    assert (code.code, code.history) == ("\n".join(WEB), [])


def test_files_that_look_alike_stay_apart():
    service = ["apiVersion: v1", "kind: Service", "metadata:", "  name: web", "spec:", "  type: NodePort"]
    config = ["apiVersion: v1", "kind: ConfigMap", "metadata:", "  name: web", "data:", "  mode: dark"]
    assert len(find_snippets([shot(5, service), shot(60, config)])) == 2
    a, b = find_snippets([shot(5, WEB, tab="one.yaml"), shot(60, WEB, tab="two.yaml")])
    assert (a.name, b.name) == ("one.yaml", "two.yaml")


def test_a_list_of_files_does_not_name_the_open_one():
    frame = shot(5, WEB)
    frame.lines += [OcrLine(x, 2, 500 + 30 * n, 90, 16, 0.9) for n, x in enumerate(("one.yaml", "two.yaml"))]
    assert find_snippets([frame])[0].name == ""


def test_doubtful_places_are_named():
    odd = [x.replace("nginx:1.25", "nginx:l.25") for x in WEB]
    [code] = find_snippets([shot(5, WEB), shot(20, WEB), shot(40, odd)])
    assert code.code == "\n".join(WEB)
    assert code.doubts == ["Line 11 was also read as `image: nginx:l.25`."]
    [code] = find_snippets([shot(5, WEB, conf={5: 0.6, 9: 0.3})])
    assert code.doubts == ["Line 6 was hard to read.", "Line 10 could not be read."]
    assert "*Check this against the video:*" in code_block(code, "From the screen:")
    assert "was hard to read" not in str(find_snippets([shot(5, WEB, conf={5: 0.6}), shot(9, WEB)])[0].doubts)


def test_a_corrected_command_shows_what_was_read():
    line = OcrLine("$ kubectl get pods -1 app=web", 10, 10, 290, 20, 0.95)
    [command] = find_commands([], [Frame(1, 5, "", lines=[line])])
    assert (command.code, command.original) == ("kubectl get pods -l app=web", "kubectl get pods -1 app=web")
    assert "*Read from the screen as* `kubectl get pods -1 app=web`" in code_block(command, "From the screen:")


def test_two_readings_of_a_command_are_both_kept():
    reads = ["$ kubectl describe pod web-frontend", "$ kubectl describe pod web-frontenc"]
    frames = [Frame(n, n, "", lines=[OcrLine(x, 10, 10, 350, 20, 0.95)]) for n, x in enumerate(reads)]
    [command] = find_commands([], frames)
    assert command.doubts == ["Also read as `kubectl describe pod web-frontenc`."]


def test_added_brackets_leave_the_original_to_compare():
    [code] = find_snippets([shot(5, ['"Statement": [', "  {", '    "Effect": "Allow",', '    "Action": "s3:Get"'])])
    assert json.loads(code.code)["Statement"] and "}" not in code.original
    assert "As it was read from the screen" in code_block(code, "From the screen:")


def test_a_line_of_code_is_not_the_name_of_a_topic():
    from jotalong_basic.topics import slide_title

    frame = shot(5, WEB)
    frame.lines[3].h = 40  # text recognition measures the height of a line badly now and then
    assert slide_title(frame) == ""
    frame.lines.insert(0, OcrLine("Deployments", 100, 20, 300, 60, 0.98))
    assert slide_title(frame) == "Deployments"
