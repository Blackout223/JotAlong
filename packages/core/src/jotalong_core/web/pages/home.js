/** The start page. */
import { ago, api, app, button, clock, h, lessonName, phaseNode, toast, view } from "../ui.js";

export const confirmed = (note) =>
  !note?.edited || confirm("You edited this note. Writing it again replaces your changes. Continue?");

export async function home(lessons) {
  const installed = document.documentElement.dataset.jotalongExtension;
  const watching = lessons.find((l) => l.state === "watching");
  const nodes = [h("h1", {}, "Your lessons")];
  if (watching) {
    const { position, transcript, frames } = await api("GET", `lessons/${watching.id}`);
    nodes.push(
      h("section", { className: "now" },
        h("h2", {}, watching.title, " ", phaseNode(watching)),
        h("p", { className: "meta" },
          watching.reading
            ? `${app.status.paused ? "Paused" : "Taking notes of a page"}. ${transcript.length} paragraphs, ${frames.length} pictures.`
            : `${app.status.paused ? "Paused" : "Taking notes"} at ${clock(position)}` +
              (watching.duration ? ` of ${clock(watching.duration)}` : "") +
              `. ${transcript.length} lines of transcript, ${frames.length} screenshots.`),
        h("div", { className: "bar" },
          button("Write the note now", async () => {
            if (!confirmed(watching)) return;
            await api("POST", `lessons/${watching.id}/write`);
            await app.route();
          }, "primary"),
          button("Live notes", () => (location.hash = "#/live")),
          button("Open lesson", () => (location.hash = `#/lesson/${watching.id}`)))),
    );
  }
  if (app.status.activity) nodes.push(h("p", { className: "meta" }, `${app.status.activity}…`));
  for (const problem of app.status.errors || []) nodes.push(h("p", { className: "problem" }, problem));
  if (lessons.length === 0 || (installed && !isConnected())) {
    nodes.push(connectCard(installed));
  }
  if (app.status.review) {
    nodes.push(h("p", { className: "bar" },
      button(`Daily review: ${app.status.review} question${app.status.review === 1 ? "" : "s"}`, () => (location.hash = "#/review"))));
  }
  if (lessons.length) {
    nodes.push(
      h("ul", { className: "lessons" },
        ...lessons.slice(0, 30).map((l) =>
          h("li", {},
            h("div", {},
              h("a", { href: `#/lesson/${l.id}` }, lessonName(l)),
              h("p", { className: "meta" }, l.course || "No course")),
            h("p", { className: "meta" },
              phaseNode(l), ` ${l.state === "captured" ? "Ready to write, " : l.edited ? "Edited by you, " : ""}${ago(l.updated)}`)))),
    );
  }
  view.replaceChildren(...nodes);
}

const isConnected = () => ["yes", "already"].includes(document.documentElement.dataset.jotalongPaired);

export function connectCard(installed) {
  if (isConnected()) {
    return h("section", { className: "now" },
      h("h2", {}, "This browser is connected"),
      h("p", {}, "Play a lesson and notes begin by themselves. If the JotAlong button shows a red !, connect again."),
      h("div", { className: "bar" }, h("button", { id: "connect-extension", type: "button" }, "Connect again")));
  }
  return h("section", { className: "now" },
    h("h2", {}, installed ? "Connect this browser" : "Add the browser extension"),
    h("p", {}, installed
      ? "The extension is installed. Connect it once, then play any lesson and notes begin by themselves."
      : "The extension notices when you play a lesson. Install it in Chrome, Edge or Brave, then reload this page."),
    installed && h("div", { className: "bar" },
      h("button", { id: "connect-extension", type: "button", className: "primary" }, "Connect")));
}

document.addEventListener("jotalong-extension", () => {
  const paired = document.documentElement.dataset.jotalongPaired;
  if (paired === "yes") {
    toast("Connected. Play a lesson to begin.");
  } else if (paired === "no") toast("The extension could not connect. Open this page from JotAlong and try again.");
  app.route();
});
