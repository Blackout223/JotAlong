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
> Written by an AI model from this lesson. Commands and code are copied from the source, not rewritten. Anything the lesson did not say is labelled as added by AI.
> Statements by the model left out because the lesson did not back them: 4.

## Overview

This lesson explains how to secure a cloud-hosted web application by implementing a layered defense strategy using a Web Application Firewall and Security Groups. *(added by AI)*

It matters because databases must never be directly exposed to the internet, as attackers scan for them all day.

## Important takeaways

- Protection is achieved by combining a Web Application Firewall (WAF) to block bad requests early, and Security Groups to control server traffic. ([00:06](https://course.example/cloud-security-on-aws-2?t=6))
- You should never open a database to the whole internet because attackers scan for it all day. ([00:28](https://course.example/cloud-security-on-aws-2?t=28))

## Key concepts

- A **WAF** is a web application firewall that blocks harmful requests before they reach your servers. ([00:06](https://course.example/cloud-security-on-aws-2?t=6))
    - *In simpler words (added by AI):* It acts like a gatekeeper for your website, stopping bad traffic so it never gets to your actual server.
- A **security group** is a virtual firewall that controls the traffic to and from a server. ([00:13](https://course.example/cloud-security-on-aws-2?t=13))
    - *In simpler words (added by AI):* It works like a digital bouncer, deciding exactly which people (data packets) are allowed to enter or leave your computer.
- **Traffic flow**: Users first reach the WAF, the WAF passes good requests to the web server, and only the web server can reach the database. ([00:19](https://course.example/cloud-security-on-aws-2?t=19))
    - *In simpler words (added by AI):* Traffic flows in a strict order: users hit the firewall first, then the web server, and finally the database is locked off from everyone else.
- **Database security**: You should never open a database to the whole internet, because attackers scan for it all day. ([00:28](https://course.example/cloud-security-on-aws-2?t=28))
    - *In simpler words (added by AI):* Leaving your database accessible to everyone online is like leaving your front door wide open; hackers will constantly try to break in.
- **aws ec2 describe-security-groups**: To find rules that are open to everyone, we use aws ec2 describe-security-groups with a filter. ([00:35](https://course.example/cloud-security-on-aws-2?t=35))
    - *In simpler words (added by AI):* This tool helps you quickly spot dangerous settings where your server accepts connections from any IP address on Earth.

## Lesson notes

### Protecting a Web Application with WAF and Security Groups

*[00:00](https://course.example/cloud-security-on-aws-2?t=0) to 00:50*

- Protection is achieved by combining a Web Application Firewall (WAF) to block bad requests early, and Security Groups to control server traffic. ([00:06](https://course.example/cloud-security-on-aws-2?t=6))

![Screenshot at 00:01](Attachments/Cloud-Security-on-AWS-4-9.jpg)

*Text in this diagram:* Users, WAF, Web server, Database

*Screenshot described by AI:* This diagram illustrates the flow of traffic through a Web Application Firewall (WAF) in a layered security architecture. It shows that users' requests first go to the WAF, which then forwards them to the web server for processing. Finally, the web server sends the processed data to the database. This sequence demonstrates how the WAF acts as an intermediary layer between the end-user and the application's core components.

![Screenshot at 00:36](Attachments/Cloud-Security-on-AWS-4-10.jpg)

*Screenshot described by AI:* The command `aws ec2 describe-security-groups --filters Name=ip-permission.cidr,Values=0.0.0.0/0` is used to retrieve information about a specific Security Group in AWS. It filters the results to show only Security Groups that allow traffic from the entire public internet (0.0.0.0/0). The output will display details such as the Security Group ID, name, description, and the list of IP addresses (CIDR blocks) that are permitted to access this Security Group.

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

> **Why does it matter that databases are not exposed to the whole internet?**
>
> It matters because databases must never be directly exposed to the internet, as attackers scan for them all day. ([00:28](https://course.example/cloud-security-on-aws-2?t=28))

> **How do you identify risky configurations using AWS CLI commands?**
>
> To find rules that are open to everyone, we use aws ec2 describe-security-groups with a filter. ([00:35](https://course.example/cloud-security-on-aws-2?t=35))

<!-- jotalong:end Write below this line. JotAlong never changes it. -->

## My notes

