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
> Statements by the model left out because the lesson did not back them: 4.

## Overview

This lesson explains cloud security layers like WAFs and security groups. It demonstrates how to filter rules to prevent direct database exposure.

Opening a database to the internet invites constant attacks from scanners. *(added by AI)*

## Important takeaways

- Never open a database to the whole internet, because attackers scan for it all day ([00:28](https://course.example/cloud-security-on-aws-2?t=28))

## Key concepts

- A **WAF** blocks harmful requests before they reach servers. ([00:06](https://course.example/cloud-security-on-aws-2?t=6))
    - *In simpler words (added by AI):* Acts like a gatekeeper filtering bad traffic early.
- A **security group** controls traffic to and from a server. ([00:13](https://course.example/cloud-security-on-aws-2?t=13))
    - *In simpler words (added by AI):* Functions as a virtual firewall for your instance.
- **Traffic flow**: Users reach the WAF first, which passes good requests to the web server. ([00:19](https://course.example/cloud-security-on-aws-2?t=19))
    - *In simpler words (added by AI):* Traffic flows from users through the WAF to the web server.
- **Database access**: Only the web server can reach the database. ([00:19](https://course.example/cloud-security-on-aws-2?t=19))
    - *In simpler words (added by AI):* The database is isolated and accessible only by the web server.
- **Database exposure**: Opening a database to the internet invites constant attacks from scanners. *(added by AI)* ([00:28](https://course.example/cloud-security-on-aws-2?t=28))
    - *In simpler words (added by AI):* Never expose your database directly to the public internet.

## Lesson notes

### Protecting a Web Application

*[00:00](https://course.example/cloud-security-on-aws-2?t=0) to 00:50*

- Use a WAF and security groups to restrict database access to the web server only. ([00:19](https://course.example/cloud-security-on-aws-2?t=19))

![Screenshot at 00:01](Attachments/Cloud-Security-on-AWS-4-9.jpg)

*Text in this diagram:* Users, WAF, Web server, Database

*Screenshot described by AI:* The diagram illustrates the flow of a web application request through four components: Users, WAF (Web Application Firewall), Web server, and Database. The sequence begins with users initiating a request, which is then processed by the WAF for protection before reaching the web server. The web server handles the request and forwards it to the database. This linear arrangement shows the order of operations in the system.

![Screenshot at 00:36](Attachments/Cloud-Security-on-AWS-4-10.jpg)

*Screenshot described by AI:* The command `aws ec2 describe-security-groups --filters Name=ip-permission.cidr,Values=0.0.0.0/0` is being executed in a terminal to retrieve detailed information about a specific AWS Security Group. The filter specifies that the security group must have an IP permission CIDR block of 0.0.0.0/0 (which means 'any source IP address'). This command will display a list of all security groups associated with the specified filter, allowing the user to identify which security groups are currently open to any public IP address.

## Technical notes

**Tools and technologies:** AWS, EC2, SSH

### Commands

> To find rules that are open to everyone, we use aws ec2 describe-security-groups with a filter. *(said at 00:35)*

Read from the screen at [00:36](https://course.example/cloud-security-on-aws-2?t=36):

```bash
aws ec2 describe-security-groups --filters Name=ip-permission.cidr,Values=0.0.0.0/0
```

## Practical examples

- The command filters security groups to find those open to all IPs. ([00:35](https://course.example/cloud-security-on-aws-2?t=35))

## Revision questions

> **What is the traffic flow when users interact with a protected web application?**
>
> Users reach the WAF first, which passes good requests to the web server. ([00:19](https://course.example/cloud-security-on-aws-2?t=19))

> **Who is allowed to access the database in this architecture?**
>
> Only the web server can reach the database. ([00:19](https://course.example/cloud-security-on-aws-2?t=19))

<!-- jotalong:end Write below this line. JotAlong never changes it. -->

## My notes

