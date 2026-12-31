/**
 * Finds what there is to read on a page: its tasks, or the article itself, and the text, lists, code and pictures in
 * them. It goes by how pages are built in general and not by the names in one site's code, which change all the time.
 */
"use strict";
var JotAlong = globalThis.JotAlong || {};
globalThis.JotAlong = JotAlong;

(() => {
  const TASK = /^Task\s*(\d{1,3})(?:\s*[:.)–—-]\s*|\s+|$)(.*)$/is;
  const HEADERS =
    "h1, h2, h3, h4, h5, h6, button, summary, [role='button'], [role='heading'], [aria-expanded], [aria-controls], [data-toggle], [data-bs-toggle], [class*='header' i], [class*='title' i]";
  const SKIP =
    "script, style, noscript, template, svg, nav, footer, iframe, video, audio, canvas, object, button, input, textarea, select, dialog, [role='button'], [role='navigation'], [role='dialog'], [aria-hidden='true'], [contenteditable='']:not(pre):not(code), [contenteditable='true']:not(pre):not(code)";
  const ANSWER = "input:not([type]), input[type='text'], input[type='number'], input[type='password'], textarea, [contenteditable='true']";
  const PER_WORD = 0.4; // seconds. The app gives pages the same pace, see timeline.py
  const PICTURE = { w: 200, h: 100 }; // smaller ones are icons and badges

  const flat = (text) => text.replace(/[\s\u200b]+/g, " ").trim();

  /** The pieces of text in an element, each on its own, because "Task 1" and its name often touch without a space. */
  const pieces = (element) => {
    const out = [];
    const walker = document.createTreeWalker(element, NodeFilter.SHOW_TEXT);
    while (walker.nextNode()) {
      const text = flat(walker.currentNode.data);
      if (text && !walker.currentNode.parentElement.closest("script, style, svg")) out.push(text);
    }
    return out;
  };

  /** "Task 3" and what it is called, or null when this is no heading of a task. */
  const readHeader = (element) => {
    if (element.textContent.length > 400 || element.closest("p, nav, pre, code")) return null;
    const parts = pieces(element);
    const at = parts.findIndex((x) => /^Task(?:\s*\d|$)/i.test(x));
    if (at < 0 || at > 2) return null;
    let head = parts[at];
    let next = at + 1;
    if (/^Task$/i.test(head)) head += ` ${parts[next++] || ""}`;
    const match = head.match(TASK);
    if (!match) return null;
    const title = flat(match[2]) || (parts[next] || "").replace(/^[:.)–—-]\s*/, "");
    return title ? { number: Number(match[1]), title: title.slice(0, 400) } : null;
  };

  const shown = (element) => {
    if (element.checkVisibility && !element.checkVisibility({ visibilityProperty: true, checkVisibilityCSS: true })) return false;
    // A closed part can also be there with a height of nothing.
    return !(element.clientHeight < 4 && element.scrollHeight > 20 && /hidden|clip/.test(getComputedStyle(element).overflowY));
  };

  /** The elements that hold the text of a task: what the heading opens, else what stands between it and the next one. */
  const bodyOf = (header, others) => {
    const named = header.closest("[aria-controls], [data-bs-target], [data-target]") || header.querySelector("[aria-controls]");
    const id = named?.getAttribute("aria-controls") || (named?.dataset.bsTarget || named?.dataset.target || "").replace(/^#/, "");
    const opened = id && document.getElementById(id);
    if (opened && !opened.contains(header)) return [opened];
    const holdsOther = (element) => others.some((o) => o !== header && element.contains(o));
    let top = header;
    while (top.parentElement && !top.parentElement.matches("body, main, article") && !holdsOther(top.parentElement)) top = top.parentElement;
    if (flat(top.textContent).length > flat(header.textContent).length + 40) return [top];
    const body = [];
    for (let next = top.nextElementSibling; next && !others.includes(next) && !holdsOther(next); next = next.nextElementSibling) body.push(next);
    return body;
  };

  /** The tasks of the page, in order: { number, title, header, body }. A list of tasks beside the text has no body. */
  const tasks = () => {
    const found = [...document.querySelectorAll(HEADERS)]
      .map((element) => ({ element, ...readHeader(element) }))
      .filter((x) => x.title);
    // A heading can sit in a button in a header. The innermost names the task, and the others belong to it unless
    // they hold more than that, such as the text of the task or a whole list of tasks.
    const length = (x) => x.element.textContent.length;
    const headers = found
      .filter((x) => !found.some((o) => o !== x && x.element.contains(o.element)))
      .map((x) => {
        const around = found.filter((o) => o.number === x.number && o.element.contains(x.element) && length(o) <= length(x) + 60);
        return { ...x, element: around.sort((a, b) => length(b) - length(a))[0].element };
      });
    const elements = headers.map((x) => x.element);
    const best = new Map();
    for (const { element, number, title } of headers) {
      const body = bodyOf(element, elements);
      const size = body.reduce((n, x) => n + x.textContent.length, 0);
      if (body.length && size > (best.get(number)?.size ?? 0)) best.set(number, { number, title, header: element, body, size });
    }
    return [...best.values()].sort((a, b) => a.number - b.number);
  };

  /** The article of any other page. */
  const article = () => {
    const words = (element) => flat(element.innerText || "").split(" ").length;
    const likely = [...document.querySelectorAll("article, main, [role='main'], [itemprop='articleBody']")].filter(shown);
    const whole = words(document.body);
    // An article is better than the main part around it, unless it is only one of many small ones.
    const best = likely.filter((x) => words(x) > whole * 0.3).sort((a, b) => words(a) - words(b))[0];
    return best || document.body;
  };

  /**
   * The answer boxes of exercises, each with its question. What somebody types there is theirs, and an answer is no
   * note. The question is the nearest text around the box, or one step further out when a label comes in between.
   */
  const exercises = (roots) => {
    const out = new Set();
    const length = (element) => flat(element.textContent).length;
    const inside = (element) => roots.some((r) => r !== element && r.contains(element));
    for (const box of roots.flatMap((r) => [...r.querySelectorAll(ANSWER)])) {
      const buttons = (element) => [...element.querySelectorAll("button, textarea")].reduce((n, x) => n + length(x), 0);
      let around = box;
      while (inside(around.parentElement) && length(around) - buttons(around) < 3) around = around.parentElement;
      const wider = around.parentElement;
      const added = inside(wider) ? flat(wider.textContent).replace(flat(around.textContent), "") : "";
      if (!around.innerText?.includes("?") && added.includes("?") && added.length < 200) around = wider;
      out.add(length(around) < 600 && !around.querySelector("pre, img") ? around : box);
    }
    return out;
  };

  /** A short line that is bold from end to end stands above a text as its heading. */
  const isTitle = (element) => {
    const [only, more] = element.children;
    const text = flat(element.textContent);
    return Boolean(only) && !more && /^(?:b|strong)$/.test(only.localName) && flat(only.textContent) === text &&
      text.split(" ").length <= 10 && !/[.!,;]$/.test(text);
  };

  const codeText = (element) => {
    let out = "";
    const line = () => out && !out.endsWith("\n") && (out += "\n");
    const walk = (node) => {
      for (const child of node.childNodes) {
        if (child.nodeType === Node.TEXT_NODE) out += child.data;
        else if (child.nodeType !== Node.ELEMENT_NODE || child.matches("button, svg, style, [aria-hidden='true']")) continue;
        else if (child.localName === "br") out += "\n";
        else {
          const own = /^(?:block|flex|grid|list-item|table-row)/.test(getComputedStyle(child).display);
          if (own) line();
          walk(child);
          if (own) line();
        }
      }
    };
    walk(element);
    return out.replace(/\u00a0/g, " ").replace(/\u200b/g, "").replace(/\r/g, "").replace(/^\s*\n/, "").trimEnd();
  };

  const languageOf = (element) => {
    const names = [element, element.parentElement, element.querySelector("code")].map((x) => x?.getAttribute?.("class") || "").join(" ");
    return names.match(/\b(?:language|lang)-([\w+#-]{1,20})/)?.[1]?.replace(/^(?:none|text|plaintext|plain)$/, "") || "";
  };

  /** Terminals are not always a <pre>. Many are boxes in the letters of a terminal, where line breaks count. */
  const isCode = (element, style) =>
    element.localName === "pre" ||
    (/mono|consolas|courier|menlo/i.test(style.fontFamily) &&
      !/^inline/.test(style.display) &&
      (element.localName === "code" || /^pre/.test(style.whiteSpace) || /terminal|console|code/i.test(element.getAttribute("class") || "")));

  /**
   * What stands in these elements, in order: { blocks, pictures }. Only what can be seen now, so closed parts stay out.
   * Every block has the time `t` at which somebody who reads it aloud would come to it.
   */
  const read = (roots, header) => {
    const questions = exercises(roots);
    const blocks = [];
    const pictures = [];
    let line = "";
    let t = 0;
    const add = (kind, text, element, more = {}) => {
      if (!text) return;
      blocks.push({ kind, text: text.slice(0, 20000), t: Math.round(t * 10) / 10, level: 0, lang: "", ...more, element });
      t += Math.max(1, Math.min(text.split(/\s+/).length, 400)) * PER_WORD;
    };
    let place = { kind: "text", level: 0 };
    let near = null;
    const flush = () => {
      const text = flat(line);
      line = "";
      if (/[\p{L}\p{N}]/u.test(text)) add(place.kind, text.slice(0, 20000), near, { level: place.level });
      near = null;
    };
    const inside = (element, kind, level) => {
      flush();
      const before = place;
      place = { kind, level };
      for (const child of element.childNodes) walk(child);
      flush();
      place = before;
    };
    const rows = (table) => {
      flush();
      const head = [...table.querySelectorAll("thead th")].map((x) => flat(x.innerText));
      for (const row of table.querySelectorAll("tr")) {
        const cells = [...row.children].map((x) => flat(x.innerText));
        if (row.closest("thead") || [...row.children].every((x) => x.localName === "th")) continue;
        const [first, ...rest] = cells;
        const told = rest.map((x, i) => (rest.length > 1 && head[i + 1] ? `${head[i + 1]} ${x}` : x)).filter(Boolean).join(", ");
        add("item", told ? `${first}: ${told}` : first, row);
      }
    };
    const walk = (node) => {
      if (node.nodeType === Node.TEXT_NODE) {
        if (node.data.trim()) near ||= node.parentElement;
        line += node.data;
        return;
      }
      if (node.nodeType !== Node.ELEMENT_NODE || node === header || node.matches(SKIP)) return;
      if (header && node.contains(header)) {
        for (const child of node.childNodes) walk(child);
        return;
      }
      if (node.localName === "br") return /[.:?!]\s*$/.test(line) ? flush() : void (line += " ");
      if (!shown(node) && getComputedStyle(node).display !== "contents") return;
      if (node.localName === "img") {
        const box = node.getBoundingClientRect();
        if (box.width >= PICTURE.w && box.height >= PICTURE.h) {
          flush();
          pictures.push({ element: node, t: Math.round(t * 10) / 10 });
          t += 1;
        }
        return;
      }
      if (questions.has(node)) return flush();
      const style = getComputedStyle(node);
      if (isCode(node, style)) {
        flush();
        return add("code", codeText(node), node, { lang: languageOf(node) });
      }
      if (/^(?:code|kbd|samp|tt)$/.test(node.localName)) {
        const text = flat(node.textContent);
        near ||= node;
        line += text.includes("`") || !text ? text : `\`${text}\``;
        return;
      }
      const heading = node.localName.match(/^h([1-6])$/)?.[1];
      if (heading) return inside(node, "heading", Number(heading));
      if (node.localName === "table" && node.querySelector("td")) return rows(node);
      if (node.localName === "li") return inside(node, "item", Math.min(9, place.kind === "item" ? place.level + 1 : 0));
      if (/^inline/.test(style.display) || style.display === "contents") {
        for (const child of node.childNodes) walk(child);
        return;
      }
      if (place.kind === "text" && isTitle(node)) return inside(node, "heading", 6);
      inside(node, place.kind === "heading" ? "text" : place.kind, place.level);
    };
    for (const root of roots) walk(root);
    flush();
    return { blocks, pictures };
  };

  JotAlong.page = { tasks, article, read };
})();
