# Examples

These pictures and quotes show notes on **cyber security, cloud security, Kubernetes and AWS**. JotAlong wrote them from
lessons made up for this page, so nothing is copied from a real course. Timestamps are switched on here. Your notes have none until
you [turn them on](user-guide.md#length-timestamps-and-screenshots).

To get notes like these, play any video on YouTube, Udemy or another learning platform.

**Jump to:** [linked lessons](#1-lessons-that-know-about-each-other) · [screen](#2-what-was-on-the-screen) ·
[commands and code](#3-commands-scripts-and-configuration) · [course guide](#4-a-guide-for-the-whole-course) ·
[library and search](#5-find-anything-again) · [side by side](#6-everything-side-by-side) ·
[glossary and concept map](#7-one-glossary-and-a-concept-map) · [lab](#8-a-lab-from-a-lesson) · [documents](#9-documents-for-a-course) · [with AI](#what-ai-adds)

**Open the full notes:**

| Course | Course guide | A lesson |
| --- | --- | --- |
| Cyber security | [Guide](../examples/model-free/Cyber%20Security%20Essentials/Course%20guide.md) | [Finding open ports](../examples/model-free/Cyber%20Security%20Essentials/Lesson%2002%20-%20Finding%20Open%20Ports.md) |
| Cloud security | [Guide](../examples/model-free/Cloud%20Security%20on%20AWS/Course%20guide.md) | [Identity and least privilege](../examples/model-free/Cloud%20Security%20on%20AWS/Lesson%2001%20-%20Identity%20and%20Least%20Privilege.md) |
| Kubernetes | [Guide](../examples/model-free/Kubernetes%20for%20Developers/Course%20guide.md) | [Deployments and services](../examples/model-free/Kubernetes%20for%20Developers/Lesson%2002%20-%20Deployments%20and%20Services.md) |
| AWS | | [Containers on EKS](../examples/model-free/AWS%20for%20Beginners/Lesson%2001%20-%20Containers%20on%20EKS.md) |

Sections 1 to 5, 8 and 9 were made **without AI**. With AI you get all of this too, plus [what AI adds](#what-ai-adds).

## 1. Lessons that know about each other

A cloud security lesson explains least privilege. A cyber security course explained it before, so the note links to that lesson:

![The note links least privilege to a lesson of the cyber security course](images/lesson-links.png)

Within a course, the note says which earlier lesson a term comes from. This is from lesson 3 of the Kubernetes course:

> - **Service** was introduced in Deployments and Services
> - **Pod** is used here and was introduced in Containers and Pods

## 2. What was on the screen

A cloud security lesson shows how a web application is protected. JotAlong keeps the diagram, and a search
for "WAF" finds it by the words in the picture:

![A diagram of users, a WAF, a web server and a database](images/diagram.png)

It also tells other pictures apart. A terminal becomes commands, an editor becomes a code block, and a slide gives
its topic a name and its points.

## 3. Commands, scripts and configuration

A cyber security lesson scans a lab server and closes a port. The note has each command with its output, and the time it was on
screen:

![An Nmap scan and firewall commands with their output](images/lesson-commands.png)

When the instructor explains a command, that sentence stands above it.

A file in an editor keeps its name and indentation. This is an access policy from the cloud security course:

![An IAM policy in JSON, with a note that some brackets were added](images/lesson-code.png)

When an instructor scrolls through a file and changes it, the note joins the screenshots and shows the change. This is from a file of 24
lines that never fitted on the screen:

> **web.yaml** · Read from the screen, joined from 4 screenshots
>
> **web.yaml changed at 03:20: 1 line added, 1 removed**
>
> ```diff
>  spec:
> -  replicas: 1
> +  replicas: 3
>    selector:
> ```

The text is read from a picture, so check a command before you run it: `l`, `1`, `O` and `0` can be confused. When something in a
file could not be read, the note says so, as it does here.

## 4. A guide for the whole course

If you want one, JotAlong joins the lessons of a course in a guide. You [ask for it](user-guide.md#course-guides-and-the-library), so your
notes folder gets no extra file by itself:

![The guide of the cyber security course, with its lessons and key concepts](images/course-guide.png)

It holds the key concepts, a command reference, files, diagrams, takeaways and revision questions. A question looks like this:

> **What is Phishing?**
>
> Phishing is an attack that tricks people into giving away passwords or opening a harmful file. (00:15)

## 5. Find anything again

The **Library** collects every concept, command and file from all your courses, with the place it comes from:

![The library shows commands from several courses](images/library-commands.png)

**Search** looks through your notes, everything that was said, and everything that was on screen:

![Results for firewall from the cyber security and cloud security courses](images/search.png)

**Ask your notes** answers a question from all your lessons. This is without AI, so the answer is what the lessons themselves say:

![The answer to What is a Pod, from two courses, each with its lesson and time](images/ask.png)

## 6. Everything side by side

**Side by side** on a lesson shows your notes next to what they were made from. Click a time, and the transcript, the screenshots and the code go to
that moment:

![A note on the left, and the transcript, screenshots and code of the same moment on the right](images/side-by-side.png)

## 7. One glossary and a concept map

The **Glossary** holds every term of all your courses. When several instructors explain one, their words stand next to each other:

![The glossary, with a term that two instructors explain](images/library-concepts.png)

The **Concept map** shows what a term rests on, what builds on it, and the lessons that lead there:

![The concept map of the term Pod, with a learning path below it](images/map.png)

## 8. A lab from a lesson

The lesson *Deployments and Services* shows a file and five commands. Press **Practise**, and they are steps to repeat. Without AI:

![The lab with the file first, then the commands](images/lab.png)

The clean-up is worked out from what the commands made. This is the end of the page:

```bash
kubectl delete -f deployment.yaml
```

The lesson *Finding Open Ports* scans `192.168.56.10` and closes a port. Its lab says that the address is the instructor's, that you may only
scan systems you have permission for, and that `sudo ufw delete deny 23/tcp` opens the port again.

## 9. Documents for a course

Ask for a document, and it is written from the notes of the whole course. You choose what kind:

![The list of documents for the Kubernetes course](images/documents.png)

This is a handbook. One chapter was edited and another can be renewed:

![A handbook with its chapters and the buttons of each](images/document.png)

And one page of it as a PDF:

![A page of the handbook as a PDF](images/document-pdf.png)

The files as they are downloaded: [handbook as a web page](../examples/documents/Kubernetes%20handbook.html), [as a
PDF](../examples/documents/Kubernetes%20handbook.pdf), and the [cheat sheet of the cyber security course](../examples/documents/Cyber%20security%20cheat%20sheet.md).

## What AI adds

This is the web application lesson of the cloud security course, written by a small AI model on an ordinary computer without a
graphics card (`qwen3.5:4b`, and `qwen3.5:2b` for pictures).

| | Without AI | With AI |
| --- | --- | --- |
| **A concept** | "A WAF is a web application firewall that blocks harmful requests before they reach your servers." | "A WAF blocks harmful requests before they reach your servers." The full form adds an everyday explanation |
| **A point** | What the instructor said, shortened: "Users first reach the WAF, the WAF passes good requests to the web server, and only the web server can reach the database" | The idea in new words: "Good requests pass through WAF to the web server, which alone touches the database" |
| **A question** | "What is a WAF?" | "What happens to good requests?" |
| **A course guide** | Starts with the list of lessons | Starts with an overview of what the course teaches |

It can also say what a command does, and redraw a diagram as text that you can edit. A model this small manages that in some runs
only. This is the lesson's diagram from an earlier run:

```mermaid
flowchart LR
    n0["Users"]
    n1["WAF"]
    n2["Web server"]
    n3["Database"]
    n0 --> n1
    n1 --> n2
    n2 --> n3
```

Compare the whole lesson (the one with AI was made before notes were ordered by topic, so its headings differ)
[without AI](../examples/model-free/Cloud%20Security%20on%20AWS/Lesson%2002%20-%20Protecting%20a%20Web%20Application.md) and
[with AI](../examples/ai/Cloud%20Security%20on%20AWS/Lesson%2002%20-%20Protecting%20a%20Web%20Application.md).

**The AI makes mistakes.** It can misread a picture, and small models do not always get the arrows of a diagram right. That is why
a redrawn diagram always sits next to the screenshot.
