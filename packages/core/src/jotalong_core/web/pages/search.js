/** Search, and questions to your notes. */
import { $, api, app, clock, frameNode, h, placeNode, view } from "../ui.js";

const FOUND = { transcript: "Said", code: "Code", screen: "On screen" };

export async function search(query) {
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
              h("p", { className: "meta" }, FOUND[r.kind] ? (r.t === null ? { transcript: "On the page", code: "Code", screen: "In a picture" }[r.kind] : `${FOUND[r.kind]} at ${clock(r.t)}`) : "In the note"))))
      : h("p", { className: "lead" }, "Nothing found. Search looks at your notes, at everything said, and at code and text on screen."));
}

const KINDS = { concept: "Definition", point: "In the note", code: "Command", said: "Said" };

/** One part of a lesson, with every place that says it. */
const partNode = (p, number, minor) =>
  h("section", { className: minor ? "minor" : "" },
    h("p", {}, ...p.text.split("\n").flatMap((line, i) => (i ? [h("br"), line] : [p.kind === "code" ? h("code", {}, line) : line]))),
    h("p", {}, h("small", {}, number ? `[${number}] ` : "", `${KINDS[p.kind]}: `, placeNode(p), p.teacher && `, ${p.teacher}`,
      p.near && ". Found by meaning, in other words than yours",
      p.also.length > 0 && h("br"), p.also.length > 0 && h("span", {}, "Also in ", ...p.also.flatMap((a, i) => [i ? ", " : "", placeNode(a)])))));

export async function askPage(question, course = 0) {
  const mine = ++app.opened;
  const input = h("input", { type: "search", value: question, required: true, maxLength: 500, autocomplete: "off",
    placeholder: "What is the difference between a NodePort and a LoadBalancer?" });
  input.setAttribute("aria-label", "Your question");
  const courses = await api("GET", "courses");
  if (mine !== app.opened) return;
  const where = h("select", {}, h("option", { value: 0 }, "All courses"),
    ...courses.filter((c) => c.notes > 0).map((c) => h("option", { value: c.id, selected: c.id === course }, c.name)));
  where.setAttribute("aria-label", "Where to look");
  const answer = h("div", { role: "status" });
  const list = h("div", { className: "library" });
  view.replaceChildren(
    h("h1", {}, "Ask your notes"),
    h("p", { className: "lead" }, app.status.ai
      ? "The AI model answers from your own lessons only, and shows which ones."
      : "Answers with what your own lessons say, and shows the lesson and the time of each part."),
    h("form", {
      className: "ask",
      onsubmit: (event) => {
        event.preventDefault();
        const next = `#/ask/${encodeURIComponent(input.value.trim())}${where.value === "0" ? "" : `/${where.value}`}`;
        if (next === location.hash) askPage(input.value.trim(), Number(where.value));
        else location.hash = next;
      },
    }, input, courses.length > 1 && where, h("button", { className: "primary" }, "Ask")),
    answer, list);
  if (!question) return input.focus();
  const body = { question, course: course || null };
  const { found, best, meaning } = await api("POST", "ask", body);
  if (mine !== app.opened) return;
  const quiet = meaning && h("p", { className: "meta" }, `Searched by words only. ${meaning}`);
  if (!found.length) {
    return answer.replaceChildren(h("p", {}, "Your lessons do not seem to cover this. Try the words that the lesson used."), quiet || "");
  }
  const rest = (used, title) => list.replaceChildren(
    ...found.some((_, n) => !used.includes(n + 1)) ? [h("h2", {}, title)] : [],
    ...found.flatMap((p, n) => (used.includes(n + 1) ? [] : [partNode(p, 0, false)])), quiet || "");
  /** What the lessons themselves say: the best parts, each with its lesson, time and screenshot. */
  const fromLessons = () => h("section", { className: "now answer" },
    h("h2", {}, "What your lessons say"),
    ...best.flatMap((n) => {
      const p = found[n - 1];
      return [partNode(p), p.frame && h("div", { className: "tiny" }, frameNode(p.frame, `On screen in ${p.title}`))].filter(Boolean);
    }));
  const plain = (...above) => {
    answer.replaceChildren(...above, best.length ? fromLessons() : "");
    rest(best, best.length ? "More from your lessons" : "Closest parts of your lessons");
  };
  if (!app.status.ai) return plain();
  plain(h("p", { className: "meta" }, "The model is reading these parts…"));
  try {
    const reply = await api("POST", "ask", { ...body, answer: true });
    if (mine !== app.opened) return;
    const kept = reply.kept.length > 0 && h("p", { className: "meta" }, "The AI service did not get the parts from ",
      ...reply.kept.flatMap((k, i) => [i ? ", " : "", h("a", { href: k.course ? `#/course/${k.course}` : `#/lesson/${k.lesson}` }, k.name)]),
      ", because you did not allow that. You can change it there.");
    if (!reply.answer) {
      return plain(h("p", { className: "meta" }, reply.problem ||
        (reply.kept.length ? "" : "The model found no answer that your notes back. This is what your lessons say.")), kept || "");
    }
    answer.replaceChildren(h("section", { className: "now answer" }, h("p", {}, reply.answer),
      h("p", { className: "meta" }, "Written by AI from the parts below. Check what matters.")), kept || "");
    list.replaceChildren(h("h2", {}, "From your lessons"),
      ...reply.used.map((n) => partNode(reply.found[n - 1], n)),
      ...reply.found.flatMap((p, n) => (reply.used.includes(n + 1) ? [] : [partNode(p, 0, true)])), quiet || "");
  } catch (error) {
    if (mine === app.opened) plain(h("p", { className: "problem" }, error.message));
  }
}
