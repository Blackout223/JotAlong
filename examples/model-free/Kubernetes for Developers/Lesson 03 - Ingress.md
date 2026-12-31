---
jotalong_id: f61750cff7bcb66f
title: Ingress
course: "Kubernetes for Developers"
lesson: 3
source: "https://course.example/kubernetes-for-developers-3"
platform: generic
created: 2026-12-31
tags:
  - jotalong
  - service
  - ingress
  - pods
  - deployment
  - traffic
---

# Ingress

Kubernetes for Developers

## Must remember

- An Ingress does nothing until an Ingress controller is installed ([00:26](https://course.example/kubernetes-for-developers-3?t=26))

## Ingress and Service

*[00:00](https://course.example/kubernetes-for-developers-3?t=0) to 00:45*

- An **Ingress** is a set of rules that sends web traffic to the right Service. ([00:06](https://course.example/kubernetes-for-developers-3?t=6))
- A **Service** keeps the same address while Pods are replaced by a Deployment. ([00:20](https://course.example/kubernetes-for-developers-3?t=20))
- The **Deployment** keeps the Pods alive, the Service finds them, and the Ingress opens the door. ([00:38](https://course.example/kubernetes-for-developers-3?t=38))
- Users first reach the Ingress, the Ingress picks a Service, and the Service forwards the request to one of the Pods ([00:12](https://course.example/kubernetes-for-developers-3?t=12))

![Screenshot at 00:01](Attachments/Kubernetes-for-Developers-7-21.jpg)

## Examples

- An online shop can send the path slash cart to a different Service than the front page ([00:31](https://course.example/kubernetes-for-developers-3?t=31))

## Test yourself

<details>
<summary>What is an Ingress?</summary>

An Ingress is a set of rules that sends web traffic to the right Service. ([00:06](https://course.example/kubernetes-for-developers-3?t=6))

</details>

<details>
<summary>What is a Service?</summary>

A Service keeps the same address while Pods are replaced by a Deployment. ([00:20](https://course.example/kubernetes-for-developers-3?t=20))

</details>

<details>
<summary>What is the Deployment?</summary>

The Deployment keeps the Pods alive, the Service finds them, and the Ingress opens the door. ([00:38](https://course.example/kubernetes-for-developers-3?t=38))

</details>

## Related

- **Service** was introduced in [Deployments and Services](Lesson%2002%20-%20Deployments%20and%20Services.md)
- **Deployment** was introduced in [Deployments and Services](Lesson%2002%20-%20Deployments%20and%20Services.md)
- **Pod** is used here and was introduced in [Containers and Pods](Lesson%2001%20-%20Containers%20and%20Pods.md)

<details>
<summary>About this note</summary>

Built by rules, without AI. Points come from the slides and from what the instructor said, shortened by fixed rules. Open a time to hear the full sentence.

</details>

<!-- jotalong:end Write below this line. JotAlong never changes it. -->

## My notes

