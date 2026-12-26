"use strict";

{
  const { text } = JotAlong.tools;

  JotAlong.addPlatform({
    name: "youtube",
    hosts: ["youtube.com", "youtube-nocookie.com"],
    id: (url) => {
      const { searchParams, pathname } = new URL(url);
      return searchParams.get("v") || pathname.match(/^\/(?:embed|shorts|live|v)\/([\w-]{6,})/)?.[1] || "";
    },
    lesson: (doc) => ({
      title: text(doc, "ytd-watch-metadata h1", "h1.ytd-watch-metadata", "h1.title", ".ytp-title-link"),
      // The playlist, or the channel when the video is opened by itself. Checked on the real site in December 2026.
      course: text(
        doc,
        "ytd-playlist-panel-renderer:not([hidden]) #header-description h3",
        "ytd-watch-metadata ytd-channel-name a",
        "#owner #channel-name a",
      ),
      teacher: text(doc, "ytd-watch-metadata ytd-channel-name a", "#owner #channel-name a"),
      number: Number(text(doc, "ytd-playlist-panel-renderer:not([hidden]) .index-message span")) || null,
    }),
    timeLink: (url) => {
      const id = JotAlong.platformFor(url).id(url);
      return id ? `https://www.youtube.com/watch?v=${encodeURIComponent(id)}&t={t}s` : "";
    },
    isAd: (doc) => Boolean(doc.querySelector(".html5-video-player.ad-showing")),
    captions: ".ytp-caption-segment",
  });
}
