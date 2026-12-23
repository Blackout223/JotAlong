/**
 * What LessonCairn knows about each site: how to name a lesson and how to link to a moment in it.
 *
 * To add a site, add one entry. Every field is optional; the generic entry fills the gaps, so a site
 * without an entry still works.
 *
 *   hosts        host names, sub-domains included
 *   lesson(doc)  { title, course, number } read from the page
 *   key(url)     what stays the same when the same lesson is opened again
 *   timeLink(url) a URL with {t} where the seconds go, or "" if the site has no such links
 *   isAd(doc)    true while the player shows an advert instead of the lesson
 *   captions     CSS selector of the element that shows captions as text, for players without text tracks
 */
"use strict";
var LessonCairn = globalThis.LessonCairn || {};
globalThis.LessonCairn = LessonCairn;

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

  const strip = (url, keep = []) => {
    const u = new URL(url);
    const query = new URLSearchParams([...u.searchParams].filter(([k]) => keep.includes(k)));
    return `${u.host.replace(/^www\./, "")}${u.pathname.replace(/\/$/, "")}${query.size ? `?${query}` : ""}`;
  };

  const withParam = (url, name, suffix = "") => {
    const u = new URL(url);
    u.searchParams.delete(name);
    u.hash = "";
    const joined = u.search ? `${u}&` : `${u}?`;
    return `${joined}${name}={t}${suffix}`;
  };

  LessonCairn.platforms = [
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
      lesson: (doc) => ({ title: text(doc, "[class*='lesson'] h1", "main h1", "h1", "h2") }),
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

  LessonCairn.platformFor = (url) => {
    const host = new URL(url).hostname;
    return LessonCairn.platforms.find((p) => p.hosts.some((h) => host === h || host.endsWith(`.${h}`)));
  };

  LessonCairn.captionSelector = (url) => {
    const own = LessonCairn.platformFor(url)?.captions;
    return own ? `${own}, ${GENERIC_CAPTIONS}` : GENERIC_CAPTIONS;
  };

  /** Name the lesson shown on this page. Runs in the top frame, even when the player is in an iframe. */
  LessonCairn.describe = (doc, url) => {
    const platform = LessonCairn.platformFor(url);
    const site = new URL(url).hostname.replace(/^www\./, "");
    let found = {};
    try {
      found = platform?.lesson?.(doc) || {};
    } catch {
      // A redesigned page must never stop note-taking.
    }
    const meta = doc.querySelector("meta[property='og:title']")?.content?.trim();
    // Single-page sites often leave og:title stale, so the tab title comes first.
    const tab = doc.title.replace(/^\(\d+\)\s*/, "").trim();
    const [first, ...rest] = tab.split(/\s+[|–—]\s+|\s+-\s+(?=[^-]+$)/);
    const title = found.title ? { title: found.title, number: found.number } : splitNumber(first || meta || site);
    const own = url.split("#")[0];
    return {
      key: (platform?.key?.(url) || strip(url, ["v", "id", "lesson", "lecture", "video", "item"])).slice(0, 600),
      url: own,
      title: title.title.slice(0, 400),
      number: found.number ?? title.number ?? null,
      course: (found.course || rest.find((r) => r.trim().length > 2) || site).slice(0, 300),
      platform: platform?.name || "generic",
      // The extension itself understands #lessoncairn-t, which gives every other site working time links.
      time_link: platform?.timeLink?.(url) || `${own}#lessoncairn-t={t}`,
    };
  };
})();
