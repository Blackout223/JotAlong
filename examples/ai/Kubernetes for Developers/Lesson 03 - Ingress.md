---
lessoncairn_id: "430207c9572ad0a0"
title: Ingress
course: "Kubernetes for Developers"
lesson: 3
source: "https://course.example/kubernetes-3"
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

[Watch the lesson](https://course.example/kubernetes-3) · Kubernetes for Developers

> **About this note**
>
> Written by an AI model from this lesson. Commands and code are copied from the source, not rewritten. Anything the lesson did not say is labelled as added by AI.

## Overview

This lesson explains how web traffic flows from users to Kubernetes Pods by using an Ingress controller to route requests to specific Services, which then forward them to the appropriate Pods managed by a Deployment. Users first reach the Ingress, the Ingress picks a Service, and the Service forwards the request to one of the Pods.

So the Deployment keeps the Pods alive, the Service finds them, and the Ingress opens the door.

## Key concepts

- **Ingress**: An Ingress is a set of rules that sends web traffic to the right Service. ([00:06](https://course.example/kubernetes-3?t=6))
    - *In simpler words (added by AI):* Think of it as a traffic cop at the entrance of a building, directing cars (web requests) to the correct room (Service) based on where they are going.
- **Service**: A Service keeps the same address while Pods are replaced by a Deployment. ([00:20](https://course.example/kubernetes-3?t=20))
    - *In simpler words (added by AI):* Even if the specific workers (Pods) are swapped out automatically, the Service address remains unchanged so traffic doesn't get lost.

## Lesson notes

### Ingress and Traffic Routing

*[00:00](https://course.example/kubernetes-3?t=0) to 00:45*

- In this lesson we're going to learn how traffic from the internet reaches our Pods. ([00:00](https://course.example/kubernetes-3?t=0))
- Users first reach the Ingress, the Ingress picks a Service, and the Service forwards the request to one of the Pods. ([00:12](https://course.example/kubernetes-3?t=12))
- So the Deployment keeps the Pods alive, the Service finds them, and the Ingress opens the door. ([00:38](https://course.example/kubernetes-3?t=38))

![Screenshot at 00:01](Attachments/Kubernetes-for-Developers-3-11.jpg)

*Text in this diagram:* Pod 1, Users, Ingress, Service: web, Pod 2

*Screenshot described by AI:* The diagram illustrates a service mesh architecture where external users connect to an Ingress controller, which then routes traffic to two different pods (Pod 1 and Pod 2) based on their labels.

## Practical examples

- An online shop can send the path slash cart to a different Service than the front page. ([00:31](https://course.example/kubernetes-3?t=31))
- The Deployment keeps the Pods alive, the Service finds them, and the Ingress opens the door. ([00:38](https://course.example/kubernetes-3?t=38))

## How the ideas connect

- **Ingress** sends web traffic to **Service**
- **Service** was introduced in [Deployments and Services](Lesson%2002%20-%20Deployments%20and%20Services.md)
- **Pod** is used here and was introduced in [Containers and Pods](Lesson%2001%20-%20Containers%20and%20Pods.md)
- **Deployment** is used here and was introduced in [Deployments and Services](Lesson%2002%20-%20Deployments%20and%20Services.md)

## Important takeaways

- Ingress: An Ingress is a set of rules that sends web traffic to the right Service. ([00:06](https://course.example/kubernetes-3?t=6))
- Service: A Service keeps the same address while Pods are replaced by a Deployment. ([00:20](https://course.example/kubernetes-3?t=20))

## Revision questions

> **What is the goal of this lesson?**
>
> In this lesson we're going to learn how traffic from the internet reaches our Pods. ([00:00](https://course.example/kubernetes-3?t=0))

> **How is an Ingress defined in these notes?**
>
> An Ingress is a set of rules that sends web traffic to the right Service. ([00:06](https://course.example/kubernetes-3?t=6))

> **What role does a Service play when Pods are being replaced?**
>
> A Service keeps the same address while Pods are replaced by a Deployment. ([00:20](https://course.example/kubernetes-3?t=20))

## Flashcards

- What is an Ingress? :: An Ingress is a set of rules that sends web traffic to the right Service.
- What is a Service? :: A Service keeps the same address while Pods are replaced by a Deployment.
- What is the goal of this lesson? :: In this lesson we're going to learn how traffic from the internet reaches our Pods.
- How is an Ingress defined in these notes? :: An Ingress is a set of rules that sends web traffic to the right Service.
- What role does a Service play when Pods are being replaced? :: A Service keeps the same address while Pods are replaced by a Deployment.

## Video timestamps

- [00:00](https://course.example/kubernetes-3?t=0) Ingress and Traffic Routing

<!-- lessoncairn:end Write below this line. LessonCairn never changes it. -->

## My notes

