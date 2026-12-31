/**
 * The only part of the extension that talks to the desktop app. Content scripts live inside web pages, so
 * they never see the access token, and can only send the few messages listed here.
 */

import { handOver, keep, waiting } from "./outbox.js";

// What the app stores only while it is not paused.
const CAPTURED = /^capture\/(?:lesson$|\d+\/(?:cues|page|progress|frame|audio))/;

const DEFAULTS = { server: "http://127.0.0.1:47600", token: "" };

const config = async () => ({ ...DEFAULTS, ...(await chrome.storage.local.get(["server", "token"])) });

/** @returns {Promise<any>} the answer, or { error } with one of: offline, unpaired, paused, gone, invalid, refused */
async function api(method, path, body, type = "application/json") {
  const { server, token } = await config();
  if (!token) return { error: "unpaired" };
  const pause = await chrome.storage.local.get(["paused", "untold"]);
  // The person paused or went on while the app was not running, so it hears that before anything else.
  if (pause.untold && path !== "pause") {
    const told = await api("POST", "pause", { paused: pause.paused });
    if (!told.error) pause.paused = told.paused;
  }
  let response;
  try {
    response = await fetch(`${server}/api/${path}`, {
      method,
      headers: { Authorization: `Bearer ${token}`, ...(body === undefined ? {} : { "Content-Type": type }) },
      body: body === undefined ? undefined : type === "application/json" ? JSON.stringify(body) : body,
    });
  } catch {
    // A pause also holds while the app is not running. Else the browser would keep what nobody wanted kept.
    return { error: pause.paused && CAPTURED.test(path) ? "paused" : "offline" };
  }
  const answer = response.ok ? await response.json() : {};
  const now = path === "status" || path === "pause" ? answer.paused : CAPTURED.test(path) ? response.status === 409 : null;
  if (typeof now === "boolean" && (response.ok || response.status === 409) && (now !== pause.paused || pause.untold)) {
    await chrome.storage.local.set({ paused: now, untold: false });
  }
  if (response.ok) return answer;
  return { error: { 401: "unpaired", 404: "gone", 409: "paused", 413: "invalid", 422: "invalid" }[response.status] || "refused" };
}

/** Pause or go on, also while the app is not running. */
async function setPaused(paused) {
  const answer = await api("POST", "pause", { paused });
  if (answer.error !== "offline") return answer;
  await chrome.storage.local.set({ paused, untold: true });
  chrome.alarms.create("catch-up", { periodInMinutes: 0.5 });
  return { paused };
}

async function state() {
  const status = await api("GET", "status");
  return status.error === "offline" ? { ...status, paused: Boolean((await chrome.storage.local.get("paused")).paused) } : status;
}

/** The sites that the person wants no notes of, by host name. */
const never = async () => (await chrome.storage.local.get("never")).never || [];
/** The sites whose lessons are text, and where notes begin by themselves because the person started them there once. */
const readSites = async () => (await chrome.storage.local.get("read")).read || [];
const hostOf = (url) => new URL(url).hostname.replace(/^www\./, "");

const BADGES = {
  recording: ["●", "#2f7d4f"],
  silent: ["CC?", "#8a6d1f"], // captions came in before, and stopped
  paused: ["❚❚", "#8a6d1f"],
  offline: ["!", "#a33a2a"],
  unpaired: ["!", "#a33a2a"],
};

function badge(tabId, status) {
  const [text, color] = BADGES[status] || ["", "#666666"];
  chrome.action.setBadgeText({ tabId, text }).catch(() => {});
  chrome.action.setBadgeBackgroundColor({ tabId, color }).catch(() => {});
}

/**
 * Which player reports each lesson: { [lesson]: { tab, frame, at } }. The same lesson can be open in two tabs, and
 * then only one of them may write, or the parts that were watched and the position would jump between the two.
 */
const QUIET = 15000; // milliseconds without news, after which another tab may take over
let owners = null;

async function claim(lesson, sender) {
  owners ||= (await chrome.storage.session.get("owners")).owners || {};
  const owner = owners[lesson];
  const own = owner?.tab === sender.tab.id && owner.frame === sender.frameId;
  if (owner && !own && Date.now() - owner.at < QUIET) return false;
  owners[lesson] = { tab: sender.tab.id, frame: sender.frameId, at: Date.now() };
  chrome.storage.session.set({ owners });
  return true;
}

async function letGo(which) {
  owners ||= (await chrome.storage.session.get("owners")).owners || {};
  const gone = Object.keys(owners).filter((lesson) => which(owners[lesson], Number(lesson)));
  for (const lesson of gone) delete owners[lesson];
  if (gone.length) chrome.storage.session.set({ owners });
  return gone.map(Number);
}

chrome.tabs.onRemoved.addListener((tab) => letGo((o) => o.tab === tab));

/** Give the app what was kept for it while it was not running. */
async function catchUp() {
  const untold = async () => (await chrome.storage.local.get("untold")).untold;
  if (await untold()) await api("GET", "status");
  if (await waiting()) await handOver(api);
  if ((await waiting()) || (await untold())) chrome.alarms.create("catch-up", { periodInMinutes: 0.5 });
  else chrome.alarms.clear("catch-up");
}

