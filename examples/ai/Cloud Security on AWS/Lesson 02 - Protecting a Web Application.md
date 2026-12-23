---
lessoncairn_id: "3113f1cd465a5016"
title: "Protecting a Web Application"
course: "Cloud Security on AWS"
lesson: 2
source: "https://course.example/cloud-security-on-aws-2"
platform: generic
created: 2026-12-23
tags:
  - lessoncairn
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

This lesson explains how to secure a web application by using a Web Application Firewall (WAF) and security groups to control traffic flow, ensuring that databases are never directly accessible from the internet.

You should never open a database to the whole internet because attackers scan for it all day.

## Key concepts

- **WAF**: A WAF is a web application firewall that blocks harmful requests before they reach your servers. ([00:06](https://course.example/cloud-security-on-aws-2?t=6))
    - *In simpler words (added by AI):* It acts like a gatekeeper for your website, stopping bad traffic before it hits your computer.
- **security group**: A security group is a virtual firewall that controls the traffic to and from a server. ([00:13](https://course.example/cloud-security-on-aws-2?t=13))
    - *In simpler words (added by AI):* It works like a digital bouncer, deciding which people (data packets) are allowed to enter or leave your server.
- **traffic flow**: Users first reach the WAF, the WAF passes good requests to the web server, and only the web server can reach the database. ([00:19](https://course.example/cloud-security-on-aws-2?t=19))
    - *In simpler words (added by AI):* Traffic flows in a specific order: users hit the firewall, the firewall lets safe traffic to the website, and the website alone talks to the database.
- **database exposure**: You should never open a database to the whole internet, because attackers scan for it all day. ([00:28](https://course.example/cloud-security-on-aws-2?t=28))
    - *In simpler words (added by AI):* Leaving a database accessible to everyone makes it an easy target for hackers looking for free data.
- **aws ec2 describe-security-groups**: To find rules that are open to everyone, we use aws ec2 describe-security-groups with a filter. ([00:35](https://course.example/cloud-security-on-aws-2?t=35))
    - *In simpler words (added by AI):* This command helps you spot security settings that allow anyone on the internet to connect to your server.

## Lesson notes

### Protecting a Web Application with WAF and Security Groups

*[00:00](https://course.example/cloud-security-on-aws-2?t=0) to 00:50*

- The specific filter used is Name=ip-permission.cidr,Values=0.0.0.0/0 to identify open rules. ([00:35](https://course.example/cloud-security-on-aws-2?t=35))

![Screenshot at 00:01](Attachments/Cloud-Security-on-AWS-4-9.jpg)

*Text in this diagram:* Users, WAF, Web server, Database

*Screenshot described by AI:* This diagram illustrates the flow of data in a web application security architecture. It shows that users send requests to a Web Application Firewall (WAF), which then forwards them to the web server. The web server subsequently sends the processed data to the database.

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

*Screenshot described by AI:* The command `aws ec2 describe-security-groups` is executed to retrieve information about a specific AWS Security Group. The filter `Name=ip-permission.cidr` specifies that the output should be limited to security groups with IP permission rules, and the value `0.0.0.0/0` indicates that all public IP addresses are permitted.

## Technical notes

**Tools and technologies:** AWS, EC2, SSH

### Commands

Read from the screen at [00:36](https://course.example/cloud-security-on-aws-2?t=36):

```bash
aws ec2 describe-security-groups --filters Name=ip-permission.cidr,Values=0.0.0.0/0
```

*What it does (added by AI):* This command lists all security groups that have a rule allowing traffic from any IP address (0.0.0.0/0).

## Practical examples

- A rule for port 22 that is open to everyone lets anybody try to log in with SSH. ([00:42](https://course.example/cloud-security-on-aws-2?t=42))

## Important takeaways

- WAF blocks harmful requests before they reach your servers, while security groups control traffic to and from a server to ensure databases are never directly accessible from the internet. ([00:06](https://course.example/cloud-security-on-aws-2?t=6))
- Traffic flow ensures users first reach the WAF, which passes good requests to the web server, and only the web server can reach the database. ([00:19](https://course.example/cloud-security-on-aws-2?t=19))

## Revision questions

> **What does a WAF do?**
>
> A WAF blocks harmful requests before they reach your servers. ([00:06](https://course.example/cloud-security-on-aws-2?t=6))

> **How is traffic flow controlled in this setup?**
>
> Users first reach the WAF, the WAF passes good requests to the web server, and only the web server can reach the database. ([00:19](https://course.example/cloud-security-on-aws-2?t=19))

> **Why should a database not be exposed to the whole internet?**
>
> You should never open a database to the whole internet because attackers scan for it all day. ([00:28](https://course.example/cloud-security-on-aws-2?t=28))

## Flashcards

- What is a WAF? :: A WAF is a web application firewall that blocks harmful requests before they reach your servers.
- What is a security group? :: A security group is a virtual firewall that controls the traffic to and from a server.
- What is traffic flow? :: Users first reach the WAF, the WAF passes good requests to the web server, and only the web server can reach the database.
- What is database exposure? :: You should never open a database to the whole internet, because attackers scan for it all day.
- What is aws ec2 describe-security-groups? :: To find rules that are open to everyone, we use aws ec2 describe-security-groups with a filter.
- What does a WAF do? :: A WAF blocks harmful requests before they reach your servers.
- How is traffic flow controlled in this setup? :: Users first reach the WAF, the WAF passes good requests to the web server, and only the web server can reach the database.
- Why should a database not be exposed to the whole internet? :: You should never open a database to the whole internet because attackers scan for it all day.

## Video timestamps

- [00:00](https://course.example/cloud-security-on-aws-2?t=0) Protecting a Web Application with WAF and Security Groups

<!-- lessoncairn:end Write below this line. LessonCairn never changes it. -->

## My notes

