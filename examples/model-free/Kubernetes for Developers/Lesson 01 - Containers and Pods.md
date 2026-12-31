---
jotalong_id: "7368ce2e9237ba43"
title: "Containers and Pods"
course: "Kubernetes for Developers"
lesson: 1
source: "https://course.example/kubernetes-for-developers-1"
platform: generic
created: 2026-12-31
tags:
  - jotalong
  - pods
  - containers
---

# Containers and Pods

Kubernetes for Developers

## Must remember

- Never create Pods directly in production, because nothing restarts them ([00:25](https://course.example/kubernetes-for-developers-1?t=25))

## What is a Pod?

*[00:00](https://course.example/kubernetes-for-developers-1?t=0) to 00:35*

- A **container** is a package that holds an application together with everything it needs to run. ([00:05](https://course.example/kubernetes-for-developers-1?t=5))
- A **Pod** is the smallest unit that you can deploy in Kubernetes, and it wraps one or more containers. ([00:11](https://course.example/kubernetes-for-developers-1?t=11))
- Smallest deployable unit
- One or more containers
- Shared network
    - Containers in the same Pod share a network, so they can reach each other on localhost ([00:19](https://course.example/kubernetes-for-developers-1?t=19))

> To see which Pods are running, we use kubectl get pods. *(said at 00:30)*

```bash
kubectl get pods
```

<details>
<summary>Output on screen</summary>

```text
NAME    READY   STATUS    AGE
web-1   1/1     Running   8s
```

</details>

![Screenshot at 00:01](Attachments/Kubernetes-for-Developers-5-11.jpg)

## Test yourself

<details>
<summary>What is a container?</summary>

A container is a package that holds an application together with everything it needs to run. ([00:05](https://course.example/kubernetes-for-developers-1?t=5))

</details>

<details>
<summary>What is a Pod?</summary>

A Pod is the smallest unit that you can deploy in Kubernetes, and it wraps one or more containers. ([00:11](https://course.example/kubernetes-for-developers-1?t=11))

</details>

<details>
<summary>What does <code>kubectl get pods</code> do?</summary>

To see which Pods are running, we use kubectl get pods. ([00:30](https://course.example/kubernetes-for-developers-1?t=30))

</details>

<details>
<summary>Fill in the gap: Never create _____ directly in production, because nothing restarts them</summary>

Pods ([00:25](https://course.example/kubernetes-for-developers-1?t=25))

</details>

<details>
<summary>About this note</summary>

Built by rules, without AI. Points come from the slides and from what the instructor said, shortened by fixed rules. Open a time to hear the full sentence.

</details>

<!-- jotalong:end Write below this line. JotAlong never changes it. -->

## My notes

