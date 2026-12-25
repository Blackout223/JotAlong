"use strict";

{
  const { text, fromSlug } = JotAlong.tools;

  JotAlong.addPlatform({
    name: "coursera",
    hosts: ["coursera.org"],
    // /learn/machine-learning/lecture/a1B2c/welcome
    lesson: (doc, url) => ({
      title: text(doc, "h1.video-name", "[data-testid='video-title']", "main h1"),
      course:
        text(doc, "[data-testid='course-name']", "a[data-click-key*='course_home']") ||
        fromSlug(new URL(url).pathname.match(/\/learn\/([\w-]+)/)?.[1] || ""),
    }),
    captions: ".rc-Phrase.active, .vjs-text-track-cue",
  });
}
