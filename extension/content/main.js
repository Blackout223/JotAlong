/** Finds the lesson video on the page and starts, switches and ends sessions. */
"use strict";

(() => {
  const MIN_SECONDS = 45; // shorter clips are previews, adverts and background loops
  // The learning page of JotAlong plays lessons that have their notes already.
  if ([...(location.ancestorOrigins || [])].some((x) => /^http:\/\/(127\.0\.0\.1|localhost)(:\d+)?$/.test(x))) return;
  const { ask } = JotAlong;
  const top = window === window.top;
  let session = null;
  let finishedKey = null;
  let switching = null;
  let parted = null; // a session whose player was taken off the page, and may come back
  const shadows = new Set(); // the insides of web components that hold a video
  let timer = null;
  let busy = false;

  const chosen = new WeakSet(); // live videos that the person asked to have notes of
  let never = null; // whether the person wants no notes of this site, or null when that is not known yet

  /** A call shows people who never agreed to be recorded, so it is left alone until somebody asks for notes. */
  const isCall = (video) => !chosen.has(video) && (JotAlong.isLive(video) || JotAlong.isMeeting(location.href));

  const isLesson = (video) => {
    if (!video || video.muted && video.loop) return false;
    const box = video.getBoundingClientRect();
    return (video.duration || 0) >= MIN_SECONDS && box.width >= 200 && box.height >= 110;
  };

  /** An advert plays in the lesson's own player, so its length and captions must not be taken for the lesson's. */
  const isAd = () => Boolean(JotAlong.platformFor(location.href)?.isAd?.(document));

  const videos = () => [document, ...shadows].flatMap((root) => [...root.querySelectorAll("video")]);

  const largest = (wanted) =>
    videos()
      .filter((v) => !v.paused && isLesson(v) && wanted(v))
      .sort((a, b) => b.clientWidth * b.clientHeight - a.clientWidth * a.clientHeight)[0];

  const playingVideo = () => (isAd() ? undefined : largest((v) => !isCall(v)));

  /** The page around an embedded player knows the lesson's name. The player itself usually does not. */
  const describe = async () => {
    if (window === window.top) return JotAlong.describe(document, location.href);
    const answer = await ask({ type: "describe-top" });
    return answer.key ? answer : JotAlong.describe(document, location.href);
  };

  const begin = async (video) => {
    never ??= (await ask({ type: "site" })).never ?? null;
    if (never) return;
    const info = await describe();
    if (JotAlong.isMeeting(info.url) && !chosen.has(video)) return; // a player inside the page of a meeting
    if (session || never || !video.isConnected) return;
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

  /** The player was replaced. If the same lesson plays on, it is one lesson, and no note is written yet. */
  const reunite = async () => {
    const { session: old, since } = parted;
    const waited = Date.now() - since;
    if (waited < 2000) return; // the address may change a moment after the player
    const video = playingVideo();
    const same = (await describe()).key === old.info.key;
    if (!video && same && waited < 10000) return;
    parted = null;
    if (!video || !same) return old.finish();
    await begin(video);
    old.handOver(false);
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
    if (parted) return reunite();
    if (!session) {
      const video = playingVideo();
      if (video) await begin(video);
      return;
    }
    if (!session.video.isConnected) {
      session.stop();
      parted = { session, since: Date.now() };
      session = null;
      return;
    }
    if (isCall(session.video)) return end(); // the player went from a lesson to something live
    // Look before anything of the next lesson is filed under this one.
    if (top && JotAlong.keyFor(location.href) !== session.info.key) return moveOn();
    session.noteSource();
    const { held } = session;
    // A player in a frame of its own does not see the address change. So when it loads something new, ask for the
    // name first, or the captions of the next lesson would be filed under this one.
    if (!held) await session.tick();
    if (session && (held || session.ticks % 5 === 0)) {
      const info = await describe();
      if (!session) return;
      if (info.key !== session.info.key) return moveOn();
      if (["title", "course", "teacher"].some((k) => info[k] !== session.info[k])) await session.rename(info);
      if (!session || !held) return;
      if (session.video.readyState < 1) return; // nothing is known about the new video yet
      if (session.replaced && Date.now() - session.loaded.since < 5000) return; // the address may still change
      // Another video on the same page, such as the next one of a list, is a lesson of its own.
      if (session.replaced && info.several_videos && !isAd()) return end();
      session.release();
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

  const ended = async (event) => {
    if (session && event.target === session.video && !isAd()) {
      finishedKey = session.info.key;
      await end();
      if (finishedKey) {
        clearInterval(timer);
        timer = null;
      }
    }
  };

  // Media events do not bubble, but they can be caught on the way down. Pages without a playing video
  // therefore cost next to nothing.
  const listen = (root) => {
    root.addEventListener("playing", wake, true);
    root.addEventListener("ended", ended, true);
  };
  listen(document);
  if (playingVideo()) wake();

  /** Some players are web components, and nothing that happens inside those can be seen from the page. */
  const lookInside = (root) => {
    for (const element of root.querySelectorAll("*")) {
      if (!element.localName.includes("-")) continue;
      const inside = element.shadowRoot || chrome.dom?.openOrClosedShadowRoot?.(element);
      if (!inside) continue;
      if (!shadows.has(inside) && inside.querySelector("video")) {
        shadows.add(inside);
        listen(inside);
      }
      lookInside(inside);
    }
  };
  setInterval(() => {
    if (session || document.hidden || innerWidth < 200 || innerHeight < 110) return;
    for (const root of shadows) if (!root.host.isConnected) shadows.delete(root);
    if (!document.querySelector("video")) lookInside(document);
    if (!timer && shadows.size && playingVideo()) wake();
  }, 3000);

  addEventListener("pagehide", () => (session || parted?.session)?.leave());

  // A jump to a moment, from a link in the notes: #jotalong-t=90
  const target = location.hash.match(/^#(?:jotalong|lessoncairn|autonotes)-t=(\d+)$/)?.[1];
  if (target && window === window.top) {
    history.replaceState(history.state, "", location.pathname + location.search);
    ask({ type: "seek-request", t: Number(target) });
  }
  let seekTo = null;
  const seekWhenReady = () => {
    const video = videos().find(isLesson);
    if (seekTo === null || !video) return;
    video.currentTime = seekTo;
    seekTo = null;
  };
  document.addEventListener("loadedmetadata", () => setTimeout(seekWhenReady, 300), true);
  document.addEventListener("playing", seekWhenReady, true);

  chrome.storage.onChanged.addListener(async (changed) => {
    if (!changed.never) return;
    never = (await ask({ type: "site" })).never ?? null;
    if (never) await end();
  });

  chrome.runtime.onMessage.addListener((message, _sender, reply) => {
    if (message.type === "describe" && window === window.top) {
      reply(JotAlong.describe(document, location.href));
    } else if (message.type === "seek") {
      seekTo = message.t;
      seekWhenReady();
    } else if (message.type === "session" && session) {
      reply(session.summary());
    } else if (message.type === "session" && !never && largest(isCall)) {
      reply({ call: true });
    } else if (message.type === "start" && !session && largest(isCall)) {
      chosen.add(largest(isCall));
      wake();
      run().then(() => reply({ ok: true }));
      return true;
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
