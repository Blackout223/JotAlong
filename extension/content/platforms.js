/**
 * Names lessons and links to moments in them. This file knows no site. Each site that needs more than the
 * general rules has one file in platforms/, which calls JotAlong.addPlatform with any of these fields:
 *
 *   name         a short name for the site
 *   hosts        host names, sub-domains included
 *   id(url)      the site's own id of the video in this address, or "" when the address names none
 *   lesson(doc, url)  { title, course, number, teacher } read from the page
 *   timeLink(url) a URL with {t} where the seconds go, or "" if the site has no such links
 *   room(doc, url)  the name of a lesson that is text, with tasks to read, or "" on every other page of the site.
 *                once the person took notes of one, notes of the others begin by themselves
 *   isAd(doc)    true while the player shows an advert instead of the lesson
 *   captions     CSS selector of the element that shows captions as text, for players without text tracks
 *
 * Every field but name and hosts is optional, and a site without a file works too.
 */
"use strict";
var JotAlong = globalThis.JotAlong || {};
globalThis.JotAlong = JotAlong;

(() => {
  const text = (doc, ...selectors) => {
    for (const selector of selectors) {
      const found = doc.querySelector(selector)?.textContent?.replace(/\s+/g, " ").trim();
      if (found) return found;
    }
    return "";
  };

  /** "12. Security groups" and "Lesson 3: IAM" carry their number in the title. */
  const splitNumber = (title) => {
    const match = title.match(/^(?:(?:lesson|lecture|video|part|episode|section)\s*)?(\d{1,3})\s*[.:)\-–|]\s*(.{3,})$/i);
    return match ? { number: Number(match[1]), title: match[2].trim() } : { title };
  };

  const SMALL = new Set("a an and as at by for from in of on or the to vs with".split(" "));
  const SHORT = new Set("ago art git go get how job lab map net new run set tip two way web day".split(" "));
  const ACRONYMS = new Set("ccna ckad cissp cncf http https json kcna kcsa pcap rbac rest saml yaml".split(" "));
  const SPELLED = { devops: "DevOps", gitops: "GitOps", mlops: "MLOps", devsecops: "DevSecOps", github: "GitHub", gitlab: "GitLab", comptia: "CompTIA", nosql: "NoSQL", oauth: "OAuth", grpc: "gRPC", ebpf: "eBPF", argocd: "ArgoCD", openshift: "OpenShift", javascript: "JavaScript", chatgpt: "ChatGPT", openai: "OpenAI" };

  /** A name from an address: "aws-eks" is AWS EKS, and "docker-for-the-absolute-beginner" keeps its small words. */
  const fromSlug = (slug) =>
    slug.split("-").filter(Boolean).map((word, i) => {
      if (SPELLED[word]) return SPELLED[word];
      if (SMALL.has(word) && i) return word;
      if (ACRONYMS.has(word) || (word.length < 4 && !SMALL.has(word) && !SHORT.has(word))) return word.toUpperCase();
      return word[0].toUpperCase() + word.slice(1);
    }).join(" ");

  /** Some sites keep the page in the part after #, such as "#/lesson/3". */
  const isRoute = (hash) => /^#!?\//.test(hash);

  // Parts of a query that name the lesson, such as ?clipId=. All others are tracking, times and settings.
  const NAMES_LESSON = /^(?:v|id|item|p|ep|(?:lesson|lecture|video|clip|episode|chapter|unit|module|topic|activity|content)[_-]?(?:id|no|number)?)$/i;

  const strip = (url) => {
    const u = new URL(url);
    const query = new URLSearchParams([...u.searchParams].filter(([k]) => NAMES_LESSON.test(k)));
    const page = `${u.host.replace(/^www\./, "")}${u.pathname.replace(/\/$/, "")}${query.size ? `?${query}` : ""}`;
    return page + (isRoute(u.hash) ? u.hash : "");
  };

  const withParam = (url, name, suffix = "") => {
    const u = new URL(url);
    u.searchParams.delete(name);
    u.hash = "";
    const joined = u.search ? `${u}&` : `${u}?`;
    return `${joined}${name}={t}${suffix}`;
  };

  /** JSON-LD, which many sites add for search engines, may name the course that a lesson belongs to. */
  const structuredCourse = (doc) => {
    for (const script of doc.querySelectorAll?.("script[type='application/ld+json']") || []) {
      try {
        const data = JSON.parse(script.textContent);
        for (const item of [data].flat().flatMap((x) => [x, ...(x["@graph"] || [])])) {
          const course = item["@type"] === "Course" ? item : [item.isPartOf].flat().find((x) => x?.["@type"] === "Course");
          if (typeof course?.name === "string") return course.name.trim();
        }
      } catch {
        // Not every site writes valid JSON.
      }
    }
    return "";
  };

  /** The same data may name who teaches the course. */
  const structuredTeacher = (doc) => {
    for (const script of doc.querySelectorAll?.("script[type='application/ld+json']") || []) {
      try {
        const data = JSON.parse(script.textContent);
        for (const item of [data].flat().flatMap((x) => [x, ...(x["@graph"] || [])])) {
          if (!["Course", "VideoObject"].includes(item["@type"])) continue;
          const runs = [item.hasCourseInstance].flat().map((x) => x?.instructor);
          const people = [...runs, item.instructor, item.creator, item.author].flat().filter((x) => x?.["@type"] === "Person");
          const names = [...new Set(people.map((x) => x.name).filter((x) => typeof x === "string"))];
          if (names.length) return names.slice(0, 3).join(", ").trim();
        }
      } catch {
        // Not every site writes valid JSON.
      }
    }
    return "";
  };

  /** For the files in platforms/. */
  JotAlong.tools = { text, splitNumber, fromSlug, withParam };
  JotAlong.platforms = [];
  JotAlong.addPlatform = (platform) => JotAlong.platforms.push(platform);

  const GENERIC_CAPTIONS = [
    ".vjs-text-track-cue",
    ".jw-text-track-cue",
    ".plyr__caption",
    ".shaka-text-container span",
    ".vp-captions span",
    ".mejs__captions-text",
  ].join(", ");

  JotAlong.platformFor = (url) => {
    const host = new URL(url).hostname;
    return JotAlong.platforms.find((p) => p.hosts.some((h) => host === h || host.endsWith(`.${h}`)));
  };

  // Sites for meetings. Their recordings are ordinary videos at other addresses, and those are fine.
  const MEETINGS = [
    /^meet\.google\.com\//,
    /^teams\.(?:microsoft|live)\.com\//,
    /^teams\.cloud\.microsoft\//,
    /^(?:[\w-]+\.)*zoom\.us\/wc\//,
    /^meet\.jit\.si\/./,
    /^(?:[\w-]+\.)?whereby\.com\/./,
    /^web\.whatsapp\.com\//,
    /^(?:[\w-]+\.)?discord\.com\/channels\//,
  ];
  JotAlong.isMeeting = (url) => {
    const { hostname, pathname } = new URL(url);
    return MEETINGS.some((m) => m.test(hostname + pathname));
  };

  /** Sound and picture that arrive live from other people or from a camera. A recorded lesson is a file or a playlist. */
  JotAlong.isLive = (video) => typeof video.srcObject?.getTracks === "function";

  JotAlong.captionSelector = (url) => {
    const own = JotAlong.platformFor(url)?.captions;
    return own ? `${own}, ${GENERIC_CAPTIONS}` : GENERIC_CAPTIONS;
  };

  const idOf = (url) => {
    const platform = JotAlong.platformFor(url);
    const id = platform?.id?.(url);
    return id ? `${platform.name}:${id}` : "";
  };

  /** What stays the same when a lesson is opened again. */
  JotAlong.keyFor = (url) => (idOf(url) || strip(url)).slice(0, 600);

  /** Name the lesson shown on this page. Runs in the top frame, even when the player is in an iframe. */
  JotAlong.describe = (doc, url) => {
    const platform = JotAlong.platformFor(url);
    const site = new URL(url).hostname.replace(/^www\./, "");
    let found = {};
    try {
      found = platform?.lesson?.(doc, url) || {};
    } catch {
      // A redesigned page must never stop note-taking.
    }
    const meta = doc.querySelector("meta[property='og:title']")?.content?.trim();
    // Single-page sites often leave og:title stale, so the tab title comes first.
    const tab = doc.title.replace(/^\(\d+\)\s*/, "").trim();
    const [first, ...rest] = tab.split(/\s+[|–—]\s+|\s+-\s+(?=[^-]+$)/);
    const title = found.title ? { title: found.title, number: found.number } : splitNumber(first || meta || site);
    const route = isRoute(new URL(url).hash);
    const own = route ? url : url.split("#")[0];
    return {
      key: JotAlong.keyFor(url),
      url: own,
      title: title.title.slice(0, 400),
      number: found.number ?? title.number ?? null,
      course: (found.course || structuredCourse(doc) || rest.find((r) => r.trim().length > 2) || site).slice(0, 300),
      teacher: (found.teacher || structuredTeacher(doc)).slice(0, 200),
      platform: platform?.name || "generic",
      // Without an id in the address, one page can hold several videos. The app then tells them apart by length.
      several_videos: !idOf(url),
      // The extension itself understands #jotalong-t, which gives every other site working time links.
      time_link: platform?.timeLink?.(url) || (route ? "" : `${own}#jotalong-t={t}`),
    };
  };
})();
