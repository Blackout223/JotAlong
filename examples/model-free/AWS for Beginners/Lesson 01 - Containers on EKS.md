---
lessoncairn_id: a96c501a94704c08
title: "Containers on EKS"
course: "AWS for Beginners"
lesson: 1
source: "https://course.example/aws-for-beginners-1"
platform: generic
created: 2026-12-23
tags:
  - lessoncairn
  - eks
  - cluster
  - script
---

# Containers on EKS

[Watch the lesson](https://course.example/aws-for-beginners-1) · AWS for Beginners

> **About this note**
>
> Built by rules, without AI. Sentences are the instructor's own words, lightly cleaned.

## Overview

In this lesson we're going to learn how to run containers on AWS with EKS. ([00:00](https://course.example/aws-for-beginners-1?t=0))

Main terms: EKS, cluster, script.

## Key concepts

- **EKS**: EKS is a managed service that runs the Kubernetes control plane for you. ([00:06](https://course.example/aws-for-beginners-1?t=6))
- **Pod**: A Pod is the smallest unit that you can schedule on an EKS cluster. ([00:11](https://course.example/aws-for-beginners-1?t=11))
- **Script**: The script connects kubectl to the cluster, applies the manifest and waits for the rollout. ([00:23](https://course.example/aws-for-beginners-1?t=23))

## Lesson notes

### Containers on AWS

*[00:00](https://course.example/aws-for-beginners-1?t=0) to 00:36*

![Screenshot at 00:01](Attachments/AWS-for-Beginners-8-22.jpg)

![Screenshot at 00:18](Attachments/AWS-for-Beginners-8-23.jpg)

## Technical notes

**Tools and technologies:** EKS, AWS, kubectl, Kubernetes, Bash

### Commands

Read from the screen at [00:18](https://course.example/aws-for-beginners-1?t=18):

```bash
aws eks update-kubeconfig --name shop
```

Read from the screen at [00:18](https://course.example/aws-for-beginners-1?t=18):

```bash
kubectl apply -f deployment.yaml
```

Read from the screen at [00:18](https://course.example/aws-for-beginners-1?t=18):

```bash
kubectl rollout status deployment/web
```

### Code and configuration

**deploy.sh** · Read from the screen at [00:18](https://course.example/aws-for-beginners-1?t=18):

```bash
#!/bin/bash
set -e
aws eks update-kubeconfig --name shop
kubectl apply -f deployment.yaml
kubectl rollout status deployment/web
```

## How the ideas connect

- **Pod** is also explained in [Kubernetes for Developers: Containers and Pods](../Kubernetes%20for%20Developers/Lesson%2001%20-%20Containers%20and%20Pods.md)

## Important takeaways

- Always delete a test cluster when you are done, because you pay for every hour that it runs. ([00:29](https://course.example/aws-for-beginners-1?t=29))

## Revision questions

> **What is EKS?**
>
> EKS is a managed service that runs the Kubernetes control plane for you. ([00:06](https://course.example/aws-for-beginners-1?t=6))

> **What is a Pod?**
>
> A Pod is the smallest unit that you can schedule on an EKS cluster. ([00:11](https://course.example/aws-for-beginners-1?t=11))

> **What is the Script?**
>
> The script connects kubectl to the cluster, applies the manifest and waits for the rollout. ([00:23](https://course.example/aws-for-beginners-1?t=23))

> **What does `aws eks update-kubeconfig --name shop` do?**
>
> Rewatch this part to check your answer. ([00:18](https://course.example/aws-for-beginners-1?t=18))

> **What does `kubectl apply -f deployment.yaml` do?**
>
> Rewatch this part to check your answer. ([00:18](https://course.example/aws-for-beginners-1?t=18))

> **What does `kubectl rollout status deployment/web` do?**
>
> Rewatch this part to check your answer. ([00:18](https://course.example/aws-for-beginners-1?t=18))

> **Fill in the gap: Always delete a test _____ when you are done, because you pay for every hour that it runs.**
>
> cluster ([00:29](https://course.example/aws-for-beginners-1?t=29))

## Flashcards

- What is EKS? :: EKS is a managed service that runs the Kubernetes control plane for you.
- What is a Pod? :: A Pod is the smallest unit that you can schedule on an EKS cluster.
- What is the Script? :: The script connects kubectl to the cluster, applies the manifest and waits for the rollout.

## Video timestamps

- [00:00](https://course.example/aws-for-beginners-1?t=0) Containers on AWS

<!-- lessoncairn:end Write below this line. LessonCairn never changes it. -->

## My notes