chrome.alarms.onAlarm.addListener(catchUp);
chrome.storage.onChanged.addListener((changed) => (changed.token || changed.server) && catchUp());
chrome.runtime.onStartup.addListener(catchUp);

/** Store something of a lesson, unless another tab takes its notes. While the app is not running, it is kept here. */
async function capture(m, sender, what, body, type) {
  if (m.lesson != null) {
    if (!(await claim(id(m.lesson), sender))) return { error: "elsewhere" };
    const answer = await api("POST", `capture/${m.lesson}/${what}`, body, type);
    if (answer.error !== "offline") return answer;
  }
  if (what !== "mark" && (await chrome.storage.local.get("paused")).paused) return { error: "paused" };
  const kept = await keep({ info: m.info, what, body, type }).catch(() => false);
  if (kept) chrome.alarms.create("catch-up", { periodInMinutes: 0.5 });
  return { error: "offline", kept };
}

const id = (value) => {
  if (!Number.isInteger(value)) throw new Error("bad lesson id");
  return value;
};

async function visiblePicture(tab, rect) {
  const shot = await chrome.tabs.captureVisibleTab(tab.windowId, { format: "jpeg", quality: 85 });
  const blob = await (await fetch(shot)).blob();
  if (!rect) return blob;
  const bitmap = await createImageBitmap(blob);
  const zoom = bitmap.width / rect.view;
  const x = Math.max(0, rect.x * zoom);
  const y = Math.max(0, rect.y * zoom);
  const w = Math.min(bitmap.width - x, rect.w * zoom);
  const h = Math.min(bitmap.height - y, rect.h * zoom);
  if (w < 100 || h < 60) return null;
  const canvas = new OffscreenCanvas(w, h);
  canvas.getContext("2d").drawImage(bitmap, x, y, w, h, 0, 0, w, h);
  return canvas.convertToBlob({ type: "image/jpeg", quality: 0.85 });
}

const sendFrame = (m, sender, blob) =>
  capture(m, sender, `frame?t=${Number(m.t)}&reason=${m.reason === "manual" ? "manual" : "scene"}`, blob, "image/jpeg");

/** Messages that a web page's content script may send. */
const fromPage = {
  open: async (m, tab, sender) => {
    const answer = await api("POST", "capture/lesson", m.lesson);
    if (answer.error) return answer;
    if (!(await claim(answer.id, sender))) return { error: "elsewhere" };
    // The tab went on to this lesson by loading a new page, so nothing told the app that the one before is over.
    const before = await letGo((o, lesson) => o.tab === tab.id && o.frame === sender.frameId && lesson !== answer.id);
    for (const lesson of before) api("POST", `capture/${lesson}/finish`);
    catchUp();
    return answer;
  },
  cues: (m, _tab, sender) => capture(m, sender, "cues", m.body),
  page: (m, _tab, sender) => capture(m, sender, "page", m.body),
  progress: (m, _tab, sender) => capture(m, sender, "progress", { ranges: m.ranges }),
  mark: (m, _tab, sender) => capture(m, sender, "mark", { t: m.t, kind: m.kind, text: m.text }),
  finish: async (m, _tab, sender) => {
    await catchUp(); // or the note would be written without the parts that were kept
    const answer = await capture(m, sender, "finish");
    if (answer.error === "elsewhere") return {}; // it goes on in another tab
    await letGo((_o, lesson) => lesson === m.lesson);
    return answer;
  },
  frame: async (m, _tab, sender) => sendFrame(m, sender, await (await fetch(m.image)).blob()),
  "tab-frame": async (m, tab, sender) => {
    if (!tab.active) return { error: "hidden" };
    const blob = await visiblePicture(tab, m.rect);
    return blob ? sendFrame(m, sender, blob) : { error: "hidden" };
  },
  site: async (_m, tab) => {
    const host = hostOf(tab.url);
    return { never: (await never()).includes(host), read: (await readSites()).includes(host) };
  },
  "describe-top": (_m, tab) => chrome.tabs.sendMessage(tab.id, { type: "describe" }, { frameId: 0 }),
  "seek-request": async (m, tab) => {
    // The player may sit in an iframe that loads later, so offer the position a few times.
    for (let i = 0; i < 5; i++) {
      await chrome.tabs.sendMessage(tab.id, { type: "seek", t: Number(m.t) }).catch(() => {});
      await new Promise((resolve) => setTimeout(resolve, 1500));
      if (i === 0) continue;
      const now = await chrome.tabs.sendMessage(tab.id, { type: "session" }).catch(() => null);
      if (now && now.t >= m.t) break;
    }
    return {};
  },
  "is-paired": async (_m, _tab, sender) => {
    const { server, token } = await config();
    if (!token || server !== new URL(sender.url).origin) return { ok: false };
    return { ok: !(await api("GET", "status")).error };
  },
  pair: async (m, _tab, sender) => {
    const origin = new URL(sender.url).origin;
    if (!/^http:\/\/(127\.0\.0\.1|localhost):\d+$/.test(origin) || typeof m.token !== "string") return { ok: false };
    await chrome.storage.local.set({ server: origin, token: m.token });
    const status = await api("GET", "status");
    return { ok: !status.error };
  },
};

