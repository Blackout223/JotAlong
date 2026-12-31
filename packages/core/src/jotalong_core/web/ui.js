/** What every page of the dashboard uses: elements, the connection to JotAlong, and small pieces of text. */
import { render } from "./markdown.js";

/** What the pages share. `opened` counts pages, so that an answer or a timer of an earlier page or tab never
 * replaces the current one. `route` draws the current page again,
 * and `leave` tidies up after a page that needs it.
 */
export const app = { status: {}, opened: 0, route: null, leave: null };

export const $ = (id) => document.getElementById(id);
export const view = $("view");
export const beside = location.search === "?live"; // the side panel of the browser, or a small window
document.body.classList.toggle("beside", beside);

// The access token arrives once in the address, then lives in this browser only.
let key = "";
const storedKey = () => {
  try {
    return localStorage.getItem("jotalong-token") || key;
  } catch {
    return key;
  }
};
export function takeKey(address) {
  const given = address.match(/#token=([\w-]+)\s*$/);
  if (!given) return false;
  key = given[1];
  try {
    localStorage.setItem("jotalong-token", key);
  } catch {} // a browser may refuse to store anything for a page inside the side panel
  history.replaceState(null, "", "#/");
  return true;
}

/** Build an element: h("p", { className: "meta" }, "text", child) */
export function h(tag, props = {}, ...children) {
  const node = document.createElement(tag);
  for (const [key, value] of Object.entries(props)) {
    if (key.startsWith("aria-") || key === "role" || key === "for") node.setAttribute(key, value);
    else node[key] = value;
  }
  node.append(...children.filter((c) => c !== null && c !== undefined && c !== false));
  return node;
}

export class NoKey extends Error {
  message = "This browser does not have the key to your notes.";
}

export async function api(method, path, body) {
  let response;
  try {
    response = await fetch(`/api/${path}`, {
      method,
      headers: {
        Authorization: `Bearer ${storedKey()}`,
        ...(body === undefined ? {} : { "Content-Type": "application/json" }),
      },
      body: body === undefined ? undefined : JSON.stringify(body),
    });
  } catch {
    throw new Error("JotAlong is not running. Start it again to continue.");
  }
  const text = await response.text();
  const isJson = response.headers.get("content-type")?.includes("json");
  const data = isJson ? JSON.parse(text) : text;
  if (response.ok) return data;
  if (response.status === 401) throw new NoKey();
  throw new Error(typeof data.detail === "string" ? data.detail : "That did not work.");
}

let toastTimer;
export function toast(message) {
  $("toast").textContent = message;
  $("toast").hidden = false;
  clearTimeout(toastTimer);
  toastTimer = setTimeout(() => ($("toast").hidden = true), 5000);
}

export const button = (label, action, className = "") =>
  h("button", {
    type: "button",
    className,
    onclick: async (event) => {
      event.currentTarget.disabled = true;
      const target = event.currentTarget;
      try {
        await action();
      } catch (error) {
        toast(error.message);
      }
      target.disabled = false;
    },
  }, label);

export const clock = (t) => {
  const s = Math.floor(t || 0);
  const mm = String(Math.floor((s % 3600) / 60)).padStart(2, "0");
  const ss = String(s % 60).padStart(2, "0");
  return s >= 3600 ? `${Math.floor(s / 3600)}:${mm}:${ss}` : `${mm}:${ss}`;
};

export const ago = (iso) => {
  const minutes = Math.round((Date.now() - new Date(iso)) / 60000);
  const format = new Intl.RelativeTimeFormat("en", { numeric: "auto" });
  if (minutes < 60) return format.format(-minutes, "minute");
  if (minutes < 1440) return format.format(-Math.round(minutes / 60), "hour");
  return format.format(-Math.round(minutes / 1440), "day");
};

export const lessonName = (l) => (l.number ? `${l.number}. ${l.title}` : l.title);

export const STATES = {
  watching: "Watching",
  captured: "Ready to write",
  queued: "Waiting to be written",
  processing: "Writing notes",
  failed: "No note",
};
const PHASES = { live: "Live", review: "Review", complete: "Complete", problem: "No note" };
/** Live while you watch, Review while the note is made, Complete when it is ready. */
export const phaseNode = (l) =>
  h("span", { className: `phase ${l.phase}` }, l.phase === "live" && app.status.paused ? "Paused" : PHASES[l.phase]);

/** What Review still has to do. */
export const leftText = ({ sound, pictures }) =>
  [sound && `${sound} piece${sound === 1 ? "" : "s"} of sound`, pictures && `${pictures} screenshot${pictures === 1 ? "" : "s"}`]
    .filter(Boolean).join(" and ");

export const stateText = (l) => STATES[l.state] || (l.edited ? "Edited by you" : "Note ready");

async function picture(id, alt) {
  const response = await fetch(`/api/frames/${id}`, {
    headers: { Authorization: `Bearer ${storedKey()}` },
  });
  return response.ok ? h("img", { src: URL.createObjectURL(await response.blob()), alt }) : null;
}

/** Screenshots are shown small, so that the text stays in view. A click shows one in full. */
export const frameNode = (id, alt) => {
  const holder = h("span", { className: "shot" });
  picture(id, alt).then((img) => {
    if (!img) return;
    const open = h("button", { type: "button", title: "Enlarge", onclick: () => enlarge(img) }, img);
    open.setAttribute("aria-label", `Enlarge: ${alt || "screenshot"}`);
    holder.append(open);
  });
  return holder;
};

function enlarge(img) {
  const box = h("dialog", { className: "zoom", onclick: () => box.close(), onclose: () => box.remove() },
    h("img", { src: img.src, alt: img.alt }), h("button", { type: "button" }, "Close"));
  document.body.append(box);
  box.showModal();
}

let refresh;
/** Look for news every two seconds, and draw the page again only when `news` of the answer has changed. */
export function follow(path, shown, news, message, reload) {
  const mine = app.opened;
  clearTimeout(refresh);
  refresh = setTimeout(async () => {
    const free = () => mine === app.opened && !document.hidden && !view.querySelector("textarea, form");
    if (free()) {
      try {
        const [now, next] = await Promise.all([api("GET", "status"), api("GET", path)]);
        if (free()) {
          app.status = now;
          if (news(next) !== news(shown)) return reload();
          message();
        }
      } catch {
        // JotAlong is being started again. Keep looking.
      }
    }
    if (mine === app.opened) follow(path, shown, news, message, reload);
  }, 2000);
}

/** Export a lesson or a course guide to the notes app. */
export async function send(path, force = false) {
  const result = await api("POST", `${path}/export?force=${force}`);
  if (result.status === "kept") {
    if (confirm(`${result.message}\n\nReplace it anyway? A backup of your version is kept.`)) await send(path, true);
    return;
  }
  toast(result.status === "unchanged" ? "Already up to date." : `Saved to ${result.target}`);
  if (result.open_url) location.href = result.open_url;
}

/** Fetch a file, which needs the key, and hand it to the browser. */
export async function download(path) {
  const response = await fetch(`/api/${path}`, { headers: { Authorization: `Bearer ${storedKey()}` } });
  if (!response.ok) throw new Error((await response.json().catch(() => ({}))).detail || "That did not work.");
  const name = response.headers.get("content-disposition")?.match(/filename\*=UTF-8''([^;]+)/)?.[1];
  const link = h("a", { href: URL.createObjectURL(await response.blob()), download: name ? decodeURIComponent(name) : "" });
  link.click();
  setTimeout(() => URL.revokeObjectURL(link.href), 60000);
}

export function editor(path, markdown, body, done) {
  const area = h("textarea", { className: "editor", value: markdown, spellcheck: true });
  area.setAttribute("aria-label", "Note in Markdown");
  body.replaceChildren(
    area,
    h("div", { className: "bar" },
      button("Save changes", async () => {
        await api("PUT", path, { markdown: area.value });
        toast("Changes saved.");
        await done();
      }, "primary"),
      button("Cancel", done)));
  area.focus();
}

export const field = (label, input, help) => {
  input.id ||= `f-${label.replace(/\W+/g, "-").toLowerCase()}`;
  return h("div", { className: "field" }, h("label", { for: input.id }, label), input, help && h("small", {}, help));
};

export const placeNode = (p) =>
  h("span", {},
    h("a", { href: `#/lesson/${p.lesson}` }, [p.course, p.title].filter(Boolean).join(": ")),
    p.t === null ? "" : " at ",
    p.t === null ? "" : p.link ? h("a", { href: p.link, target: "_blank", rel: "noreferrer" }, clock(p.t)) : clock(p.t));

export const block = (code) => render(`\`\`\`\`\`\`\n${code}\n\`\`\`\`\`\``);

/** Asks once for each course before anything of it goes to an AI service on another machine. */
export function consentBox(path, consent, what, reload) {
  if (!consent) return null;
  const { service, allowed } = consent;
  const say = (allow) => async () => {
    const { again } = await api("PUT", `${path}/consent`, { allow });
    toast(!allow ? `Nothing of this ${what} is sent.` : again ? `Allowed. ${again} note${again === 1 ? " is" : "s are"} written again with AI.` : "Allowed.");
    await reload();
  };
  if (allowed === null) {
    return h("section", { className: "now consent" },
      h("h2", {}, `Send this ${what} to ${service}?`),
      h("p", {}, "With AI writes better notes, but this AI service is not on your computer. It would get the transcript and the text on screen " +
        `of every lesson of this ${what}, and screenshots if you chose a model for them. Nothing more is sent until you answer.`),
      h("div", { className: "bar" }, button("Allow", say(true), "primary"), button("Keep it on this computer", say(false))));
  }
  return h("p", { className: "meta consent" },
    allowed ? `You allowed sending this ${what} to ${service}. ` : `This ${what} stays on this computer, so new notes are written Without AI. `,
    button(allowed ? "Stop sending it" : `Send it to ${service}`, say(!allowed), "small"));
}
