---
lessoncairn_id: f61750cff7bcb66f
title: Ingress
course: "Kubernetes for Developers"
lesson: 3
source: "https://course.example/kubernetes-for-developers-3"
platform: generic
created: 2026-12-23
tags:
  - lessoncairn
  - service
  - ingress
  - pods
  - deployment
  - traffic
---

# Ingress

[Watch the lesson](https://course.example/kubernetes-for-developers-3) · Kubernetes for Developers

> **About this note**
>
> Built by rules, without AI. Sentences are the instructor's own words, lightly cleaned.

## Overview

In this lesson we're going to learn how traffic from the internet reaches our Pods. ([00:00](https://course.example/kubernetes-for-developers-3?t=0))

Main terms: Service, Ingress, Pods, Deployment, traffic.

## Key concepts

- **Ingress**: An Ingress is a set of rules that sends web traffic to the right Service. ([00:06](https://course.example/kubernetes-for-developers-3?t=6))
- **Service**: A Service keeps the same address while Pods are replaced by a Deployment. ([00:20](https://course.example/kubernetes-for-developers-3?t=20))
- **Deployment**: The Deployment keeps the Pods alive, the Service finds them, and the Ingress opens the door. ([00:38](https://course.example/kubernetes-for-developers-3?t=38))

## Lesson notes

### Ingress and Service

*[00:00](https://course.example/kubernetes-for-developers-3?t=0) to 00:45*

- Users first reach the Ingress, the Ingress picks a Service, and the Service forwards the request to one of the Pods. ([00:12](https://course.example/kubernetes-for-developers-3?t=12))

![Screenshot at 00:01](Attachments/Kubernetes-for-Developers-7-21.jpg)

*Text in this diagram:* Pod 1, Users, Ingress, Service: web, Pod 2

## Practical examples

- For example, an online shop can send the path slash cart to a different Service than the front page. ([00:31](https://course.example/kubernetes-for-developers-3?t=31))

## How the ideas connect

- **Service** was introduced in [Deployments and Services](Lesson%2002%20-%20Deployments%20and%20Services.md)
- **Deployment** was introduced in [Deployments and Services](Lesson%2002%20-%20Deployments%20and%20Services.md)
- **Pod** is used here and was introduced in [Containers and Pods](Lesson%2001%20-%20Containers%20and%20Pods.md)

## Important takeaways

- Remember that an Ingress does nothing until an Ingress controller is installed. ([00:26](https://course.example/kubernetes-for-developers-3?t=26))

## Revision questions

> **What is an Ingress?**
>
> An Ingress is a set of rules that sends web traffic to the right Service. ([00:06](https://course.example/kubernetes-for-developers-3?t=6))

> **What is a Service?**
>
> A Service keeps the same address while Pods are replaced by a Deployment. ([00:20](https://course.example/kubernetes-for-developers-3?t=20))

> **What is the Deployment?**
>
> The Deployment keeps the Pods alive, the Service finds them, and the Ingress opens the door. ([00:38](https://course.example/kubernetes-for-developers-3?t=38))

## Flashcards

- What is an Ingress? :: An Ingress is a set of rules that sends web traffic to the right Service.
- What is a Service? :: A Service keeps the same address while Pods are replaced by a Deployment.
- What is the Deployment? :: The Deployment keeps the Pods alive, the Service finds them, and the Ingress opens the door.

## Video timestamps

- [00:00](https://course.example/kubernetes-for-developers-3?t=0) Ingress and Service

<!-- lessoncairn:end Write below this line. LessonCairn never changes it. -->

## My notes

