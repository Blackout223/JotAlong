---
jotalong_id: "10d6762c2be56514"
title: "Course guide"
course: "Kubernetes for Developers"
created: 2026-12-31
tags:
  - jotalong
  - course-guide
---

# Kubernetes for Developers: course guide

3 lessons with notes

> **About this guide**
>
> Put together by rules from your lesson notes. Nothing in it was written by AI for this guide.

## Lessons

- [1. Containers and Pods](Lesson%2001%20-%20Containers%20and%20Pods.md): In this lesson we're going to learn what containers and Pods are. ([00:00](https://course.example/kubernetes-for-developers-1?t=0))
- [2. Deployments and Services](Lesson%2002%20-%20Deployments%20and%20Services.md): In this lesson we're going to learn about Deployments and Services in Kubernetes. ([00:08](https://course.example/kubernetes-for-developers-2?t=8))
- [3. Ingress](Lesson%2003%20-%20Ingress.md): In this lesson we're going to learn how traffic from the internet reaches our Pods. ([00:00](https://course.example/kubernetes-for-developers-3?t=0))

## Key concepts

- **ClusterIP** is the default type, and it is only reachable from inside the cluster. ([2. Deployments and Services](Lesson%2002%20-%20Deployments%20and%20Services.md) at [02:57](https://course.example/kubernetes-for-developers-2?t=177))
- A **container** is a package that holds an application together with everything it needs to run. ([1. Containers and Pods](Lesson%2001%20-%20Containers%20and%20Pods.md) at [00:05](https://course.example/kubernetes-for-developers-1?t=5))
- A **Deployment** is a controller that keeps the number of Pods you asked for running at all times. ([2. Deployments and Services](Lesson%2002%20-%20Deployments%20and%20Services.md) at [01:11](https://course.example/kubernetes-for-developers-2?t=71))
    - Also explained in [3. Ingress](Lesson%2003%20-%20Ingress.md) at [00:38](https://course.example/kubernetes-for-developers-3?t=38)
    - Builds on **Pod**
- An **Ingress** is a set of rules that sends web traffic to the right Service. ([3. Ingress](Lesson%2003%20-%20Ingress.md) at [00:06](https://course.example/kubernetes-for-developers-3?t=6))
    - Builds on **Service**
- **LoadBalancer** asks your cloud provider for a real load balancer with a public address. ([2. Deployments and Services](Lesson%2002%20-%20Deployments%20and%20Services.md) at [03:09](https://course.example/kubernetes-for-developers-2?t=189))
- A **Pod** is the smallest unit that you can deploy in Kubernetes, and it wraps one or more containers. ([1. Containers and Pods](Lesson%2001%20-%20Containers%20and%20Pods.md) at [00:11](https://course.example/kubernetes-for-developers-1?t=11))
    - Also explained in [2. Deployments and Services](Lesson%2002%20-%20Deployments%20and%20Services.md) at [00:26](https://course.example/kubernetes-for-developers-2?t=26)
    - Builds on **Container**
- A **rolling update** means that old Pods are replaced a few at a time, so users never see an outage. ([2. Deployments and Services](Lesson%2002%20-%20Deployments%20and%20Services.md) at [01:29](https://course.example/kubernetes-for-developers-2?t=89))
    - Builds on **Pod**
- A **Service** is a stable network address in front of a group of Pods. ([2. Deployments and Services](Lesson%2002%20-%20Deployments%20and%20Services.md) at [02:33](https://course.example/kubernetes-for-developers-2?t=153))
    - Also explained in [3. Ingress](Lesson%2003%20-%20Ingress.md) at [00:20](https://course.example/kubernetes-for-developers-3?t=20)
    - Builds on **Pod**

## Command reference

### kubectl

> To see which Pods are running, we use kubectl get pods. *(said at 00:30)*

Shown in [1. Containers and Pods](Lesson%2001%20-%20Containers%20and%20Pods.md) at [00:31](https://course.example/kubernetes-for-developers-1?t=31)

```bash
kubectl get pods
```

> I will jump into the terminal and run kubectl apply to create it. *(said at 02:05)*

Shown in [2. Deployments and Services](Lesson%2002%20-%20Deployments%20and%20Services.md) at [02:06](https://course.example/kubernetes-for-developers-2?t=126)

```bash
kubectl apply -f deployment.yaml
```

> kubectl get pods shows us the three Pods that are starting up. *(said at 02:11)*

Shown in [2. Deployments and Services](Lesson%2002%20-%20Deployments%20and%20Services.md) at [02:06](https://course.example/kubernetes-for-developers-2?t=126)

```bash
kubectl get pods -l app=web
```

Shown in [2. Deployments and Services](Lesson%2002%20-%20Deployments%20and%20Services.md) at [02:18](https://course.example/kubernetes-for-developers-2?t=138)

```bash
kubectl set image deployment/web nginx=nginx:1.28
```

Shown in [2. Deployments and Services](Lesson%2002%20-%20Deployments%20and%20Services.md) at [02:18](https://course.example/kubernetes-for-developers-2?t=138)

```bash
kubectl rollout status deployment/web
```

Shown in [2. Deployments and Services](Lesson%2002%20-%20Deployments%20and%20Services.md) at [02:18](https://course.example/kubernetes-for-developers-2?t=138)

```bash
kubectl rollout undo deployment/web
```

## Scripts and configuration

**deployment.yaml** · Shown in [2. Deployments and Services](Lesson%2002%20-%20Deployments%20and%20Services.md) at [01:46](https://course.example/kubernetes-for-developers-2?t=106)

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: web
spec:
  replicas: 3
  selector:
    matchLabels:
      app: web
  template:
    metadata:
      labels:
        app: web
    spec:
      containers:
        - name: nginx
          image: nginx:1.27
```

## Diagrams

[3. Ingress](Lesson%2003%20-%20Ingress.md) at [00:01](https://course.example/kubernetes-for-developers-3?t=1)

![Diagram from the lesson](Attachments/Kubernetes-for-Developers-7-21.jpg)

## Important takeaways

### [1. Containers and Pods](Lesson%2001%20-%20Containers%20and%20Pods.md)

- Never create Pods directly in production, because nothing restarts them ([00:25](https://course.example/kubernetes-for-developers-1?t=25))

### [2. Deployments and Services](Lesson%2002%20-%20Deployments%20and%20Services.md)

- The most important setting here is maxUnavailable, which limits how many Pods can be down during the update ([01:37](https://course.example/kubernetes-for-developers-2?t=97))
- Labels are how everything in Kubernetes finds everything else ([02:01](https://course.example/kubernetes-for-developers-2?t=121))
- To summarize, use Deployments to manage Pods and use Services to reach them ([03:23](https://course.example/kubernetes-for-developers-2?t=203))
- Always set resource requests and limits on your containers, because the scheduler depends on them ([03:29](https://course.example/kubernetes-for-developers-2?t=209))

### [3. Ingress](Lesson%2003%20-%20Ingress.md)

- An Ingress does nothing until an Ingress controller is installed ([00:26](https://course.example/kubernetes-for-developers-3?t=26))

## Revision questions

### [1. Containers and Pods](Lesson%2001%20-%20Containers%20and%20Pods.md)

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

### [2. Deployments and Services](Lesson%2002%20-%20Deployments%20and%20Services.md)

<details>
<summary>What is a Deployment?</summary>

A Deployment is a controller that keeps the number of Pods you asked for running at all times. ([01:11](https://course.example/kubernetes-for-developers-2?t=71))

</details>

<details>
<summary>What is a rolling update?</summary>

A rolling update means that old Pods are replaced a few at a time, so users never see an outage. ([01:29](https://course.example/kubernetes-for-developers-2?t=89))

</details>

<details>
<summary>What is a Service?</summary>

A Service is a stable network address in front of a group of Pods. ([02:33](https://course.example/kubernetes-for-developers-2?t=153))

</details>

<details>
<summary>What is ClusterIP?</summary>

ClusterIP is the default type, and it is only reachable from inside the cluster. ([02:57](https://course.example/kubernetes-for-developers-2?t=177))

</details>

### [3. Ingress](Lesson%2003%20-%20Ingress.md)

<details>
<summary>What is an Ingress?</summary>

An Ingress is a set of rules that sends web traffic to the right Service. ([00:06](https://course.example/kubernetes-for-developers-3?t=6))

</details>

<details>
<summary>What is the Deployment?</summary>

The Deployment keeps the Pods alive, the Service finds them, and the Ingress opens the door. ([00:38](https://course.example/kubernetes-for-developers-3?t=38))

</details>

## Tools and technologies

- **kubectl**: [1. Containers and Pods](Lesson%2001%20-%20Containers%20and%20Pods.md), [2. Deployments and Services](Lesson%2002%20-%20Deployments%20and%20Services.md)
- **Kubernetes**: [1. Containers and Pods](Lesson%2001%20-%20Containers%20and%20Pods.md), [2. Deployments and Services](Lesson%2002%20-%20Deployments%20and%20Services.md)
- **Nginx**: [2. Deployments and Services](Lesson%2002%20-%20Deployments%20and%20Services.md)

<!-- jotalong:end Write below this line. JotAlong never changes it. -->

## My notes

