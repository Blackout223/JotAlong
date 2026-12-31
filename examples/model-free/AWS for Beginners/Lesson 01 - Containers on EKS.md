---
jotalong_id: a96c501a94704c08
title: "Containers on EKS"
course: "AWS for Beginners"
lesson: 1
source: "https://course.example/aws-for-beginners-1"
platform: generic
created: 2026-12-31
tags:
  - jotalong
  - eks
  - cluster
  - script
---

# Containers on EKS

AWS for Beginners

## Must remember

- Always delete a test cluster when you are done, because you pay for every hour that it runs ([00:29](https://course.example/aws-for-beginners-1?t=29))

## Containers on AWS

*[00:00](https://course.example/aws-for-beginners-1?t=0) to 00:36*

- **EKS** is a managed service that runs the Kubernetes control plane for you. ([00:06](https://course.example/aws-for-beginners-1?t=6))
- A **Pod** is the smallest unit that you can schedule on an EKS cluster. ([00:11](https://course.example/aws-for-beginners-1?t=11))
- The **script** connects kubectl to the cluster, applies the manifest and waits for the rollout. ([00:23](https://course.example/aws-for-beginners-1?t=23))
- EKS runs Kubernetes for you
- Pods run on worker nodes

At [00:18](https://course.example/aws-for-beginners-1?t=18):

```bash
aws eks update-kubeconfig --name shop
```

> The script connects kubectl to the cluster, applies the manifest and waits for the rollout. *(said at 00:23)*

```bash
kubectl apply -f deployment.yaml
```

> The script connects kubectl to the cluster, applies the manifest and waits for the rollout. *(said at 00:23)*

```bash
kubectl rollout status deployment/web
```

**deploy.sh** ([00:18](https://course.example/aws-for-beginners-1?t=18))

```bash
#!/bin/bash
set -e
aws eks update-kubeconfig --name shop
kubectl apply -f deployment.yaml
kubectl rollout status deployment/web
```

![Screenshot at 00:01](Attachments/AWS-for-Beginners-8-22.jpg)

## Test yourself

<details>
<summary>What is EKS?</summary>

EKS is a managed service that runs the Kubernetes control plane for you. ([00:06](https://course.example/aws-for-beginners-1?t=6))

</details>

<details>
<summary>What is a Pod?</summary>

A Pod is the smallest unit that you can schedule on an EKS cluster. ([00:11](https://course.example/aws-for-beginners-1?t=11))

</details>

<details>
<summary>What is the script?</summary>

The script connects kubectl to the cluster, applies the manifest and waits for the rollout. ([00:23](https://course.example/aws-for-beginners-1?t=23))

</details>

<details>
<summary>What does <code>kubectl apply -f deployment.yaml</code> do?</summary>

The script connects kubectl to the cluster, applies the manifest and waits for the rollout. ([00:23](https://course.example/aws-for-beginners-1?t=23))

</details>

<details>
<summary>Fill in the gap: Always delete a test _____ when you are done, because you pay for every hour that it runs</summary>

cluster ([00:29](https://course.example/aws-for-beginners-1?t=29))

</details>

## Related

- **Pod** is also explained in [Kubernetes for Developers: Containers and Pods](../Kubernetes%20for%20Developers/Lesson%2001%20-%20Containers%20and%20Pods.md)

<details>
<summary>About this note</summary>

Built by rules, without AI. Points come from the slides and from what the instructor said, shortened by fixed rules. Open a time to hear the full sentence.

</details>

<!-- jotalong:end Write below this line. JotAlong never changes it. -->

## My notes

