---
jotalong_id: f0a1cba320cac732
title: "Course guide"
course: "Cloud Security on AWS"
created: 2026-12-31
tags:
  - jotalong
  - course-guide
---

# Cloud Security on AWS: course guide

2 lessons with notes

> **About this guide**
>
> Put together by rules from your lesson notes. Nothing in it was written by AI for this guide.

## Lessons

- [1. Identity and Least Privilege](Lesson%2001%20-%20Identity%20and%20Least%20Privilege.md): In this lesson we're going to learn how to control access in the cloud with IAM. ([00:00](https://course.example/cloud-security-on-aws-1?t=0))
- [2. Protecting a Web Application](Lesson%2002%20-%20Protecting%20a%20Web%20Application.md): In this lesson we're going to learn how to protect a web application in the cloud. ([00:00](https://course.example/cloud-security-on-aws-2?t=0))

## Key concepts

- **IAM** is the AWS service that decides who can do what in your account. ([1. Identity and Least Privilege](Lesson%2001%20-%20Identity%20and%20Least%20Privilege.md) at [00:06](https://course.example/cloud-security-on-aws-1?t=6))
- An **IAM policy** is a JSON document that lists the actions that are allowed or denied. ([1. Identity and Least Privilege](Lesson%2001%20-%20Identity%20and%20Least%20Privilege.md) at [00:12](https://course.example/cloud-security-on-aws-1?t=12))
    - Builds on **IAM**
- **Least privilege** is the rule that a policy allows only the actions that a job needs. ([1. Identity and Least Privilege](Lesson%2001%20-%20Identity%20and%20Least%20Privilege.md) at [00:18](https://course.example/cloud-security-on-aws-1?t=18))
- A **security group** is a virtual firewall that controls the traffic to and from a server. ([2. Protecting a Web Application](Lesson%2002%20-%20Protecting%20a%20Web%20Application.md) at [00:13](https://course.example/cloud-security-on-aws-2?t=13))
- A **WAF** is a web application firewall that blocks harmful requests before they reach your servers. ([2. Protecting a Web Application](Lesson%2002%20-%20Protecting%20a%20Web%20Application.md) at [00:06](https://course.example/cloud-security-on-aws-2?t=6))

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

<details>
<summary>As it was read from the screen</summary>

```json
"Version": "2012-10-17",
"Statement": [
  {
    "Effect": "Allow",
    "Action": "s3:GetObject",
    "Resource": "arn:aws:s3:::reports/*"
```

</details>

## Diagrams

[2. Protecting a Web Application](Lesson%2002%20-%20Protecting%20a%20Web%20Application.md) at [00:01](https://course.example/cloud-security-on-aws-2?t=1)

![Diagram from the lesson](Attachments/Cloud-Security-on-AWS-4-9.jpg)

## Important takeaways

### [1. Identity and Least Privilege](Lesson%2001%20-%20Identity%20and%20Least%20Privilege.md)

- Never use a star for both the action and the resource, because that allows everything ([00:31](https://course.example/cloud-security-on-aws-1?t=31))
- Always turn on multi-factor authentication for the root user ([00:42](https://course.example/cloud-security-on-aws-1?t=42))

### [2. Protecting a Web Application](Lesson%2002%20-%20Protecting%20a%20Web%20Application.md)

- Never open a database to the whole internet, because attackers scan for it all day ([00:28](https://course.example/cloud-security-on-aws-2?t=28))

## Revision questions

### [1. Identity and Least Privilege](Lesson%2001%20-%20Identity%20and%20Least%20Privilege.md)

<details>
<summary>What is IAM?</summary>

IAM is the AWS service that decides who can do what in your account. ([00:06](https://course.example/cloud-security-on-aws-1?t=6))

</details>

<details>
<summary>What is an IAM policy?</summary>

An IAM policy is a JSON document that lists the actions that are allowed or denied. ([00:12](https://course.example/cloud-security-on-aws-1?t=12))

</details>

<details>
<summary>What is least privilege?</summary>

Least privilege is the rule that a policy allows only the actions that a job needs. ([00:18](https://course.example/cloud-security-on-aws-1?t=18))

</details>

<details>
<summary>What does <code>aws sts get-caller-identity --query Arn --output text</code> do?</summary>

To check which identity you are using, run aws sts get-caller-identity. ([00:38](https://course.example/cloud-security-on-aws-1?t=38))

</details>

### [2. Protecting a Web Application](Lesson%2002%20-%20Protecting%20a%20Web%20Application.md)

<details>
<summary>What is a WAF?</summary>

A WAF is a web application firewall that blocks harmful requests before they reach your servers. ([00:06](https://course.example/cloud-security-on-aws-2?t=6))

</details>

<details>
<summary>What is a security group?</summary>

A security group is a virtual firewall that controls the traffic to and from a server. ([00:13](https://course.example/cloud-security-on-aws-2?t=13))

</details>

<details>
<summary>What does <code>aws ec2 describe-security-groups --filters Name=ip-permission.cidr,Values=0.0.0.0/0</code> do?</summary>

To find rules that are open to everyone, we use aws ec2 describe-security-groups with a filter. ([00:35](https://course.example/cloud-security-on-aws-2?t=35))

</details>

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

