# Example notes

Notes that JotAlong wrote. For a tour with pictures, see [Examples](../docs/examples.md).

| Folder | What is in it |
| --- | --- |
| [model-free](model-free) | **Without AI.** Cyber security, cloud security, Kubernetes and AWS. Start with the [cyber security guide](model-free/Cyber%20Security%20Essentials/Course%20guide.md) |
| [ai](ai) | **With AI.** The same courses. In the cloud security course, the [web application lesson](ai/Cloud%20Security%20on%20AWS/Lesson%2002%20-%20Protecting%20a%20Web%20Application.md) and the [course guide](ai/Cloud%20Security%20on%20AWS/Course%20guide.md) were written with a local AI model |
| [documents](documents) | A handbook as a web page and a PDF, and a cheat sheet |
| [plugin](plugin) | The plugin that the [plugin guide](../docs/development/plugins.md) explains |

The lessons are made up, so the links to their videos lead nowhere. These are the files that the **Markdown folder** setting
produces. For Obsidian, questions fold open and links work the way Obsidian expects.

The AI notes are exactly as the model wrote them.

## Make them again

```bash
uv run python examples/make_examples.py model-free --home /tmp/examples
uv run python examples/make_pictures.py /tmp/examples
uv run python examples/make_examples.py ai --model qwen3.5:4b --vision-model qwen3.5:2b
```

The last command needs Ollama and takes several minutes without a graphics card.
