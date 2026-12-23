# Example notes

What LessonCairn writes, unedited. For a tour with pictures, see [Examples](../docs/examples.md).

| Folder | What is in it |
| --- | --- |
| [model-free](model-free) | Two courses. Start with the [course guide](model-free/Kubernetes%20for%20Developers/Course%20guide.md) |
| [ai](ai) | The Kubernetes course again. The [Ingress lesson](ai/Kubernetes%20for%20Developers/Lesson%2003%20-%20Ingress.md) and the [course guide](ai/Kubernetes%20for%20Developers/Course%20guide.md) were written with a local AI model |

The lessons are made up, so the links to their videos lead nowhere. These are the files that the **Markdown folder** setting
produces. For Obsidian, questions fold open and links work the way Obsidian expects.

## Make them again

```bash
uv run python examples/make_examples.py model-free --home /tmp/examples
uv run python examples/make_pictures.py /tmp/examples
uv run python examples/make_examples.py ai --model qwen3.5:4b --vision-model qwen3.5:2b
```

The last command needs Ollama and takes several minutes without a graphics card.
