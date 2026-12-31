/** One lesson: its note, transcript and screenshots. */
import { render } from "../markdown.js";
import { confirmed } from "./home.js";
import {
  api, app, button, clock, consentBox, download, editor, field, follow, frameNode, h, leftText, phaseNode, send, STATES, stateText,
  toast, view,
} from "../ui.js";

/** Without a note, say what is happening and what the person can do about it. */
function whyNoNote({ lesson, transcript, frames }) {
  const heard = `${transcript.length} lines of transcript and ${frames.length} screenshots so far.`;
  const out = [h("p", { className: "lead" }, lesson.message || `${stateText(lesson)}. ${heard}`)];
  if (lesson.reading) {
    if (lesson.state === "watching") {
      out[0].textContent = `${stateText(lesson)}. ${transcript.length} paragraphs and ${frames.length} pictures so far.`;
      out.push(h("p", {}, "The note is written when you go on to the next task, or a few minutes after you stop. To get it now, press Write note."));
    }
    return out;
  }
  if (lesson.state === "watching") {
    out.push(h("p", {}, "The note is written when the video ends, or a few minutes after you stop. To get it now, press Write note."));
  }
  if (!transcript.length) {
    out.push(h("p", { className: "problem" }, "Nothing that was said has arrived yet. Turn captions on in the video player and play it again."));
  }
  for (const problem of app.status.errors || []) out.push(h("p", { className: "problem" }, problem));
  out.push(reportButton());
  return out;
}

export const reportButton = () =>
  h("div", { className: "bar" }, button("Copy a report of the problem", async () => {
    await navigator.clipboard.writeText(await api("GET", "report"));
    toast("Copied. It holds no titles or text from your lessons. Paste it where you ask for help.");
  }));

export async function lessonPage(id, tab = "note") {
  const mine = ++app.opened;
  const data = await api("GET", `lessons/${id}`);
  if (mine !== app.opened) return;
  const { lesson, note } = data;
  const reload = () => lessonPage(id, tab);
  const body = h("div", { className: tab === "note" ? "note" : "" });

  const write = button(note ? "Write again" : "Write note", async () => {
    if (!confirmed(note)) return;
    await api("POST", `lessons/${id}/write`);
    await reload();
  }, note ? "" : "primary");

  const bar = h("div", { className: "bar" },
    note && button("Side by side", () => (location.hash = `#/side/${id}`)),
    write,
    note?.questions > 0 && button("Test yourself", () => (location.hash = `#/test/lesson/${id}`)),
    note && button("Practise", () => (location.hash = `#/lab/${id}`)),
    note && button("Edit", () => editor(`lessons/${id}/note`, note.markdown, body, () => lessonPage(id))),
    note && button("Save to notes app", () => send(`lessons/${id}`)),
    note && button("Anki cards", async () => {
      const cards = await api("GET", `lessons/${id}/anki`);
      h("a", { href: URL.createObjectURL(new Blob([cards])), download: `${lesson.title}.txt` }).click();
    }),
    note && button("Save as PDF", () => download(`lessons/${id}/file/pdf`)),
    button("Details", () => details(lesson, body)),
    button("Delete", async () => {
      if (!confirm("Delete this lesson, its transcript and its screenshots from JotAlong? Exported notes stay.")) return;
      await api("DELETE", `lessons/${id}`);
      location.hash = "#/";
    }, "danger"));

  const tabs = { note: "Note", transcript: lesson.reading ? "Text of the page" : "Transcript", screenshots: `Screenshots (${data.frames.length})` };
  const tabBar = h("div", { className: "tabs", role: "tablist" },
    ...Object.entries(tabs).map(([key, label]) =>
      h("button", { type: "button", role: "tab", "aria-selected": String(key === tab), onclick: () => lessonPage(id, key) }, label)));

  if (tab === "note") {
    if (note) body.append(render(note.markdown, frameNode));
    else body.append(...whyNoNote(data));
  } else if (tab === "transcript") {
    if (!lesson.reading) body.append(correctionBox(reload));
    body.append(data.transcript.length
      ? h("ul", { className: lesson.reading ? "lines plain" : "lines" }, ...data.transcript.map((l) => h("li", {}, !lesson.reading && h("span", {}, clock(l.t)), h("span", {}, l.text))))
      : h("p", { className: "lead" }, "No speech was captured for this lesson."));
  } else {
    body.append(h("div", { className: "shots" },
      ...data.frames.map((f) => h("figure", {}, frameNode(f.id, f.text.slice(0, 200) || "Screenshot"),
        h("figcaption", {}, lesson.reading ? "" : clock(f.t), " ", deleteShot(f, reload))))));
  }

  const busy = ["queued", "processing"].includes(lesson.state);
  const line = h("p", { className: "meta" });
  const message = () => {
    const left = lesson.phase === "review" && leftText(data.waiting);
    line.replaceChildren(phaseNode(lesson), " ", [
      lesson.course, busy ? app.status.activity || STATES[lesson.state] : lesson.message, left && `Still to read: ${left}`,
    ].filter(Boolean).join(". "));
  };
  message();
  view.replaceChildren(
    ...(note ? [] : [h("h1", {}, lesson.title)]),
    line,
    consentBox(`lessons/${id}`, data.consent, lesson.course ? "course" : "lesson", reload) || "",
    bar, tabBar,
    ...(tab === "note" && note && !busy ? [lookBar(id, note, reload, lesson.reading)] : []),
    body,
  );
  // While a video plays, its transcript grows all the time. That is only news on the tab that shows it.
  const news = (d) => JSON.stringify([
    d.lesson.phase, d.lesson.state, d.lesson.message, d.lesson.phase === "review" && d.waiting, d.lesson.title, d.lesson.course, d.note, d.consent,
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
function lookBar(id, note, reload, reading) {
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
    !reading && h("span", { className: "check" }, times, h("label", { for: "look-times" }, "Timestamps")),
    note.older && h("span", { className: "meta" }, "An earlier version of JotAlong wrote this note. Write again uses the newer rules."));
}

function details(lesson, body) {
  const title = h("input", { value: lesson.title, required: true });
  const course = h("input", { value: lesson.course });
  const teacher = h("input", { value: lesson.teacher });
  const number = h("input", { type: "number", min: 0, max: 9999, value: lesson.number ?? "" });
  body.replaceChildren(
    h("form", {
      onsubmit: async (event) => {
        event.preventDefault();
        try {
          await api("PATCH", `lessons/${lesson.id}`, {
            title: title.value, course: course.value, number: number.value === "" ? null : Number(number.value),
            teacher: teacher.value,
          });
        } catch (error) {
          return toast(error.message);
        }
        toast("Saved. Choose Save to notes app to rename the exported note.");
        await app.route();
      },
    },
    h("fieldset", {},
      h("legend", {}, "Lesson details"),
      field("Title", title),
      field("Course", course, "Lessons of one course share a folder."),
      field("Instructor", teacher, "Who teaches it. The glossary uses this to compare explanations."),
      field("Lesson number", number, "Leave empty if the course does not number its lessons."),
      h("div", {}, h("button", { className: "primary" }, "Save details")))));
}
