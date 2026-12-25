/**
 * The only part of the extension that talks to the desktop app. Content scripts live inside web pages, so
 * they never see the access token, and can only send the few messages listed here.
 */

const DEFAULTS = { server: "http://127.0.0.1:47600", token: "" };

const config = async () => ({ ...DEFAULTS, ...(await chrome.storage.local.get(["server", "token"])) });

/** @returns {Promise<any>} the answer, or { error } with one of: offline, unpaired, paused, gone, invalid, refused */
async function api(method, path, body, type = "application/json") {
  const { server, token } = await config();
  if (!token) return { error: "unpaired" };
  let response;
  try {
    response = await fetch(`${server}/api/${path}`, {
      method,
      headers: { Authorization: `Bearer ${token}`, ...(body === undefined ? {} : { "Content-Type": type }) },
      body: body === undefined ? undefined : type === "application/json" ? JSON.stringify(body) : body,
    });
  } catch {
    return { error: "offline" };
  }
  if (response.ok) return response.json();
  return { error: { 401: "unpaired", 404: "gone", 409: "paused", 413: "invalid", 422: "invalid" }[response.status] || "refused" };
}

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

const sendFrame = (m, blob) =>
  api("POST", `capture/${id(m.lesson)}/frame?t=${Number(m.t)}&reason=${m.reason === "manual" ? "manual" : "scene"}`, blob, "image/jpeg");

/** Messages that a web page's content script may send. */
const fromPage = {
  open: (m) => api("POST", "capture/lesson", m.lesson),
  cues: (m) => api("POST", `capture/${id(m.lesson)}/cues`, m.body),
  progress: (m) => api("POST", `capture/${id(m.lesson)}/progress`, { ranges: m.ranges }),
  mark: (m) => api("POST", `capture/${id(m.lesson)}/mark`, { t: m.t, kind: m.kind, text: m.text }),
  finish: (m) => api("POST", `capture/${id(m.lesson)}/finish`),
  frame: async (m) => sendFrame(m, await (await fetch(m.image)).blob()),
  "tab-frame": async (m, tab) => {
    if (!tab.active) return { error: "hidden" };
    const blob = await visiblePicture(tab, m.rect);
    return blob ? sendFrame(m, blob) : { error: "hidden" };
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
  status: () => api("GET", "status"),
  pause: (m) => api("POST", "pause", { paused: Boolean(m.paused) }),
  dashboard: async () => {
    const { server, token } = await config();
    await chrome.tabs.create({ url: token ? `${server}/#token=${token}` : server });
    return {};
  },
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
      if (!own && ["open", "cues", "progress"].includes(message.type)) {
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
    const status = await api("GET", "status");
    if (!status.error) await api("POST", "pause", { paused: !status.paused });
    if (tab) badge(tab.id, status.paused ? "" : "paused"); // a lesson that is playing sets its own sign again
  } else if (tab) {
    const answer = await chrome.tabs.sendMessage(tab.id, { type: "act", action: command }).catch(() => null);
    if (!answer || answer.error) return;
    chrome.action.setBadgeText({ tabId: tab.id, text: "✓" });
    setTimeout(() => badge(tab.id, "recording"), 1200);
  }
});
