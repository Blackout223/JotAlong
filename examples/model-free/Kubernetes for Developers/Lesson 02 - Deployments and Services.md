---
jotalong_id: "3c8b2f2317fe470f"
title: "Deployments and Services"
course: "Kubernetes for Developers"
lesson: 2
source: "https://course.example/kubernetes-for-developers-2"
platform: generic
created: 2026-12-31
tags:
  - jotalong
  - pods
  - deployments
  - kubernetes
  - kubectl
  - services
---

# Deployments and Services

Kubernetes for Developers

## Summary

By the end you will be able to roll out a new version of an application without any downtime. ([00:14](https://course.example/kubernetes-for-developers-2?t=14))

## Must remember

- Never create Pods directly in production, because nothing will restart them if the node dies ([00:47](https://course.example/kubernetes-for-developers-2?t=47))
- The most important setting here is maxUnavailable, which limits how many Pods can be down during the update ([01:37](https://course.example/kubernetes-for-developers-2?t=97))
- Labels are how everything in Kubernetes finds everything else ([02:01](https://course.example/kubernetes-for-developers-2?t=121))
- To summarize, use Deployments to manage Pods and use Services to reach them ([03:23](https://course.example/kubernetes-for-developers-2?t=203))

## Deployments and Services

*[00:00](https://course.example/kubernetes-for-developers-2?t=0) to 01:07*

- A **Pod** is the smallest unit that you can deploy in Kubernetes, and it wraps one or more containers. ([00:26](https://course.example/kubernetes-for-developers-2?t=26))
- What is a Pod?
    - Smallest deployable unit
    - One or more containers
    - Shared network
        - Containers in the same Pod share a network namespace, so they can reach each other on localhost ([00:34](https://course.example/kubernetes-for-developers-2?t=34))
    - Ephemeral
        - Pods are ephemeral, which means that Kubernetes can replace them at any time ([00:41](https://course.example/kubernetes-for-developers-2?t=41))

![Screenshot at 00:01](Attachments/Kubernetes-for-Developers-6-13.jpg)

## Deployments

*[01:07](https://course.example/kubernetes-for-developers-2?t=67) to 01:44*

- A **Deployment** is a controller that keeps the number of Pods you asked for running at all times. ([01:11](https://course.example/kubernetes-for-developers-2?t=71))
- Keep N Pods running
- Deployment > ReplicaSet > Pod
- A **rolling update** means that old Pods are replaced a few at a time, so users never see an outage.
- When you change the image of a Deployment, Kubernetes performs a rolling update ([01:24](https://course.example/kubernetes-for-developers-2?t=84))

![Screenshot at 01:08](Attachments/Kubernetes-for-Developers-6-15.jpg)

## Kubectl and image

*[01:45](https://course.example/kubernetes-for-developers-2?t=105) to 02:29*

- To release a new version we use kubectl set image, and then we watch the rollout status ([02:17](https://course.example/kubernetes-for-developers-2?t=137))

**deployment.yaml** ([01:46](https://course.example/kubernetes-for-developers-2?t=106))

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

> I will jump into the terminal and run kubectl apply to create it. *(said at 02:05)*

```bash
kubectl apply -f deployment.yaml
```

<details>
<summary>Output on screen</summary>

```text
deployment.apps/web created
```

</details>

> kubectl get pods shows us the three Pods that are starting up. *(said at 02:11)*

```bash
kubectl get pods -l app=web
```

<details>
<summary>Output on screen</summary>

```text
NAME                   READY   STATUS    RESTARTS   AGE
web-5d9c7b8f6d-2xkqp   1/1     Running   0          8s
web-5d9c7b8f6d-9mzvt   1/1     Running   0          8s
web-5d9c7b8f6d-tl4hn   1/1     Running   0          8s
```

</details>

At [02:18](https://course.example/kubernetes-for-developers-2?t=138):

```bash
kubectl set image deployment/web nginx=nginx:1.28
kubectl rollout status deployment/web
kubectl rollout undo deployment/web
```

<details>
<summary>Output on screen</summary>

```text
$ kubectl set image deployment/web nginx=nginx:1.28
deployment.apps/web image updated

$ kubectl rollout status deployment/web
deployment "web" successfully rolled out

$ kubectl rollout undo deployment/web
deployment.apps/web rolled back
```

</details>

![Screenshot at 01:46](Attachments/Kubernetes-for-Developers-6-16.jpg)

## Services

*[02:30](https://course.example/kubernetes-for-developers-2?t=150) to 03:40*

- A **Service** is a stable network address in front of a group of Pods. ([02:33](https://course.example/kubernetes-for-developers-2?t=153))
- **ClusterIP** is the default type, and it is only reachable from inside the cluster. ([02:57](https://course.example/kubernetes-for-developers-2?t=177))
- Stable address for Pods
- NodePort
    - NodePort opens a port on every node, which is handy for testing but not recommended for production ([03:02](https://course.example/kubernetes-for-developers-2?t=182))
- **LoadBalancer** asks your cloud provider for a real load balancer with a public address.
- The Service uses a label selector to find the Pods, and it load balances the traffic between them ([02:45](https://course.example/kubernetes-for-developers-2?t=165))

![Screenshot at 02:31](Attachments/Kubernetes-for-Developers-6-19.jpg)

## Examples

- In the real world, a web shop would expose the frontend with a LoadBalancer and keep the database on ClusterIP ([03:15](https://course.example/kubernetes-for-developers-2?t=195))

## Test yourself

<details>
<summary>What is a Pod?</summary>

A Pod is the smallest unit that you can deploy in Kubernetes, and it wraps one or more containers. ([00:26](https://course.example/kubernetes-for-developers-2?t=26))

</details>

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

## Related

- **Pod** was introduced in [Containers and Pods](Lesson%2001%20-%20Containers%20and%20Pods.md)
- **Container** is used here and was introduced in [Containers and Pods](Lesson%2001%20-%20Containers%20and%20Pods.md)

<details>
<summary>About this note</summary>

Built by rules, without AI. Points come from the slides and from what the instructor said, shortened by fixed rules. Open a time to hear the full sentence.

</details>

<!-- jotalong:end Write below this line. JotAlong never changes it. -->

## My notes

