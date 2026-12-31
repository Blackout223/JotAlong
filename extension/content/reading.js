/**
 * Takes notes of a page that is read. Nothing here starts by itself on a page where nobody asked for it: the person
 * presses "Take notes" in the small window. Only a site with rooms, such as TryHackMe, is remembered after that, and
 * there only its rooms are read. A room is one lesson, and each task that was read is a part of it.
 */
"use strict";

(() => {
  if (window !== window.top) return;
  const EVERY = 2000; // milliseconds between two looks
  const LOOKS = 2; // so many in a row before a task counts as read, or everything scrolled past would be
  const APART = 5000; // seconds between the beginnings of two tasks, so that each keeps its place whatever is read first
  const STILL = 45000; // milliseconds after which the app hears that the page is still open
  const LEFT = 30 * 60000; // milliseconds without any sign of the person, after which the note is written
  const MOST = 3000; // blocks that the app takes
  const LEAST = 15; // words. Less is a page that has not loaded, or a task that is closed
  const { ask, page } = JotAlong;

  let on = false;
  let timer = null;
  let busy = false;
  let since = { key: "", looks: 0 };
  let current = null; // the lesson being read
  let beat = 0; // when the app last heard of this page
  let active = 0; // when the person last did something here
  let status = "recording";
  let retry = 0;

  const room = () => {
    try {
      return JotAlong.platformFor(location.href)?.room?.(document, location.href) || "";
    } catch {
      return ""; // a redesigned page must never stop note-taking
    }
  };

  /** What can be read here: { info, list }, where the list has every task of the page, or the page itself. */
  const parts = () => {
    const found = JotAlong.describe(document, location.href);
    const h1 = flat([...document.querySelectorAll("h1")].find((x) => x.checkVisibility())?.textContent);
    const info = {
      ...{ url: found.url, platform: found.platform, reading: true, teacher: found.teacher, course: found.course, number: found.number },
      key: `${found.key}#read`.slice(-600),
      title: (room() || h1 || found.title).slice(0, 400),
    };
    if (info.course === info.title) info.course = "";
    const tasks = page.tasks().filter((x) => x.number > 0 && x.number <= 100);
    if (tasks.length) return { info, list: tasks };
    if (room()) return { info, list: [] }; // its tasks have not loaded yet
    return { info, list: [{ number: 0, title: "", header: null, body: [page.article()] }] };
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
  const send = async (lesson, part, blocks) => {
    const body = { task: part.title, number: part.number, blocks: blocks.slice(0, MOST).map(({ element: _, ...block }) => block) };
    const text = JSON.stringify(body);
    if (text === lesson.sent.get(part.number) || Date.now() < retry) return;
    if (!lesson.id) {
      const answer = await ask({ type: "open", lesson: lesson.info });
      if (answer.id) {
        lesson.id = answer.id;
        lesson.pictures = answer.capture_frames;
      } else if (answer.error !== "offline") return refused(answer);
    }
    const answer = await tell(lesson, "page", { body });
    if (answer.error && !answer.kept) {
      if (answer.error === "gone") {
        lesson.id = null; // deleted in the dashboard, so start again
        lesson.sent.clear();
      }
      return refused(answer);
    }
    status = answer.kept ? "offline" : "recording";
    lesson.sent.set(part.number, text);
    beat = active = Date.now();
    lesson.finished = false;
    lesson.words.set(part.number, wordsIn(blocks));
  };
  const wordsIn = (blocks) => blocks.reduce((n, b) => n + b.text.split(/\s+/).length, 0);
  const refused = (answer) => {
    status = answer.error === "invalid" ? "refused" : answer.error;
    retry = Date.now() + 6000;
  };

  /** A picture is taken once, when it can be seen whole. The browser only gives a picture of what is on the screen. */
  const look = async (lesson, pictures) => {
    if (!lesson.sent.size || lesson.pictures === false || document.hidden) return;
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
    if (!lesson?.sent.size || lesson.finished) return;
    lesson.finished = true;
    await tell(lesson, "finish");
  };

  const step = async () => {
    if (document.hidden) return;
    const { info, list } = parts();
    const part = list.map((x) => [share(x), x]).sort((a, b) => b[0] - a[0]).find(([pixels]) => pixels > 15)?.[1];
    const { blocks, pictures } = part ? page.read(part.body, part.header) : { blocks: [], pictures: [] };
    if (wordsIn(blocks) < LEAST) {
      since = { key: "", looks: 0 };
      return;
    }
    const key = `${info.key} ${part.number}`;
    since = since.key === key ? { key, looks: since.looks + 1 } : { key, looks: 1 };
    if (since.looks < LOOKS) return;
    for (const x of [...blocks, ...pictures]) x.t = Math.min(x.t, APART - 1) + part.number * APART;
    current ||= { info, id: null, sent: new Map(), words: new Map(), seen: new Set(), frames: 0 };
    current.blocks = blocks;
    current.task = part.title;
    await send(current, part, blocks);
    await look(current, pictures);
  };

  /** Exercises take longer than the app waits, so it hears that the room is still open. */
  const stay = async () => {
    if (!current?.sent.size || current.finished || Date.now() - beat < STILL || Date.now() - active > LEFT) return;
    beat = Date.now();
    await tell(current, "progress", { ranges: [] });
  };
  for (const event of ["scroll", "pointerdown", "keydown", "focus"]) {
    addEventListener(event, () => (active = Date.now()), { capture: true, passive: true });
  }

  const run = async () => {
    if (busy || !on) return;
    busy = true;
    try {
      if (startedAt !== JotAlong.keyFor(location.href)) await moved();
      if (on) await step();
      if (on) await stay();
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
      const { info = {}, id = null, words = new Map(), frames = 0, task = "" } = current || {};
      reply({ reading: true, title: info.title || "", course: task || info.course || "", lesson: id, words: [...words.values()].reduce((a, b) => a + b, 0), frames, status });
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
