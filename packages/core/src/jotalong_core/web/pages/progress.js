/** How far you are with every lesson, and what to do next. */
import { api, app, h, lessonName, view } from "../ui.js";

const part = (label, done, all) => all
  ? h("div", {}, h("progress", { max: all, value: done, ariaLabel: label }), h("small", {}, `${done} of ${all}`))
  : h("span", { className: "minor" }, "none");

export async function progressPage() {
  const mine = ++app.opened;
  const { courses, next, exams } = await api("GET", "progress");
  if (mine !== app.opened) return;
  const nodes = [
    h("h1", {}, "Progress"),
    h("p", { className: "lead" }, courses.length
      ? "Counted from what you answered and ticked. A question is known when you knew it twice in a row in Daily review."
      : "Nothing here yet. It fills when you have notes and practise with them."),
  ];
  if (next.length) {
    nodes.push(h("section", { className: "now" }, h("h2", {}, "What to do next"),
      h("ul", {}, ...next.map((x) => h("li", {}, h("a", { href: x.href }, x.text))))));
  }
  for (const course of courses) {
    const { lessons } = course;
    const sum = (key) => lessons.reduce((total, l) => total + l.questions[key], 0);
    nodes.push(
      h("h2", {}, course.id ? h("a", { href: `#/course/${course.id}` }, course.name) : "Other lessons"),
      h("p", { className: "meta" }, `${sum("known")} of ${sum("all")} questions known, ${sum("learning")} on the way.`),
      h("div", { className: "table" }, h("table", { className: "progress" },
        h("thead", {}, h("tr", {}, ...["Lesson", "Questions known", "Lab steps", "Scenarios right"].map((x) => h("th", {}, x)))),
        h("tbody", {}, ...lessons.map((l) => h("tr", {},
          h("td", {}, h("a", { href: `#/lesson/${l.id}` }, lessonName(l))),
          h("td", {}, part("Questions known", l.questions.known, l.questions.all)),
          h("td", {}, l.lab ? h("a", { href: `#/lab/${l.id}` }, part("Lab steps", l.lab.done, l.lab.all)) : part("", 0, 0)),
          h("td", {}, l.scenarios.all
            ? h("a", { href: `#/scenarios/lesson/${l.id}` }, part("Scenarios right", l.scenarios.right, l.scenarios.all))
            : part("", 0, 0))))))));
  }
  if (exams.length) {
    nodes.push(h("h2", {}, "Mock exams"), h("div", { className: "table" }, h("table", {}, h("tbody", {},
      ...exams.toReversed().slice(0, 20).map((s) => h("tr", {},
        h("td", {}, h("a", { href: `#/exam/${s.id}` }, s.name)),
        h("td", {}, new Date(s.taken).toLocaleDateString("en-GB", { day: "numeric", month: "long", year: "numeric" })),
        h("td", {}, `${Math.round((100 * s.right) / s.asked)}% (${s.right} of ${s.asked})`)))))));
  }
  view.replaceChildren(...nodes);
}
