/** The learning page: video, notes, transcript, screenshots and code side by side, all at the same moment. */
import { render } from "../markdown.js";
import { api, app, block, button, clock, frameNode, h, view } from "../ui.js";

const YOUTUBE = "https://www.youtube-nocookie.com";
const KEYS = "Space or K plays and pauses, J and L jump 10 seconds, the left and right arrows 5 seconds.";

/** Players that work the same for the page: at() is the time now, and `tick` hears each new time. */
function filePlayer(src, tick) {
  const video = h("video", { src, controls: true, preload: "metadata" });
  video.addEventListener("timeupdate", () => tick(video.currentTime));
  return {
    node: video,
    at: () => video.currentTime,
    seek: (t) => ((video.currentTime = t), tick(t)),
    toggle: () => (video.paused ? video.play().catch(() => {}) : video.pause()),
    stop: () => video.pause(),
  };
}

/** YouTube's own player. It is spoken to with messages, so none of its scripts run in JotAlong. */
function youtubePlayer(id, start, tick) {
  const query = new URLSearchParams({ enablejsapi: 1, origin: location.origin, start: Math.floor(start), autoplay: 1, rel: 0 });
  const frame = h("iframe", {
    src: `${YOUTUBE}/embed/${id}?${query}`, title: "Video", allow: "autoplay; encrypted-media; fullscreen; picture-in-picture",
    referrerPolicy: "strict-origin-when-cross-origin", // without an address to refer to, YouTube refuses to play
  });
  let now = start, playing = true, heard = false;
  const send = (message) => frame.contentWindow?.postMessage(JSON.stringify({ id: 1, channel: "widget", ...message }), YOUTUBE);
  const command = (func, ...args) => send({ event: "command", func, args });
  const hear = (event) => {
    if (event.origin !== YOUTUBE || event.source !== frame.contentWindow) return;
    heard = true;
    let info;
    try {
      ({ info } = JSON.parse(event.data));
    } catch {
      return;
    }
    if (typeof info?.playerState === "number") playing = info.playerState === 1 || info.playerState === 3;
    if (typeof info?.currentTime === "number") tick((now = info.currentTime));
  };
  window.addEventListener("message", hear);
  const greet = setInterval(() => (heard || !frame.isConnected ? clearInterval(greet) : send({ event: "listening" })), 500);
  return {
    node: frame,
    at: () => now,
    seek: (t) => (command("seekTo", t, true), tick((now = t))),
    toggle: () => command(playing ? "pauseVideo" : "playVideo"),
    stop: () => (window.removeEventListener("message", hear), clearInterval(greet)),
  };
}

