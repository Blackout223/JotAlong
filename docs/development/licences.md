# Licences

## This project: Apache 2.0

| Option | For | Against |
| --- | --- | --- |
| MIT | Short, familiar | Says nothing about patents |
| **Apache 2.0** | As free as MIT, with a patent grant from every contributor. Same licence as the default model and the OCR | Longer text |
| GPL or AGPL | Keeps every fork open | Puts off some contributors and plugin authors |

Speech and language models are a field with many patents, so the patent grant decided it. All dependencies below allow it.

## What the words mean

- **Open source:** you may use, change and share the code.
- **Open weight:** you may download and run the model. How it was trained is usually not published, and some licences set limits.
- **Free but proprietary:** costs nothing, but the code is closed.

## Dependencies

Read from the installed packages in December 2026.

| Component | Used for | Licence |
| --- | --- | --- |
| FastAPI, Pydantic, platformdirs | Server, settings | MIT |
| Uvicorn, Starlette | Server | BSD-3-Clause |
| Pillow | Pictures | MIT-CMU |
| RapidOCR with its built-in PaddleOCR files (`ocr`) | Screen text | Apache 2.0 |
| ONNX Runtime (`ocr`, `whisper`) | Runs recognisers | MIT |
| OpenCV (`ocr`) | Pictures | Apache 2.0 |
| faster-whisper, CTranslate2 (`whisper`) | Speech to text | MIT |
| PyAV (`whisper`) | Reads sound. Includes FFmpeg libraries | BSD-3-Clause, FFmpeg under LGPL or GPL depending on the build |
| tqdm, certifi (`whisper`) | Downloads | MPL 2.0 |
| Vosk (`vosk`) | Speech to text | Apache 2.0 |
| Tesseract, FFmpeg | Separate programs you install yourself | Apache 2.0, LGPL or GPL |

YAKE, a well-known keyword extractor, was left out because it is LGPL and our own short one does the job.
Vosk's Python package was last released in 2022. It still works, but Whisper is the default for that reason.

## Models

| Model | Licence | Kind |
| --- | --- | --- |
| Qwen3.5 0.8B to 9B (**default: 4B**) | [Apache 2.0](https://www.promptquorum.com/local-llms/small-local-llm-models) | Open weight, no use limits |
| EmbeddingGemma 300M, for the search by meaning | [Gemma Terms of Use](https://ai.google.dev/gemma/terms) | Optional and not part of JotAlong. Not an open source licence: it has rules on use. `nomic-embed-text` is Apache 2.0, and works less well |
| Gemma 4 E2B, E4B | [Apache 2.0](https://www.promptquorum.com/local-llms/small-local-llm-models) | Open weight, no use limits |
| Phi-4 Mini | [MIT](https://www.promptquorum.com/local-llms/small-local-llm-models) | Open weight, no use limits |
| Llama family | Llama Community Licence | Open weight, **with limits**. Not open source, so not recommended here |
| Whisper | MIT | Open weight |
| Vosk models | Differ by model, mostly Apache 2.0 | Check the [model list](https://alphacephei.com/vosk/models) |

JotAlong does not ship any language or speech model. You download them from their makers.

## Programs it works with

| Program | Kind |
| --- | --- |
| Ollama | Open source (MIT) |
| Joplin, Logseq | Open source (AGPL 3.0) |
| Obsidian, LM Studio | Free but proprietary |
| Notion, OpenAI, Anthropic, Google | Paid or limited services, never required |
