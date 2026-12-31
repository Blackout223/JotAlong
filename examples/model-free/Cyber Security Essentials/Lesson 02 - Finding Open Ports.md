---
jotalong_id: ae2e49d6681c24ff
title: "Finding Open Ports"
course: "Cyber Security Essentials"
lesson: 2
source: "https://course.example/cyber-security-essentials-2"
platform: generic
created: 2026-12-31
tags:
  - jotalong
  - port
  - nmap
  - open-ports
  - machine
  - services
---

# Finding Open Ports

Cyber Security Essentials

## Must remember

- Never scan a machine without written permission, because it can be against the law ([00:20](https://course.example/cyber-security-essentials-2?t=20))

## Open Ports

*[00:00](https://course.example/cyber-security-essentials-2?t=0) to 00:51*

- A **port** is a numbered door through which a program accepts network connections. ([00:07](https://course.example/cyber-security-essentials-2?t=7))
- **Nmap** is a tool that shows which ports of a machine are open and which services answer. ([00:13](https://course.example/cyber-security-essentials-2?t=13))
- **Telnet** is an old protocol that sends passwords without encryption, so replace it with SSH. ([00:45](https://course.example/cyber-security-essentials-2?t=45))
- Every service listens on a port
- Scan only what you may scan
- An old version can have a known vulnerability, and an open port that nobody needs is a vulnerability too ([00:32](https://course.example/cyber-security-essentials-2?t=32))

> To see the services and their versions, we use nmap with the option sV. *(said at 00:26)*

```bash
nmap -sV 192.168.56.10
```

<details>
<summary>Output on screen</summary>

```text
PORT     STATE  SERVICE  VERSION
22/tcp   open   ssh       OpenSSH 9.6
23/tcp   open   telnet    Linux telnetd
443/tcp  open   https    nginx 1.27
```

</details>

At [00:41](https://course.example/cyber-security-essentials-2?t=41):

```bash
sudo ufw deny 23/tcp
sudo ufw status
```

<details>
<summary>Output on screen</summary>

```text
$ sudo ufw deny 23/tcp
Rule added

$ sudo ufw status
Status: active
```

</details>

![Screenshot at 00:01](Attachments/Cyber-Security-Essentials-2-3.jpg)

## Test yourself

<details>
<summary>What is a port?</summary>

A port is a numbered door through which a program accepts network connections. ([00:07](https://course.example/cyber-security-essentials-2?t=7))

</details>

<details>
<summary>What is Nmap?</summary>

Nmap is a tool that shows which ports of a machine are open and which services answer. ([00:13](https://course.example/cyber-security-essentials-2?t=13))

</details>

<details>
<summary>What is Telnet?</summary>

Telnet is an old protocol that sends passwords without encryption, so replace it with SSH. ([00:45](https://course.example/cyber-security-essentials-2?t=45))

</details>

<details>
<summary>What does <code>nmap -sV 192.168.56.10</code> do?</summary>

To see the services and their versions, we use nmap with the option sV. ([00:26](https://course.example/cyber-security-essentials-2?t=26))

</details>

<details>
<summary>Fill in the gap: Never scan a _____ without written permission, because it can be against the law</summary>

machine ([00:20](https://course.example/cyber-security-essentials-2?t=20))

</details>

<details>
<summary>About this note</summary>

Built by rules, without AI. Points come from the slides and from what the instructor said, shortened by fixed rules. Open a time to hear the full sentence.

</details>

<!-- jotalong:end Write below this line. JotAlong never changes it. -->

## My notes

