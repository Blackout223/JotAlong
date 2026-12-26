/** Exam objectives, and which lessons cover them. */
import { api, app, button, field, h, toast, view } from "../ui.js";

export async function examsPage() {
  const mine = ++app.opened;
  const { exams, built_in } = await api("GET", "exams");
  if (mine !== app.opened) return;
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

export async function examPage(id) {
  const mine = ++app.opened;
  const exam = await api("GET", `exams/${id}`);
  if (mine !== app.opened) return;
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
