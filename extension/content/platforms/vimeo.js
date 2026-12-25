"use strict";

{
  JotAlong.addPlatform({
    name: "vimeo",
    hosts: ["vimeo.com"],
    lesson: (doc) => ({ title: doc.title.replace(/\s+on Vimeo$/, "").trim() }),
    timeLink: (url) => {
      const u = new URL(url);
      return /\/\d{6,}/.test(u.pathname) ? `${u.origin}${u.pathname}${u.search}#t={t}s` : "";
    },
    captions: ".vp-captions span",
  });
}
