/** The dashboard: lessons, one lesson, search and settings. No framework and no build step. */
import { render } from "./markdown.js";

const $ = (id) => document.getElementById(id);
const view = $("view");
const beside = location.search === "?live"; // the small window that the extension opens beside the video
document.body.classList.toggle("beside", beside);

// The access token arrives once in the address, then lives in this browser only.
function takeKey(address) {
  const given = address.match(/#token=([\w-]+)\s*$/);
  if (!given) return false;
  localStorage.setItem("jotalong-token", given[1]);
  history.replaceState(null, "", "#/");
  return true;
}
takeKey(location.hash);

/** Build an element: h("p", { className: "meta" }, "text", child) */
function h(tag, props = {}, ...children) {
  const node = document.createElement(tag);
  for (const [key, value] of Object.entries(props)) {
    if (key.startsWith("aria-") || key === "role" || key === "for") node.setAttribute(key, value);
    else node[key] = value;
  }
  node.append(...children.filter((c) => c !== null && c !== undefined && c !== false));
  return node;
}

class NoKey extends Error {
  message = "This browser does not have the key to your notes.";
}

async function api(method, path, body) {
  let response;
  try {
    response = await fetch(`/api/${path}`, {
      method,
      headers: {
        Authorization: `Bearer ${localStorage.getItem("jotalong-token") || ""}`,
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
function toast(message) {
  $("toast").textContent = message;
  $("toast").hidden = false;
  clearTimeout(toastTimer);
  toastTimer = setTimeout(() => ($("toast").hidden = true), 5000);
}

const button = (label, action, className = "") =>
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

const clock = (t) => {
  const s = Math.floor(t || 0);
  const mm = String(Math.floor((s % 3600) / 60)).padStart(2, "0");
  const ss = String(s % 60).padStart(2, "0");
  return s >= 3600 ? `${Math.floor(s / 3600)}:${mm}:${ss}` : `${mm}:${ss}`;
};

const ago = (iso) => {
  const minutes = Math.round((Date.now() - new Date(iso)) / 60000);
  const format = new Intl.RelativeTimeFormat("en", { numeric: "auto" });
  if (minutes < 60) return format.format(-minutes, "minute");
  if (minutes < 1440) return format.format(-Math.round(minutes / 60), "hour");
  return format.format(-Math.round(minutes / 1440), "day");
};

const lessonName = (l) => (l.number ? `${l.number}. ${l.title}` : l.title);

const STATES = {
  watching: "Watching",
  captured: "Ready to write",
  queued: "Waiting to be written",
  processing: "Writing notes",
  failed: "No note",
};
const PHASES = { live: "Live", review: "Review", complete: "Complete", problem: "No note" };
/** Live while you watch, Review while the note is made, Complete when it is ready. */
const phaseNode = (l) =>
  h("span", { className: `phase ${l.phase}` }, l.phase === "live" && status.paused ? "Paused" : PHASES[l.phase]);

/** What Review still has to do. */
const leftText = ({ sound, pictures }) =>
  [sound && `${sound} piece${sound === 1 ? "" : "s"} of sound`, pictures && `${pictures} screenshot${pictures === 1 ? "" : "s"}`]
    .filter(Boolean).join(" and ");

const stateText = (l) => STATES[l.state] || (l.edited ? "Edited by you" : "Note ready");

async function picture(id, alt) {
  const response = await fetch(`/api/frames/${id}`, {
    headers: { Authorization: `Bearer ${localStorage.getItem("jotalong-token")}` },
  });
  return response.ok ? h("img", { src: URL.createObjectURL(await response.blob()), alt }) : null;
}

/** Screenshots are shown small, so that the text stays in view. A click shows one in full. */
const frameNode = (id, alt) => {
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

// Side bar

let status = {};
async function refreshSide() {
  const [next, lessons, known] = await Promise.all([api("GET", "status"), api("GET", "lessons"), api("GET", "courses")]);
  const ids = new Map(known.map((c) => [c.name, c.id]));
  status = next;
  $("pause").textContent = status.paused ? "Resume note-taking" : "Pause note-taking";
  $("review").textContent = status.review ? `Daily review (${status.review})` : "Daily review";
  $("edition").textContent = `${status.edition} · version ${status.version}`;
  const courses = Map.groupBy(lessons, (l) => l.course || "Other lessons");
  const entry = (href, label, className = "") => {
    const link = h("a", { href, className }, label);
    if (link.hash === location.hash) link.setAttribute("aria-current", "page");
    return link;
  };
  $("courses").replaceChildren(
    ...[...courses].flatMap(([course, items]) => [
      h("h2", {}, course),
      ids.has(course) && entry(`#/course/${ids.get(course)}`, "Whole course", "guide"),
      ...items
        .toSorted((a, b) => (a.number ?? 1e9) - (b.number ?? 1e9) || a.id - b.id)
        .map((l) => entry(`#/lesson/${l.id}`, lessonName(l))),
    ].filter(Boolean)),
  );
  return lessons;
}

$("pause").onclick = async () => {
  await api("POST", "pause", { paused: !status.paused });
  await route();
};
$("search").onsubmit = (event) => {
  event.preventDefault();
  location.hash = `#/search/${encodeURIComponent($("q").value.trim())}`;
};

// Home

const confirmed = (note) =>
  !note?.edited || confirm("You edited this note. Writing it again replaces your changes. Continue?");

async function home(lessons) {
  const installed = document.documentElement.dataset.jotalongExtension;
  const watching = lessons.find((l) => l.state === "watching");
  const nodes = [h("h1", {}, "Your lessons")];
  if (watching) {
    const { position, transcript, frames } = await api("GET", `lessons/${watching.id}`);
    nodes.push(
      h("section", { className: "now" },
        h("h2", {}, watching.title, " ", phaseNode(watching)),
        h("p", { className: "meta" },
          `${status.paused ? "Paused" : "Taking notes"} at ${clock(position)}` +
            (watching.duration ? ` of ${clock(watching.duration)}` : "") +
            `. ${transcript.length} lines of transcript, ${frames.length} screenshots.`),
        h("div", { className: "bar" },
          button("Write the note now", async () => {
            if (!confirmed(watching)) return;
            await api("POST", `lessons/${watching.id}/write`);
            await route();
          }, "primary"),
          button("Live notes", () => (location.hash = "#/live")),
          button("Open lesson", () => (location.hash = `#/lesson/${watching.id}`)))),
    );
  }
  if (status.activity) nodes.push(h("p", { className: "meta" }, `${status.activity}…`));
  for (const problem of status.errors || []) nodes.push(h("p", { className: "problem" }, problem));
  if (lessons.length === 0 || (installed && !isConnected())) {
    nodes.push(connectCard(installed));
  }
  if (status.review) {
    nodes.push(h("p", { className: "bar" },
      button(`Daily review: ${status.review} question${status.review === 1 ? "" : "s"}`, () => (location.hash = "#/review"))));
  }
  if (lessons.length) {
    nodes.push(
      h("ul", { className: "lessons" },
        ...lessons.slice(0, 30).map((l) =>
          h("li", {},
            h("div", {},
              h("a", { href: `#/lesson/${l.id}` }, lessonName(l)),
              h("p", { className: "meta" }, l.course || "No course")),
            h("p", { className: "meta" },
              phaseNode(l), ` ${l.state === "captured" ? "Ready to write, " : l.edited ? "Edited by you, " : ""}${ago(l.updated)}`)))),
    );
  }
  view.replaceChildren(...nodes);
}

const isConnected = () => ["yes", "already"].includes(document.documentElement.dataset.jotalongPaired);

function connectCard(installed) {
  if (isConnected()) {
    return h("section", { className: "now" },
      h("h2", {}, "This browser is connected"),
      h("p", {}, "Play a lesson and notes begin by themselves. If the JotAlong button shows a red !, connect again."),
      h("div", { className: "bar" }, h("button", { id: "connect-extension", type: "button" }, "Connect again")));
  }
  return h("section", { className: "now" },
    h("h2", {}, installed ? "Connect this browser" : "Add the browser extension"),
    h("p", {}, installed
      ? "The extension is installed. Connect it once, then play any lesson and notes begin by themselves."
      : "The extension notices when you play a lesson. Install it in Chrome, Edge or Brave, then reload this page."),
    installed && h("div", { className: "bar" },
      h("button", { id: "connect-extension", type: "button", className: "primary" }, "Connect")));
}

document.addEventListener("jotalong-extension", () => {
  const paired = document.documentElement.dataset.jotalongPaired;
  if (paired === "yes") {
    toast("Connected. Play a lesson to begin.");
  } else if (paired === "no") toast("The extension could not connect. Open this page from JotAlong and try again.");
  route();
});

// One lesson

let opened = 0; // counts pages, so that an answer or a timer of an earlier page or tab never replaces the current one
let refresh;

/** Look for news every two seconds, and draw the page again only when `news` of the answer has changed. */
function follow(path, shown, news, message, reload) {
  const mine = opened;
  clearTimeout(refresh);
  refresh = setTimeout(async () => {
    const free = () => mine === opened && !document.hidden && !view.querySelector("textarea, form");
    if (free()) {
      try {
        const [now, next] = await Promise.all([api("GET", "status"), api("GET", path)]);
        if (free()) {
          status = now;
          if (news(next) !== news(shown)) return reload();
          message();
        }
      } catch {
        // JotAlong is being started again. Keep looking.
      }
    }
    if (mine === opened) follow(path, shown, news, message, reload);
  }, 2000);
}

/** Without a note, say what is happening and what the person can do about it. */
function whyNoNote({ lesson, transcript, frames }) {
  const heard = `${transcript.length} lines of transcript and ${frames.length} screenshots so far.`;
  const out = [h("p", { className: "lead" }, lesson.message || `${stateText(lesson)}. ${heard}`)];
  if (lesson.state === "watching") {
    out.push(h("p", {}, "The note is written when the video ends, or a few minutes after you stop. To get it now, press Write note."));
  }
  if (!transcript.length) {
    out.push(h("p", { className: "problem" }, "Nothing that was said has arrived yet. Turn captions on in the video player and play it again."));
  }
  for (const problem of status.errors || []) out.push(h("p", { className: "problem" }, problem));
  out.push(reportButton());
  return out;
}

const reportButton = () =>
  h("div", { className: "bar" }, button("Copy a report of the problem", async () => {
    await navigator.clipboard.writeText(await api("GET", "report"));
    toast("Copied. It holds no titles or text from your lessons. Paste it where you ask for help.");
  }));

async function lessonPage(id, tab = "note") {
  const mine = ++opened;
  const data = await api("GET", `lessons/${id}`);
  if (mine !== opened) return;
  const { lesson, note } = data;
  const reload = () => lessonPage(id, tab);
  const body = h("div", { className: tab === "note" ? "note" : "" });

  const write = button(note ? "Write again" : "Write note", async () => {
    if (!confirmed(note)) return;
    await api("POST", `lessons/${id}/write`);
    await reload();
  }, note ? "" : "primary");

  const bar = h("div", { className: "bar" },
    write,
    note?.questions > 0 && button("Test yourself", () => (location.hash = `#/test/lesson/${id}`)),
    note && status.ai && button("Practice task", async () => {
      toast("The model is writing a task. This can take a few minutes, and you can go on meanwhile.");
      const { message } = await api("POST", `lessons/${id}/practice`);
      toast(message || "The task is at the end of the note, under Practice.");
      if (mine === opened) await reload();
    }),
    note && button("Edit", () => editor(`lessons/${id}/note`, note.markdown, body, () => lessonPage(id))),
    note && button("Save to notes app", () => send(`lessons/${id}`)),
    note && button("Anki cards", async () => {
      const cards = await api("GET", `lessons/${id}/anki`);
      h("a", { href: URL.createObjectURL(new Blob([cards])), download: `${lesson.title}.txt` }).click();
    }),
    button("Details", () => details(lesson, body)),
    button("Delete", async () => {
      if (!confirm("Delete this lesson, its transcript and its screenshots from JotAlong? Exported notes stay.")) return;
      await api("DELETE", `lessons/${id}`);
      location.hash = "#/";
    }, "danger"));

  const tabs = { note: "Note", transcript: "Transcript", screenshots: `Screenshots (${data.frames.length})` };
  const tabBar = h("div", { className: "tabs", role: "tablist" },
    ...Object.entries(tabs).map(([key, label]) =>
      h("button", { type: "button", role: "tab", "aria-selected": String(key === tab), onclick: () => lessonPage(id, key) }, label)));

  if (tab === "note") {
    if (note) body.append(render(note.markdown, frameNode));
    else body.append(...whyNoNote(data));
  } else if (tab === "transcript") {
    body.append(correctionBox(reload));
    body.append(data.transcript.length
      ? h("ul", { className: "lines" }, ...data.transcript.map((l) => h("li", {}, h("span", {}, clock(l.t)), h("span", {}, l.text))))
      : h("p", { className: "lead" }, "No speech was captured for this lesson."));
  } else {
    body.append(h("div", { className: "shots" },
      ...data.frames.map((f) => h("figure", {}, frameNode(f.id, f.text.slice(0, 200) || "Screenshot"),
        h("figcaption", {}, clock(f.t), " ", deleteShot(f, reload))))));
  }

  const busy = ["queued", "processing"].includes(lesson.state);
  const line = h("p", { className: "meta" });
  const message = () => {
    const left = lesson.phase === "review" && leftText(data.waiting);
    line.replaceChildren(phaseNode(lesson), " ", [
      lesson.course, busy ? status.activity || STATES[lesson.state] : lesson.message, left && `Still to read: ${left}`,
    ].filter(Boolean).join(". "));
  };
  message();
  view.replaceChildren(
    ...(note ? [] : [h("h1", {}, lesson.title)]),
    line, bar, tabBar,
    ...(tab === "note" && note && !busy ? [lookBar(id, note, reload)] : []),
    body,
  );
  // While a video plays, its transcript grows all the time. That is only news on the tab that shows it.
  const news = (d) => JSON.stringify([
    d.lesson.phase, d.lesson.state, d.lesson.message, d.lesson.phase === "review" && d.waiting, d.lesson.title, d.lesson.course, d.note,
    !d.note && [d.transcript.length > 0, d.lesson.state === "watching" && d.frames.length],
    tab === "transcript" && d.transcript, tab === "screenshots" && d.frames,
  ]);
  follow(`lessons/${id}`, data, news, message, reload);
}

function deleteShot(frame, reload) {
  const node = button("Delete", async () => {
    if (!confirm("Delete this screenshot and take it out of the note? Text and code read from it stay until you press Write again. " +
      "A copy that is already in your notes folder stays there.")) return;
    const { message } = await api("DELETE", `frames/${frame.id}`);
    toast(message || "Screenshot deleted.");
    await reload();
  });
  node.className = "small";
  node.setAttribute("aria-label", `Delete the screenshot at ${clock(frame.t)}`);
  return node;
}

/** Correct a word that captions or speech recognition got wrong, in all lessons at once. */
function correctionBox(reload) {
  const wrong = h("input", { required: true, minLength: 2, maxLength: 100, autocomplete: "off" });
  const right = h("input", { required: true, maxLength: 100, autocomplete: "off" });
  const known = h("ul", { className: "corrections" });
  const tell = ({ found, lessons, kept }) => toast(
    `Found in ${found} lesson${found === 1 ? "" : "s"}. ` +
    (lessons ? `${lessons} note${lessons === 1 ? " is" : "s are"} being brought up to date.` : "") +
    (kept ? ` ${kept} that you edited ${kept === 1 ? "was" : "were"} left alone.` : ""));
  const box = h("details", { className: "fix" },
    h("summary", {}, "Fix a misheard word"),
    h("form", {
      onsubmit: async (event) => {
        event.preventDefault();
        try {
          tell(await api("POST", "corrections", { wrong: wrong.value, right: right.value }));
          await reload();
        } catch (error) {
          toast(error.message);
        }
      },
    },
    field("It says", wrong), field("It should say", right), h("button", { className: "primary" }, "Fix everywhere")),
    h("small", {}, "It is corrected in every lesson, also in new ones. Notes that you edited are left alone."), known);
  box.ontoggle = async () => {
    if (!box.open || known.children.length) return;
    known.replaceChildren(...(await api("GET", "corrections")).map((c) =>
      h("li", {}, `${c.wrong} → ${c.right} `, button("Remove", async () => {
        tell(await api("DELETE", `corrections/${c.id}`));
        await reload();
      }))));
  };
  return box;
}

/** Change how a note looks. It is printed again from what is stored, so this does not start the AI model. */
function lookBar(id, note, reload) {
  const length = h("select", { id: "look-length" },
    ...[["short", "Short"], ["full", "Full"]].map(([value, label]) =>
      h("option", { value, selected: value === note.look.length }, label)));
  const times = h("input", { id: "look-times", type: "checkbox", checked: note.look.timestamps });
  const change = async () => {
    if (note.edited && !confirm("You edited this note. Changing how it looks replaces your changes. Continue?")) return reload();
    try {
      const { message } = await api("POST", `lessons/${id}/look`, { length: length.value, timestamps: times.checked });
      if (message) toast(message);
    } catch (error) {
      toast(error.message);
    }
    await reload();
  };
  length.onchange = times.onchange = change;
  return h("div", { className: "look" },
    h("label", { for: "look-length" }, "Length"), length,
    h("span", { className: "check" }, times, h("label", { for: "look-times" }, "Timestamps")),
    note.older && h("span", { className: "meta" }, "An earlier version of JotAlong wrote this note. Write again uses the newer rules."));
}

/** Questions one at a time. Those you did not know come back until you do. */
async function testPage(kind, id) {
  const mine = ++opened;
  const daily = kind === "review" || kind === "weak";
  const { title, questions, next } = kind === "weak"
    ? { title: "Weak spots", questions: (await api("GET", "weak")).flatMap((s) => s.questions) }
    : await api("GET", daily ? "review" : `${kind}s/${id}/questions`);
  if (mine !== opened) return;
  const back = kind === "weak" ? "#/weak" : daily ? "#/" : `#/${kind}/${id}`;
  // Only the first try of each question counts for the day it comes back.
  const remember = (q, knew) => {
    if (q.counted) return;
    q.counted = true;
    api("POST", "review", { lesson: q.lesson, question: q.question, known: knew }).catch((error) => toast(error.message));
  };
  let queue = questions.map((q) => ({ ...q, order: Math.random() })).sort((a, b) => a.order - b.order);
  let known = 0;
  const first = new Set();
  const card = h("section", { className: "now quiz" });
  card.setAttribute("aria-live", "polite");
  const count = h("p", { className: "meta" });
  const ask = () => {
    count.textContent = `${known} of ${questions.length} known`;
    if (!queue.length) {
      const again = first.size;
      card.replaceChildren(
        h("h2", {}, questions.length ? "You know them all" : daily ? "Nothing to review today" : "No questions yet"),
        h("p", {}, questions.length
          ? (again ? `${again} of ${questions.length} needed another try.` : "Every answer was right the first time.") +
            " The questions come back in Daily review: tomorrow at first, later after days and weeks."
          : daily && next ? `The next questions are due on ${new Date(`${next}T12:00`).toLocaleDateString("en-GB", { weekday: "long", day: "numeric", month: "long" })}.`
          : "Questions come with a note. Write the note first."),
        h("div", { className: "bar" },
          questions.length > 0 && button(kind === "review" ? "More questions" : "Start again", () => testPage(kind, id), "primary"),
          h("a", { href: back }, kind === "weak" ? "Back to your weak spots" : daily ? "Back to your lessons" : "Back to the notes")));
      return;
    }
    const [q, ...rest] = queue;
    const answer = h("p", { hidden: true }, q.answer, h("br"), h("small", {}, h("a", { href: `#/lesson/${q.lesson}` }, q.title)));
    const rate = h("div", { className: "bar", hidden: true },
      button("I knew it", () => {
        remember(q, true);
        known += 1;
        queue = rest;
        ask();
      }, "primary"),
      button("Ask me again", () => {
        remember(q, false);
        first.add(q);
        queue = [...rest, q];
        ask();
      }));
    const show = h("div", { className: "bar" }, button("Show the answer", () => {
      answer.hidden = rate.hidden = false;
      show.hidden = true;
      rate.querySelector("button").focus();
    }, "primary"));
    card.replaceChildren(h("h2", {}, q.question), answer, show, rate);
    show.querySelector("button").focus();
  };
  view.replaceChildren(
    h("h1", {}, kind === "review" ? "Daily review" : "Test yourself"),
    h("p", { className: "lead" }, h("a", { href: back }, title), ". Say the answer to yourself first, then look."),
    count, card);
  ask();
}

/** Topics whose questions were missed, with the place in the lesson that explains them. */
async function weakPage() {
  const mine = ++opened;
  const spots = await api("GET", "weak");
  if (mine !== opened) return;
  view.replaceChildren(
    h("h1", {}, "Weak spots"),
    h("p", { className: "lead" }, spots.length
      ? "Questions you missed, by topic. One leaves this page when you know it twice in a row in Daily review."
      : "Nothing here. When you press Ask me again on a question, or miss one in a mock exam, its topic appears here."),
    ...(spots.length ? [h("div", { className: "bar" }, button("Practise these", () => (location.hash = "#/test/weak"), "primary"))] : []),
    h("div", { className: "library" }, ...spots.map((s) => h("section", {},
      h("h2", {}, s.topic),
      h("p", { className: "meta" }, `Missed ${s.missed} time${s.missed === 1 ? "" : "s"}`),
      ...s.questions.map((q) => h("details", {}, h("summary", {}, q.question),
        h("p", {}, q.answer, h("br"), h("small", {}, placeNode(q)))))))));
}

/** A timed exam. Every question asks which term belongs to a definition from the notes. */
async function mockPage(id) {
  const mine = ++opened;
  const size = h("select", {}, ...[10, 20, 40, 90].map((n) => h("option", { value: n, selected: n === 20 }, `${n} questions, ${n} minutes`)));
  const start = async () => {
    const { questions } = await api("GET", `exams/${id}/mock?count=${size.value}`);
    if (mine !== opened) return;
    if (questions.length < 5) {
      throw new Error("There are not enough notes on this exam yet. It needs lessons with at least five key concepts.");
    }
    run(questions);
  };
  view.replaceChildren(
    h("h1", {}, "Mock exam"),
    h("p", { className: "lead" }, "Pick the term that fits each definition. The questions come from your own notes, so this tests what you have covered, not the whole exam."),
    field("Length", size),
    h("div", { className: "bar" }, button("Start", start, "primary"), h("a", { href: `#/exam/${id}` }, "Back to the exam")));

  function run(questions) {
    const end = Date.now() + questions.length * 60000;
    const chosen = questions.map(() => null);
    let at = 0;
    const left = h("p", { className: "meta" });
    const card = h("section", { className: "now quiz" });
    const tell = () => {
      if (mine !== opened) return clearInterval(tick);
      const seconds = Math.max(0, Math.round((end - Date.now()) / 1000));
      left.textContent = `Question ${at + 1} of ${questions.length}. ${clock(seconds)} left.`;
      if (!seconds) finish();
    };
    const tick = setInterval(tell, 250);
    const show = () => {
      const q = questions[at];
      const go = (step) => {
        at += step;
        show();
      };
      card.replaceChildren(
        h("p", { className: "meta" }, q.section),
        h("h2", {}, q.question),
        h("div", { className: "options", role: "radiogroup" }, ...q.options.map((text, n) =>
          h("label", {}, h("input", { type: "radio", name: "option", checked: chosen[at] === n, onchange: () => (chosen[at] = n) }), text))),
        h("div", { className: "bar" },
          at > 0 && button("Back", () => go(-1)),
          at < questions.length - 1 && button("Next", () => go(1), "primary"),
          button("Finish", () => {
            const open = chosen.filter((c) => c === null).length;
            if (!open || confirm(`${open} question${open === 1 ? " has" : "s have"} no answer yet. Finish anyway?`)) finish();
          }, at === questions.length - 1 ? "primary" : "")));
      tell();
    };
    const finish = () => {
      clearInterval(tick);
      const right = questions.map((q, n) => chosen[n] === q.answer);
      questions.forEach((q, n) => {
        if (q.card && chosen[n] !== null) api("POST", "review", { lesson: q.lesson, question: q.card, known: right[n] }).catch(() => {});
      });
      const score = (list) => `${list.filter((n) => right[n]).length} of ${list.length}`;
      const all = questions.map((_, n) => n);
      const wrong = all.filter((n) => !right[n]);
      view.replaceChildren(
        h("h1", {}, `${Math.round((100 * (all.length - wrong.length)) / all.length)}% right`),
        h("p", { className: "lead" }, `${score(all)} questions from your own notes. The real exam asks more, and differently.`),
        h("div", { className: "table" }, h("table", {}, h("tbody", {}, ...[...Map.groupBy(all, (n) => questions[n].section)].map(([name, list]) =>
          h("tr", {}, h("td", {}, name || "All objectives"), h("td", {}, score(list))))))),
        h("div", { className: "bar" }, button("Another mock exam", () => mockPage(id), "primary"), h("a", { href: `#/exam/${id}` }, "Back to the exam")),
        ...(wrong.length ? [h("h2", {}, "What to look at again")] : []),
        h("div", { className: "library" }, ...wrong.map((n) => {
          const q = questions[n];
          return h("section", {}, h("p", {}, q.question),
            h("p", {}, h("strong", {}, q.options[q.answer]), chosen[n] === null ? ". You gave no answer." : `. You chose ${q.options[chosen[n]]}.`),
            h("p", {}, h("small", {}, placeNode(q))));
        })));
      window.scrollTo(0, 0);
    };
    view.replaceChildren(h("h1", {}, "Mock exam"), left, card);
    show();
  }
}

/** Export a lesson or a course guide to the notes app. */
async function send(path, force = false) {
  const result = await api("POST", `${path}/export?force=${force}`);
  if (result.status === "kept") {
    if (confirm(`${result.message}\n\nReplace it anyway? A backup of your version is kept.`)) await send(path, true);
    return;
  }
  toast(result.status === "unchanged" ? "Already up to date." : `Saved to ${result.target}`);
  if (result.open_url) location.href = result.open_url;
}

function editor(path, markdown, body, done) {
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

const field = (label, input, help) => {
  input.id ||= `f-${label.replace(/\W+/g, "-").toLowerCase()}`;
  return h("div", { className: "field" }, h("label", { for: input.id }, label), input, help && h("small", {}, help));
};

function details(lesson, body) {
  const title = h("input", { value: lesson.title, required: true });
  const course = h("input", { value: lesson.course });
  const number = h("input", { type: "number", min: 0, max: 9999, value: lesson.number ?? "" });
  body.replaceChildren(
    h("form", {
      onsubmit: async (event) => {
        event.preventDefault();
        try {
          await api("PATCH", `lessons/${lesson.id}`, {
            title: title.value, course: course.value, number: number.value === "" ? null : Number(number.value),
          });
        } catch (error) {
          return toast(error.message);
        }
        toast("Saved. Choose Save to notes app to rename the exported note.");
        await route();
      },
    },
    h("fieldset", {},
      h("legend", {}, "Lesson details"),
      field("Title", title),
      field("Course", course, "Lessons of one course share a folder."),
      field("Lesson number", number, "Leave empty if the course does not number its lessons."),
      h("div", {}, h("button", { className: "primary" }, "Save details")))));
}

// A whole course

async function coursePage(id) {
  const mine = ++opened;
  const course = await api("GET", `courses/${id}`);
  if (mine !== opened) return;
  const { guide } = course;
  const busy = ["queued", "processing"].includes(guide?.state);
  const written = guide?.markdown;
  const body = h("div", { className: "note" });
  if (written) body.append(render(guide.markdown, frameNode));
  else {
    body.append(h("p", { className: "lead" }, course.notes
      ? "A course guide joins the notes of all lessons: concepts, commands, files, diagrams, takeaways and questions. " +
        "It is optional, and is not a file in your notes app unless you save it there."
      : "Write the note of at least one lesson first."));
  }
  const line = h("p", { className: "meta" });
  const message = () => {
    line.textContent = busy ? `${status.activity || "Waiting to be written"}…` : guide?.message || "";
  };
  message();
  view.replaceChildren(
    ...(written ? [] : [h("h1", {}, course.name)]),
    line,
    h("div", { className: "bar" },
      course.notes > 0 && button(written ? "Write again" : "Write course guide", async () => {
        if (guide?.edited && !confirm("You edited this guide. Writing it again replaces your changes. Continue?")) return;
        await api("POST", `courses/${id}/guide`);
        await coursePage(id);
      }, written ? "" : "primary"),
      course.notes > 0 && button("Test yourself", () => (location.hash = `#/test/course/${id}`)),
      written && button("Edit", () => editor(`courses/${id}/guide`, guide.markdown, body, () => coursePage(id))),
      written && button("Save to notes app", () => send(`courses/${id}`))),
    body,
  );
  follow(`courses/${id}`, course, JSON.stringify, message, () => coursePage(id));
}

// Library: everything learned, over all courses

const placeNode = (p) =>
  h("span", {},
    h("a", { href: `#/lesson/${p.lesson}` }, [p.course, p.title].filter(Boolean).join(": ")),
    p.t === null ? "" : " at ",
    p.t === null ? "" : p.link ? h("a", { href: p.link, target: "_blank", rel: "noreferrer" }, clock(p.t)) : clock(p.t));

const block = (code) => render(`\`\`\`\`\`\`\n${code}\n\`\`\`\`\`\``);

const LIBRARY = {
  concepts: {
    label: "Concepts",
    text: (x) => [x.term, ...x.explained.map((e) => e.text)],
    node: (x) => [h("h2", {}, x.term), ...x.explained.map((e) =>
      h("p", {}, e.text, e.origin === "extra" ? h("em", {}, " (added by AI)") : "", h("br"), h("small", {}, placeNode(e))))],
  },
  commands: {
    label: "Commands",
    text: (x) => [x.code, x.said, x.explanation],
    node: (x) => [
      x.careful && h("p", { className: "problem" }, x.careful),
      block(x.code),
      x.said && h("p", {}, h("em", {}, "Said in the lesson: "), x.said),
      x.explanation && h("p", {}, h("em", {}, "Added by AI: "), x.explanation),
      h("p", {}, h("small", {}, x.origin === "said" ? "Heard, so check the spelling. " : "", ...x.shown.map(placeNode))),
    ],
  },
  files: {
    label: "Scripts and configuration",
    text: (x) => [x.name, x.lang, x.code],
    node: (x) => [
      h("h2", {}, x.name || x.lang),
      x.careful && h("p", { className: "problem" }, x.careful),
      block(x.code),
      x.problem && h("p", { className: "problem" }, x.problem),
      h("p", {}, h("small", {}, ...x.shown.map(placeNode))),
    ],
  },
};

async function libraryPage(tab) {
  const all = await api("GET", "library");
  const { text, node } = LIBRARY[tab];
  const items = all[tab];
  const list = h("div", { className: "library" });
  const filter = h("input", { type: "search", placeholder: "Filter", autocomplete: "off" });
  filter.setAttribute("aria-label", "Filter this list");
  const show = () => {
    const wanted = filter.value.toLowerCase().split(/\s+/).filter(Boolean);
    const found = items.filter((x) => {
      const words = text(x).join(" ").toLowerCase();
      return wanted.every((w) => words.includes(w));
    });
    list.replaceChildren(
      ...found.slice(0, 200).map((x) => h("section", {}, ...node(x).filter(Boolean))),
      ...(found.length > 200 ? [h("p", { className: "lead" }, `${found.length - 200} more. Filter to find them.`)] : []),
      ...(found.length ? [] : [h("p", { className: "lead" }, items.length ? "Nothing matches." : "Nothing here yet. It fills as you take notes.")]));
  };
  filter.oninput = show;
  show();
  view.replaceChildren(
    h("h1", {}, "Library"),
    h("p", { className: "lead" }, "Everything your lessons explained and showed, with the place it comes from."),
    h("div", { className: "tabs" }, ...Object.entries(LIBRARY).map(([key, { label }]) => {
      const link = h("a", { href: `#/library/${key}` }, `${label} (${all[key].length})`);
      if (key === tab) link.setAttribute("aria-current", "page");
      return link;
    })),
    filter, list,
  );
}

// Exams

async function examsPage() {
  const mine = ++opened;
  const { exams, built_in } = await api("GET", "exams");
  if (mine !== opened) return;
  const choice = h("select", {}, ...built_in.map((e) => h("option", { value: e.key }, e.name)), h("option", { value: "" }, "Another exam"));
  const name = h("input", { placeholder: "AWS Solutions Architect Associate" });
  const list = h("textarea", { rows: 8, placeholder: "# Domain 1\nFirst objective\nSecond objective" });
  const own = h("div", { className: "exam-add" },
    field("Name of the exam", name),
    field("Objectives, one on each line", list, "Copy them from the official exam guide. A line that starts with # is a heading."));
  const show = () => (own.hidden = choice.value !== "");
  choice.onchange = show;
  show();
  view.replaceChildren(
    h("h1", {}, "Exams"),
    h("p", { className: "lead" }, "See which objectives your notes cover, and what is still missing."),
    exams.length > 0 && h("ul", { className: "lessons" }, ...exams.map((e) =>
      h("li", {}, h("div", {}, h("a", { href: `#/exam/${e.id}` }, e.name)),
        h("p", { className: "meta" }, `Notes on ${e.with_notes} of ${e.total}, ${e.done} ticked`)))) || "",
    h("div", { className: "exam-add" },
      h("h2", {}, "Add an exam"),
      field("Exam", choice), own,
      h("div", {}, button("Add", async () => {
        const { id } = await api("POST", "exams", choice.value ? { built_in: choice.value } : { name: name.value, text: list.value });
        location.hash = `#/exam/${id}`;
      }, "primary"))));
}

async function examPage(id) {
  const mine = ++opened;
  const exam = await api("GET", `exams/${id}`);
  if (mine !== opened) return;
  const covered = exam.objectives.filter((o) => o.lessons.length).length;
  const count = h("p", {});
  const tell = () => {
    const done = exam.objectives.filter((o) => o.done).length;
    count.textContent = `You have notes on ${covered} of ${exam.objectives.length} objectives, and ticked ${done}.`;
  };
  tell();
  const bar = h("progress", { max: exam.objectives.length, value: covered });
  bar.setAttribute("aria-label", "Objectives with notes");
  const only = h("input", { type: "checkbox", id: "only-missing" });
  const sections = h("div");
  const row = (o, n) => {
    const tick = h("input", { type: "checkbox", checked: o.done, id: `objective-${n}` });
    tick.onchange = async () => {
      try {
        await api("PUT", `exams/${id}/done`, { objective: o.text, done: tick.checked });
        o.done = tick.checked;
        tell();
      } catch (error) {
        tick.checked = o.done;
        toast(error.message);
      }
    };
    return h("li", {}, tick, h("label", { for: tick.id }, o.text),
      h("p", { className: o.lessons.length ? "meta" : "meta problem" },
        ...(o.lessons.length
          ? o.lessons.flatMap((l, i) => [i ? ", " : "", h("a", { href: `#/lesson/${l.id}` }, l.title)])
          : ["No notes yet"])));
  };
  const draw = () => {
    const shown = exam.objectives.map((o, n) => [o, n]).filter(([o]) => !only.checked || (!o.lessons.length && !o.done));
    sections.replaceChildren(
      ...[...Map.groupBy(shown, ([o]) => o.section)].flatMap(([section, items]) => [
        section ? h("h2", {}, section) : "",
        h("ul", { className: "objectives" }, ...items.map(([o, n]) => row(o, n)))]),
      ...(shown.length ? [] : [h("p", { className: "lead" }, "Nothing is missing.")]));
  };
  only.onchange = draw;
  draw();
  view.replaceChildren(
    h("h1", {}, exam.name), count, bar,
    h("p", { className: "meta" },
      "Lessons are matched by their words, so check them. A note does not mean that you know it: tick an objective when you do. ",
      exam.source),
    h("div", { className: "bar" },
      button("Mock exam", () => (location.hash = `#/mock/${id}`), "primary"),
      h("span", { className: "check" }, only, h("label", { for: "only-missing" }, "Only what is missing")),
      button("Remove this exam", async () => {
        if (!confirm("Remove this exam and its ticks? Your notes stay.")) return;
        await api("DELETE", `exams/${id}`);
        location.hash = "#/exams";
      }, "danger")),
    sections);
}

// Search

const FOUND = { transcript: "Said", code: "Code", screen: "On screen" };

async function search(query) {
  $("q").value = query;
  const found = query ? await api("GET", `search?q=${encodeURIComponent(query)}`) : [];
  const snippet = (text) =>
    text.split(/(\u0001.*?\u0002)/s).map((part) =>
      part.startsWith("\u0001") ? h("mark", {}, part.slice(1, -1)) : part.replace(/[#*>`]+/g, ""));
  view.replaceChildren(
    h("h1", {}, query ? `Results for “${query}”` : "Search"),
    found.length
      ? h("ul", { className: "lessons" },
          ...found.map((r) =>
            h("li", {},
              h("div", {}, h("a", { href: `#/lesson/${r.lesson_id}` }, r.title), h("p", {}, ...snippet(r.snippet))),
              h("p", { className: "meta" }, FOUND[r.kind] ? `${FOUND[r.kind]} at ${clock(r.t)}` : "In the note"))))
      : h("p", { className: "lead" }, "Nothing found. Search looks at your notes, at everything said, and at code and text on screen."));
}

// Ask your notes

const KINDS = { concept: "Definition", point: "In the note", code: "Command", said: "Said" };

async function askPage(question) {
  const mine = ++opened;
  const input = h("input", { type: "search", value: question, required: true, maxLength: 500, autocomplete: "off",
    placeholder: "What is the difference between a NodePort and a LoadBalancer?" });
  input.setAttribute("aria-label", "Your question");
  const answer = h("div", { role: "status" });
  const list = h("div", { className: "library" });
  view.replaceChildren(
    h("h1", {}, "Ask your notes"),
    h("p", { className: "lead" }, status.ai
      ? "The AI model answers from your own lessons only, and shows which ones."
      : "Shows the parts of your lessons that are closest to your question. With AI, a model also writes an answer from them."),
    h("form", {
      className: "ask",
      onsubmit: (event) => {
        event.preventDefault();
        const next = `#/ask/${encodeURIComponent(input.value.trim())}`;
        if (next === location.hash) askPage(input.value.trim());
        else location.hash = next;
      },
    }, input, h("button", { className: "primary" }, "Ask")),
    answer, list);
  if (!question) return input.focus();
  const { found } = await api("POST", "ask", { question });
  if (mine !== opened) return;
  const show = (used = []) => list.replaceChildren(
    ...(found.length ? [h("h2", {}, used.length ? "From your lessons" : "Closest parts of your lessons")] : []),
    ...found.map((p, n) => h("section", { className: used.length && !used.includes(n + 1) ? "minor" : "" },
      h("p", {}, ...p.text.split("\n").flatMap((line, i) => (i ? [h("br"), line] : [p.kind === "code" ? h("code", {}, line) : line])),
        p.added && h("em", {}, " (added by AI)")),
      h("p", {}, h("small", {}, `${used.includes(n + 1) ? `[${n + 1}] ` : ""}${KINDS[p.kind]}: `, placeNode(p))))));
  show();
  if (!found.length) {
    return answer.replaceChildren(h("p", {}, "Your lessons do not seem to cover this. Try the words that the lesson used."));
  }
  if (!status.ai) return;
  answer.replaceChildren(h("p", { className: "meta" }, "The model is reading these parts…"));
  try {
    const reply = await api("POST", "ask", { question, answer: true });
    if (mine !== opened) return;
    if (reply.answer) {
      answer.replaceChildren(h("section", { className: "now" }, h("p", {}, reply.answer),
        h("p", { className: "meta" }, `Written by AI from ${reply.used.map((n) => `[${n}]`).join(" ")} below. Check what matters.`)));
      show(reply.used);
    } else {
      answer.replaceChildren(h("p", { className: "meta" }, reply.problem || "The model found no answer that your notes back. These parts are the closest."));
    }
  } catch (error) {
    if (mine === opened) answer.replaceChildren(h("p", { className: "problem" }, error.message));
  }
}

// Beside the video: what the notes say so far

async function livePage() {
  const mine = ++opened;
  const title = h("h1", {}, "Live notes");
  const place = h("p", { className: "meta", role: "status" });
  const lines = h("ul", { className: "lines live-lines" });
  const notes = h("div", { className: "note" });
  const text = h("input", { id: "live-note", autocomplete: "off", maxLength: 5000, required: true });
  let lesson, data, drawn = "", seen = "", nextDraft = 0;
  const mark = async (t, kind, words = "") => {
    await api("POST", `capture/${lesson.id}/mark`, { t, kind, text: words });
    nextDraft = 0;
    await look();
  };
  const here = () => data.position;
  const tools = h("div", { hidden: true },
    h("div", { className: "bar" }, button("Mark this moment", () => mark(here(), "important"), "primary")),
    h("form", {
      className: "ask",
      onsubmit: async (event) => {
        event.preventDefault();
        try {
          await mark(here(), "note", text.value.trim());
          text.value = "";
        } catch (error) {
          toast(error.message);
        }
      },
    }, text, h("button", {}, "Add")),
    h("h2", {}, "Just said"), lines);
  text.setAttribute("aria-label", "Add your own note at this moment");
  text.placeholder = "Your own note";
  view.replaceChildren(title, place, tools, notes);

  const star = (l) => {
    const known = data.marks.find((m) => m.kind === "important" && Math.abs(m.t - l.t) < 0.5);
    const node = button(known ? "★" : "☆", async () => {
      if (!known) return mark(l.t, "important");
      await api("DELETE", `lessons/${lesson.id}/marks/${known.id}`);
      nextDraft = 0;
      await look();
    }, "star");
    node.setAttribute("aria-label", known ? "Remove the star" : "Star this line");
    node.setAttribute("aria-pressed", String(Boolean(known)));
    return node;
  };

  async function look() {
    const lessons = await api("GET", "lessons");
    const now = lessons.filter((l) => l.state === "watching").sort((a, b) => b.updated.localeCompare(a.updated))[0];
    if (mine !== opened) return;
    if (!now) {
      tools.hidden = true;
      const last = lesson && lessons.find((l) => l.id === lesson.id);
      if (!last) {
        place.textContent = "No lesson is playing. Start a video, and its notes appear here.";
        return;
      }
      const over = await api("GET", `lessons/${last.id}`);
      if (mine !== opened) return;
      const text = {
        review: `The video ended. ${leftText(over.waiting) ? `Still to read: ${leftText(over.waiting)}` : "Your notes are being put in order"}.`,
        complete: "These are your final notes.",
        problem: last.message,
      }[last.phase];
      place.replaceChildren(phaseNode(last), ` ${text} `, h("a", { href: `#/lesson/${last.id}` }, "Open the note"));
      if (last.phase === "complete" && over.note && drawn !== over.note.markdown) {
        drawn = over.note.markdown;
        notes.replaceChildren(render(drawn.replace(/^# .*\n/, ""), frameNode)); // the title stands above it already
      }
      return;
    }
    if (now.id !== lesson?.id) {
      drawn = seen = "";
      nextDraft = 0;
      notes.replaceChildren();
    }
    lesson = now;
    data = await api("GET", `lessons/${lesson.id}`);
    if (mine !== opened) return;
    title.textContent = lesson.title;
    tools.hidden = false;
    place.replaceChildren(phaseNode(lesson), ` ${clock(data.position)}${lesson.duration ? ` of ${clock(lesson.duration)}` : ""}. ` +
      (data.transcript.length ? "These notes grow while you watch. The final ones are written at the end." : "Nothing that was said has arrived yet. Turn captions on in the player."));
    const recent = data.transcript.filter((l) => l.t <= here() + 1).slice(-4).reverse();
    const state = JSON.stringify([recent, data.marks]);
    if (state !== seen) {
      seen = state;
      lines.replaceChildren(...recent.map((l) => h("li", {}, star(l), h("span", {}, l.text))));
    }
    if (Date.now() < nextDraft) return;
    const asked = Date.now();
    nextDraft = asked + 10000;
    const { markdown } = await api("GET", `lessons/${lesson.id}/draft`);
    nextDraft = Math.max(nextDraft, Date.now() + 10 * (Date.now() - asked)); // a long lesson takes longer
    if (mine !== opened || markdown === drawn) return;
    drawn = markdown;
    notes.replaceChildren(...(markdown ? [render(markdown, frameNode)] : []));
  }

  const again = async () => {
    if (mine !== opened) return;
    try {
      if (!document.hidden) await look();
    } catch (error) {
      if (error instanceof NoKey) return route();
      place.textContent = error.message;
    }
    if (mine === opened) setTimeout(again, 2000);
  };
  await again();
}

// Settings

async function settingsPage() {
  const { values, notes_dir, vaults, data_dir } = await api("GET", "settings");
  const inputs = {};
  const pick = h("input", { type: "file", accept: ".zip", hidden: true, onchange: async () => {
    const [file] = pick.files;
    pick.value = "";
    if (!file || !confirm(`Go back to ${file.name}? It replaces all lessons and notes in JotAlong when you start it the next time. What is here now is kept in the backups folder.`)) return;
    const response = await fetch("/api/restore", { method: "POST", body: file, headers: { Authorization: `Bearer ${localStorage.getItem("jotalong-token") || ""}` } });
    const answer = await response.json().catch(() => ({}));
    toast(response.ok ? "The backup is ready. Close JotAlong and start it again to use it." : answer.detail || "That did not work.");
  } });
  pick.setAttribute("aria-label", "Backup file");
  const use = (key, input) => ((inputs[key] = input), (input.id = `s-${key}`), input);
  const text = (key, props = {}) => use(key, h("input", { value: values[key], ...props }));
  const check = (key, label, help) =>
    h("div", { className: "field" },
      h("div", { className: "check" }, use(key, h("input", { type: "checkbox", checked: values[key] })), h("label", { for: `s-${key}` }, label)),
      help && h("small", {}, help));
  const choose = (key, options) =>
    use(key, h("select", { value: values[key] }, ...options.map(([value, label, disabled = false]) =>
      h("option", { value, disabled, selected: value === values[key] }, label))));
  const plugins = (items) => [
    ["auto", "Automatic"],
    ...items.map((p) => [p.name, p.available ? p.name : `${p.name} (not installed)`, !p.available]),
    ["off", "Off"],
  ];
  const ai = status.engines.some((e) => e.uses_ai);

  const only = {
    markdown: [field("Notes folder", text("notes_dir", { placeholder: notes_dir }), "Leave empty to use the folder shown.")],
    obsidian: [
      field("Obsidian vault", text("obsidian_vault", { placeholder: vaults[0] || "/path/to/your/vault" }),
        vaults.length ? `Found on this computer: ${vaults.join(", ")}` : "The folder that Obsidian opens."),
      check("link_own_notes", "Link to my own notes",
        "When a note of yours is named after something in the lesson, such as Phishing, the new note links to it. Your notes are not changed."),
    ],
    logseq: [field("Logseq graph folder", text("logseq_graph"), "File graphs only. Database graphs are not supported yet.")],
    joplin: [
      field("Joplin address", text("joplin_url")),
      field("Joplin token", text("joplin_token", { type: "password" }), "In Joplin: Settings, Web Clipper, turn on the service and copy the token."),
    ],
  };
  const groups = Object.entries(only).map(([name, fields]) => [name, h("div", { className: "field" }, ...fields)]);
  const destination = choose("destination", status.exporters.map((e) => [e.name, e.label]));
  const showDestination = () => groups.forEach(([name, node]) => (node.hidden = name !== destination.value));
  destination.onchange = showDestination;
  if (!values.obsidian_vault && vaults.length === 1) inputs.obsidian_vault.value = vaults[0];

  const save = async () => {
    const changes = {};
    for (const [key, input] of Object.entries(inputs)) {
      changes[key] = input.type === "checkbox" ? input.checked : typeof values[key] === "number" ? Number(input.value) : input.value.trim();
    }
    await api("PUT", "settings", changes);
  };
  const test = (group, label) => {
    // The answer can say what to enter instead, so it stays on the page.
    const answer = h("p", { role: "status" });
    const work = async () => {
      answer.textContent = "Checking…";
      try {
        await save();
        const { ok, message, example, missing, instead } = await api("POST", `check/${group}`);
        answer.className = ok ? "" : "problem";
        answer.textContent = message || (ok ? "Saved. This works." : "This does not work yet.");
        if (example) answer.append(h("br"), "A note goes to ", h("code", {}, example));
        if (missing) {
          const them = missing === 1 ? "it" : "them";
          answer.append(h("br"), `${missing} of your notes ${missing === 1 ? "is" : "are"} not there yet. `,
            button(`Save ${them} there now`, async () => {
              const { saved, problem } = await api("POST", "save-missing");
              answer.textContent = `${saved} note${saved === 1 ? "" : "s"} saved. ${problem}`;
            }));
        }
        if (Object.keys(instead || {}).length) {
          answer.append(h("br"), button("Use these settings", async () => {
            for (const [key, value] of Object.entries(instead)) inputs[key].value = value;
            await work();
          }, "primary"));
        }
      } catch (error) {
        answer.textContent = "";
        throw error;
      }
    };
    return h("div", {}, button(label, work), answer);
  };

  const form = h("form", {
    onsubmit: async (event) => {
      event.preventDefault();
      try {
        await save();
        toast("Settings saved.");
        await refreshSide();
      } catch (error) {
        toast(error.message);
      }
    },
  },
  h("fieldset", {},
    h("legend", {}, "How notes are written"),
    ai && field("Write notes", choose("engine", status.engines.map((e) => [e.name, e.label])),
      "Without AI, fixed rules pick and sort what was said. With AI, the model below explains it. If the model is unavailable, the note is written without AI."),
    field("Template", choose("template", status.templates.map((t) => [t.name, t.name[0].toUpperCase() + t.name.slice(1)])),
      status.templates.map((t) => `${t.name}: ${t.description}`).join(" ")),
    field("Length", choose("note_length", [["short", "Short: every fact once, for learning"], ["full", "Full: everything, for looking things up"]]),
      "You can switch a single note on its page. The full version is always kept."),
    check("timestamps", "Show timestamps",
      "Times in the video that you can click. Without them, notes are cleaner."),
    field("Screenshot size", choose("screenshot_size", [["small", "Small"], ["medium", "Medium"], ["original", "Original size"]]),
      "In Obsidian, Joplin and Logseq. In JotAlong itself, click a screenshot to enlarge it."),
    h("div", {}, button("Use this look for all my notes", async () => {
      await save();
      const { changed, kept } = await api("POST", "look");
      toast(`${changed} note${changed === 1 ? "" : "s"} changed.${kept ? ` ${kept} that you edited ${kept === 1 ? "was" : "were"} left alone.` : ""}`);
    })),
    field("Cover", choose("notes_scope", [["watched", "Only the parts I watched"], ["full", "The whole lesson when captions allow it"]])),
    check("auto_generate", "Write the note when a lesson ends"),
    check("course_guides", "Also add a Course guide to my notes",
      "This puts an extra file, called Course guide, next to your lesson notes. It sums up all lessons of a course, and is written once a course has two notes. " +
      "Without this, you only get your lesson notes. Unticking it leaves files that are already there, so delete those yourself."),
    field("Minutes without playback before a lesson counts as ended", text("idle_minutes", { type: "number", min: 1, max: 120 }))),
  ai && h("fieldset", {},
    h("legend", {}, "AI model"),
    field("Service", choose("provider", status.providers.map((p) => [p, { ollama: "Ollama", "openai-compatible": "OpenAI-compatible server" }[p] || p]))),
    field("Address", text("provider_url")),
    field("Model", text("model"), "Small and quick: qwen3.5:2b. Balanced: qwen3.5:4b. Best on a good graphics card: qwen3.5:9b."),
    field("Model for describing screenshots", text("vision_model"), "Leave empty to skip this. It adds about a minute per screenshot without a graphics card."),
    field("Key", text("provider_key", { type: "password" }), "Only needed for some services."),
    check("allow_external", "Allow an AI service outside this computer",
      "The transcript and the text on screen of each lesson are then sent to the address above. Off by default."),
    test("provider", "Save and test the model")),
  h("fieldset", {},
    h("legend", {}, "Where notes go"),
    field("Notes app", destination),
    ...groups.map(([, node]) => node),
    field("Name of each note", text("path_template"), "To save into a folder, new or existing, put it first: Study/Security+/{title}. You can use {course}, {lesson}, {title}, {platform} and {date}."),
    field("Folder for screenshots", text("attachments_template")),
    test("destination", "Save and test this destination")),
  h("fieldset", {},
    h("legend", {}, "What is captured"),
    check("capture_frames", "Take screenshots when the picture changes"),
    field("How many screenshots", choose("screenshot_changes", [["few", "Few: only when most of the picture is new"], ["normal", "Normal"], ["many", "Many: also after a small change, such as one line of code"]]),
      "More screenshots help to put long files together, and take more space and time to read."),
    field("Least seconds between two screenshots", text("screenshot_gap", { type: "number", min: 0, max: 600 }), "0 takes one whenever the picture changed. The screenshots you take yourself always count."),
    field("Most screenshots in one note", text("max_screenshots", { type: "number", min: 0, max: 50 })),
    field("Reading text on screen", choose("ocr", plugins(status.ocr))),
    field("Speech to text for videos without captions", choose("speech", plugins(status.transcribers)),
      status.speech_ready ? "Sound is turned into text on this computer and then deleted." : "Not installed. To add it, start JotAlong again and answer y when it asks about videos without captions."),
    field("Whisper model", choose("whisper_model", ["tiny", "base", "small", "medium", "large-v3-turbo"].map((m) => [m, m])),
      "Larger models make fewer mistakes and need more memory and time."),
    field("Language of your courses", text("language", { maxLength: 10 }), "A code such as en, es or de.")),
  h("fieldset", {},
    h("legend", {}, "Backup"),
    h("p", {}, "One file with all lessons, notes, screenshots and settings. Keys and passwords are left out."),
    h("div", { className: "bar" },
      button("Save a backup", async () => toast(`Saved ${(await api("POST", "backup")).file}`)),
      button("Go back to a backup", () => pick.click())), pick),
  h("p", { className: "meta" }, `Everything is stored in ${data_dir}. JotAlong sends nothing anywhere unless you allow it above.`),
  h("div", { className: "bar" }, h("button", { className: "primary" }, "Save settings")),
  reportButton());
  showDestination();
  view.replaceChildren(h("h1", {}, "Settings"), connectCard(document.documentElement.dataset.jotalongExtension), form);
}

let tried = false; // a key was entered, and it did not fit

/** Shown when the dashboard was opened without its key, for example by typing the address into another browser. */
function keyPage() {
  const address = h("input", { id: "key-address", type: "password", autocomplete: "off", required: true });
  const wrong = h("p", { role: "alert", className: "problem" },
    tried ? "That key does not fit. Copy the address from the start window that is open now." : "");
  tried = false;
  view.replaceChildren(
    h("h1", {}, "Open your notes in this browser"),
    h("p", { className: "lead" }, "JotAlong is running. This browser only needs the key to your notes, once."),
    h("ol", {},
      h("li", {}, "Find the JotAlong start window, the one with text in it."),
      h("li", {}, "Copy the whole line that starts with ", h("code", {}, `${location.origin}/#token=`), "."),
      h("li", {}, "Paste it here.")),
    h("form", {
      onsubmit: (event) => {
        event.preventDefault();
        tried = takeKey(address.value);
        if (tried) route();
        else wrong.textContent = "That is not the whole address. It must include #token= and everything after it.";
      },
    },
    field("Address from the start window", address, "It is the key to your notes, so do not share it."),
    wrong,
    h("div", { className: "bar" }, h("button", { className: "primary" }, "Open my notes"))));
  address.focus();
}

// Routing

let latest = 0;
async function route() {
  const mine = ++latest;
  opened++;
  const [, page = "", arg = "", number = ""] = location.hash.split("/");
  try {
    const lessons = await refreshSide();
    if (mine !== latest) return;
    if (page === "live" || (beside && !page)) await livePage();
    else if (page === "lesson") await lessonPage(Number(arg));
    else if (page === "course") await coursePage(Number(arg));
    else if (page === "test") await testPage(["course", "weak"].includes(arg) ? arg : "lesson", Number(number));
    else if (page === "review") await testPage("review");
    else if (page === "ask") await askPage(decodeURIComponent(arg));
    else if (page === "weak") await weakPage();
    else if (page === "mock") await mockPage(Number(arg));
    else if (page === "exams") await examsPage();
    else if (page === "exam") await examPage(Number(arg));
    else if (page === "library") await libraryPage(LIBRARY[arg] ? arg : "concepts");
    else if (page === "search") await search(decodeURIComponent(arg));
    else if (page === "settings") await settingsPage();
    else await home(lessons);
  } catch (error) {
    if (mine !== latest) return;
    if (error instanceof NoKey) return keyPage();
    view.replaceChildren(h("h1", {}, "Something is in the way"), h("p", { className: "lead" }, error.message));
  }
}

// The window beside the video keeps showing the live notes, so a link opens in the browser itself.
if (beside) {
  document.addEventListener("click", (event) => {
    const link = event.target.closest('a[href^="#/"]');
    if (!link) return;
    event.preventDefault();
    window.open(`/${link.getAttribute("href")}`, "_blank", "noopener");
  });
}

window.addEventListener("hashchange", () => {
  takeKey(location.hash); // pasted into a tab that already shows the dashboard, which does not load it again
  route();
  view.focus();
  window.scrollTo(0, 0);
});
setInterval(() => {
  if (!beside && !document.hidden && !$("key-address") && (location.hash === "#/" || !location.hash)) route();
}, 4000);
route();
