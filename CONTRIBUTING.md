# Contributing

## Set up

You need [uv](https://docs.astral.sh/uv/), Node 22 and Chrome or Chromium. For the browser tests also `ffmpeg` and `espeak-ng`.

```bash
uv sync --all-packages --all-extras
uv run playwright install chromium
uv run jotalong start            # without AI
uv run jotalong-ai start         # with AI
```

Load the `extension` folder at `chrome://extensions` with **Developer mode** on. After changing it, press its reload button.

## Test

```bash
uv run pytest -m "not browser and not ollama"   # seconds
uv run pytest -m browser -n 2                   # real Chromium, about two minutes
uv run pytest -m ollama                         # needs Ollama and a model
node --test "tests/extension/*.test.mjs"
uv run ruff check . && uv run ruff format .
uv run python docs/development/make_api.py      # after a change to the API
```

[docs/development/testing.md](docs/development/testing.md) explains what each group covers.

## Good first contributions

- **A site**: one file in [platforms/](extension/content/platforms), see [plugins](docs/development/plugins.md#a-video-site).
- **A document or a file format**: one small class, see [plugins](docs/development/plugins.md).
- **Better model-free notes**: words and patterns in [vocabulary.py](packages/basic/src/jotalong_basic/vocabulary.py) and
  [extract.py](packages/basic/src/jotalong_basic/extract.py). Add a test with a sentence that went wrong.
- **Another language**: the patterns are English only.

## Rules that keep this project what it is

1. The model-free edition never imports a model or opens a connection.
2. Only `jotalong_core/net.py` opens connections, and `uv` when a person adds a plugin. A new destination needs the person's permission.
3. Text the lesson did not contain is labelled as such, everywhere.
4. Never overwrite what a person wrote.
5. No bypassing of DRM, logins or access controls.
6. Test material must be your own. Do not add transcripts of real courses.
