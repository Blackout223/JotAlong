/** Everything learned, over all courses. */
import { api, block, h, placeNode, view } from "../ui.js";

export const LIBRARY = {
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

export async function libraryPage(tab) {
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
