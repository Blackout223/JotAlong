/** A whole course and its guide. */
import { render } from "../markdown.js";
import { api, app, button, consentBox, editor, follow, frameNode, h, send, view } from "../ui.js";

export async function coursePage(id) {
  const mine = ++app.opened;
  const course = await api("GET", `courses/${id}`);
  if (mine !== app.opened) return;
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
    line.textContent = busy ? `${app.status.activity || "Waiting to be written"}…` : guide?.message || "";
  };
  message();
  view.replaceChildren(
    ...(written ? [] : [h("h1", {}, course.name)]),
    line,
    consentBox(`courses/${id}`, course.consent, "course", () => coursePage(id)) || "",
    h("div", { className: "bar" },
      course.notes > 0 && button(written ? "Write again" : "Write course guide", async () => {
        if (guide?.edited && !confirm("You edited this guide. Writing it again replaces your changes. Continue?")) return;
        await api("POST", `courses/${id}/guide`);
        await coursePage(id);
      }, written ? "" : "primary"),
      course.notes > 0 && button("Documents", () => (location.hash = `#/documents/${id}`)),
      course.notes > 0 && button("Test yourself", () => (location.hash = `#/test/course/${id}`)),
      course.notes > 0 && button("Scenarios", () => (location.hash = `#/scenarios/course/${id}`)),
      written && button("Edit", () => editor(`courses/${id}/guide`, guide.markdown, body, () => coursePage(id))),
      written && button("Save to notes app", () => send(`courses/${id}`))),
    body,
  );
  follow(`courses/${id}`, course, JSON.stringify, message, () => coursePage(id));
}
