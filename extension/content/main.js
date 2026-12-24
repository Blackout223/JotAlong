/** Finds the lesson video on the page and starts, switches and ends sessions. */
"use strict";

(() => {
  const MIN_SECONDS = 45; // shorter clips are previews, adverts and background loops
  const { ask } = JotAlong;
  const top = window === window.top;
  let session = null;
  let finishedKey = null;
  let switching = null;
  let timer = null;
  let busy = false;

  const isLesson = (video) => {
    if (!video || video.muted && video.loop) return false;
    const box = video.getBoundingClientRect();
    return (video.duration || 0) >= MIN_SECONDS && box.width >= 200 && box.height >= 110;
  };

  /** An advert plays in the lesson's own player, so its length and captions must not be taken for the lesson's. */
  const isAd = () => Boolean(JotAlong.platformFor(location.href)?.isAd?.(document));

  const playingVideo = () =>
    !isAd() &&
    [...document.querySelectorAll("video")]
      .filter((v) => !v.paused && isLesson(v))
      .sort((a, b) => b.clientWidth * b.clientHeight - a.clientWidth * a.clientHeight)[0];

  /** The page around an embedded player knows the lesson's name. The player itself usually does not. */
  const describe = async () => {
    if (window === window.top) return JotAlong.describe(document, location.href);
    const answer = await ask({ type: "describe-top" });
    return answer.key ? answer : JotAlong.describe(document, location.href);
  };

  const begin = async (video) => {
    const info = await describe();
    if (session || !video.isConnected) return;
    finishedKey = null;
    session = new JotAlong.Session(video, info, JotAlong.platformFor(location.href));
  };

  /** The page moved to another lesson. It may keep the player, so wait until that has loaded something new. */
  const moveOn = async () => {
    const { video, loaded } = session;
    // Some sites load the next video a moment before they change the address.
    const already = Date.now() - loaded.since < 5000;
    switching = { video, src: already ? null : loaded.src, duration: loaded.duration, since: Date.now() };
    await end();
  };

  const end = async () => {
    const ending = session;
    session = null;
    if (ending) await ending.finish();
  };

  const step = async () => {
    if (switching) {
      // On single-page sites the address changes before the player has loaded the new lesson. Starting
      // too early would file the old lesson's captions under the new name.
      const { video, src, duration, since } = switching;
      const changed = video.currentSrc !== src || video.duration !== duration || !video.isConnected;
      if (!changed && Date.now() - since < 15000) return;
      switching = null;
    }
    if (!session) {
      const video = playingVideo();
      if (video) await begin(video);
      return;
    }
    if (!session.video.isConnected) return end();
    // Look before anything of the next lesson is filed under this one.
    if (top && JotAlong.keyFor(location.href) !== session.info.key) return moveOn();
    const changed = session.noteSource();
    // A player in a frame of its own does not see the address change. So when it loads something new, ask for the
    // name first, or the captions of the next lesson would be filed under this one.
    if (!changed) await session.tick();
    if (session && (changed || session.ticks % 5 === 0)) {
      const info = await describe();
      if (!session) return;
      if (info.key !== session.info.key) {
        await moveOn();
      } else if (info.title !== session.info.title || info.course !== session.info.course) {
        await session.rename(info);
      }
    }
  };

  const run = async () => {
    if (busy) return;
    busy = true;
    try {
      await step();
    } finally {
      busy = false;
    }
  };

  const wake = () => {
    finishedKey = null; // something plays again, so keep looking
    timer ||= setInterval(run, 1000);
  };

  // Media events do not bubble, but they can be caught on the way down. Pages without a playing video
  // therefore cost nothing at all.
  document.addEventListener("playing", wake, true);
  if (playingVideo()) wake();
  document.addEventListener(
    "ended",
    async (event) => {
      if (session && event.target === session.video && !isAd()) {
        finishedKey = session.info.key;
        await end();
        if (finishedKey) {
          clearInterval(timer);
          timer = null;
        }
      }
    },
    true,
  );

  // A jump to a moment, from a link in the notes: #jotalong-t=90
  const target = location.hash.match(/^#(?:jotalong|lessoncairn|autonotes)-t=(\d+)$/)?.[1];
  if (target && window === window.top) {
    history.replaceState(history.state, "", location.pathname + location.search);
    ask({ type: "seek-request", t: Number(target) });
  }
  let seekTo = null;
  const seekWhenReady = () => {
    const video = [...document.querySelectorAll("video")].find(isLesson);
    if (seekTo === null || !video) return;
    video.currentTime = seekTo;
    seekTo = null;
  };
  document.addEventListener("loadedmetadata", () => setTimeout(seekWhenReady, 300), true);
  document.addEventListener("playing", seekWhenReady, true);

  chrome.runtime.onMessage.addListener((message, _sender, reply) => {
    if (message.type === "describe" && window === window.top) {
      reply(JotAlong.describe(document, location.href));
    } else if (message.type === "seek") {
      seekTo = message.t;
      seekWhenReady();
    } else if (message.type === "session" && session) {
      reply(session.summary());
    } else if (message.type === "act" && session) {
      const action = {
        mark: () => session.mark("important"),
        note: () => session.mark("note", message.text),
        screenshot: () => session.screenshot(),
        finish: () => end().then(() => ({ ok: true })),
      }[message.action];
      if (!action) return;
      action().then(reply);
      return true;
    }
  });
})();