export async function learnPage(id, start) {
  const mine = ++app.opened;
  const data = await api("GET", `lessons/${id}/study`);
  if (mine !== app.opened) return;
  const { lesson, video } = data;
  let player, moment = start || 0;

  const stage = h("div", { className: "stage" });
  const follow = h("input", { type: "checkbox", id: "follow", checked: true });
  const timed = []; // everything with a time: { t, node, box }
  const lit = new Map(); // what is marked now, for each box

  /** Mark what belongs to this moment, and keep it in view. */
  const tick = (t) => {
    moment = t;
    for (const box of new Set(timed.map((x) => x.box))) {
      const now = timed.filter((x) => x.box === box && x.t <= t + 0.3).at(-1)?.node;
      if (now === lit.get(box)) continue;
      lit.get(box)?.classList.remove("on");
      now?.classList.add("on");
      lit.set(box, now);
      if (now && follow.checked && !box.contains(document.activeElement)) {
        box.scrollTo({ top: now.offsetTop - box.offsetTop - box.clientHeight / 3, left: now.offsetLeft - box.offsetLeft - 20 });
      }
    }
  };
  const use = (next) => {
    player?.stop();
    player = next;
    stage.replaceChildren(player.node);
  };
  const watch = (t) => {
    if (player) return player.seek(t);
    if (video.kind === "youtube") use(youtubePlayer(video.id, t, tick));
    tick(t);
  };
  const jump = (t) => {
    const node = h("button", { type: "button", className: "time", onclick: () => watch(t) }, clock(t));
    node.setAttribute("aria-label", `Go to ${clock(t)}`);
    return node;
  };

  const pick = h("input", { type: "file", accept: "video/*,audio/*", hidden: true, onchange: () => {
    if (!pick.files[0]) return;
    use(filePlayer(URL.createObjectURL(pick.files[0]), tick));
    player.node.addEventListener("loadedmetadata", () => player.seek(moment), { once: true });
  } });
  pick.setAttribute("aria-label", "Video file");
  const elsewhere = /^https?:/.test(lesson.url) && h("a", {
    href: lesson.url, target: "_blank", rel: "noreferrer",
    onclick: (event) => (event.currentTarget.href = lesson.time_link ? lesson.time_link.replace("{t}", Math.floor(moment)) : lesson.url),
  }, "Open the lesson at this moment");
  if (video.kind === "file") {
    use(filePlayer(video.url, tick));
    player.node.addEventListener("loadedmetadata", () => start && player.seek(start), { once: true });
  } else {
    stage.append(h("div", { className: "poster" },
      video.kind === "youtube"
        ? h("div", {}, button("Play the video here", () => watch(moment), "primary"),
            h("p", { className: "meta" }, "This loads it from YouTube, which then knows that you watch it. Nothing of your notes is sent."))
        : h("div", {}, h("p", {}, "This site does not let its videos play in other pages."),
            button("Play a video file from this computer", () => pick.click(), "primary"),
            h("p", { className: "meta" }, "The file stays where it is. Without one, open the lesson beside this page."))));
  }

  const panel = (title, className, empty, items) => {
    const box = h("div", { className: "scroll", tabIndex: 0 }, ...(items.length ? items.map((x) => x.node) : [h("p", { className: "meta" }, empty)]));
    box.setAttribute("role", "region");
    box.setAttribute("aria-label", title);
    timed.push(...items.filter((x) => x.t !== null).map((x) => ({ ...x, box })).sort((a, b) => a.t - b.t));
    return h("section", { className: `panel ${className}` }, h("h2", {}, title), box);
  };
  const topics = data.topics.length > 1 && h("select", { onchange: () => topics.value && watch(Number(topics.value)) },
    h("option", { value: "" }, "Go to a topic"), ...data.topics.map((t) => h("option", { value: t.t }, `${clock(t.t)} ${t.title}`)));
  if (topics) topics.setAttribute("aria-label", "Go to a topic");

  const written = h("div", { className: "scroll note", tabIndex: 0, role: "region", "aria-label": "Notes" }, data.markdown
    ? render(data.markdown.replace(/^# .*\n/, ""), frameNode) : h("p", { className: "meta" }, "This lesson has no note yet."));
  // A time in the note moves the video on this page.
  written.addEventListener("click", (event) => {
    const time = event.target.closest("a")?.textContent.match(/^(?:(\d+):)?(\d+):(\d\d)$/);
    if (!time || (!player && video.kind === "none")) return;
    event.preventDefault();
    watch(Number(time[1] || 0) * 3600 + Number(time[2]) * 60 + Number(time[3]));
  });

  document.body.classList.add("wide");
  view.replaceChildren(h("div", { className: "learn" },
    h("header", {},
      h("div", {}, h("h1", {}, lesson.title), h("p", { className: "meta" }, [lesson.course, lesson.teacher].filter(Boolean).join(", "))),
      h("div", { className: "bar" }, h("a", { href: `#/lesson/${id}` }, "Back to the lesson"), elsewhere, topics,
        h("span", { className: "check" }, follow, h("label", { for: "follow" }, "Follow the video")))),
    h("div", { className: "left" }, stage, pick,
      panel("Transcript", "said", "No speech was captured for this lesson.",
        data.transcript.map((l) => ({ t: l.t, node: h("p", { className: "line" }, jump(l.t), " ", l.text) })))),
    h("div", { className: "right" },
      h("section", { className: "panel written" }, h("h2", {}, "Notes"),
        written),
      panel("Screenshots", "seen", "No screenshots.",
        data.frames.map((f) => ({ t: f.t, node: h("figure", {}, frameNode(f.id, f.text.slice(0, 200) || "Screenshot"), h("figcaption", {}, jump(f.t))) }))),
      panel("Code", "code-panel", "No commands or files were shown.",
        data.code.map((c) => ({ t: c.t, node: h("div", {}, h("p", {}, c.t === null ? "" : jump(c.t), " ", c.name || c.lang),
          c.careful && h("p", { className: "problem" }, c.careful), block(c.code)) })))),
    h("p", { className: "meta keys" }, `Keyboard: ${KEYS}`)));
  tick(moment);

  const keys = (event) => {
    if (mine !== app.opened) return document.removeEventListener("keydown", keys);
    if (!player || event.ctrlKey || event.metaKey || event.altKey || event.target.closest("input, select, textarea, video")) return;
    if (event.key === " " && event.target.closest("button, a")) return;
    const act = {
      " ": () => player.toggle(), k: () => player.toggle(),
      j: () => player.seek(Math.max(0, player.at() - 10)), l: () => player.seek(player.at() + 10),
      ArrowLeft: () => player.seek(Math.max(0, player.at() - 5)), ArrowRight: () => player.seek(player.at() + 5),
    }[event.key];
    if (!act) return;
    event.preventDefault();
    act();
  };
  document.addEventListener("keydown", keys);
  app.leave = () => {
    player?.stop();
    document.removeEventListener("keydown", keys);
    document.body.classList.remove("wide");
  };
}
