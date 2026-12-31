/** Beside the video: what the notes say so far. */
import { render } from "../markdown.js";
import { api, app, button, clock, frameNode, h, leftText, NoKey, phaseNode, toast, view } from "../ui.js";

export async function livePage() {
  const mine = ++app.opened;
  const title = h("h1", {}, "Live notes");
  const place = h("p", { className: "meta", role: "status" });
  const lines = h("ul", { className: "lines live-lines" });
  const notes = h("div", { className: "note" });
  const text = h("input", { id: "live-note", autocomplete: "off", maxLength: 5000, required: true });
  let lesson, data, drawn = "", seen = "", nextDraft = 0;
  const mark = async (t, kind, words = "") => {
    await api("POST", `capture/${lesson.id}/mark`, { t, kind, text: words });
    nextDraft = 0;
    await look();
  };
  const here = () => data.position;
  const tools = h("div", { hidden: true },
    h("div", { className: "bar" }, button("Mark this moment", () => mark(here(), "important"), "primary")),
    h("form", {
      className: "ask",
      onsubmit: async (event) => {
        event.preventDefault();
        try {
          await mark(here(), "note", text.value.trim());
          text.value = "";
        } catch (error) {
          toast(error.message);
        }
      },
    }, text, h("button", {}, "Add")),
    h("h2", {}, "Just said"), lines);
  text.setAttribute("aria-label", "Add your own note at this moment");
  text.placeholder = "Your own note";
  view.replaceChildren(title, place, tools, notes);

  const star = (l) => {
    const known = data.marks.find((m) => m.kind === "important" && Math.abs(m.t - l.t) < 0.5);
    const node = button(known ? "★" : "☆", async () => {
      if (!known) return mark(l.t, "important");
      await api("DELETE", `lessons/${lesson.id}/marks/${known.id}`);
      nextDraft = 0;
      await look();
    }, "star");
    node.setAttribute("aria-label", known ? "Remove the star" : "Star this line");
    node.setAttribute("aria-pressed", String(Boolean(known)));
    return node;
  };

  async function look() {
    const lessons = await api("GET", "lessons");
    const now = lessons.filter((l) => l.state === "watching").sort((a, b) => b.updated.localeCompare(a.updated))[0];
    if (mine !== app.opened) return;
    if (!now) {
      tools.hidden = true;
      const last = lesson && lessons.find((l) => l.id === lesson.id);
      if (!last) {
        place.textContent = "No lesson is playing. Start a video, and its notes appear here.";
        return;
      }
      const over = await api("GET", `lessons/${last.id}`);
      if (mine !== app.opened) return;
      const text = {
        review: `${last.reading ? "You went on" : "The video ended"}. ${leftText(over.waiting) ? `Still to read: ${leftText(over.waiting)}` : "Your notes are being put in order"}.`,
        complete: "These are your final notes.",
        problem: last.message,
      }[last.phase];
      place.replaceChildren(phaseNode(last), ` ${text} `, h("a", { href: `#/lesson/${last.id}` }, "Open the note"));
      if (last.phase === "complete" && over.note && drawn !== over.note.markdown) {
        drawn = over.note.markdown;
        notes.replaceChildren(render(drawn.replace(/^# .*\n/, ""), frameNode)); // the title stands above it already
      }
      return;
    }
    if (now.id !== lesson?.id) {
      drawn = seen = "";
      nextDraft = 0;
      notes.replaceChildren();
    }
    lesson = now;
    data = await api("GET", `lessons/${lesson.id}`);
    if (mine !== app.opened) return;
    title.textContent = lesson.title;
    tools.hidden = Boolean(lesson.reading); // marks go to a time, and the small window knows where on the page that is
    if (lesson.reading) place.replaceChildren(phaseNode(lesson), " These notes grow while you read. The final ones are written when you go on to the next task.");
    else place.replaceChildren(phaseNode(lesson), ` ${clock(data.position)}${lesson.duration ? ` of ${clock(lesson.duration)}` : ""}. ` +
      (data.transcript.length ? "These notes grow while you watch. The final ones are written at the end." : "Nothing that was said has arrived yet. Turn captions on in the player."));
    const recent = data.transcript.filter((l) => l.t <= here() + 1).slice(-4).reverse();
    const state = JSON.stringify([recent, data.marks]);
    if (state !== seen) {
      seen = state;
      lines.replaceChildren(...recent.map((l) => h("li", {}, star(l), h("span", {}, l.text))));
    }
    if (Date.now() < nextDraft) return;
    const asked = Date.now();
    nextDraft = asked + 10000;
    const { markdown } = await api("GET", `lessons/${lesson.id}/draft`);
    nextDraft = Math.max(nextDraft, Date.now() + 10 * (Date.now() - asked)); // a long lesson takes longer
    if (mine !== app.opened || markdown === drawn) return;
    drawn = markdown;
    notes.replaceChildren(...(markdown ? [render(markdown, frameNode)] : []));
  }

  const again = async () => {
    if (mine !== app.opened) return;
    try {
      if (!document.hidden) await look();
    } catch (error) {
      if (error instanceof NoKey) return app.route();
      place.textContent = error.message;
    }
    if (mine === app.opened) setTimeout(again, 2000);
  };
  await again();
}
