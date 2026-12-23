# Examples

Each picture and quote below is LessonCairn' own work, unedited. The lessons are made up, so nothing is copied from a real course,
and their links lead nowhere.

**Jump to:** [linked lessons](#1-lessons-that-know-about-each-other) · [screen](#2-what-was-on-the-screen) ·
[commands and code](#3-commands-scripts-and-configuration) · [course guide](#4-a-guide-for-the-whole-course) ·
[library and search](#5-find-anything-again) · [AI version](#what-the-ai-version-adds)

**Open the full notes:** [a lesson](../examples/model-free/Kubernetes%20for%20Developers/Lesson%2002%20-%20Deployments%20and%20Services.md) ·
[a course guide](../examples/model-free/Kubernetes%20for%20Developers/Course%20guide.md) · [the same course with AI](../examples/ai/Kubernetes%20for%20Developers/Course%20guide.md)

Sections 1 to 5 use the **model-free version**. The AI version does all of this too.

## 1. Lessons that know about each other

You watch a lesson about containers on AWS. It mentions Pods, which a Kubernetes course explained earlier. The note links to it:

![The note links Pod to a lesson of another course](images/lesson-links.png)

Within a course, the note says which earlier lesson a term comes from. This is from lesson 3 of the Kubernetes course:

> - **Service** was introduced in Deployments and Services
> - **Pod** is used here and was introduced in Containers and Pods

## 2. What was on the screen

A diagram appears in the video. LessonCairn keeps the picture and reads its labels, so searching for "Ingress" finds it:

![A diagram kept in the course guide, with its labels as text](images/diagram.png)

It also tells other pictures apart. A terminal becomes commands, an editor becomes a code block, and the title of a slide names
the topic.

## 3. Commands, scripts and configuration

The instructor types in a terminal. The note has each command with its output, and the time it was on screen:

![Commands with their output and times, each with a copy button](images/lesson-commands.png)

A file in an editor keeps its name and indentation:

> **deployment.yaml** · Read from the screen at 01:46
>
> ```yaml
> apiVersion: apps/v1
> kind: Deployment
> metadata:
>   name: web
> spec:
>   replicas: 3
> ```

The [full note](../examples/model-free/Kubernetes%20for%20Developers/Lesson%2002%20-%20Deployments%20and%20Services.md) has the whole file. The text is read from a picture, so check a
command before you run it: `l`, `1`, `O` and `0` can be confused.

## 4. A guide for the whole course

After the second lesson of a course, LessonCairn writes a guide that joins them, and updates it with every new one:

![A course guide with its lessons and key concepts](images/course-guide.png)

It holds the key concepts, a command reference, files, diagrams, takeaways and revision questions. A question looks like this:

> **What is a rolling update?**
>
> A rolling update means that old Pods are replaced a few at a time, so users never see an outage. (01:29)

[Open the full guide](../examples/model-free/Kubernetes%20for%20Developers/Course%20guide.md)

## 5. Find anything again

The **Library** collects every concept, command and file from all your courses, with the place it comes from:

![The library shows commands from two courses](images/library-commands.png)

**Search** looks through your notes, everything that was said, and everything that was on screen:

![Results for rollout, from code, the screen and speech](images/search.png)

## What the AI version adds

These come from the same lessons, written by a small AI model on an ordinary computer without a graphics card (`qwen3.5:4b`, and
`qwen3.5:2b` for pictures).

| | Model-free | AI |
| --- | --- | --- |
| **A concept** | "An Ingress is a set of rules that sends web traffic to the right Service." | The same, plus: "Think of it as a traffic cop at the entrance of a building" *(labelled as added by AI)* |
| **How ideas connect** | "**Ingress** builds on **Service**" | "**Ingress** routes requests to **Service**" |
| **A course guide** | Starts with the list of lessons | Starts with an overview and the themes of the course |
| **A diagram** | The picture and its labels | A description too, and the diagram redrawn as text you can edit, when the model reads its arrows well enough |

An overview from the AI course guide:

> The course begins by defining the fundamental building blocks, containers and Pods, before introducing Deployments and Services to
> manage and expose them. It then adds the Ingress layer on top of Services to handle external web traffic routing.

Compare the whole notes: the Ingress lesson
[without AI](../examples/model-free/Kubernetes%20for%20Developers/Lesson%2003%20-%20Ingress.md) and
[with AI](../examples/ai/Kubernetes%20for%20Developers/Lesson%2003%20-%20Ingress.md).

**The AI makes mistakes.** In that lesson it calls the diagram a "service mesh", which it is not, and says that traffic is routed by
labels, which the lesson never says. That is why descriptions of pictures are always marked as AI, and shown next to the picture.
