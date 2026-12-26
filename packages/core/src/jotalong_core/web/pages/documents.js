/** Documents of a course: a list of them, and one with its chapters. */
import { render } from "../markdown.js";
import { api, app, button, download, editor, frameNode, h, send, toast, view } from "../ui.js";

const plural = (n, word) => `${n} ${word}${n === 1 ? "" : "s"}`;

export async function documentsPage(course) {
  const mine = ++app.opened;
  const [{ documents, kinds }, courses] = await Promise.all([api("GET", "documents"), api("GET", "courses")]);
  if (mine !== app.opened) return;
  const ready = courses.filter((c) => c.notes > 0);
  const pick = h("select", {}, ...ready.map((c) => h("option", { value: c.id, selected: c.id === course }, c.name)));
  pick.setAttribute("aria-label", "Course");
  const list = h("ul", { className: "kinds" });
  const show = () => {
    const id = Number(pick.value);
    list.replaceChildren(...kinds.map((kind) => {
      const made = documents.find((d) => d.course_id === id && d.kind === kind.name);
      const write = button("Write it", async () => {
        location.hash = `#/document/${(await api("POST", "documents", { course: id, kind: kind.name })).id}`;
      });
      write.setAttribute("aria-label", `Write the ${kind.label.toLowerCase()}`);
      return h("li", {},
        h("div", {},
          made ? h("a", { href: `#/document/${made.id}` }, kind.label) : h("strong", {}, kind.label),
          h("p", {}, kind.description),
          made && h("small", {}, plural(made.chapters, "chapter"), made.edited > 0 && `, ${made.edited} changed by you`)),
        made ? "" : write);
    }));
  };
  pick.onchange = () => {
    history.replaceState(null, "", `#/documents/${pick.value}`);
    show();
  };
  const old = documents.filter((d) => !ready.some((c) => c.id === d.course_id));
  if (ready.length) show();
  view.replaceChildren(
    h("h1", {}, "Documents"),
    h("p", { className: "lead" }, ready.length
      ? "Made from your notes when you ask for one. A document stays in JotAlong until you download it or save it to your notes app."
      : "Write the note of a lesson that belongs to a course first."),
    ...(ready.length ? [h("div", { className: "ask" }, pick), list] : []),
    ...(old.length ? [h("h2", {}, "From courses that you deleted"),
      h("ul", {}, ...old.map((d) => h("li", {}, h("a", { href: `#/document/${d.id}` }, `${d.course}: ${d.label.toLowerCase()}`))))] : []));
}

const STATES = {
  changed: "Your notes changed since this was written.",
  gone: "No lesson has this any more.",
};

