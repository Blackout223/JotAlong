"use strict";

{
  const { text, fromSlug } = JotAlong.tools;

  JotAlong.addPlatform({
    name: "kodekloud",
    hosts: ["kodekloud.com"],
    // The address names the course: /learn/courses/aws-eks/module/…/lesson/…
    lesson: (doc, url) => ({
      title: text(doc, "[class*='lesson'] h1", "main h1", "h1", "h2"),
      course: fromSlug(new URL(url).pathname.match(/\/courses\/([\w-]+)/)?.[1] || ""),
    }),
  });
}
