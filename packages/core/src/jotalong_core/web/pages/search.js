/** Search, and questions to your notes. */
import { $, api, app, clock, h, placeNode, view } from "../ui.js";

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
              h("p", { className: "meta" }, FOUND[r.kind] ? `${FOUND[r.kind]} at ${clock(r.t)}` : "In the note"))))
      : h("p", { className: "lead" }, "Nothing found. Search looks at your notes, at everything said, and at code and text on screen."));
}

const KINDS = { concept: "Definition", point: "In the note", code: "Command", said: "Said" };

export async function askPage(question) {
  const mine = ++app.opened;
  const input = h("input", { type: "search", value: question, required: true, maxLength: 500, autocomplete: "off",
    placeholder: "What is the difference between a NodePort and a LoadBalancer?" });
  input.setAttribute("aria-label", "Your question");
  const answer = h("div", { role: "status" });
  const list = h("div", { className: "library" });
  view.replaceChildren(
    h("h1", {}, "Ask your notes"),
    h("p", { className: "lead" }, app.status.ai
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
  if (mine !== app.opened) return;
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
  if (!app.status.ai) return;
  answer.replaceChildren(h("p", { className: "meta" }, "The model is reading these parts…"));
  try {
    const reply = await api("POST", "ask", { question, answer: true });
    if (mine !== app.opened) return;
    if (reply.answer) {
      answer.replaceChildren(h("section", { className: "now" }, h("p", {}, reply.answer),
        h("p", { className: "meta" }, `Written by AI from ${reply.used.map((n) => `[${n}]`).join(" ")} below. Check what matters.`)));
      show(reply.used);
    } else {
      answer.replaceChildren(h("p", { className: "meta" }, reply.problem || "The model found no answer that your notes back. These parts are the closest."));
    }
  } catch (error) {
    if (mine === app.opened) answer.replaceChildren(h("p", { className: "problem" }, error.message));
  }
}
