---
jotalong_id: f0a1cba320cac732
title: "Course guide"
course: "Cloud Security on AWS"
created: 2026-12-23
tags:
  - jotalong
  - course-guide
---

# Cloud Security on AWS: course guide

2 lessons with notes

> **About this guide**
>
> The overview, the themes and the connections were written by an AI model from your lesson notes, and anything those notes did not say is labelled. The rest is copied from the notes.

## Overview

This course teaches how to control access in the cloud with IAM and how to secure a cloud-hosted web application by implementing a layered defense strategy. It covers essential security practices such as using multi-factor authentication for the root user, ensuring databases are not open to the whole internet, and understanding the specific roles of WAFs and Security Groups in traffic flow.

The course begins by establishing the foundational principle of controlling access through IAM policies and the rule of least privilege. It then applies these security concepts to a specific scenario, explaining how to protect a web application using a layered defense strategy that combines Web Application Firewalls with Security Groups. By understanding the basic rules of permission management first, students can effectively implement complex traffic controls where users reach a WAF before a web server, which in turn only allows the database.

## Lessons

- [1. Identity and Least Privilege](Lesson%2001%20-%20Identity%20and%20Least%20Privilege.md): In this lesson we're going to learn how to control access in the cloud with IAM. ([00:00](https://course.example/cloud-security-on-aws-1?t=0))
- [2. Protecting a Web Application](Lesson%2002%20-%20Protecting%20a%20Web%20Application.md): This lesson explains how to secure a cloud-hosted web application by implementing a layered defense strategy using a Web Application Firewall and Security Groups. *(added by AI)*

## Key concepts

