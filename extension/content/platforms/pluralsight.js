"use strict";

{
  const { text } = JotAlong.tools;

  JotAlong.addPlatform({
    name: "pluralsight",
    hosts: ["pluralsight.com"],
    lesson: (doc) => ({
      title: text(doc, "[class*='clipTitle']", "[data-testid='clip-title']", "[aria-current='true'] h3"),
      course: text(doc, "[class*='courseTitle']", "[data-testid='course-title']", "h1"),
    }),
    captions: "[class*='caption'] [class*='cue'], .vjs-text-track-cue",
  });
}
