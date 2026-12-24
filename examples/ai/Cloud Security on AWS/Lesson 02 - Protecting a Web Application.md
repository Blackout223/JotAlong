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
> Statements by the model left out because the lesson did not back them: 1.

## Overview

This lesson teaches how to protect a web application in the cloud using AWS tools. It demonstrates how to use AWS commands to find dangerous open ports like SSH.

You should never open a database to the whole internet, because attackers scan for it all day.

## Important takeaways

- This lesson teaches how to protect a web application in the cloud using AWS tools. ([00:00](https://course.example/cloud-security-on-aws-2?t=0))
- The command `aws ec2 describe-security-groups --filters Name=ip-permission.cidr,Values=0.0.0.0/0` is used to identify security groups with overly broad access rules. ([00:35](https://course.example/cloud-security-on-aws-2?t=35))
- You should never open a database to the whole internet, because attackers scan for it all day. ([00:28](https://course.example/cloud-security-on-aws-2?t=28))

## Key concepts

- A **WAF** is a web application firewall that blocks harmful requests before they reach your servers. ([00:06](https://course.example/cloud-security-on-aws-2?t=6))
    - *In simpler words (added by AI):* It acts like a gatekeeper for your website, stopping bad traffic before it hits your computer.
- A **security group** is a virtual firewall that controls the traffic to and from a server. ([00:13](https://course.example/cloud-security-on-aws-2?t=13))
    - *In simpler words (added by AI):* It works like a digital bouncer, deciding which people (data packets) are allowed to enter or leave your server.
- **Traffic flow**: Users first reach the WAF, the WAF passes good requests to the web server, and only the web server can reach the database. ([00:19](https://course.example/cloud-security-on-aws-2?t=19))
    - *In simpler words (added by AI):* Traffic flows in a strict order: users hit the firewall, the firewall lets safe traffic through to the website, and the website alone talks to the database.
- **Database access**: You should never open a database to the whole internet, because attackers scan for it all day. ([00:28](https://course.example/cloud-security-on-aws-2?t=28))
    - *In simpler words (added by AI):* Leaving a database accessible from everywhere makes it an easy target for hackers looking for free data.
- **aws ec2 describe-security-groups**: To find rules that are open to everyone, we use aws ec2 describe-security-groups with a filter. ([00:35](https://course.example/cloud-security-on-aws-2?t=35))
    - *In simpler words (added by AI):* This tool helps you quickly spot security settings that are too permissive and leave your server exposed.

## Lesson notes

### Protecting a Web Application with AWS Security Tools

*[00:00](https://course.example/cloud-security-on-aws-2?t=0) to 00:50*

- This lesson teaches how to protect a web application in the cloud using AWS tools. ([00:00](https://course.example/cloud-security-on-aws-2?t=0))
- The command aws ec2 describe-security-groups --filters Name=ip-permission.cidr,Values=0.0.0.0/0 is used to identify security groups with overly broad access rules. ([00:35](https://course.example/cloud-security-on-aws-2?t=35))

![Screenshot at 00:01](Attachments/Cloud-Security-on-AWS-4-9.jpg)

*Text in this diagram:* Users, WAF, Web server, Database

*Screenshot described by AI:* The diagram illustrates the flow of a request through an AWS WAF (Web Application Firewall) in a web application architecture. It shows that users send requests to a Web server, which then forwards them to a Database. The WAF sits between the user and the web server, acting as a security layer that filters or blocks malicious traffic before it reaches the server.

*Diagram redrawn by AI, so check it against the screenshot:*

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

![Screenshot at 00:36](Attachments/Cloud-Security-on-AWS-4-10.jpg)

*Screenshot described by AI:* The command is executed to retrieve the details of a specific AWS Security Group based on its IP permission rules. The filter specifies that the Security Group must allow traffic from any source IP address (0.0.0.0/0). The output will display the name, ID, and current state of the Security Group that matches this criteria.

## Technical notes

**Tools and technologies:** AWS, EC2, SSH

### Commands

> To find rules that are open to everyone, we use aws ec2 describe-security-groups with a filter. *(said at 00:35)*

Read from the screen at [00:36](https://course.example/cloud-security-on-aws-2?t=36):

```bash
aws ec2 describe-security-groups --filters Name=ip-permission.cidr,Values=0.0.0.0/0
```

*What it does (added by AI):* This command lists all security groups that have a rule allowing traffic from any IP address (0.0.0.0/0).

## Practical examples

- A rule for port 22 that is open to everyone lets anybody try to log in with SSH. ([00:42](https://course.example/cloud-security-on-aws-2?t=42))

## Revision questions

> **What does the command `aws ec2 describe-security-groups --filters Name=ip-permission.cidr,Values=0.0.0.0/0` demonstrate?**
>
> It demonstrates how to use AWS commands to find dangerous open ports like SSH. ([00:42](https://course.example/cloud-security-on-aws-2?t=42))

> **Why should you never open a database to the whole internet?**
>
> You should never open a database to the whole internet, because attackers scan for it all day. ([00:28](https://course.example/cloud-security-on-aws-2?t=28))

<!-- jotalong:end Write below this line. JotAlong never changes it. -->

## My notes

