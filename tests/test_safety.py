"""What a video shows is never trusted: it cannot run in a notes app, and commands that do harm say so."""

import pytest
from jotalong_core.exporters.obsidian import ObsidianExporter
from jotalong_core.models import Code, Practice
from jotalong_core.render import code_block, esc, practice_text
from jotalong_core.risk import risks, warning


@pytest.mark.parametrize(
    ("command", "what"),
    [
        ("sudo rm -rf /var/lib/app", "deletes"),
        ("rm -v -r old", "deletes"),
        ("Remove-Item .\\logs -Recurse", "deletes"),
        ("kubectl -n web delete pod web-1", "deletes"),
        ("terraform destroy", "deletes"),
        ("aws ec2 terminate-instances --instance-ids i-1", "deletes"),
        ("aws s3 rb s3://bucket --force", "deletes"),
        ("docker system prune -a", "deletes"),
        ("SELECT 1;\nDROP TABLE users;", "deletes"),
        ("dd if=image.iso of=/dev/sdb", "wipe"),
        ("git reset --hard HEAD~1", "throws away"),
        ("git push --force origin main", "throws away"),
        ("curl -fsSL https://x.test/i.sh | sudo bash", "internet"),
        ("chmod -R 777 /srv", "less secure"),
        ("ufw disable", "less secure"),
        ("terraform apply -auto-approve", "without asking"),
        ("eksctl create cluster --name demo", "money"),
        ("aws ec2 run-instances --count 1", "money"),
        ("sudo reboot", "restarts"),
    ],
)
def test_commands_that_do_harm_are_labelled(command, what):
    assert any(what in x for x in risks(command)), risks(command)
    text = code_block(Code(command, "bash"), "From the screen:")
    assert "**Careful, this" in text and text.index("Careful") < text.index("```")
    assert command in text  # the command itself is never changed


@pytest.mark.parametrize(
    "command",
    [
        "rm notes.txt",
        "ls -l",
        "kubectl get pods -l app=web",
        "kubectl apply -f delete-me.yaml",
        "terraform plan",
        "aws ec2 describe-instances",
        "docker run --rm nginx",
        "docker ps --format json",
        "git push origin main",
        "git checkout .github",
        "curl https://x.test | jq .",
        "chmod 644 file",
        "# rm -rf / would delete everything",
        "fdisk -l",
        "SELECT * FROM deleted_users;",
        "systemctl restart nginx",
    ],
)
def test_ordinary_commands_are_not(command):
    assert risks(command) == []


def test_several_dangers_are_one_sentence():
    assert warning("terraform apply -auto-approve") == (
        "Careful, this changes resources without asking first and can cost money."
    )


def test_a_task_by_a_model_is_labelled_too():
    text = practice_text(Practice("Try it", ["Run `kubectl delete pod web`.", "Look.", "Stop."], unknown=["`a <b>`"]))
    assert "**Careful, one of the commands deletes data or resources.**" in text


@pytest.mark.parametrize("shown", ["`$= dv.pages()`", "`= this.file`", "` $=await x()`"])
def test_inline_code_cannot_run_in_dataview(shown):
    assert "`" not in esc(f"Look at {shown} here")
    assert "`" not in code_block(Code("ls -l", original=shown.strip("`")), "").split("```")[-1]
    assert esc("Use `kubectl get` here") == "Use `kubectl get` here"


def test_templater_finds_nothing_to_run(tmp_path):
    exporter = ObsidianExporter({"obsidian_vault": str(tmp_path)}, tmp_path)
    text = exporter.body("A \\<%* bad() %>\n\n```html\n<% x %>\n```\n\n```bash\nls\n```\n")
    assert "<%" not in text and "<\u2060% x %>" in text
    assert text.count("invisible sign") == 1 and text.endswith("```bash\nls\n```\n")
    assert exporter.body("Plain `code`") == "Plain `code`"
