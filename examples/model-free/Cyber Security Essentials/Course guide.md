---
jotalong_id: "206160131ffc8808"
title: "Course guide"
course: "Cyber Security Essentials"
created: 2026-12-31
tags:
  - jotalong
  - course-guide
---

# Cyber Security Essentials: course guide

2 lessons with notes

> **About this guide**
>
> Put together by rules from your lesson notes. Nothing in it was written by AI for this guide.

## Lessons

- [1. Threats and Protection](Lesson%2001%20-%20Threats%20and%20Protection.md): In this lesson we're going to learn the basic words of cyber security. ([00:00](https://course.example/cyber-security-essentials-1?t=0))
- [2. Finding Open Ports](Lesson%2002%20-%20Finding%20Open%20Ports.md): In this lesson we're going to learn how to find open ports on our own lab server with Nmap. ([00:00](https://course.example/cyber-security-essentials-2?t=0))

## Key concepts

- **Least privilege** is the rule that every person and program gets only the access it needs. ([1. Threats and Protection](Lesson%2001%20-%20Threats%20and%20Protection.md) at [00:43](https://course.example/cyber-security-essentials-1?t=43))
- **Multi-factor authentication** is a login that asks for a second proof, such as a code from your phone. ([1. Threats and Protection](Lesson%2001%20-%20Threats%20and%20Protection.md) at [00:30](https://course.example/cyber-security-essentials-1?t=30))
- **Nmap** is a tool that shows which ports of a machine are open and which services answer. ([2. Finding Open Ports](Lesson%2002%20-%20Finding%20Open%20Ports.md) at [00:13](https://course.example/cyber-security-essentials-2?t=13))
    - Builds on **Port**
- **Phishing** is an attack that tricks people into giving away passwords or opening a harmful file. ([1. Threats and Protection](Lesson%2001%20-%20Threats%20and%20Protection.md) at [00:15](https://course.example/cyber-security-essentials-1?t=15))
- A **port** is a numbered door through which a program accepts network connections. ([2. Finding Open Ports](Lesson%2002%20-%20Finding%20Open%20Ports.md) at [00:07](https://course.example/cyber-security-essentials-2?t=7))
- **Telnet** is an old protocol that sends passwords without encryption, so replace it with SSH. ([2. Finding Open Ports](Lesson%2002%20-%20Finding%20Open%20Ports.md) at [00:45](https://course.example/cyber-security-essentials-2?t=45))
- A **threat** is anything that could use a vulnerability to cause harm. ([1. Threats and Protection](Lesson%2001%20-%20Threats%20and%20Protection.md) at [00:10](https://course.example/cyber-security-essentials-1?t=10))
    - Builds on **Vulnerability**
- A **vulnerability** is a weakness in a system that an attacker can use. ([1. Threats and Protection](Lesson%2001%20-%20Threats%20and%20Protection.md) at [00:05](https://course.example/cyber-security-essentials-1?t=5))

## Command reference

### nmap

> To see the services and their versions, we use nmap with the option sV. *(said at 00:26)*

Shown in [2. Finding Open Ports](Lesson%2002%20-%20Finding%20Open%20Ports.md) at [00:27](https://course.example/cyber-security-essentials-2?t=27)

```bash
nmap -sV 192.168.56.10
```

### ufw

Shown in [2. Finding Open Ports](Lesson%2002%20-%20Finding%20Open%20Ports.md) at [00:41](https://course.example/cyber-security-essentials-2?t=41)

```bash
sudo ufw deny 23/tcp
```

Shown in [2. Finding Open Ports](Lesson%2002%20-%20Finding%20Open%20Ports.md) at [00:41](https://course.example/cyber-security-essentials-2?t=41)

```bash
sudo ufw status
```

## Important takeaways

### [1. Threats and Protection](Lesson%2001%20-%20Threats%20and%20Protection.md)

- Always turn on multi-factor authentication, because a stolen password alone is then not enough ([00:37](https://course.example/cyber-security-essentials-1?t=37))

### [2. Finding Open Ports](Lesson%2002%20-%20Finding%20Open%20Ports.md)

- Never scan a machine without written permission, because it can be against the law ([00:20](https://course.example/cyber-security-essentials-2?t=20))

## Revision questions

### [1. Threats and Protection](Lesson%2001%20-%20Threats%20and%20Protection.md)

<details>
<summary>What is a vulnerability?</summary>

A vulnerability is a weakness in a system that an attacker can use. ([00:05](https://course.example/cyber-security-essentials-1?t=5))

</details>

<details>
<summary>What is a threat?</summary>

A threat is anything that could use a vulnerability to cause harm. ([00:10](https://course.example/cyber-security-essentials-1?t=10))

</details>

<details>
<summary>What is Phishing?</summary>

Phishing is an attack that tricks people into giving away passwords or opening a harmful file. ([00:15](https://course.example/cyber-security-essentials-1?t=15))

</details>

<details>
<summary>What is multi-factor authentication?</summary>

Multi-factor authentication is a login that asks for a second proof, such as a code from your phone. ([00:30](https://course.example/cyber-security-essentials-1?t=30))

</details>

### [2. Finding Open Ports](Lesson%2002%20-%20Finding%20Open%20Ports.md)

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

## Tools and technologies

- **Nmap**: [2. Finding Open Ports](Lesson%2002%20-%20Finding%20Open%20Ports.md)
- **TCP**: [2. Finding Open Ports](Lesson%2002%20-%20Finding%20Open%20Ports.md)
- **SSH**: [2. Finding Open Ports](Lesson%2002%20-%20Finding%20Open%20Ports.md)
- **Linux**: [2. Finding Open Ports](Lesson%2002%20-%20Finding%20Open%20Ports.md)
- **HTTPS**: [2. Finding Open Ports](Lesson%2002%20-%20Finding%20Open%20Ports.md)
- **Nginx**: [2. Finding Open Ports](Lesson%2002%20-%20Finding%20Open%20Ports.md)

<!-- jotalong:end Write below this line. JotAlong never changes it. -->

## My notes

