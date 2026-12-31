/**
 * Takes notes of a page that is read. Nothing here starts by itself on a page where nobody asked for it: the person
 * presses "Take notes" in the small window. Only a site with rooms, such as TryHackMe, is remembered after that, and
 * there only its rooms are read. Each task is a lesson of its own, with the room as its course.
 */
"use strict";

(() => {
  if (window !== window.top) return;
  const EVERY = 2000; // milliseconds between two looks
  const LOOKS = 2; // so many in a row before a task counts as read, or everything scrolled past would be
  const MOST = 3000; // blocks that the app takes
  const LEAST = 15; // words. Less is a page that has not loaded, or a task that is closed
  const { ask, page } = JotAlong;

  let on = false;
  let timer = null;
  let busy = false;
  let since = { key: "", looks: 0 };
  let current = null; // the lesson being read
  let lessons = new Map(); // everything read since the page was opened, by key
  let status = "recording";
  let retry = 0;

  const room = () => {
    try {
      return JotAlong.platformFor(location.href)?.room?.(document, location.href) || "";
    } catch {
      return ""; // a redesigned page must never stop note-taking
    }
  };

  /** What can be read here: every task that the page has, or the page as one lesson. */
  const parts = () => {
    const found = JotAlong.describe(document, location.href);
    const base = { url: found.url, platform: found.platform, reading: true, teacher: found.teacher };
    const tasks = page.tasks();
    if (tasks.length) {
      const course = room() || flat(document.querySelector("h1")?.textContent) || found.title;
      return tasks.map(({ number, title, header, body }) => ({
        info: { ...base, key: `${found.key}#task=${number}`.slice(-600), title, number, course: course.slice(0, 300) },
        header,
        body,
      }));
    }
    if (room()) return []; // its tasks have not loaded yet
    const h1 = flat([...document.querySelectorAll("h1")].find((x) => x.checkVisibility())?.textContent);
    const info = { ...base, key: `${found.key}#read`.slice(-600), title: (h1 || found.title).slice(0, 400), number: found.number, course: found.course };
    return [{ info, header: null, body: [page.article()] }];
  };
  const flat = (text) => (text || "").replace(/\s+/g, " ").trim();

  /** How much of the window a part fills. */
  const share = (part) => {
    let pixels = 0;
    for (const element of part.body) {
      const box = element.getBoundingClientRect();
      pixels += Math.max(0, Math.min(innerHeight, box.bottom) - Math.max(0, box.top));
    }
    return pixels;
  };

  const tell = (lesson, type, more) => ask({ type, lesson: lesson.id, info: lesson.info, ...more });

  /** Hand over what the task says now, unless the app has that already. */
  const send = async (lesson, blocks) => {
    const body = { blocks: blocks.slice(0, MOST).map(({ element: _, ...block }) => block) };
    const text = JSON.stringify(body);
    if (text === lesson.sent || Date.now() < retry) return;
    if (!lesson.id) {
      const answer = await ask({ type: "open", lesson: lesson.info });
      if (answer.id) {
        lesson.id = answer.id;
        lesson.pictures = answer.capture_frames;
      } else if (answer.error !== "offline") return refused(answer);
    }
    const answer = await tell(lesson, "page", { body });
    if (answer.error && !answer.kept) {
      if (answer.error === "gone") lesson.id = null; // deleted in the dashboard, so start again
      return refused(answer);
    }
    status = answer.kept ? "offline" : "recording";
    lesson.sent = text;
    lesson.finished = false;
    lesson.words = blocks.reduce((n, b) => n + b.text.split(/\s+/).length, 0);
  };
  const refused = (answer) => {
    status = answer.error === "invalid" ? "refused" : answer.error;
    retry = Date.now() + 6000;
  };

  /** A picture is taken once, when it can be seen whole. The browser only gives a picture of what is on the screen. */
  const look = async (lesson, pictures) => {
    if (!lesson.sent || lesson.pictures === false || document.hidden) return;
    const next = pictures.find(({ element }) => {
      const box = element.getBoundingClientRect();
      if (lesson.seen.has(element.currentSrc) || !element.complete || box.top < 0 || box.left < 0) return false;
      if (box.bottom > innerHeight || box.right > innerWidth) return false;
      const middle = document.elementFromPoint(box.x + box.width / 2, box.y + box.height / 2);
      return middle === element || element.contains(middle) || middle?.contains(element); // nothing lies on top of it
    });
    if (!next) return;
    const { x, y, width: w, height: h } = next.element.getBoundingClientRect();
    const answer = await tell(lesson, "tab-frame", { t: next.t, rect: { x, y, w, h, view: innerWidth }, reason: "scene" });
    if (answer.error && !answer.kept) return;
    lesson.seen.add(next.element.currentSrc);
    if (answer.result === "saved") lesson.frames++;
  };

  const finish = async (lesson) => {
    if (!lesson?.sent || lesson.finished) return;
    lesson.finished = true;
    await tell(lesson, "finish");
  };

  const step = async () => {
    if (document.hidden) return;
    const all = parts();
    const part = all.map((x) => [share(x), x]).sort((a, b) => b[0] - a[0]).find(([pixels]) => pixels > 40)?.[1];
    const { blocks, pictures } = part ? page.read(part.body, part.header) : { blocks: [], pictures: [] };
    if (blocks.reduce((n, b) => n + b.text.split(/\s+/).length, 0) < LEAST) {
      since = { key: "", looks: 0 };
      return;
    }
    const { key } = part.info;
    since = since.key === key ? { key, looks: since.looks + 1 } : { key, looks: 1 };
    if (since.looks < LOOKS) return;
    const lesson = lessons.get(key) || { info: part.info, id: null, sent: "", seen: new Set(), frames: 0, words: 0 };
    lessons.set(key, lesson);
    if (current !== lesson) {
      const before = current;
      current = lesson;
      await finish(before);
    }
    lesson.blocks = blocks;
    await send(lesson, blocks);
    await look(lesson, pictures);
  };

  const run = async () => {
    if (busy || !on) return;
    busy = true;
    try {
      if (startedAt !== JotAlong.keyFor(location.href)) await moved();
      if (on) await step();
    } finally {
      busy = false;
    }
  };

  let startedAt = "";
  const start = () => {
    if (on) return;
    on = true;
    status = "recording";
    startedAt = JotAlong.keyFor(location.href);
    timer = setInterval(run, EVERY);
    run();
  };
  const stop = async () => {
    on = false;
    clearInterval(timer);
    const last = current;
    current = null;
    lessons = new Map();
    since = { key: "", looks: 0 };
    await finish(last);
  };

  /** The site showed another page without loading it. Only a room begins by itself there. */
  const moved = async () => {
    await stop();
    await begin();
  };
  const begin = async () => {
    if (!room()) return;
    const { never, read } = await ask({ type: "site" });
    if (read && !never) start();
  };

  if (JotAlong.platformFor(location.href)?.room) {
    let last = location.href;
    begin();
    setInterval(() => {
      if (on || last === location.href) return;
      last = location.href;
      begin();
    }, EVERY);
  }

  addEventListener("pagehide", () => finish(current));
  chrome.storage.onChanged.addListener(async (changed) => {
    if (changed.never && on && (await ask({ type: "site" })).never) await stop();
  });

  /** Where the person is on the page: the block in the middle of the window. */
  const here = () => {
    const passed = (current.blocks || []).filter((b) => b.element?.getBoundingClientRect().top < innerHeight / 2);
    return passed.at(-1)?.t || 0;
  };
  const mark = async (kind, text = "") => {
    const answer = await tell(current, "mark", { t: here(), kind, text });
    if (!answer.error) current.finished = false;
    return answer;
  };

  chrome.runtime.onMessage.addListener((message, _sender, reply) => {
    if (message.type === "readable") {
      const name = room();
      reply({ on, room: name, title: name || flat(document.title), call: JotAlong.isMeeting(location.href) });
    } else if (message.type === "read") {
      (message.on ? Promise.resolve(start()) : stop()).then(() => reply({ ok: true }));
      return true;
    } else if (message.type === "session" && on) {
      const { info = {}, id = null, words = 0, frames = 0 } = current || {};
      reply({ reading: true, title: info.title || "", course: info.course || "", lesson: id, words, frames, status });
    } else if (message.type === "act" && on && current) {
      const action = {
        mark: () => mark("important"),
        note: () => mark("note", message.text),
        finish: () => finish(current).then(() => ({ ok: true })),
      }[message.action];
      if (!action) return;
      action().then(reply);
      return true;
    }
  });
})();
