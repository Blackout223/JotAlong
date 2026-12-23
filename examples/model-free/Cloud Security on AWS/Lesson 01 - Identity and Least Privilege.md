---
jotalong_id: "42a417de02fe4e78"
title: "Identity and Least Privilege"
course: "Cloud Security on AWS"
lesson: 1
source: "https://course.example/cloud-security-on-aws-1"
platform: generic
created: 2026-12-23
tags:
  - jotalong
  - iam
  - aws
  - policy
---

# Identity and Least Privilege

[Watch the lesson](https://course.example/cloud-security-on-aws-1) · Cloud Security on AWS

> **About this note**
>
> Built by rules, without AI. Sentences are the instructor's own words, lightly cleaned.

## Overview

In this lesson we're going to learn how to control access in the cloud with IAM. ([00:00](https://course.example/cloud-security-on-aws-1?t=0))

Main terms: IAM, AWS, policy.

## Key concepts

- **IAM**: IAM is the AWS service that decides who can do what in your account. ([00:06](https://course.example/cloud-security-on-aws-1?t=6))
- **IAM policy**: An IAM policy is a JSON document that lists the actions that are allowed or denied. ([00:12](https://course.example/cloud-security-on-aws-1?t=12))
- **Least privilege**: Least privilege is the rule that a policy allows only the actions that a job needs. ([00:18](https://course.example/cloud-security-on-aws-1?t=18))

## Lesson notes

### Identity and Access

*[00:00](https://course.example/cloud-security-on-aws-1?t=0) to 00:46*

- This policy lets a program read the files of one bucket and nothing else. ([00:25](https://course.example/cloud-security-on-aws-1?t=25))
- To check which identity you are using, run aws sts get-caller-identity. ([00:38](https://course.example/cloud-security-on-aws-1?t=38))

![Screenshot at 00:01](Attachments/Cloud-Security-on-AWS-3-6.jpg)

![Screenshot at 00:26](Attachments/Cloud-Security-on-AWS-3-7.jpg)

![Screenshot at 00:39](Attachments/Cloud-Security-on-AWS-3-8.jpg)

## Technical notes

**Tools and technologies:** AWS, IAM, JSON, S3

### Commands

Read from the screen at [00:39](https://course.example/cloud-security-on-aws-1?t=39):

```bash
aws sts get-caller-identity --query Arn --output text
```

Output on screen:

```text
arn:aws:iam::123456789012:user/sam
```

*Said at 00:38:* To check which identity you are using, run aws sts get-caller-identity.

### Code and configuration

**read-reports.json** · Read from the screen at [00:26](https://course.example/cloud-security-on-aws-1?t=26):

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

## How the ideas connect

- **Least privilege** is also explained in [Cyber Security Essentials: Threats and Protection](../Cyber%20Security%20Essentials/Lesson%2001%20-%20Threats%20and%20Protection.md)

## Important takeaways

- You should never use a star for both the action and the resource, because that allows everything. ([00:31](https://course.example/cloud-security-on-aws-1?t=31))
- Always turn on multi-factor authentication for the root user. ([00:42](https://course.example/cloud-security-on-aws-1?t=42))

## Revision questions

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

## Flashcards

- What is IAM? :: IAM is the AWS service that decides who can do what in your account.
- What is an IAM policy? :: An IAM policy is a JSON document that lists the actions that are allowed or denied.
- What is least privilege? :: Least privilege is the rule that a policy allows only the actions that a job needs.

## Video timestamps

- [00:00](https://course.example/cloud-security-on-aws-1?t=0) Identity and Access

<!-- jotalong:end Write below this line. JotAlong never changes it. -->

## My notes

