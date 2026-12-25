"use strict";

{
  const { text, fromSlug } = JotAlong.tools;

  JotAlong.addPlatform({
    name: "linkedin-learning",
    hosts: ["linkedin.com"],
    lesson: (doc, url) => ({
      title: text(doc, ".classroom-nav__subtitle", "[data-live-test-classroom-video-title]", "h2.classroom-layout-panel-layout__title"),
      // /learning/learning-docker-17236240/welcome
      course:
        text(doc, ".classroom-nav__title", "h1") ||
        fromSlug((new URL(url).pathname.match(/\/learning\/([\w-]+)/)?.[1] || "").replace(/-\d+$/, "")),
    }),
    captions: ".vjs-text-track-cue",
  });
}
