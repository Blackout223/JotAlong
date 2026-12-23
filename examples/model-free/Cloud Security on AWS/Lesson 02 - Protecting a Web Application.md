---
jotalong_id: "3113f1cd465a5016"
title: "Protecting a Web Application"
course: "Cloud Security on AWS"
lesson: 2
source: "https://course.example/cloud-security-on-aws-2"
platform: generic
created: 2026-12-23
tags:
  - jotalong
  - web-application
  - open
  - server
  - waf
  - database
---

# Protecting a Web Application

[Watch the lesson](https://course.example/cloud-security-on-aws-2) · Cloud Security on AWS

> **About this note**
>
> Built by rules, without AI. Sentences are the instructor's own words, lightly cleaned.

## Overview

In this lesson we're going to learn how to protect a web application in the cloud. ([00:00](https://course.example/cloud-security-on-aws-2?t=0))

Main terms: web application, open, server, WAF, database, requests.

## Key concepts

- **WAF**: A WAF is a web application firewall that blocks harmful requests before they reach your servers. ([00:06](https://course.example/cloud-security-on-aws-2?t=6))
- **Security group**: A security group is a virtual firewall that controls the traffic to and from a server. ([00:13](https://course.example/cloud-security-on-aws-2?t=13))

## Lesson notes

### WAF and Security group

*[00:00](https://course.example/cloud-security-on-aws-2?t=0) to 00:50*

- Users first reach the WAF, the WAF passes good requests to the web server, and only the web server can reach the database. ([00:19](https://course.example/cloud-security-on-aws-2?t=19))
- To find rules that are open to everyone, we use aws ec2 describe-security-groups with a filter. ([00:35](https://course.example/cloud-security-on-aws-2?t=35))

![Screenshot at 00:01](Attachments/Cloud-Security-on-AWS-4-9.jpg)

*Text in this diagram:* Users, WAF, Web server, Database

![Screenshot at 00:36](Attachments/Cloud-Security-on-AWS-4-10.jpg)

## Technical notes

**Tools and technologies:** AWS, EC2, SSH

### Commands

Read from the screen at [00:36](https://course.example/cloud-security-on-aws-2?t=36):

```bash
aws ec2 describe-security-groups --filters Name=ip-permission.cidr,Values=0.0.0.0/0
```

*Said at 00:35:* To find rules that are open to everyone, we use aws ec2 describe-security-groups with a filter.

## Practical examples

- For example, a rule for port 22 that is open to everyone lets anybody try to log in with SSH. ([00:42](https://course.example/cloud-security-on-aws-2?t=42))

## Important takeaways

- You should never open a database to the whole internet, because attackers scan for it all day. ([00:28](https://course.example/cloud-security-on-aws-2?t=28))

## Revision questions

> **What is a WAF?**
>
> A WAF is a web application firewall that blocks harmful requests before they reach your servers. ([00:06](https://course.example/cloud-security-on-aws-2?t=6))

> **What is a security group?**
>
> A security group is a virtual firewall that controls the traffic to and from a server. ([00:13](https://course.example/cloud-security-on-aws-2?t=13))

> **What does `aws ec2 describe-security-groups --filters Name=ip-permission.cidr,Values=0.0.0.0/0` do?**
>
> To find rules that are open to everyone, we use aws ec2 describe-security-groups with a filter. ([00:35](https://course.example/cloud-security-on-aws-2?t=35))

> **Fill in the gap: You should never open a _____ to the whole internet, because attackers scan for it all day.**
>
> database ([00:28](https://course.example/cloud-security-on-aws-2?t=28))

## Flashcards

- What is a WAF? :: A WAF is a web application firewall that blocks harmful requests before they reach your servers.
- What is a security group? :: A security group is a virtual firewall that controls the traffic to and from a server.

## Video timestamps

- [00:00](https://course.example/cloud-security-on-aws-2?t=0) WAF and Security group

<!-- jotalong:end Write below this line. JotAlong never changes it. -->

## My notes