- **aws ec2 describe-security-groups**: To find rules that are open to everyone, we use aws ec2 describe-security-groups with a filter. ([2. Protecting a Web Application](Lesson%2002%20-%20Protecting%20a%20Web%20Application.md) at [00:35](https://course.example/cloud-security-on-aws-2?t=35))
    - *In simpler words (added by AI):* This tool helps you quickly spot dangerous settings where your server accepts connections from any IP address on Earth.
    - Builds on **security group**
- **Database security**: You should never open a database to the whole internet, because attackers scan for it all day. ([2. Protecting a Web Application](Lesson%2002%20-%20Protecting%20a%20Web%20Application.md) at [00:28](https://course.example/cloud-security-on-aws-2?t=28))
    - *In simpler words (added by AI):* Leaving your database accessible to everyone online is like leaving your front door wide open; hackers will constantly try to break in.
- **IAM** is the AWS service that decides who can do what in your account. ([1. Identity and Least Privilege](Lesson%2001%20-%20Identity%20and%20Least%20Privilege.md) at [00:06](https://course.example/cloud-security-on-aws-1?t=6))
- An **IAM policy** is a JSON document that lists the actions that are allowed or denied. ([1. Identity and Least Privilege](Lesson%2001%20-%20Identity%20and%20Least%20Privilege.md) at [00:12](https://course.example/cloud-security-on-aws-1?t=12))
    - Builds on **IAM**
- **Least privilege** is the rule that a policy allows only the actions that a job needs. ([1. Identity and Least Privilege](Lesson%2001%20-%20Identity%20and%20Least%20Privilege.md) at [00:18](https://course.example/cloud-security-on-aws-1?t=18))
- A **security group** is a virtual firewall that controls the traffic to and from a server. ([2. Protecting a Web Application](Lesson%2002%20-%20Protecting%20a%20Web%20Application.md) at [00:13](https://course.example/cloud-security-on-aws-2?t=13))
    - *In simpler words (added by AI):* It works like a digital bouncer, deciding exactly which people (data packets) are allowed to enter or leave your computer.
- **Traffic flow**: Users first reach the WAF, the WAF passes good requests to the web server, and only the web server can reach the database. ([2. Protecting a Web Application](Lesson%2002%20-%20Protecting%20a%20Web%20Application.md) at [00:19](https://course.example/cloud-security-on-aws-2?t=19))
    - *In simpler words (added by AI):* Traffic flows in a strict order: users hit the firewall first, then the web server, and finally the database is locked off from everyone else.
    - Builds on **WAF**
- A **WAF** is a web application firewall that blocks harmful requests before they reach your servers. ([2. Protecting a Web Application](Lesson%2002%20-%20Protecting%20a%20Web%20Application.md) at [00:06](https://course.example/cloud-security-on-aws-2?t=6))
    - *In simpler words (added by AI):* It acts like a gatekeeper for your website, stopping bad traffic so it never gets to your actual server.

## How the ideas connect

- **WAF** passes good requests to **security group**

## Command reference

### aws

> To check which identity you are using, run aws sts get-caller-identity. *(said at 00:38)*

Shown in [1. Identity and Least Privilege](Lesson%2001%20-%20Identity%20and%20Least%20Privilege.md) at [00:39](https://course.example/cloud-security-on-aws-1?t=39)

```bash
aws sts get-caller-identity --query Arn --output text
```

> To find rules that are open to everyone, we use aws ec2 describe-security-groups with a filter. *(said at 00:35)*

Shown in [2. Protecting a Web Application](Lesson%2002%20-%20Protecting%20a%20Web%20Application.md) at [00:36](https://course.example/cloud-security-on-aws-2?t=36)

```bash
aws ec2 describe-security-groups --filters Name=ip-permission.cidr,Values=0.0.0.0/0
```

*What it does (added by AI):* This command lists all security groups that have a rule allowing traffic from any IP address (0.0.0.0/0).

## Scripts and configuration

**read-reports.json** · Shown in [1. Identity and Least Privilege](Lesson%2001%20-%20Identity%20and%20Least%20Privilege.md) at [00:26](https://course.example/cloud-security-on-aws-1?t=26)

```json
{
  "Version": "2012-10-17",
  "Statement": [
    {
      "Effect": "Allow",
      "Action": "s3:GetObject",
      "Resource": "arn:aws:s3:::reports/*"
    }
  ]
}
```

*Check this against the video:* Brackets that could not be read from the screen were added. If the file goes on below, that part is missing.

## Diagrams

[2. Protecting a Web Application](Lesson%2002%20-%20Protecting%20a%20Web%20Application.md) at [00:01](https://course.example/cloud-security-on-aws-2?t=1)

![Diagram from the lesson](Attachments/Cloud-Security-on-AWS-4-9.jpg)

*Text in this diagram:* Users, WAF, Web server, Database

*Screenshot described by AI:* This diagram illustrates the flow of traffic through a Web Application Firewall (WAF) in a layered security architecture. It shows that users' requests first go to the WAF, which then forwards them to the web server for processing. Finally, the web server sends the processed data to the database. This sequence demonstrates how the WAF acts as an intermediary layer between the end-user and the application's core components.

## Important takeaways

### [1. Identity and Least Privilege](Lesson%2001%20-%20Identity%20and%20Least%20Privilege.md)

- You should never use a star for both the action and the resource, because that allows everything. ([00:31](https://course.example/cloud-security-on-aws-1?t=31))
- Always turn on multi-factor authentication for the root user. ([00:42](https://course.example/cloud-security-on-aws-1?t=42))

### [2. Protecting a Web Application](Lesson%2002%20-%20Protecting%20a%20Web%20Application.md)

- Protection is achieved by combining a Web Application Firewall (WAF) to block bad requests early, and Security Groups to control server traffic. ([00:06](https://course.example/cloud-security-on-aws-2?t=6))
- You should never open a database to the whole internet because attackers scan for it all day. ([00:28](https://course.example/cloud-security-on-aws-2?t=28))

## Revision questions

### Across the course, written by AI

> **How do you identify security group rules that are open to everyone?**
>
> To find rules that are open to everyone, we use aws ec2 describe-security-groups with a filter. ([2. Protecting a Web Application](Lesson%2002%20-%20Protecting%20a%20Web%20Application.md))

> **Why should you never open a database to the whole internet?**
>
> You should never open a database to the whole internet because attackers scan for it all day. ([2. Protecting a Web Application](Lesson%2002%20-%20Protecting%20a%20Web%20Application.md))

### [1. Identity and Least Privilege](Lesson%2001%20-%20Identity%20and%20Least%20Privilege.md)

> **What is IAM?**
>
> IAM is the AWS service that decides who can do what in your account. ([00:06](https://course.example/cloud-security-on-aws-1?t=6))

> **What is an IAM policy?**
>
> An IAM policy is a JSON document that lists the actions that are allowed or denied. ([00:12](https://course.example/cloud-security-on-aws-1?t=12))

> **What is least privilege?**
>
> Least privilege is the rule that a policy allows only the actions that a job needs. ([00:18](https://course.example/cloud-security-on-aws-1?t=18))

> **What does `aws sts get-caller-identity --query Arn --output text` do?**
>
> To check which identity you are using, run aws sts get-caller-identity. ([00:38](https://course.example/cloud-security-on-aws-1?t=38))

### [2. Protecting a Web Application](Lesson%2002%20-%20Protecting%20a%20Web%20Application.md)

> **Why does it matter that databases are not exposed to the whole internet?**
>
> It matters because databases must never be directly exposed to the internet, as attackers scan for them all day. ([00:28](https://course.example/cloud-security-on-aws-2?t=28))

> **How do you identify risky configurations using AWS CLI commands?**
>
> To find rules that are open to everyone, we use aws ec2 describe-security-groups with a filter. ([00:35](https://course.example/cloud-security-on-aws-2?t=35))

## Tools and technologies

- **AWS**: [1. Identity and Least Privilege](Lesson%2001%20-%20Identity%20and%20Least%20Privilege.md), [2. Protecting a Web Application](Lesson%2002%20-%20Protecting%20a%20Web%20Application.md)
- **IAM**: [1. Identity and Least Privilege](Lesson%2001%20-%20Identity%20and%20Least%20Privilege.md)
- **JSON**: [1. Identity and Least Privilege](Lesson%2001%20-%20Identity%20and%20Least%20Privilege.md)
- **S3**: [1. Identity and Least Privilege](Lesson%2001%20-%20Identity%20and%20Least%20Privilege.md)
- **EC2**: [2. Protecting a Web Application](Lesson%2002%20-%20Protecting%20a%20Web%20Application.md)
- **SSH**: [2. Protecting a Web Application](Lesson%2002%20-%20Protecting%20a%20Web%20Application.md)

## Links to your other courses

- **Least privilege** is also explained in [Cyber Security Essentials: Threats and Protection](../Cyber%20Security%20Essentials/Lesson%2001%20-%20Threats%20and%20Protection.md)

<!-- jotalong:end Write below this line. JotAlong never changes it. -->

## My notes

