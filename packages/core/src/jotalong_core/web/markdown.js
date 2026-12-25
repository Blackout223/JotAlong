/**
 * Shows the Markdown that JotAlong writes. It builds elements instead of HTML strings, so text captured
 * from a web page can never run as code here.
 */

const el = (tag, ...children) => {
  const node = document.createElement(tag);
  node.append(...children);
  return node;
};

const INLINE =
  /\\([\\<[\]*#>+.\-])|(`+)(.+?)\2|\*\*(.+?)\*\*|(?<![\w*])\*(?!\s)(.+?)(?<!\s)\*(?!\*)|!\[([^\]]*)\]\(([^)\s]+)\)|\[((?:\\.|[^\]\\])+)\]\(([^)\s]+)\)/;

function inline(text, frame) {
  const out = [];
  let rest = text;
  let match;
  while ((match = rest.match(INLINE))) {
    out.push(rest.slice(0, match.index));
    const [whole, escaped, , code, bold, italic, alt, src, label, href] = match;
    if (escaped) out.push(escaped);
    else if (code) out.push(el("code", code));
    else if (bold) out.push(el("strong", ...inline(bold, frame)));
    else if (italic) out.push(el("em", ...inline(italic, frame)));
    else if (src) out.push(src.startsWith("frame:") ? frame(Number(src.slice(6)), alt) : alt);
    else {
      const lesson = href.match(/^lesson:(\d+)$/);
      const link = el("a", ...inline(label, frame));
      if (lesson) link.href = `#/lesson/${lesson[1]}`;
      else if (/^https?:\/\//.test(href)) Object.assign(link, { href, target: "_blank", rel: "noreferrer" });
      out.push(link);
    }
    rest = rest.slice(match.index + whole.length);
  }
  out.push(rest);
  return out.filter((x) => x !== "");
}

/** @param {string} source @param {(id: number, alt: string) => Node} frame @returns {DocumentFragment} */
export function render(source, frame) {
  const root = document.createDocumentFragment();
  const lines = source.split("\n");
  let i = 0;
  while (i < lines.length) {
    const line = lines[i];
    const fence = line.match(/^(`{3,})(\S*)/);
    const heading = line.match(/^(#{1,6})\s+(.*)/);
    if (!line.trim()) {
      i++;
    } else if (fence) {
      const body = [];
      while (++i < lines.length && !lines[i].startsWith(fence[1])) body.push(lines[i]);
      i++;
      const text = body.join("\n");
      const copy = el("button", "Copy");
      copy.className = "copy";
      copy.addEventListener("click", async () => {
        await navigator.clipboard.writeText(text);
        copy.textContent = "Copied";
        setTimeout(() => (copy.textContent = "Copy"), 1200);
      });
      const block = el("div", el("pre", el("code", text)), copy);
      block.className = "code";
      root.append(block);
    } else if (heading) {
      root.append(el(`h${heading[1].length}`, ...inline(heading[2], frame)));
      i++;
    } else if (line.startsWith(">")) {
      const body = [];
      while (i < lines.length && lines[i].startsWith(">")) body.push(lines[i++].replace(/^> ?/, ""));
      const callout = body[0].match(/^\[!(\w+)\]([-+]?) ?(.*)/);
      if (!callout) {
        root.append(el("blockquote", render(body.join("\n"), frame)));
      } else if (callout[2]) {
        root.append(el("details", el("summary", ...inline(callout[3], frame)), render(body.slice(1).join("\n"), frame)));
      } else {
        const title = el("strong", ...inline(callout[3], frame));
        const box = el("aside", title, ...body.slice(1).map((x) => el("p", ...inline(x, frame))));
        box.className = "callout";
        root.append(box);
      }
    } else if (line.startsWith("| ") && /^\|( --- \|)+$/.test(lines[i + 1] || "")) {
      const cells = (row) => row.slice(1, -1).split(/(?<!\\)\|/).map((c) => inline(c.trim().replace(/\\\|/g, "|"), frame));
      const head = cells(line);
      const body = [];
      for (i += 2; i < lines.length && lines[i].startsWith("| "); i++) body.push(cells(lines[i]));
      const table = el("table",
        el("thead", el("tr", ...head.map((c) => el("th", ...c)))),
        el("tbody", ...body.map((row) => el("tr", ...row.map((c) => el("td", ...c))))));
      const box = el("div", table); // a wide table scrolls by itself
      box.className = "table";
      root.append(box);
    } else if (/^\d+\. /.test(line)) {
      const list = el("ol");
      while (i < lines.length && /^\d+\. /.test(lines[i])) list.append(el("li", ...inline(lines[i++].replace(/^\d+\. /, ""), frame)));
      root.append(list);
    } else if (/^\s*[-*] /.test(line)) {
      const list = el("ul");
      while (i < lines.length && /^\s*[-*] /.test(lines[i])) {
        const nested = /^\s{2,}/.test(lines[i]) && list.lastChild;
        const item = el("li", ...inline(lines[i].replace(/^\s*[-*] /, ""), frame));
        if (nested) {
          if (list.lastChild.lastChild?.nodeName !== "UL") list.lastChild.append(el("ul"));
          list.lastChild.lastChild.append(item);
        } else list.append(item);
        i++;
      }
      root.append(list);
    } else {
      const body = [];
      while (i < lines.length && lines[i].trim() && !/^(#{1,6} |>|`{3}|\s*[-*] |\d+\. |\| )/.test(lines[i])) body.push(lines[i++]);
      if (!body.length) body.push(lines[i++]);
      root.append(el("p", ...inline(body.join(" "), frame)));
    }
  }
  return root;
}
