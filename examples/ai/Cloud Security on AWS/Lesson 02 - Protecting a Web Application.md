---
jotalong_id: "3113f1cd465a5016"
title: "Protecting a Web Application"
course: "Cloud Security on AWS"
lesson: 2
source: "https://course.example/cloud-security-on-aws-2"
platform: generic
created: 2026-12-24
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
> Written by an AI model from this lesson. Commands and code are copied from the source, not rewritten. Anything the lesson did not say is labelled as added by AI.
> Statements by the model left out because the lesson did not back them: 3.

## Overview

This lesson explains cloud security using WAFs and security groups to protect web apps. It shows how to find dangerous open rules and why databases must stay private.

## Important takeaways

- Never open a database to the whole internet, because attackers scan for it all day ([00:28](https://course.example/cloud-security-on-aws-2?t=28))

## Key concepts

- A **WAF** blocks harmful requests before they reach your servers. ([00:06](https://course.example/cloud-security-on-aws-2?t=6))
- A **security group** is a virtual firewall controlling server traffic. ([00:13](https://course.example/cloud-security-on-aws-2?t=13))

## Lesson notes

### Protecting Web Applications with Firewalls

*[00:00](https://course.example/cloud-security-on-aws-2?t=0) to 00:50*

- Good requests pass through WAF to the web server, which alone touches the database. ([00:19](https://course.example/cloud-security-on-aws-2?t=19))

![Screenshot at 00:01](Attachments/Cloud-Security-on-AWS-4-9.jpg)

*Screenshot described by AI:* This diagram illustrates the flow of a web application request through a Web Application Firewall (WAF) and a Web server, before reaching a database.

![Screenshot at 00:36](Attachments/Cloud-Security-on-AWS-4-10.jpg)

## Technical notes

**Tools and technologies:** AWS, EC2, SSH

### Commands

> To find rules that are open to everyone, we use aws ec2 describe-security-groups with a filter. *(said at 00:35)*

Read from the screen at [00:36](https://course.example/cloud-security-on-aws-2?t=36):

```bash
aws ec2 describe-security-groups --filters Name=ip-permission.cidr,Values=0.0.0.0/0
```

## Practical examples

- An open SSH rule lets anyone log in remotely. ([00:42](https://course.example/cloud-security-on-aws-2?t=42))

## Revision questions

> **What happens to good requests?**
>
> Good requests pass through WAF to the web server. ([00:19](https://course.example/cloud-security-on-aws-2?t=19))

> **What is the function of a WAF?**
>
> A WAF blocks harmful requests before they reach your servers. ([00:06](https://course.example/cloud-security-on-aws-2?t=6))

<!-- jotalong:end Write below this line. JotAlong never changes it. -->

## My notes

