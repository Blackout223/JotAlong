"use strict";

{
  const { fromSlug } = JotAlong.tools;
  const slug = (url) => new URL(url).pathname.match(/^\/(?:room|r\/room)\/([\w-]+)/)?.[1] || "";

  /** The tab says "TryHackMe | Name" or "Name - TryHackMe". The page itself can still show the room before. */
  const room = (doc, url) => {
    if (!slug(url)) return "";
    const parts = doc.title.split(/\s+[|–—-]\s+/).map((x) => x.trim());
    return parts.find((x) => x && !/tryhackme|^(?:room|learn|dashboard)$/i.test(x)) || fromSlug(slug(url).toLowerCase());
  };

  JotAlong.addPlatform({
    name: "tryhackme",
    hosts: ["tryhackme.com"],
    lesson: (doc, url) => (slug(url) ? { title: room(doc, url), course: "TryHackMe" } : {}),
    room,
  });
}
