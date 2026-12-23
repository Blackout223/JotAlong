---
lessoncairn_id: ae2e49d6681c24ff
title: "Finding Open Ports"
course: "Cyber Security Essentials"
lesson: 2
source: "https://course.example/cyber-security-essentials-2"
platform: generic
created: 2026-12-23
tags:
  - lessoncairn
  - port
  - nmap
  - open-ports
  - machine
  - services
---

# Finding Open Ports

[Watch the lesson](https://course.example/cyber-security-essentials-2) · Cyber Security Essentials

> **About this note**
>
> Built by rules, without AI. Sentences are the instructor's own words, lightly cleaned.

## Overview

In this lesson we're going to learn how to find open ports on our own lab server with Nmap. ([00:00](https://course.example/cyber-security-essentials-2?t=0))

Main terms: port, Nmap, open ports, machine, services, Telnet.

## Key concepts

- **Port**: A port is a numbered door through which a program accepts network connections. ([00:07](https://course.example/cyber-security-essentials-2?t=7))
- **Nmap**: Nmap is a tool that shows which ports of a machine are open and which services answer. ([00:13](https://course.example/cyber-security-essentials-2?t=13))
- **Telnet**: Telnet is an old protocol that sends passwords without encryption, so replace it with SSH. ([00:45](https://course.example/cyber-security-essentials-2?t=45))

## Lesson notes

### Open Ports

*[00:00](https://course.example/cyber-security-essentials-2?t=0) to 00:51*

- To see the services and their versions, we use nmap with the option sV. ([00:26](https://course.example/cyber-security-essentials-2?t=26))
- An old version can have a known vulnerability, and an open port that nobody needs is a vulnerability too. ([00:32](https://course.example/cyber-security-essentials-2?t=32))

![Screenshot at 00:01](Attachments/Cyber-Security-Essentials-2-3.jpg)

![Screenshot at 00:27](Attachments/Cyber-Security-Essentials-2-4.jpg)

![Screenshot at 00:41](Attachments/Cyber-Security-Essentials-2-5.jpg)

## Technical notes

**Tools and technologies:** Nmap, TCP, SSH, Linux, HTTPS, Nginx

### Commands

Read from the screen at [00:27](https://course.example/cyber-security-essentials-2?t=27):

```bash
nmap -sV 192.168.56.10
```

Output on screen:

```text
PORT     STATE  SERVICE  VERSION
22/tcp   open   ssh       OpenSSH 9.6
23/tcp   open   telnet    Linux telnetd
443/tcp  open   https    nginx 1.27
```

Read from the screen at [00:41](https://course.example/cyber-security-essentials-2?t=41):

```bash
sudo ufw deny 23/tcp
```

Output on screen:

```text
Rule added
```

Read from the screen at [00:41](https://course.example/cyber-security-essentials-2?t=41):

```bash
sudo ufw status
```

Output on screen:

```text
Status: active
```

## Important takeaways

- You should never scan a machine without written permission, because it can be against the law. ([00:20](https://course.example/cyber-security-essentials-2?t=20))

## Revision questions

> **What is a Port?**
>
> A port is a numbered door through which a program accepts network connections. ([00:07](https://course.example/cyber-security-essentials-2?t=7))

> **What is Nmap?**
>
> Nmap is a tool that shows which ports of a machine are open and which services answer. ([00:13](https://course.example/cyber-security-essentials-2?t=13))

> **What is Telnet?**
>
> Telnet is an old protocol that sends passwords without encryption, so replace it with SSH. ([00:45](https://course.example/cyber-security-essentials-2?t=45))

> **What does `nmap -sV 192.168.56.10` do?**
>
> Rewatch this part to check your answer. ([00:27](https://course.example/cyber-security-essentials-2?t=27))

> **What does `sudo ufw deny 23/tcp` do?**
>
> Rewatch this part to check your answer. ([00:41](https://course.example/cyber-security-essentials-2?t=41))

> **What does `sudo ufw status` do?**
>
> Rewatch this part to check your answer. ([00:41](https://course.example/cyber-security-essentials-2?t=41))

> **Fill in the gap: You should never scan a _____ without written permission, because it can be against the law.**
>
> machine ([00:20](https://course.example/cyber-security-essentials-2?t=20))

## Flashcards

- What is a Port? :: A port is a numbered door through which a program accepts network connections.
- What is Nmap? :: Nmap is a tool that shows which ports of a machine are open and which services answer.
- What is Telnet? :: Telnet is an old protocol that sends passwords without encryption, so replace it with SSH.

## Video timestamps

- [00:00](https://course.example/cyber-security-essentials-2?t=0) Open Ports

<!-- lessoncairn:end Write below this line. LessonCairn never changes it. -->

## My notes