/** Messages from the extension's own popup. */
const fromPopup = {
  status: async () => ({ ...(await state()), kept: await waiting().catch(() => 0) }),
  kept: async () => {
    await catchUp();
    return {};
  },
  "listening-ended": async (m) => {
    badge(m.tabId, "silent");
    return {};
  },
  pause: (m) => setPaused(Boolean(m.paused)),
  "paused-here": async () => ({ paused: Boolean((await chrome.storage.local.get("paused")).paused) }),
  never: async (m) => {
    const others = (await never()).filter((host) => host !== m.host);
    await chrome.storage.local.set({ never: m.on ? [...others, m.host] : others });
    const heard = m.on && (await fromPopup.listening())?.tabId;
    if (heard && hostOf((await chrome.tabs.get(heard)).url) === m.host) await fromPopup["stop-listening"]();
    return {};
  },
  "read-site": async (m) => {
    const others = (await readSites()).filter((host) => host !== m.host);
    await chrome.storage.local.set({ read: m.on ? [...others, m.host] : others });
    return {};
  },
  "is-never": async (m) => ({ never: (await never()).includes(m.host) }),
  dashboard: async () => {
    const { server, token } = await config();
    await chrome.tabs.create({ url: token ? `${server}/#token=${token}` : server });
    return {};
  },
  /** The address of the live notes for the side panel, or why there is none. */
  panel: async () => {
    const { server, token } = await config();
    const { error } = await api("GET", "status");
    return error ? { error } : { url: `${server}/?live#token=${token}` };
  },
  /** For a browser without a side panel: a window, which goes behind the browser at a click there. */
  live: async () => {
    const { server, token } = await config();
    const open = (await chrome.storage.session.get("live")).live;
    // Opened before, so bring that window back instead of adding another.
    if (open && (await chrome.windows.update(open, { focused: true }).catch(() => null))) return {};
    const now = await chrome.windows.getLastFocused();
    const size = { width: 440, height: now.height };
    const place = { top: now.top, left: Math.max(0, now.left + now.width - size.width) };
    const page = { url: `${server}/?live#token=${token}`, type: "popup" };
    // Chrome refuses a place that is mostly off the screen, and then picks one itself.
    const made = await chrome.windows.create({ ...page, ...size, ...place }).catch(() => chrome.windows.create(page));
    await chrome.storage.session.set({ live: made.id });
    return {};
  },
  listen: async (m) => {
    const { server, token } = await config();
    const stream = await chrome.tabCapture.getMediaStreamId({ targetTabId: m.tabId });
    if (!(await chrome.offscreen.hasDocument())) {
      await chrome.offscreen.createDocument({
        url: "offscreen.html",
        reasons: ["USER_MEDIA"],
        justification: "Turns the sound of a lesson without captions into text on this computer.",
      });
    }
    return chrome.runtime.sendMessage({ target: "offscreen", type: "listen", stream, tabId: m.tabId, server, token });
  },
  "stop-listening": () => chrome.runtime.sendMessage({ target: "offscreen", type: "stop" }),
  listening: async () =>
    (await chrome.offscreen.hasDocument())
      ? chrome.runtime.sendMessage({ target: "offscreen", type: "state" })
      : { tabId: null },
};

chrome.runtime.onMessage.addListener((message, sender, reply) => {
  if (message.target === "offscreen" || message.type === "position") return;
  const own = sender.url?.startsWith(chrome.runtime.getURL(""));
  const allowed = own ? fromPopup : sender.tab ? fromPage : {};
  if (!Object.hasOwn(allowed, message.type)) return;
  const handler = allowed[message.type];
  handler(message, sender.tab, sender)
    .then(async (answer) => {
      if (!own && ["open", "cues", "page", "progress"].includes(message.type)) {
        const heard = message.silent && !answer.error && (await fromPopup.listening())?.tabId === sender.tab.id;
        badge(sender.tab.id, answer.error || (message.silent && !heard ? "silent" : "recording"));
      } else if (!own && message.type === "finish") {
        badge(sender.tab.id, "");
      }
      reply(answer);
    })
    .catch(() => reply({ error: "failed" }));
  return true;
});

chrome.commands.onCommand.addListener(async (command, tab) => {
  if (command === "pause") {
    const status = await state();
    if (status.error && status.error !== "offline") return;
    await setPaused(!status.paused);
    if (tab) badge(tab.id, status.paused ? "" : "paused"); // a lesson that is playing sets its own sign again
  } else if (tab) {
    const answer = await chrome.tabs.sendMessage(tab.id, { type: "act", action: command }).catch(() => null);
    if (!answer || (answer.error && !answer.kept)) return;
    chrome.action.setBadgeText({ tabId: tab.id, text: "✓" });
    setTimeout(() => badge(tab.id, "recording"), 1200);
  }
});