export async function documentPage(id) {
  const mine = ++app.opened;
  const [made, { formats }] = await Promise.all([api("GET", `documents/${id}`), api("GET", "documents")]);
  if (mine !== app.opened) return;
  const reload = async () => {
    const top = window.scrollY;
    await documentPage(id);
    window.scrollTo(0, top);
  };
  const behind = made.chapters.filter((c) => c.state !== "fresh");
  const waiting = behind.filter((c) => !c.edited).length + made.new.length;
  const update = async (timestamps) => {
    const done = await api("POST", `documents/${id}/update${timestamps === undefined ? "" : `?timestamps=${timestamps}`}`);
    const said = [[done.renewed, "renewed"], [done.added, "added"], [done.removed, "removed"]]
      .filter(([n]) => n).map(([n, word]) => `${plural(n, "chapter")} ${word}`);
    toast([said.join(", ") || "Nothing had to change", done.kept ? `. ${plural(done.kept, "chapter")} that you changed stayed as ${done.kept === 1 ? "it is" : "they are"}` : "", "."].join(""));
    await reload();
  };
  const chapter = (c) => {
    const body = h("div", { className: "note" }, render(c.text, frameNode));
    const note = [c.edited && "Changed by you.", STATES[c.state]].filter(Boolean).join(" ");
    const versions = h("div", { className: "versions" });
    const bar = h("div", { className: "bar small-bar" },
      button("Edit", () => editor(`chapters/${c.id}`, c.text, body, reload), "small"),
      c.state !== "gone" && (c.edited || c.state === "changed") && button(c.edited ? "Write again from my notes" : "Renew", async () => {
        if (c.edited && !confirm("You changed this chapter. Writing it again replaces your text. It is kept under Earlier versions. Continue?")) return;
        await api("POST", `chapters/${c.id}/renew?replace=${c.edited}`);
        await reload();
      }, "small"),
      c.versions > 0 && button(`Earlier versions (${c.versions})`, async () => {
        if (versions.firstChild) return versions.replaceChildren();
        const all = await api("GET", `chapters/${c.id}/versions`);
        versions.replaceChildren(...all.map((v) => h("details", {},
          h("summary", {}, `${new Date(v.saved).toLocaleString()}, ${v.edited ? "with your changes" : "as JotAlong wrote it"}`),
          button("Go back to this version", async () => {
            await api("POST", `chapters/${c.id}/versions/${v.id}`);
            await reload();
          }, "small"),
          render(v.text, frameNode))));
      }, "small"),
      c.state === "gone" && button("Remove chapter", async () => {
        if (!confirm("Remove this chapter and its earlier versions?")) return;
        await api("DELETE", `chapters/${c.id}`);
        await reload();
      }, "small danger"));
    for (const b of bar.querySelectorAll("button")) b.setAttribute("aria-label", `${b.textContent}: ${c.title}`);
    return h("section", { className: "chapter", id: `chapter-${c.id}` },
      h("h2", { tabIndex: -1 }, c.title), bar, note && h("p", { className: "meta" }, note), versions, body);
  };
  const jump = (c) => h("li", {}, h("button", {
    type: "button", className: "link",
    onclick: () => {
      const target = document.querySelector(`#chapter-${c.id}`);
      target.scrollIntoView({ behavior: "smooth" });
      target.querySelector("h2").focus({ preventScroll: true });
    },
  }, c.title), h("small", {}, [c.state === "gone" ? "no longer in your notes" : c.state === "changed" && "can be renewed", c.edited && "changed by you"]
    .filter(Boolean).map((x, n) => (n ? `, ${x}` : ` ${x}`)).join("")));
  const as = h("select", {}, ...formats.map((f) => h("option", { value: f.name, disabled: !f.ready, title: f.message }, f.label + (f.ready ? "" : " (not available)"))));
  as.setAttribute("aria-label", "File format");
  const times = h("input", { type: "checkbox", checked: made.timestamps, id: "times", onchange: () => update(times.checked).catch((e) => toast(e.message)) });
  view.replaceChildren(...[
    h("p", { className: "meta" }, h("a", { href: `#/documents/${made.course_id}` }, "Documents")),
    h("h1", {}, `${made.course}: ${made.label.toLowerCase()}`),
    made.problem && h("p", { className: "problem" }, made.problem),
    waiting > 0 && h("section", { className: "now" },
      h("h2", {}, "Your notes have moved on"),
      h("p", {}, `${plural(waiting, "chapter")} can be written again or added. What you changed yourself stays.`),
      h("div", { className: "bar" }, button("Bring it up to date", () => update(), "primary"))),
    h("div", { className: "bar" },
      as, button("Download", () => download(`documents/${id}/file/${as.value}`)),
      button("Save to notes app", () => send(`documents/${id}`)),
      button("Delete", async () => {
        if (!confirm("Delete this document with your changes to it? Files that you saved stay.")) return;
        await api("DELETE", `documents/${id}`);
        location.hash = `#/documents/${made.course_id}`;
      }, "danger")),
    h("div", { className: "look" }, h("span", { className: "check" }, times, h("label", { htmlFor: "times" }, "Show timestamps"))),
    h("ol", { className: "contents" }, ...made.chapters.map(jump)),
    ...made.chapters.map(chapter),
  ].filter(Boolean));
}
