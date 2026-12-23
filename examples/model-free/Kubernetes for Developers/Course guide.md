---
jotalong_id: "10d6762c2be56514"
title: "Course guide"
course: "Kubernetes for Developers"
created: 2026-12-23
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

- **ClusterIP**: ClusterIP is the default type, and it is only reachable from inside the cluster. ([2. Deployments and Services](Lesson%2002%20-%20Deployments%20and%20Services.md) at [02:57](https://course.example/kubernetes-for-developers-2?t=177))
- **Container**: A container is a package that holds an application together with everything it needs to run. ([1. Containers and Pods](Lesson%2001%20-%20Containers%20and%20Pods.md) at [00:05](https://course.example/kubernetes-for-developers-1?t=5))
- **Deployment**: A Deployment is a controller that keeps the number of Pods you asked for running at all times. ([2. Deployments and Services](Lesson%2002%20-%20Deployments%20and%20Services.md) at [01:11](https://course.example/kubernetes-for-developers-2?t=71))
    - Also explained in [3. Ingress](Lesson%2003%20-%20Ingress.md) at [00:38](https://course.example/kubernetes-for-developers-3?t=38)
    - Builds on **Pod**
- **Ingress**: An Ingress is a set of rules that sends web traffic to the right Service. ([3. Ingress](Lesson%2003%20-%20Ingress.md) at [00:06](https://course.example/kubernetes-for-developers-3?t=6))
    - Builds on **Service**
- **LoadBalancer**: LoadBalancer asks your cloud provider for a real load balancer with a public address. ([2. Deployments and Services](Lesson%2002%20-%20Deployments%20and%20Services.md) at [03:09](https://course.example/kubernetes-for-developers-2?t=189))
- **Pod**: A Pod is the smallest unit that you can deploy in Kubernetes, and it wraps one or more containers. ([1. Containers and Pods](Lesson%2001%20-%20Containers%20and%20Pods.md) at [00:11](https://course.example/kubernetes-for-developers-1?t=11))
    - Also explained in [2. Deployments and Services](Lesson%2002%20-%20Deployments%20and%20Services.md) at [00:26](https://course.example/kubernetes-for-developers-2?t=26)
    - Builds on **Container**
- **Rolling update**: A rolling update means that old Pods are replaced a few at a time, so users never see an outage. ([2. Deployments and Services](Lesson%2002%20-%20Deployments%20and%20Services.md) at [01:29](https://course.example/kubernetes-for-developers-2?t=89))
    - Builds on **Pod**
- **Service**: A Service is a stable network address in front of a group of Pods. ([2. Deployments and Services](Lesson%2002%20-%20Deployments%20and%20Services.md) at [02:33](https://course.example/kubernetes-for-developers-2?t=153))
    - Also explained in [3. Ingress](Lesson%2003%20-%20Ingress.md) at [00:20](https://course.example/kubernetes-for-developers-3?t=20)
    - Builds on **Pod**

## Command reference

### kubectl

Shown in [1. Containers and Pods](Lesson%2001%20-%20Containers%20and%20Pods.md) at [00:31](https://course.example/kubernetes-for-developers-1?t=31)

```bash
kubectl get pods
```

*Said at 00:30:* To see which Pods are running, we use kubectl get pods.

Shown in [2. Deployments and Services](Lesson%2002%20-%20Deployments%20and%20Services.md) at [02:06](https://course.example/kubernetes-for-developers-2?t=126)

```bash
kubectl apply -f deployment.yaml
```

*Said at 02:05:* I will jump into the terminal and run kubectl apply to create it.

Shown in [2. Deployments and Services](Lesson%2002%20-%20Deployments%20and%20Services.md) at [02:06](https://course.example/kubernetes-for-developers-2?t=126)

```bash
kubectl get pods -l app=web
```

*Said at 02:11:* kubectl get pods shows us the three Pods that are starting up.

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

*Text in this diagram:* Pod 1, Users, Ingress, Service: web, Pod 2

## Important takeaways

### [1. Containers and Pods](Lesson%2001%20-%20Containers%20and%20Pods.md)

- You should never create Pods directly in production, because nothing restarts them. ([00:25](https://course.example/kubernetes-for-developers-1?t=25))

### [2. Deployments and Services](Lesson%2002%20-%20Deployments%20and%20Services.md)

- The most important setting here is maxUnavailable, which limits how many Pods can be down during the update. ([01:37](https://course.example/kubernetes-for-developers-2?t=97))
- Remember that labels are how everything in Kubernetes finds everything else. ([02:01](https://course.example/kubernetes-for-developers-2?t=121))
- To summarize, use Deployments to manage Pods and use Services to reach them. ([03:23](https://course.example/kubernetes-for-developers-2?t=203))
- Always set resource requests and limits on your containers, because the scheduler depends on them. ([03:29](https://course.example/kubernetes-for-developers-2?t=209))

### [3. Ingress](Lesson%2003%20-%20Ingress.md)

- Remember that an Ingress does nothing until an Ingress controller is installed. ([00:26](https://course.example/kubernetes-for-developers-3?t=26))

## Revision questions

### [1. Containers and Pods](Lesson%2001%20-%20Containers%20and%20Pods.md)

> **What is a container?**
>
> A container is a package that holds an application together with everything it needs to run. ([00:05](https://course.example/kubernetes-for-developers-1?t=5))

> **What is a Pod?**
>
> A Pod is the smallest unit that you can deploy in Kubernetes, and it wraps one or more containers. ([00:11](https://course.example/kubernetes-for-developers-1?t=11))

> **What does `kubectl get pods` do?**
>
> To see which Pods are running, we use kubectl get pods. ([00:30](https://course.example/kubernetes-for-developers-1?t=30))

### [2. Deployments and Services](Lesson%2002%20-%20Deployments%20and%20Services.md)

> **What is a Deployment?**
>
> A Deployment is a controller that keeps the number of Pods you asked for running at all times. ([01:11](https://course.example/kubernetes-for-developers-2?t=71))

> **What is a rolling update?**
>
> A rolling update means that old Pods are replaced a few at a time, so users never see an outage. ([01:29](https://course.example/kubernetes-for-developers-2?t=89))

> **What is a Service?**
>
> A Service is a stable network address in front of a group of Pods. ([02:33](https://course.example/kubernetes-for-developers-2?t=153))

> **What is ClusterIP?**
>
> ClusterIP is the default type, and it is only reachable from inside the cluster. ([02:57](https://course.example/kubernetes-for-developers-2?t=177))

### [3. Ingress](Lesson%2003%20-%20Ingress.md)

> **What is an Ingress?**
>
> An Ingress is a set of rules that sends web traffic to the right Service. ([00:06](https://course.example/kubernetes-for-developers-3?t=6))

> **What is the Deployment?**
>
> The Deployment keeps the Pods alive, the Service finds them, and the Ingress opens the door. ([00:38](https://course.example/kubernetes-for-developers-3?t=38))

## Tools and technologies

- **kubectl**: [1. Containers and Pods](Lesson%2001%20-%20Containers%20and%20Pods.md), [2. Deployments and Services](Lesson%2002%20-%20Deployments%20and%20Services.md)
- **Kubernetes**: [1. Containers and Pods](Lesson%2001%20-%20Containers%20and%20Pods.md), [2. Deployments and Services](Lesson%2002%20-%20Deployments%20and%20Services.md)
- **Nginx**: [2. Deployments and Services](Lesson%2002%20-%20Deployments%20and%20Services.md)

## Links to your other courses

- **Pod** is also explained in [AWS for Beginners: Containers on EKS](../AWS%20for%20Beginners/Lesson%2001%20-%20Containers%20on%20EKS.md)

<!-- jotalong:end Write below this line. JotAlong never changes it. -->

## My notes

