import assert from "node:assert/strict";
import { readdirSync, readFileSync } from "node:fs";
import { test } from "node:test";

const extension = new URL("../../extension/", import.meta.url);
const listed = JSON.parse(readFileSync(new URL("manifest.json", extension))).content_scripts[0].js;
const scripts = listed.filter((file) => file.startsWith("content/platforms"));
for (const file of scripts) await import(new URL(file, extension));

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
  assert.equal(info.teacher, "Some Channel");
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

test("every file for a site is loaded, after the general part", () => {
  const files = readdirSync(new URL("content/platforms/", extension)).map((file) => `content/platforms/${file}`);
  assert.deepEqual(scripts.slice(1).toSorted(), files.toSorted());
  assert.equal(scripts[0], "content/platforms.js");
  assert.equal(globalThis.JotAlong.platforms.length, files.length);
});

test("a YouTube playlist is the course", () => {
  const doc = page("Phishing - YouTube", {
    "ytd-watch-metadata h1": "Phishing",
    "ytd-playlist-panel-renderer:not([hidden]) #header-description h3": "CompTIA SY0-701 Security+ Training Course",
    "ytd-playlist-panel-renderer:not([hidden]) .index-message span": "22",
    "ytd-watch-metadata ytd-channel-name a": "Professor Messer",
  });
  const info = describe(doc, "https://www.youtube.com/watch?v=9SD6DRCKZFU&list=PL1&index=22");
  assert.deepEqual([info.course, info.number, info.several_videos], ["CompTIA SY0-701 Security+ Training Course", 22, false]);
});

test("a YouTube video is the same video at every address", () => {
  for (const path of ["watch?v=9SD6DRCKZFU", "embed/9SD6DRCKZFU?rel=0", "shorts/9SD6DRCKZFU", "live/9SD6DRCKZFU"]) {
    const info = describe(page("YouTube"), `https://www.youtube.com/${path}`);
    assert.equal(info.key, "youtube:9SD6DRCKZFU");
    assert.equal(info.time_link, "https://www.youtube.com/watch?v=9SD6DRCKZFU&t={t}s");
  }
});

test("a Udemy lecture is not named after its course while the course content is closed", () => {
  const info = describe(page("Course: AWS Solutions Architect | Udemy"), "https://www.udemy.com/course/aws/learn/lecture/4711");
  assert.deepEqual([info.title, info.course], ["Lecture 4711", "AWS Solutions Architect"]);
});

test("Vimeo", () => {
  const info = describe(page("The New Player on Vimeo"), "https://vimeo.com/76979871?share=copy");
  assert.deepEqual([info.key, info.title, info.platform], ["vimeo.com/76979871", "The New Player", "vimeo"]);
  assert.equal(info.time_link, "https://vimeo.com/76979871?share=copy#t={t}s");
});

test("Coursera and LinkedIn Learning name the course in the address", () => {
  const coursera = describe(page("Welcome | Coursera"), "https://www.coursera.org/learn/network-security/lecture/a1B2/welcome");
  assert.deepEqual([coursera.title, coursera.course, coursera.key], ["Welcome", "Network Security", "coursera.org/learn/network-security/lecture/a1B2/welcome"]);
  const linkedin = describe(page("Welcome | LinkedIn Learning"), "https://www.linkedin.com/learning/learning-docker-17236240/welcome?u=1");
  assert.deepEqual([linkedin.title, linkedin.course], ["Welcome", "Learning Docker"]);
});

test("lessons named in the query are told apart, and tracking is not", () => {
  const key = (url) => describe(page("x"), url).key;
  const player = "https://app.pluralsight.com/course-player";
  assert.notEqual(key(`${player}?clipId=aa-1`), key(`${player}?clipId=bb-2`));
  assert.notEqual(key("https://lms.example/play?lesson_id=1"), key("https://lms.example/play?lesson_id=2"));
  assert.equal(key("https://lms.example/play?lesson_id=1&utm_source=mail&t=40"), "lms.example/play?lesson_id=1");
});

test("a course can be named in structured data", () => {
  const data = { "@type": "VideoObject", name: "Pods", isPartOf: { "@type": "Course", name: "Kubernetes Basics" } };
  const doc = { ...page("Pods"), querySelectorAll: () => [{ textContent: "{broken" }, { textContent: JSON.stringify(data) }] };
  assert.equal(describe(doc, "https://a.example/pods").course, "Kubernetes Basics");
});

test("meetings are known, and their recordings are not taken for one", () => {
  const { isMeeting, isLive } = globalThis.JotAlong;
  for (const url of [
    "https://meet.google.com/abc-defg-hij",
    "https://teams.microsoft.com/v2/",
    "https://teams.live.com/meet/1",
    "https://app.zoom.us/wc/123/join",
    "https://us02web.zoom.us/wc/join/123",
    "https://discord.com/channels/1/2",
  ]) assert.ok(isMeeting(url), url);
  for (const url of [
    "https://us02web.zoom.us/rec/play/abc",
    "https://www.youtube.com/watch?v=meet.google.com",
    "https://course.test/meet.google.com/lesson",
    "https://notzoom.us/wc/1",
    "https://meet.jit.si/",
  ]) assert.ok(!isMeeting(url), url);
  assert.ok(isLive({ srcObject: { getTracks: () => [] } }));
  assert.ok(!isLive({ srcObject: null }) && !isLive({ srcObject: {} }), "a playlist that a worker loads is no call");
});

test("a room is named after its tab, and the rest of the site is no room", () => {
  const { room } = globalThis.JotAlong.platformFor("https://tryhackme.com/room/x");
  const at = (path) => `https://tryhackme.com${path}`;
  assert.equal(room(page("TryHackMe | Open Doors"), at("/room/opendoors")), "Open Doors");
  assert.equal(room(page("Open Doors - TryHackMe"), at("/room/opendoors")), "Open Doors");
  assert.equal(room(page("TryHackMe"), at("/room/open-doors")), "Open Doors");
  for (const path of ["/", "/dashboard", "/path/outline/x", "/p/somebody"]) assert.equal(room(page("TryHackMe | x"), at(path)), "");
  const info = describe(page("TryHackMe | Open Doors"), at("/room/opendoors?taskNo=2"));
  assert.deepEqual([info.title, info.course, info.key], ["Open Doors", "TryHackMe", "tryhackme.com/room/opendoors"]);
});
