"use strict";

{
  const { text, splitNumber, withParam } = JotAlong.tools;

  JotAlong.addPlatform({
    name: "udemy",
    hosts: ["udemy.com"],
    id: (url) => new URL(url).pathname.match(/lecture\/(\d+)/)?.[1] || "",
    lesson: (doc, url) => {
      const lecture = new URL(url).pathname.match(/lecture\/(\d+)/)?.[1];
      const found = splitNumber(
        text(doc, "li[aria-current='true'] [data-purpose='item-title']", "[class*='curriculum-item'][aria-current='true'] span"),
      );
      // With the course content closed, the page only names the course. That name must not become the lesson's.
      const tab = doc.title.match(/^(?:\(\d+\)\s*)?Course:\s*(.+?)(?:\s*\|\s*Udemy.*)?$/)?.[1];
      return {
        ...(found.title || !lecture ? found : { title: `Lecture ${lecture}` }),
        course: text(doc, "[data-purpose='course-header-title']", "h1[data-purpose='course-header-title'] a") || tab,
      };
    },
    timeLink: (url) => (/\/lecture\/\d+/.test(url) ? withParam(url, "start") : ""),
    captions: "[data-purpose='captions-cue-text']",
  });
}
