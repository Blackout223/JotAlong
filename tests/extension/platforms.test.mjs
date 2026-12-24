import assert from "node:assert/strict";
import { test } from "node:test";
import "../../extension/content/platforms.js";

const { describe } = globalThis.JotAlong;

/** Just enough of a document: a tab title and a map from selector to text. */
const page = (title, found = {}) => ({
  title,
  querySelector: (list) => {
    const hit = list.split(", ").find((s) => s in found);
    return hit ? { textContent: found[hit] } : null;
  },
});

test("an unknown site is named after its tab", () => {
  const info = describe(page("3. Security groups | AWS Basics | Learn"), "https://learn.example/aws/3?utm_source=x#top");
  assert.deepEqual(
    [info.title, info.number, info.course, info.platform, info.key],
    ["Security groups", 3, "AWS Basics", "generic", "learn.example/aws/3"],
  );
  assert.equal(info.time_link, "https://learn.example/aws/3?utm_source=x#jotalong-t={t}");
});

test("a dash inside a title is not taken for a course", () => {
  assert.equal(describe(page("Blue-green deployments"), "https://a.example/x").title, "Blue-green deployments");
  assert.equal(describe(page("Blue-green deployments"), "https://a.example/x").course, "a.example");
});

test("numbers in names stay in the name", () => {
  for (const title of ["12 Factor Apps", "2026 in review", "S3 basics"]) {
    const info = describe(page(title), "https://a.example/x");
    assert.deepEqual([info.title, info.number], [title, null]);
  }
});

test("KodeKloud names its course in the address", () => {
  const course = (slug) => describe(page("Load Balancers", { h1: "Load Balancers" }), `https://learn.kodekloud.com/learn/courses/${slug}/module/1a/lesson/2b`).course;
  assert.equal(course("aws-eks"), "AWS EKS");
  assert.equal(course("docker-training-course-for-the-absolute-beginner"), "Docker Training Course for the Absolute Beginner");
  assert.equal(course("certified-kubernetes-administrator-cka"), "Certified Kubernetes Administrator CKA");
  assert.equal(describe(page("Load Balancers | KodeKloud"), "https://learn.kodekloud.com/x").course, "KodeKloud");
});

test("YouTube", () => {
  const doc = page("(2) Pods explained - YouTube", {
    "ytd-watch-metadata h1": "Pods explained",
    "ytd-watch-metadata ytd-channel-name a": "Some Channel",
  });
  const info = describe(doc, "https://www.youtube.com/watch?v=abc123&list=PL1&t=50s");
  assert.deepEqual([info.key, info.title, info.course], ["youtube:abc123", "Pods explained", "Some Channel"]);
  assert.equal(info.time_link, "https://www.youtube.com/watch?v=abc123&t={t}s");
});

test("Udemy", () => {
  const url = "https://www.udemy.com/course/aws/learn/lecture/4711?start=15#overview";
  const doc = page("Course: AWS | Udemy", {
    "li[aria-current='true'] [data-purpose='item-title']": "24. IAM roles",
    "[data-purpose='course-header-title']": "AWS Solutions Architect",
  });
  const info = describe(doc, url);
  assert.deepEqual([info.key, info.title, info.number, info.course], ["udemy:4711", "IAM roles", 24, "AWS Solutions Architect"]);
  assert.equal(info.time_link, "https://www.udemy.com/course/aws/learn/lecture/4711?start={t}");
});

test("a site that changed its page still gets a name", () => {
  const broken = {
    title: "Lesson 5: Volumes | Coursera",
    querySelector: (selector) => {
      if (selector.startsWith("meta")) return null;
      throw new Error("gone");
    },
  };
  const info = describe(broken, "https://www.coursera.org/learn/k8s/lecture/x");
  assert.deepEqual([info.title, info.number, info.platform], ["Volumes", 5, "coursera"]);
});

test("lessons in the part after # are told apart", () => {
  const one = describe(page("One"), "https://lms.example/app#/lesson/1");
  const two = describe(page("Two"), "https://lms.example/app#/lesson/2");
  assert.notEqual(one.key, two.key);
  assert.equal(two.url, "https://lms.example/app#/lesson/2");
  assert.equal(two.time_link, "");
  assert.equal(describe(page("One"), "https://lms.example/app#top").key, "lms.example/app");
});
