---
jotalong_id: f0a1cba320cac732
title: "Course guide"
course: "Cloud Security on AWS"
created: 2026-12-24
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

The course teaches how to control access in the cloud with IAM and protect web applications using WAFs and security groups. It explains why databases must stay private and warns against using broad wildcards in policies.

Lesson 1 establishes the foundation of access control using IAM policies and least privilege principles. Lesson 2 applies these security concepts by introducing WAFs and security groups to protect web applications from harmful requests. *(added by AI)*

## Lessons

- [1. Identity and Least Privilege](Lesson%2001%20-%20Identity%20and%20Least%20Privilege.md): In this lesson we're going to learn how to control access in the cloud with IAM. ([00:00](https://course.example/cloud-security-on-aws-1?t=0))
- [2. Protecting a Web Application](Lesson%2002%20-%20Protecting%20a%20Web%20Application.md): This lesson explains cloud security using WAFs and security groups to protect web apps. It shows how to find dangerous open rules and why databases must stay private.

## Key concepts

- **IAM** is the AWS service that decides who can do what in your account. ([1. Identity and Least Privilege](Lesson%2001%20-%20Identity%20and%20Least%20Privilege.md) at [00:06](https://course.example/cloud-security-on-aws-1?t=6))
- An **IAM policy** is a JSON document that lists the actions that are allowed or denied. ([1. Identity and Least Privilege](Lesson%2001%20-%20Identity%20and%20Least%20Privilege.md) at [00:12](https://course.example/cloud-security-on-aws-1?t=12))
    - Builds on **IAM**
- **Least privilege** is the rule that a policy allows only the actions that a job needs. ([1. Identity and Least Privilege](Lesson%2001%20-%20Identity%20and%20Least%20Privilege.md) at [00:18](https://course.example/cloud-security-on-aws-1?t=18))
- A **security group** is a virtual firewall controlling server traffic. ([2. Protecting a Web Application](Lesson%2002%20-%20Protecting%20a%20Web%20Application.md) at [00:13](https://course.example/cloud-security-on-aws-2?t=13))
    - *In simpler words (added by AI):* Acts like a digital bouncer for your computer's connections.
- A **WAF** blocks harmful requests before they reach your servers. ([2. Protecting a Web Application](Lesson%2002%20-%20Protecting%20a%20Web%20Application.md) at [00:06](https://course.example/cloud-security-on-aws-2?t=6))
    - *In simpler words (added by AI):* Like a gatekeeper that stops bad traffic early.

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

*Screenshot described by AI:* This diagram illustrates the flow of a web application request through a Web Application Firewall (WAF) and a Web server, before reaching a database. The sequence begins with 'Users' initiating a request, which is then processed by the 'WAF'. After passing through the WAF, the request is directed to the 'Web server', which in turn forwards it to the 'Database'. This flow represents the typical order of operations for an application that relies on a database.

## Important takeaways

### [1. Identity and Least Privilege](Lesson%2001%20-%20Identity%20and%20Least%20Privilege.md)

- Never use a star for both the action and the resource, because that allows everything ([00:31](https://course.example/cloud-security-on-aws-1?t=31))
- Always turn on multi-factor authentication for the root user ([00:42](https://course.example/cloud-security-on-aws-1?t=42))

### [2. Protecting a Web Application](Lesson%2002%20-%20Protecting%20a%20Web%20Application.md)

- Never open a database to the whole internet, because attackers scan for it all day ([00:28](https://course.example/cloud-security-on-aws-2?t=28))

## Revision questions

### Across the course, written by AI

> **What is the restriction regarding using wildcards in IAM policies?**
>
> Never use a star for both the action and the resource, because that allows everything. ([1. Identity and Least Privilege](Lesson%2001%20-%20Identity%20and%20Least%20Privilege.md))

> **What security setting must be enabled for the root user?**
>
> Always turn on multi-factor authentication for the root user. ([1. Identity and Least Privilege](Lesson%2001%20-%20Identity%20and%20Least%20Privilege.md))

> **Why should databases not be exposed to the entire internet?**
>
> Never open a database to the whole internet, because attackers scan for it all day. ([2. Protecting a Web Application](Lesson%2002%20-%20Protecting%20a%20Web%20Application.md))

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

> **What happens to good requests?**
>
> Good requests pass through WAF to the web server. ([00:19](https://course.example/cloud-security-on-aws-2?t=19))

> **What is the function of a WAF?**
>
> A WAF blocks harmful requests before they reach your servers. ([00:06](https://course.example/cloud-security-on-aws-2?t=6))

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

