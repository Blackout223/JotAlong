---
jotalong_id: "7368ce2e9237ba43"
title: "Containers and Pods"
course: "Kubernetes for Developers"
lesson: 1
source: "https://course.example/kubernetes-for-developers-1"
platform: generic
created: 2026-12-23
tags:
  - jotalong
  - pods
  - containers
---

# Containers and Pods

[Watch the lesson](https://course.example/kubernetes-for-developers-1) · Kubernetes for Developers

> **About this note**
>
> Built by rules, without AI. Sentences are the instructor's own words, lightly cleaned.

## Overview

In this lesson we're going to learn what containers and Pods are. ([00:00](https://course.example/kubernetes-for-developers-1?t=0))

Main terms: Pods, containers.

## Key concepts

- **Container**: A container is a package that holds an application together with everything it needs to run. ([00:05](https://course.example/kubernetes-for-developers-1?t=5))
- **Pod**: A Pod is the smallest unit that you can deploy in Kubernetes, and it wraps one or more containers. ([00:11](https://course.example/kubernetes-for-developers-1?t=11))

## Lesson notes

### What is a Pod?

*[00:00](https://course.example/kubernetes-for-developers-1?t=0) to 00:35*

- Containers in the same Pod share a network, so they can reach each other on localhost. ([00:19](https://course.example/kubernetes-for-developers-1?t=19))
- To see which Pods are running, we use kubectl get pods. ([00:30](https://course.example/kubernetes-for-developers-1?t=30))

![Screenshot at 00:01](Attachments/Kubernetes-for-Developers-5-11.jpg)

![Screenshot at 00:31](Attachments/Kubernetes-for-Developers-5-12.jpg)

## Technical notes

**Tools and technologies:** kubectl, Kubernetes

### Commands

Read from the screen at [00:31](https://course.example/kubernetes-for-developers-1?t=31):

```bash
kubectl get pods
```

Output on screen:

```text
NAME    READY   STATUS    AGE
web-1   1/1     Running   8s
```

*Said at 00:30:* To see which Pods are running, we use kubectl get pods.

## How the ideas connect

- **Pod** is also explained in [AWS for Beginners: Containers on EKS](../AWS%20for%20Beginners/Lesson%2001%20-%20Containers%20on%20EKS.md)

## Important takeaways

- You should never create Pods directly in production, because nothing restarts them. ([00:25](https://course.example/kubernetes-for-developers-1?t=25))

## Revision questions

> **What is a container?**
>
> A container is a package that holds an application together with everything it needs to run. ([00:05](https://course.example/kubernetes-for-developers-1?t=5))

> **What is a Pod?**
>
> A Pod is the smallest unit that you can deploy in Kubernetes, and it wraps one or more containers. ([00:11](https://course.example/kubernetes-for-developers-1?t=11))

> **What does `kubectl get pods` do?**
>
> To see which Pods are running, we use kubectl get pods. ([00:30](https://course.example/kubernetes-for-developers-1?t=30))

> **Fill in the gap: You should never create _____ directly in production, because nothing restarts them.**
>
> Pods ([00:25](https://course.example/kubernetes-for-developers-1?t=25))

## Flashcards

- What is a container? :: A container is a package that holds an application together with everything it needs to run.
- What is a Pod? :: A Pod is the smallest unit that you can deploy in Kubernetes, and it wraps one or more containers.

## Video timestamps

- [00:00](https://course.example/kubernetes-for-developers-1?t=0) What is a Pod?

<!-- jotalong:end Write below this line. JotAlong never changes it. -->

## My notes

