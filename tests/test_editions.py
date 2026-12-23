"""The line between the two editions, checked by reading the code itself."""

import ast
import tomllib
from pathlib import Path

ROOT = Path(__file__).parent.parent / "packages"
MODELS = {
    "lessoncairn_ai",
    "ollama",
    "openai",
    "anthropic",
    "transformers",
    "torch",
    "llama_cpp",
    "litellm",
    "langchain",
}
NETWORK = {"urllib.request", "http.client", "requests", "httpx", "aiohttp", "socket"}


def imports(folder: Path) -> dict[str, set[str]]:
    found = {}
    for path in folder.rglob("*.py"):
        names = set()
        for node in ast.walk(ast.parse(path.read_text("utf-8"))):
            if isinstance(node, ast.Import):
                names |= {a.name for a in node.names}
            elif isinstance(node, ast.ImportFrom) and node.module and not node.level:
                names.add(node.module)
        found[path.name] = names
    return found


def test_model_free_edition_has_no_way_to_reach_a_model():
    for package in ("core", "basic"):
        for file, names in imports(ROOT / package).items():
            assert not {n for n in names if n.split(".")[0] in MODELS}, file
    for file, names in imports(ROOT / "basic").items():
        assert not names & (NETWORK | {"lessoncairn_core.net"}), file


def test_only_one_file_opens_connections():
    for package in ("core", "basic", "ai"):
        for file, names in imports(ROOT / package).items():
            # cli.py checks whether its own port is free
            assert not names & NETWORK or file in ("net.py", "cli.py"), file


def test_model_free_edition_depends_on_nothing_of_the_other():
    basic = tomllib.loads((ROOT / "basic/pyproject.toml").read_text("utf-8"))["project"]
    core = tomllib.loads((ROOT / "core/pyproject.toml").read_text("utf-8"))["project"]
    assert basic["dependencies"] == ["lessoncairn-core"]
    assert "engines" not in str(core["entry-points"]) and "providers" not in str(core["entry-points"])


def test_model_free_edition_ignores_an_ai_engine_installed_beside_it(make_app):
    from lessoncairn_core.pipeline import Pipeline

    app = make_app(engine="ai")
    assert list(Pipeline(app.store, app.config, allow_ai=False).engines()) == ["rules"]
    assert set(Pipeline(app.store, app.config).engines()) == {"rules", "ai"}
