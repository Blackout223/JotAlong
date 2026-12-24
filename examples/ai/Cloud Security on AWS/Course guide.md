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
> Put together by rules from your lesson notes. Nothing in it was written by AI for this guide.
> The AI model was not used, so this guide was written without AI. No AI service answers at http://127.0.0.1:11434.

## Lessons

- [1. Identity and Least Privilege](Lesson%2001%20-%20Identity%20and%20Least%20Privilege.md): In this lesson we're going to learn how to control access in the cloud with IAM. ([00:00](https://course.example/cloud-security-on-aws-1?t=0))
- [2. Protecting a Web Application](Lesson%2002%20-%20Protecting%20a%20Web%20Application.md): This lesson teaches how to protect a web application in the cloud using AWS tools. It demonstrates how to use AWS commands to find dangerous open ports like SSH.

## Key concepts

- **aws ec2 describe-security-groups**: To find rules that are open to everyone, we use aws ec2 describe-security-groups with a filter. ([2. Protecting a Web Application](Lesson%2002%20-%20Protecting%20a%20Web%20Application.md) at [00:35](https://course.example/cloud-security-on-aws-2?t=35))
    - *In simpler words (added by AI):* This tool helps you quickly spot security settings that are too permissive and leave your server exposed.
    - Builds on **security group**
- **Database access**: You should never open a database to the whole internet, because attackers scan for it all day. ([2. Protecting a Web Application](Lesson%2002%20-%20Protecting%20a%20Web%20Application.md) at [00:28](https://course.example/cloud-security-on-aws-2?t=28))
    - *In simpler words (added by AI):* Leaving a database accessible from everywhere makes it an easy target for hackers looking for free data.
- **IAM** is the AWS service that decides who can do what in your account. ([1. Identity and Least Privilege](Lesson%2001%20-%20Identity%20and%20Least%20Privilege.md) at [00:06](https://course.example/cloud-security-on-aws-1?t=6))
- An **IAM policy** is a JSON document that lists the actions that are allowed or denied. ([1. Identity and Least Privilege](Lesson%2001%20-%20Identity%20and%20Least%20Privilege.md) at [00:12](https://course.example/cloud-security-on-aws-1?t=12))
    - Builds on **IAM**
- **Least privilege** is the rule that a policy allows only the actions that a job needs. ([1. Identity and Least Privilege](Lesson%2001%20-%20Identity%20and%20Least%20Privilege.md) at [00:18](https://course.example/cloud-security-on-aws-1?t=18))
- A **security group** is a virtual firewall that controls the traffic to and from a server. ([2. Protecting a Web Application](Lesson%2002%20-%20Protecting%20a%20Web%20Application.md) at [00:13](https://course.example/cloud-security-on-aws-2?t=13))
    - *In simpler words (added by AI):* It works like a digital bouncer, deciding which people (data packets) are allowed to enter or leave your server.
- **Traffic flow**: Users first reach the WAF, the WAF passes good requests to the web server, and only the web server can reach the database. ([2. Protecting a Web Application](Lesson%2002%20-%20Protecting%20a%20Web%20Application.md) at [00:19](https://course.example/cloud-security-on-aws-2?t=19))
    - *In simpler words (added by AI):* Traffic flows in a strict order: users hit the firewall, the firewall lets safe traffic through to the website, and the website alone talks to the database.
    - Builds on **WAF**
- A **WAF** is a web application firewall that blocks harmful requests before they reach your servers. ([2. Protecting a Web Application](Lesson%2002%20-%20Protecting%20a%20Web%20Application.md) at [00:06](https://course.example/cloud-security-on-aws-2?t=6))
    - *In simpler words (added by AI):* It acts like a gatekeeper for your website, stopping bad traffic before it hits your computer.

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

## Important takeaways

### [1. Identity and Least Privilege](Lesson%2001%20-%20Identity%20and%20Least%20Privilege.md)

- Never use a star for both the action and the resource, because that allows everything ([00:31](https://course.example/cloud-security-on-aws-1?t=31))
- Always turn on multi-factor authentication for the root user ([00:42](https://course.example/cloud-security-on-aws-1?t=42))

### [2. Protecting a Web Application](Lesson%2002%20-%20Protecting%20a%20Web%20Application.md)

- This lesson teaches how to protect a web application in the cloud using AWS tools. ([00:00](https://course.example/cloud-security-on-aws-2?t=0))
- The command `aws ec2 describe-security-groups --filters Name=ip-permission.cidr,Values=0.0.0.0/0` is used to identify security groups with overly broad access rules. ([00:35](https://course.example/cloud-security-on-aws-2?t=35))
- You should never open a database to the whole internet, because attackers scan for it all day. ([00:28](https://course.example/cloud-security-on-aws-2?t=28))

## Revision questions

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

> **What does the command `aws ec2 describe-security-groups --filters Name=ip-permission.cidr,Values=0.0.0.0/0` demonstrate?**
>
> It demonstrates how to use AWS commands to find dangerous open ports like SSH. ([00:42](https://course.example/cloud-security-on-aws-2?t=42))

> **Why should you never open a database to the whole internet?**
>
> You should never open a database to the whole internet, because attackers scan for it all day. ([00:28](https://course.example/cloud-security-on-aws-2?t=28))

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

