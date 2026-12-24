---
jotalong_id: a96c501a94704c08
title: "Containers on EKS"
course: "AWS for Beginners"
lesson: 1
source: "https://course.example/aws-for-beginners-1"
platform: generic
created: 2026-12-24
tags:
  - jotalong
  - eks
  - cluster
  - script
---

# Containers on EKS

[Watch the lesson](https://course.example/aws-for-beginners-1) · AWS for Beginners

> **About this note**
>
> Built by rules, without AI. Points come from the slides and from what the instructor said, shortened by fixed rules. Open a time to hear the full sentence.

## Overview

In this lesson we're going to learn how to run containers on AWS with EKS. ([00:00](https://course.example/aws-for-beginners-1?t=0))

Main terms: EKS, cluster, script.

## Important takeaways

- Always delete a test cluster when you are done, because you pay for every hour that it runs ([00:29](https://course.example/aws-for-beginners-1?t=29))

## Key concepts

- **EKS** is a managed service that runs the Kubernetes control plane for you. ([00:06](https://course.example/aws-for-beginners-1?t=6))
- A **Pod** is the smallest unit that you can schedule on an EKS cluster. ([00:11](https://course.example/aws-for-beginners-1?t=11))
- The **script** connects kubectl to the cluster, applies the manifest and waits for the rollout. ([00:23](https://course.example/aws-for-beginners-1?t=23))

## Lesson notes

### Containers on AWS

*[00:00](https://course.example/aws-for-beginners-1?t=0) to 00:36*

*On the slide at [00:01](https://course.example/aws-for-beginners-1?t=1):*

- EKS runs Kubernetes for you
- Pods run on worker nodes

![Screenshot at 00:01](Attachments/AWS-for-Beginners-8-22.jpg)

![Screenshot at 00:18](Attachments/AWS-for-Beginners-8-23.jpg)

## Technical notes

**Tools and technologies:** EKS, AWS, kubectl, Kubernetes, Bash

### Commands

Read from the screen at [00:18](https://course.example/aws-for-beginners-1?t=18):

```bash
aws eks update-kubeconfig --name shop
```

> The script connects kubectl to the cluster, applies the manifest and waits for the rollout. *(said at 00:23)*

Read from the screen at [00:18](https://course.example/aws-for-beginners-1?t=18):

```bash
kubectl apply -f deployment.yaml
```

> The script connects kubectl to the cluster, applies the manifest and waits for the rollout. *(said at 00:23)*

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

## Revision questions

> **What is EKS?**
>
> EKS is a managed service that runs the Kubernetes control plane for you. ([00:06](https://course.example/aws-for-beginners-1?t=6))

> **What is a Pod?**
>
> A Pod is the smallest unit that you can schedule on an EKS cluster. ([00:11](https://course.example/aws-for-beginners-1?t=11))

> **What is the script?**
>
> The script connects kubectl to the cluster, applies the manifest and waits for the rollout. ([00:23](https://course.example/aws-for-beginners-1?t=23))

> **What does `kubectl apply -f deployment.yaml` do?**
>
> The script connects kubectl to the cluster, applies the manifest and waits for the rollout. ([00:23](https://course.example/aws-for-beginners-1?t=23))

> **Fill in the gap: Always delete a test _____ when you are done, because you pay for every hour that it runs**
>
> cluster ([00:29](https://course.example/aws-for-beginners-1?t=29))

<!-- jotalong:end Write below this line. JotAlong never changes it. -->

## My notes

