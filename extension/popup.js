/** The small window behind the toolbar button: what is happening now, and the few things to do about it. */
const $ = (id) => document.getElementById(id);
const send = (message) => chrome.runtime.sendMessage(message);
const [tab] = await chrome.tabs.query({ active: true, currentWindow: true });
const act = (action, text) => chrome.tabs.sendMessage(tab.id, { type: "act", action, text }).catch(() => null);

const clock = (t) => {
  const s = Math.floor(t || 0);
  const parts = [Math.floor(s / 3600), Math.floor((s % 3600) / 60), s % 60];
  return (parts[0] ? parts : parts.slice(1)).map((n, i) => (i ? String(n).padStart(2, "0") : n)).join(":");
};

const STATES = {
  offline: "JotAlong is not running on this computer. This browser keeps what you watch, and hands it over when you start it.",
  unpaired: "This browser is not connected yet. Open the JotAlong dashboard and choose Connect.",
  paused: "Note-taking is paused.",
  connecting: "Connecting…",
  elsewhere: "This lesson is also playing in another tab, and that one takes the notes.",
  refused: "JotAlong could not store this lesson.",
};

let paused = false;
let unwanted = false; // the person wants no notes of this site
const host = /^https?:\/\/(?!127\.0\.0\.1|localhost)/.test(tab?.url || "") ? new URL(tab.url).hostname.replace(/^www\./, "") : "";

async function refresh() {
  const status = await send({ type: "status" });
  let old = false; // a page that was open before the extension was added, or before it was updated
  let lesson = await chrome.tabs.sendMessage(tab.id, { type: "session" }).catch(() => {
    old = /^https?:\/\/(?!127\.0\.0\.1|localhost)/.test(tab.url || "");
    return null;
  });
  paused = Boolean(status.paused);
  const call = Boolean(lesson?.call);
  if (call) lesson = null;
  unwanted = Boolean(host) && (await send({ type: "is-never", host })).never;
  $("pause").hidden = Boolean(status.error) && status.error !== "offline";
  $("never").hidden = !host || status.error === "unpaired";
  $("never").textContent = unwanted ? `Take notes on ${host} again` : `Never take notes on ${host}`;
  $("call").hidden = !call || paused || unwanted || Boolean(status.error && status.error !== "offline");
  $("pause").textContent = paused ? "Resume note-taking" : "Pause note-taking";
  $("lesson").hidden = !lesson;
  if (status.error && status.error !== "offline") $("state").textContent = STATES[status.error];
  else if (paused) $("state").textContent = STATES.paused;
  else if (unwanted) $("state").textContent = "You chose to take no notes on this site.";
  else if (call) $("state").textContent = "This looks like a live call, so JotAlong leaves it alone.";
  else if (status.error) $("state").textContent = STATES.offline;
  else if (old) $("state").textContent = "Reload this page once, so that JotAlong can see its videos.";
  else if (!lesson) $("state").textContent = "No lesson is playing here. Start a video and notes begin by themselves.";
  else $("state").textContent = (lesson.status !== "paused" && STATES[lesson.status]) || (lesson.playing ? "Taking notes" : "Waiting while the video is paused");
  if (!lesson) return;

  const listening = await send({ type: "listening" });
  const here = listening?.tabId === tab.id;
  $("title").textContent = lesson.title;
  $("course").textContent = lesson.course;
  $("time").textContent = clock(lesson.t) + (lesson.duration ? ` / ${clock(lesson.duration)}` : "");
  $("source").textContent = lesson.captions ? "From captions" : here ? "Listening" : "No captions";
  $("frames").textContent = lesson.frames;
  $("listen").hidden = lesson.captions || !lesson.speech_ready;
  $("listen").textContent = here ? "Stop listening" : "Listen to this tab";
  $("listen-help").hidden = lesson.captions || here;
  if (lesson.stopped && !here) $("state").textContent = "Captions stopped. Turn them on again and keep this tab in view.";
  if (!lesson.speech_ready) {
    $("listen-help").textContent =
      "This video shows no captions. Turn them on in the player, or start JotAlong again and answer y when it asks about videos without captions.";
  }
  $("listen").onclick = async () => {
    const answer = await send(here ? { type: "stop-listening" } : { type: "listen", tabId: tab.id });
    if (answer?.error) $("state").textContent = "This tab could not be heard. Reload the page and try again.";
    else await refresh();
  };
}

/** Show that a button worked, on the button itself. */
async function confirm(button, work, done) {
  const label = button.textContent;
  const answer = await work;
  button.textContent = answer && (!answer.error || answer.kept) ? done : "Not saved";
  setTimeout(() => (button.textContent = label), 1500);
}

$("start").onclick = async () => {
  await chrome.tabs.sendMessage(tab.id, { type: "start" }).catch(() => null);
  await refresh();
};
$("never").onclick = async () => {
  await send({ type: "never", host, on: !unwanted });
  await refresh();
};
$("dashboard").onclick = () => send({ type: "dashboard" });
$("live").onclick = async () => {
  await send({ type: "live" });
  window.close();
};
$("mark").onclick = (e) => confirm(e.target, act("mark"), "Marked");
$("screenshot").onclick = (e) => confirm(e.target, act("screenshot"), "Saved");
$("finish").onclick = (e) => confirm(e.target, act("finish"), "Writing the note");
$("note").onsubmit = (event) => {
  event.preventDefault();
  const text = $("text").value.trim();
  if (!text) return;
  $("text").value = "";
  confirm(event.submitter || $("note").querySelector("button"), act("note", text), "Added");
};
$("pause").onclick = async () => {
  await send({ type: "pause", paused: !paused });
  await refresh();
};

await refresh();
setInterval(refresh, 1500);
