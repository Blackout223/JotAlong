/**
 * What JotAlong knows about each site: how to name a lesson and how to link to a moment in it.
 *
 * To add a site, add one entry. Every field is optional; the generic entry fills the gaps, so a site
 * without an entry still works.
 *
 *   hosts        host names, sub-domains included
 *   lesson(doc, url)  { title, course, number } read from the page
 *   key(url)     what stays the same when the same lesson is opened again
 *   timeLink(url) a URL with {t} where the seconds go, or "" if the site has no such links
 *   isAd(doc)    true while the player shows an advert instead of the lesson
 *   captions     CSS selector of the element that shows captions as text, for players without text tracks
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

  const strip = (url, keep = []) => {
    const u = new URL(url);
    const query = new URLSearchParams([...u.searchParams].filter(([k]) => keep.includes(k)));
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

  JotAlong.platforms = [
    {
      name: "youtube",
      hosts: ["youtube.com", "youtube-nocookie.com"],
      lesson: (doc) => ({
        title: text(doc, "ytd-watch-metadata h1", "h1.ytd-watch-metadata", "h1.title"),
        course:
          text(doc, "ytd-playlist-panel-renderer:not([hidden]) h3 yt-formatted-string.title") ||
          text(doc, "ytd-watch-metadata ytd-channel-name a", "#owner #channel-name a"),
        number: Number(text(doc, "ytd-playlist-panel-renderer:not([hidden]) .index-message span")) || null,
      }),
      key: (url) => `youtube:${new URL(url).searchParams.get("v") || strip(url)}`,
      timeLink: (url) => {
        const id = new URL(url).searchParams.get("v");
        return id ? `https://www.youtube.com/watch?v=${encodeURIComponent(id)}&t={t}s` : "";
      },
      isAd: (doc) => Boolean(doc.querySelector(".html5-video-player.ad-showing")),
      captions: ".ytp-caption-segment",
    },
    {
      name: "udemy",
      hosts: ["udemy.com"],
      lesson: (doc) => ({
        ...splitNumber(
          text(doc, "li[aria-current='true'] [data-purpose='item-title']", "[class*='curriculum-item'][aria-current='true'] span"),
        ),
        course: text(doc, "[data-purpose='course-header-title']", "h1[data-purpose='course-header-title'] a"),
      }),
      key: (url) => `udemy:${new URL(url).pathname.match(/lecture\/(\d+)/)?.[1] || strip(url)}`,
      timeLink: (url) => (/\/lecture\/\d+/.test(url) ? withParam(url, "start") : ""),
      captions: "[data-purpose='captions-cue-text']",
    },
    {
      name: "coursera",
      hosts: ["coursera.org"],
      lesson: (doc) => ({
        title: text(doc, "h1.video-name", "[data-testid='video-title']", "main h1"),
        course: text(doc, "[data-testid='course-name']", "a[data-click-key*='course_home']"),
      }),
      captions: ".rc-Phrase.active, .vjs-text-track-cue",
    },
    {
      name: "kodekloud",
      hosts: ["kodekloud.com"],
      // The address names the course: /learn/courses/aws-eks/module/…/lesson/…
      lesson: (doc, url) => ({
        title: text(doc, "[class*='lesson'] h1", "main h1", "h1", "h2"),
        course: fromSlug(new URL(url).pathname.match(/\/courses\/([\w-]+)/)?.[1] || ""),
      }),
    },
    {
      name: "pluralsight",
      hosts: ["pluralsight.com"],
      lesson: (doc) => ({
        title: text(doc, "[class*='clipTitle']", "[data-testid='clip-title']", "[aria-current='true'] h3"),
        course: text(doc, "[class*='courseTitle']", "[data-testid='course-title']", "h1"),
      }),
      captions: "[class*='caption'] [class*='cue'], .vjs-text-track-cue",
    },
    {
      name: "linkedin-learning",
      hosts: ["linkedin.com"],
      lesson: (doc) => ({
        title: text(doc, ".classroom-nav__subtitle", "[data-live-test-classroom-video-title]", "h2.classroom-layout-panel-layout__title"),
        course: text(doc, ".classroom-nav__title", "h1"),
      }),
      captions: ".vjs-text-track-cue",
    },
  ];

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

  JotAlong.captionSelector = (url) => {
    const own = JotAlong.platformFor(url)?.captions;
    return own ? `${own}, ${GENERIC_CAPTIONS}` : GENERIC_CAPTIONS;
  };

  /** What stays the same when a lesson is opened again. */
  JotAlong.keyFor = (url) =>
    (
      JotAlong.platformFor(url)?.key?.(url) || strip(url, ["v", "id", "lesson", "lecture", "video", "item"])
    ).slice(0, 600);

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
      course: (found.course || rest.find((r) => r.trim().length > 2) || site).slice(0, 300),
      platform: platform?.name || "generic",
      // The extension itself understands #jotalong-t, which gives every other site working time links.
      time_link: platform?.timeLink?.(url) || (route ? "" : `${own}#jotalong-t={t}`),
    };
  };
})();
