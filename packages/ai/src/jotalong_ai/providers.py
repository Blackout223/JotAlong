"""Places a language model can run. Local ones come first; anything else needs explicit permission."""

from __future__ import annotations

import base64
import json
from pathlib import Path
from typing import Any

from jotalong_core.net import HttpError, call, is_local
from jotalong_core.pipeline import NoteError

TIMEOUT = 1200  # a laptop without a GPU can need minutes for one long answer


class ProviderError(NoteError):
    """The model could not be used. The message is shown to the person as it is."""


class _Provider:
    def __init__(self, settings: dict[str, Any]) -> None:
        self.url = settings["provider_url"].rstrip("/")
        self.key = settings["provider_key"]
        self.model = settings["model"]
        if not self.url.startswith(("http://", "https://")):
            raise ProviderError("The model address must start with http:// or https://.")
        if not is_local(self.url) and not settings["allow_external"]:
            raise ProviderError(
                "This address is not on your computer. Allow external AI in settings to send it your lessons."
            )

    def _call(self, method: str, path: str, body: Any = None, timeout: float = TIMEOUT) -> Any:
        headers = {"Authorization": f"Bearer {self.key}"} if self.key else {}
        try:
            return call(method, f"{self.url}{path}", body, headers, timeout)
        except HttpError as error:
            if error.status in (401, 403):
                raise ProviderError("The AI service refused the key.") from None
            raise
        except TimeoutError:
            raise ProviderError("The model took too long. Try a smaller one.") from None
        except OSError:
            raise ProviderError(f"No AI service answers at {self.url}.") from None
        except ValueError:
            raise ProviderError(f"The service at {self.url} did not answer as expected.") from None


class OllamaProvider(_Provider):
    name = "ollama"

    def __init__(self, settings: dict[str, Any]) -> None:
        try:
            super().__init__(settings)
            self.problem = ""
        except ProviderError as error:
            self.problem = str(error)

    def check(self) -> tuple[bool, str]:
        if self.problem:
            return False, self.problem
        try:
            models = [m["name"] for m in self._call("GET", "/api/tags", timeout=5)["models"]]
        except ProviderError as error:
            return False, f"{error} Install Ollama and start it."
        except (HttpError, KeyError, TypeError):
            return False, f"The service at {self.url} is not Ollama."
        if self.model not in models and f"{self.model}:latest" not in models:
            return False, f"The model is not downloaded yet. Run: ollama pull {self.model}"
        return True, f"Ready with {self.model}."

    def ask(
        self, system: str, prompt: str, schema: dict[str, Any] | None = None, image: Path | None = None, model: str = ""
    ) -> Any:
        if self.problem:
            raise ProviderError(self.problem)
        message: dict[str, Any] = {"role": "user", "content": prompt}
        if image:
            message["images"] = [base64.b64encode(image.read_bytes()).decode()]
        body: dict[str, Any] = {
            "model": model or self.model,
            "messages": [{"role": "system", "content": system}, message],
            "stream": False,
            "think": False,
            "options": {"temperature": 0.2, "num_ctx": 8192, "num_predict": 2500, "repeat_penalty": 1.05},
        }
        if schema:
            body["format"] = schema
        try:
            answer = self._call("POST", "/api/chat", body)
        except HttpError as error:
            if "think" not in error.body:
                raise _explain(error) from None
            del body["think"]  # older models reject the option
            try:
                answer = self._call("POST", "/api/chat", body)
            except HttpError as again:
                raise _explain(again) from None
        return _decode(answer["message"]["content"], schema)

    def embed(self, texts: list[str], model: str) -> list[list[float]]:
        if self.problem:
            raise ProviderError(self.problem)
        try:
            return self._call("POST", "/api/embed", {"model": model, "input": texts})["embeddings"]
        except HttpError as error:
            if error.status == 404:
                raise ProviderError(
                    f"The model for the search is not downloaded yet. Run: ollama pull {model}"
                ) from None
            raise _explain(error) from None


class OpenAiCompatibleProvider(_Provider):
    """llama.cpp server, LM Studio, vLLM, Jan and most hosted services speak this protocol."""

    name = "openai-compatible"

    def __init__(self, settings: dict[str, Any]) -> None:
        try:
            super().__init__(settings)
            self.problem = ""
        except ProviderError as error:
            self.problem = str(error)
            return
        if not self.url.endswith("/v1"):
            self.url += "/v1"

    def check(self) -> tuple[bool, str]:
        if self.problem:
            return False, self.problem
        try:
            models = [m["id"] for m in self._call("GET", "/models", timeout=10)["data"]]
        except ProviderError as error:
            return False, str(error)
        except (HttpError, KeyError, TypeError):
            return False, f"The service at {self.url} does not list any models."
        if self.model not in models:
            return False, f"{self.model} is not offered there. Available: {', '.join(models[:8])}"
        where = "on this computer" if is_local(self.url) else "outside this computer"
        return True, f"Ready with {self.model}, running {where}."

    def ask(
        self, system: str, prompt: str, schema: dict[str, Any] | None = None, image: Path | None = None, model: str = ""
    ) -> Any:
        if self.problem:
            raise ProviderError(self.problem)
        content: Any = prompt
        if image:
            data = base64.b64encode(image.read_bytes()).decode()
            content = [
                {"type": "text", "text": prompt},
                {"type": "image_url", "image_url": {"url": f"data:image/jpeg;base64,{data}"}},
            ]
        body: dict[str, Any] = {
            "model": model or self.model,
            "messages": [{"role": "system", "content": system}, {"role": "user", "content": content}],
        }
        if schema:
            body["response_format"] = {"type": "json_schema", "json_schema": {"name": "notes", "schema": schema}}
        try:
            answer = self._call("POST", "/chat/completions", body)
        except HttpError as error:
            if not schema or error.status not in (400, 422):
                raise _explain(error) from None
            # Not every server can enforce a schema, so ask for it in words instead.
            del body["response_format"]
            body["messages"][0]["content"] = (
                f"{system}\nAnswer with JSON only, matching this schema:\n{json.dumps(schema)}"
            )
            try:
                answer = self._call("POST", "/chat/completions", body)
            except HttpError as again:
                raise _explain(again) from None
        return _decode(answer["choices"][0]["message"]["content"], schema)

    def embed(self, texts: list[str], model: str) -> list[list[float]]:
        if self.problem:
            raise ProviderError(self.problem)
        try:
            answer = self._call("POST", "/embeddings", {"model": model, "input": texts})
        except HttpError as error:
            raise _explain(error) from None
        return [x["embedding"] for x in sorted(answer["data"], key=lambda x: x["index"])]


def _explain(error: HttpError) -> ProviderError:
    if error.status == 404:
        return ProviderError("The model was not found. Check its name in settings.")
    if error.status == 429:
        return ProviderError("The AI service says you reached its limit.")
    return ProviderError(f"The AI service answered with error {error.status}.")


def _decode(text: str, schema: dict[str, Any] | None) -> Any:
    """JSON when a schema was asked for, else plain text. Raises ValueError for broken JSON."""
    text = text.rpartition("</think>")[2].strip()
    if not schema:
        return text
    return json.loads(text[text.find("{") : text.rfind("}") + 1])
