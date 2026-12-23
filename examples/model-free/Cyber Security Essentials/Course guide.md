---
jotalong_id: "206160131ffc8808"
title: "Course guide"
course: "Cyber Security Essentials"
created: 2026-12-23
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

- **Least privilege**: Least privilege is the rule that every person and program gets only the access it needs. ([1. Threats and Protection](Lesson%2001%20-%20Threats%20and%20Protection.md) at [00:43](https://course.example/cyber-security-essentials-1?t=43))
- **Multi-factor authentication**: Multi-factor authentication is a login that asks for a second proof, such as a code from your phone. ([1. Threats and Protection](Lesson%2001%20-%20Threats%20and%20Protection.md) at [00:30](https://course.example/cyber-security-essentials-1?t=30))
- **Nmap**: Nmap is a tool that shows which ports of a machine are open and which services answer. ([2. Finding Open Ports](Lesson%2002%20-%20Finding%20Open%20Ports.md) at [00:13](https://course.example/cyber-security-essentials-2?t=13))
    - Builds on **Port**
- **Phishing**: Phishing is an attack that tricks people into giving away passwords or opening a harmful file. ([1. Threats and Protection](Lesson%2001%20-%20Threats%20and%20Protection.md) at [00:15](https://course.example/cyber-security-essentials-1?t=15))
- **Port**: A port is a numbered door through which a program accepts network connections. ([2. Finding Open Ports](Lesson%2002%20-%20Finding%20Open%20Ports.md) at [00:07](https://course.example/cyber-security-essentials-2?t=7))
- **Telnet**: Telnet is an old protocol that sends passwords without encryption, so replace it with SSH. ([2. Finding Open Ports](Lesson%2002%20-%20Finding%20Open%20Ports.md) at [00:45](https://course.example/cyber-security-essentials-2?t=45))
- **Threat**: A threat is anything that could use a vulnerability to cause harm. ([1. Threats and Protection](Lesson%2001%20-%20Threats%20and%20Protection.md) at [00:10](https://course.example/cyber-security-essentials-1?t=10))
    - Builds on **Vulnerability**
- **Vulnerability**: A vulnerability is a weakness in a system that an attacker can use. ([1. Threats and Protection](Lesson%2001%20-%20Threats%20and%20Protection.md) at [00:05](https://course.example/cyber-security-essentials-1?t=5))

## Command reference

### nmap

Shown in [2. Finding Open Ports](Lesson%2002%20-%20Finding%20Open%20Ports.md) at [00:27](https://course.example/cyber-security-essentials-2?t=27)

```bash
nmap -sV 192.168.56.10
```

*Said at 00:26:* To see the services and their versions, we use nmap with the option sV.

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

- Always turn on multi-factor authentication, because a stolen password alone is then not enough. ([00:37](https://course.example/cyber-security-essentials-1?t=37))

### [2. Finding Open Ports](Lesson%2002%20-%20Finding%20Open%20Ports.md)

- You should never scan a machine without written permission, because it can be against the law. ([00:20](https://course.example/cyber-security-essentials-2?t=20))

## Revision questions

### [1. Threats and Protection](Lesson%2001%20-%20Threats%20and%20Protection.md)

> **What is a vulnerability?**
>
> A vulnerability is a weakness in a system that an attacker can use. ([00:05](https://course.example/cyber-security-essentials-1?t=5))

> **What is a threat?**
>
> A threat is anything that could use a vulnerability to cause harm. ([00:10](https://course.example/cyber-security-essentials-1?t=10))

> **What is Phishing?**
>
> Phishing is an attack that tricks people into giving away passwords or opening a harmful file. ([00:15](https://course.example/cyber-security-essentials-1?t=15))

> **What is multi-factor authentication?**
>
> Multi-factor authentication is a login that asks for a second proof, such as a code from your phone. ([00:30](https://course.example/cyber-security-essentials-1?t=30))

### [2. Finding Open Ports](Lesson%2002%20-%20Finding%20Open%20Ports.md)

> **What is a port?**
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
> To see the services and their versions, we use nmap with the option sV. ([00:26](https://course.example/cyber-security-essentials-2?t=26))

## Tools and technologies

- **Nmap**: [2. Finding Open Ports](Lesson%2002%20-%20Finding%20Open%20Ports.md)
- **TCP**: [2. Finding Open Ports](Lesson%2002%20-%20Finding%20Open%20Ports.md)
- **SSH**: [2. Finding Open Ports](Lesson%2002%20-%20Finding%20Open%20Ports.md)
- **Linux**: [2. Finding Open Ports](Lesson%2002%20-%20Finding%20Open%20Ports.md)
- **HTTPS**: [2. Finding Open Ports](Lesson%2002%20-%20Finding%20Open%20Ports.md)
- **Nginx**: [2. Finding Open Ports](Lesson%2002%20-%20Finding%20Open%20Ports.md)

## Links to your other courses

- **Least privilege** is also explained in [Cloud Security on AWS: Identity and Least Privilege](../Cloud%20Security%20on%20AWS/Lesson%2001%20-%20Identity%20and%20Least%20Privilege.md)

<!-- jotalong:end Write below this line. JotAlong never changes it. -->

## My notes

