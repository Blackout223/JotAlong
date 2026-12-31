---
jotalong_id: "42a417de02fe4e78"
title: "Identity and Least Privilege"
course: "Cloud Security on AWS"
lesson: 1
source: "https://course.example/cloud-security-on-aws-1"
platform: generic
created: 2026-12-31
tags:
  - jotalong
  - iam
  - aws
  - policy
---

# Identity and Least Privilege

Cloud Security on AWS

## Must remember

- Never use a star for both the action and the resource, because that allows everything ([00:31](https://course.example/cloud-security-on-aws-1?t=31))
- Always turn on multi-factor authentication for the root user ([00:42](https://course.example/cloud-security-on-aws-1?t=42))

## Identity and Access

*[00:00](https://course.example/cloud-security-on-aws-1?t=0) to 00:46*

- **IAM** is the AWS service that decides who can do what in your account. ([00:06](https://course.example/cloud-security-on-aws-1?t=6))
- An **IAM policy** is a JSON document that lists the actions that are allowed or denied. ([00:12](https://course.example/cloud-security-on-aws-1?t=12))
- Who can do what
- Policies are JSON
- **Least privilege** is the rule that a policy allows only the actions that a job needs.
- This policy lets a program read the files of one bucket and nothing else ([00:25](https://course.example/cloud-security-on-aws-1?t=25))

**read-reports.json** ([00:26](https://course.example/cloud-security-on-aws-1?t=26))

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

> To check which identity you are using, run aws sts get-caller-identity. *(said at 00:38)*

```bash
aws sts get-caller-identity --query Arn --output text
```

<details>
<summary>Output on screen</summary>

```text
arn:aws:iam::123456789012:user/sam
```

</details>

![Screenshot at 00:01](Attachments/Cloud-Security-on-AWS-3-6.jpg)

## Test yourself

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

## Related

- **Least privilege** is also explained in [Cyber Security Essentials: Threats and Protection](../Cyber%20Security%20Essentials/Lesson%2001%20-%20Threats%20and%20Protection.md)

<details>
<summary>About this note</summary>

Built by rules, without AI. Points come from the slides and from what the instructor said, shortened by fixed rules. Open a time to hear the full sentence.

</details>

<!-- jotalong:end Write below this line. JotAlong never changes it. -->

## My notes

