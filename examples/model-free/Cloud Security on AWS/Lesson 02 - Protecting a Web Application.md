---
jotalong_id: "3113f1cd465a5016"
title: "Protecting a Web Application"
course: "Cloud Security on AWS"
lesson: 2
source: "https://course.example/cloud-security-on-aws-2"
platform: generic
created: 2026-12-31
tags:
  - jotalong
  - web-application
  - open
  - server
  - waf
  - database
---

# Protecting a Web Application

Cloud Security on AWS

## Must remember

- Never open a database to the whole internet, because attackers scan for it all day ([00:28](https://course.example/cloud-security-on-aws-2?t=28))

## WAF and Security group

*[00:00](https://course.example/cloud-security-on-aws-2?t=0) to 00:50*

- A **WAF** is a web application firewall that blocks harmful requests before they reach your servers. ([00:06](https://course.example/cloud-security-on-aws-2?t=6))
- A **security group** is a virtual firewall that controls the traffic to and from a server. ([00:13](https://course.example/cloud-security-on-aws-2?t=13))
- Users first reach the WAF, the WAF passes good requests to the web server, and only the web server can reach the database ([00:19](https://course.example/cloud-security-on-aws-2?t=19))

> To find rules that are open to everyone, we use aws ec2 describe-security-groups with a filter. *(said at 00:35)*

```bash
aws ec2 describe-security-groups --filters Name=ip-permission.cidr,Values=0.0.0.0/0
```

![Screenshot at 00:01](Attachments/Cloud-Security-on-AWS-4-9.jpg)

![Screenshot at 00:36](Attachments/Cloud-Security-on-AWS-4-10.jpg)

## Examples

- A rule for port 22 that is open to everyone lets anybody try to log in with SSH ([00:42](https://course.example/cloud-security-on-aws-2?t=42))

## Test yourself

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

<details>
<summary>Fill in the gap: Never open a _____ to the whole internet, because attackers scan for it all day</summary>

database ([00:28](https://course.example/cloud-security-on-aws-2?t=28))

</details>

<details>
<summary>About this note</summary>

Built by rules, without AI. Points come from the slides and from what the instructor said, shortened by fixed rules. Open a time to hear the full sentence.

</details>

<!-- jotalong:end Write below this line. JotAlong never changes it. -->

## My notes

