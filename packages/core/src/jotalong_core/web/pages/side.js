/** Side by side: the notes next to the transcript, the screenshots and the code, all at the same moment. */
import { render } from "../markdown.js";
import { api, app, block, clock, frameNode, h, view } from "../ui.js";

export async function sidePage(id, start) {
  const mine = ++app.opened;
  const data = await api("GET", `lessons/${id}/study`);
  if (mine !== app.opened) return;
  const { lesson } = data;
  const timed = []; // everything with a time: { t, node, box }
  const lit = new Map(); // what is marked now, for each box

  /** Mark what belongs to this moment, and bring it into view. */
  const show = (t) => {
    for (const box of new Set(timed.map((x) => x.box))) {
      const now = timed.filter((x) => x.box === box && x.t <= t + 0.3).at(-1)?.node;
      lit.get(box)?.classList.remove("on");
      now?.classList.add("on");
      lit.set(box, now);
      if (now && !box.contains(document.activeElement)) {
        box.scrollTo({ top: now.offsetTop - box.offsetTop - box.clientHeight / 3 });
      }
    }
  };
  const jump = (t) => {
    const node = h("button", { type: "button", className: "time", onclick: () => show(t) }, lesson.reading ? "Show" : clock(t));
    node.setAttribute("aria-label", lesson.reading ? "Show what belongs to this" : `Show what belongs to ${clock(t)}`);
    return node;
  };

  const panel = (title, className, empty, items) => {
    const box = h("div", { className: "scroll", tabIndex: 0 }, ...(items.length ? items.map((x) => x.node) : [h("p", { className: "meta" }, empty)]));
    box.setAttribute("role", "region");
    box.setAttribute("aria-label", title);
    timed.push(...items.filter((x) => x.t !== null).map((x) => ({ ...x, box })).sort((a, b) => a.t - b.t));
    return h("section", { className: `panel ${className}` }, h("h2", {}, title), box);
  };
  const topics = data.topics.length > 1 && h("select", { onchange: () => topics.value && show(Number(topics.value)) },
    h("option", { value: "" }, "Go to a topic"), ...data.topics.map((t) => h("option", { value: t.t }, lesson.reading ? t.title : `${clock(t.t)} ${t.title}`)));
  if (topics) topics.setAttribute("aria-label", "Go to a topic");

  const written = h("div", { className: "scroll note", tabIndex: 0, role: "region", "aria-label": "Notes" }, data.markdown
    ? render(data.markdown.replace(/^# .*\n/, ""), frameNode) : h("p", { className: "meta" }, "This lesson has no note yet."));
  // A time in the note shows what was said and seen then, instead of opening the site of the video.
  written.addEventListener("click", (event) => {
    const time = event.target.closest("a")?.textContent.match(/^(?:(\d+):)?(\d+):(\d\d)$/);
    if (!time) return;
    event.preventDefault();
    show(Number(time[1] || 0) * 3600 + Number(time[2]) * 60 + Number(time[3]));
  });

  document.body.classList.add("wide");
  view.replaceChildren(h("div", { className: "side" },
    h("header", {},
      h("div", {}, h("h1", {}, lesson.title), h("p", { className: "meta" }, [lesson.course, lesson.teacher].filter(Boolean).join(", "))),
      h("div", { className: "bar" }, h("a", { href: `#/lesson/${id}` }, "Back to the lesson"), topics)),
    h("section", { className: "panel written" }, h("h2", {}, "Notes"), written),
    h("div", { className: "right" },
      panel(lesson.reading ? "Text of the page" : "Transcript", "said", "No speech was captured for this lesson.",
        data.transcript.map((l) => ({ t: l.t, node: h("p", { className: "line" }, jump(l.t), " ", l.text) }))),
      panel("Screenshots", "seen", "No screenshots.",
        data.frames.map((f) => ({ t: f.t, node: h("figure", {}, frameNode(f.id, f.text.slice(0, 200) || "Screenshot"), h("figcaption", {}, jump(f.t))) }))),
      panel("Code", "code-panel", "No commands or files were shown.",
        data.code.map((c) => ({ t: c.t, node: h("div", {}, h("p", {}, c.t === null ? "" : jump(c.t), " ", c.name || c.lang),
          c.careful && h("p", { className: "problem" }, c.careful), block(c.code)) }))))));
  if (start !== undefined && !Number.isNaN(start)) show(start);
  app.leave = () => document.body.classList.remove("wide");
}
