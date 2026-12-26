/** The concept map: what a term rests on, what builds on it, and the lessons that lead there. */
import { api, app, block, clock, h, placeNode, view } from "../ui.js";
import { differs, explained } from "./library.js";

const WIDTH = 760, BOX = 212, TALL = 38, STEP = 50, MOST = 7;
const to = (key) => `#/map/${encodeURIComponent(key)}`;

function svg(tag, props = {}, ...children) {
  const node = document.createElementNS("http://www.w3.org/2000/svg", tag);
  for (const [key, value] of Object.entries(props)) node.setAttribute(key, value);
  node.append(...children);
  return node;
}

const short = (text, most) => (text.length > most ? `${text.slice(0, most - 1).trimEnd()}…` : text);

/** Three columns: learn first, the term itself, and what builds on it. Every box is a link. */
function drawing(terms, key) {
  const { term, uses, used_by } = terms[key];
  const [left, right] = [uses.slice(0, MOST), used_by.slice(0, MOST)];
  const rows = Math.max(left.length, right.length, 1);
  const height = 34 + rows * STEP;
  const middle = 34 + (rows * STEP) / 2;
  const top = (list, i) => 34 + ((rows - list.length) * STEP) / 2 + i * STEP + (STEP - TALL) / 2;
  const box = (k, x, y, className = "") => {
    const link = svg("a", { href: to(k), class: `box ${className}` },
      svg("title", {}, terms[k].term),
      svg("rect", { x, y, width: BOX, height: TALL, rx: 8 }),
      svg("text", { x: x + BOX / 2, y: y + TALL / 2 + 5, "text-anchor": "middle" }, short(terms[k].term, 25)));
    if (k === key) link.setAttribute("aria-current", "page");
    return link;
  };
  const line = (x1, y1, x2, y2) =>
    svg("path", { class: "line", d: `M${x1} ${y1} C${(x1 + x2) / 2} ${y1} ${(x1 + x2) / 2} ${y2} ${x2} ${y2}` });
  const centre = (WIDTH - BOX) / 2, far = WIDTH - BOX - 1;
  const head = (text, x) => svg("text", { x: x + BOX / 2, y: 18, class: "head", "text-anchor": "middle" }, text);
  return svg("svg", { viewBox: `0 0 ${WIDTH} ${height}`, role: "group", "aria-label": `What ${term} is connected to`, class: "map" },
    ...(left.length ? [head("Learn first", 1)] : []), ...(right.length ? [head("Builds on it", far)] : []),
    ...left.map((_, i) => line(1 + BOX, top(left, i) + TALL / 2, centre, middle)),
    ...right.map((_, i) => line(centre + BOX, middle, far, top(right, i) + TALL / 2)),
    ...left.map((k, i) => box(k, 1, top(left, i))),
    box(key, centre, middle - TALL / 2, "here"),
    ...right.map((k, i) => box(k, far, top(right, i))));
}

const listed = (terms, keys) => keys.flatMap((k, i) => [i ? ", " : "", h("a", { href: to(k) }, terms[k].term)]);

export async function mapPage(key) {
  const mine = ++app.opened;
  const { terms, unexplained } = await api("GET", "knowledge");
  if (mine !== app.opened) return;
  const names = Object.entries(terms);
  const find = h("input", { type: "search", placeholder: "Find a term", autocomplete: "off" });
  find.setAttribute("aria-label", "Find a term");
  const found = h("p", { className: "found", role: "status" });
  find.oninput = () => {
    const wanted = find.value.trim().toLowerCase();
    const hits = wanted ? names.filter(([, t]) => t.term.toLowerCase().includes(wanted)).slice(0, 12).map(([k]) => k) : [];
    found.replaceChildren(...(hits.length ? listed(terms, hits) : wanted ? ["No lesson explains this."] : []));
  };
  const known = terms[key];
  view.replaceChildren(
    h("h1", {}, known ? known.term : "Concept map"),
    h("p", { className: "lead" }, known
      ? "What to learn before it, and what you can learn after it. Taken from how your lessons explain each term."
      : "How the terms of your lessons hang together. Choose one to see what it rests on and which lessons lead there."),
    h("div", { className: "ask" }, find), found,
    ...(known ? about(terms, key) : overview(terms, names, unexplained)));
}

