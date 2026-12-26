/** Everything learned, over all courses. */
import { api, app, block, h, placeNode, view } from "../ui.js";

const who = (e) => e.teacher || e.course || e.title;

const told = (e) => h("p", {}, e.text, e.origin === "extra" ? h("em", {}, " (added by AI)") : "", h("br"),
  h("small", {}, placeNode(e)));

/** One explanation, or several next to each other, by who gave them. */
export const explained = (all) => {
  const groups = Map.groupBy(all, who);
  if (groups.size < 2) return h("div", {}, ...all.map(told));
  return h("div", { className: "compare" },
    ...[...groups].map(([name, items]) => h("div", {}, h("h3", {}, name), ...items.map(told))));
};

export const differs = (d) =>
  h("div", { className: "callout differs" },
    h("p", {}, h("strong", {}, "These may not agree: "), `${d.what}. Both can be right in their own case, so check which one fits yours.`),
    told(d.a), told(d.b));

export const LIBRARY = {
  concepts: {
    label: "Glossary",
    text: (x) => [x.term, ...x.explained.flatMap((e) => [e.text, e.teacher, e.course])],
    node: (x) => [
      h("h2", {}, x.term, " ", h("a", { className: "more", href: `#/map/${encodeURIComponent(x.key)}` }, "Map")),
      explained(x.explained),
      ...x.disagree.map(differs),
    ],
    only: {
      "": ["All terms", () => true],
      several: ["Explained by more than one", (x) => new Set(x.explained.map(who)).size > 1],
      differ: ["Explanations that differ", (x) => x.disagree.length > 0],
    },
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
  const mine = ++app.opened;
  const [all, { terms }] = await Promise.all([api("GET", "library"), api("GET", "knowledge")]);
  if (mine !== app.opened) return;
  all.concepts = Object.entries(terms).map(([key, x]) => ({ key, ...x }));
  const { text, node, only } = LIBRARY[tab];
  const items = all[tab];
  const kind = only && h("select", {}, ...Object.entries(only).map(([value, [label, fits]]) =>
    h("option", { value }, `${label} (${items.filter(fits).length})`)));
  kind?.setAttribute("aria-label", "Which terms");
  const list = h("div", { className: "library" });
  const filter = h("input", { type: "search", placeholder: "Filter", autocomplete: "off" });
  filter.setAttribute("aria-label", "Filter this list");
  const show = () => {
    const wanted = filter.value.toLowerCase().split(/\s+/).filter(Boolean);
    const found = items.filter((x) => {
      if (kind && !only[kind.value][1](x)) return false;
      const words = text(x).join(" ").toLowerCase();
      return wanted.every((w) => words.includes(w));
    });
    list.replaceChildren(
      ...found.slice(0, 200).map((x) => h("section", {}, ...node(x).filter(Boolean))),
      ...(found.length > 200 ? [h("p", { className: "lead" }, `${found.length - 200} more. Filter to find them.`)] : []),
      ...(found.length ? [] : [h("p", { className: "lead" }, items.length ? "Nothing matches." : "Nothing here yet. It fills as you take notes.")]));
  };
  filter.oninput = show;
  if (kind) kind.onchange = show;
  show();
  view.replaceChildren(
    h("h1", {}, "Library"),
    h("p", { className: "lead" }, "Everything your lessons explained and showed, with the place it comes from."),
    h("div", { className: "tabs" }, ...Object.entries(LIBRARY).map(([key, { label }]) => {
      const link = h("a", { href: `#/library/${key}` }, `${label} (${all[key].length})`);
      if (key === tab) link.setAttribute("aria-current", "page");
      return link;
    })),
    h("div", { className: "ask" }, filter, kind || ""), list,
  );
}