function overview(terms, names, unexplained) {
  if (!names.length) return [h("p", { className: "lead" }, "Nothing here yet. It fills as you take notes.")];
  const base = names.filter(([, t]) => t.used_by.length).sort((a, b) => b[1].used_by.length - a[1].used_by.length).slice(0, 12);
  const linked = names.filter(([, t]) => t.uses.length || t.used_by.length || t.related.length).map(([k]) => k);
  const alone = names.map(([k]) => k).filter((k) => !linked.includes(k));
  return [
    ...(base.length ? [
      h("h2", {}, "Start with these"),
      h("p", {}, "Other terms are explained with them, so they open up the most."),
      h("ul", {}, ...base.map(([k, t]) => h("li", {}, h("a", { href: to(k) }, t.term), h("span", { className: "meta" }, ` leads to ${t.used_by.map((x) => terms[x].term).join(", ")}`)))),
    ] : []),
    ...(unexplained.length ? [
      h("h2", {}, "Used, but never explained"),
      h("p", {}, "Your lessons name these several times and no lesson explains them. They may be worth looking up."),
      h("ul", {}, ...unexplained.map((u) => h("li", {}, h("strong", {}, u.term), " ", h("small", {}, ...u.places.slice(0, 3).map(placeNode))))),
    ] : []),
    ...(linked.length ? [h("h2", {}, "Connected terms"), h("p", {}, ...listed(terms, linked))] : []),
    ...(alone.length ? [h("h2", {}, "Terms without a connection"), h("p", {}, ...listed(terms, alone))] : []),
  ];
}

function about(terms, key) {
  const t = terms[key];
  const connected = t.uses.length || t.used_by.length;
  const extra = [["also learn first", t.uses.slice(MOST)], ["also builds on it", t.used_by.slice(MOST)]].filter(([, x]) => x.length);
  const steps = t.path.map((k) => ({ term: terms[k].term, key: k, ...terms[k].explained[0] }));
  return [
    connected
      ? h("div", { className: "map-box" }, drawing(terms, key))
      : h("p", { className: "meta" }, "Its explanation names no other term of your lessons, and no other term is explained with it."),
    ...extra.map(([label, keys]) => h("p", {}, `${label[0].toUpperCase()}${label.slice(1)}: `, ...listed(terms, keys))),
    ...(t.related.length ? [h("p", {}, "Related: ", ...listed(terms, t.related))] : []),
    ...(t.relations.length ? [h("p", {}, h("em", {}, "Seen by AI: "),
      t.relations.map((r) => `${terms[r.from].term} ${r.relation} ${terms[r.to].term}`).join("; "))] : []),
    ...(steps.length > 1 ? [
      h("h2", {}, "Learning path"),
      h("ol", { className: "path" }, ...steps.map((s) => h("li", {},
        s.key === key ? h("strong", {}, s.term) : h("a", { href: to(s.key) }, s.term), " ",
        h("small", {}, h("a", { href: `#/learn/${s.lesson}/${Math.floor(s.t || 0)}` }, s.title), s.t === null ? "" : ` at ${clock(s.t)}`,
          s.course && `, ${s.course}`)))),
    ] : []),
    h("h2", {}, new Set(t.explained.map((e) => e.teacher || e.course)).size > 1 ? "How each one explains it" : "Explanation"),
    explained(t.explained),
    ...t.disagree.map(differs),
    ...(t.commands.length ? [h("h2", {}, "Commands"), ...t.commands.map((c) => h("div", {}, block(c.code), h("p", {}, h("small", {}, placeNode(c)))))] : []),
  ];
}
