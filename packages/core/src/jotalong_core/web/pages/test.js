/** Questions: a test, the daily review, weak spots and mock exams. */
import { api, app, button, clock, field, h, placeNode, toast, view } from "../ui.js";

/** Questions one at a time. Those you did not know come back until you do. */
export async function testPage(kind, id) {
  const mine = ++app.opened;
  const daily = kind === "review" || kind === "weak";
  const { title, questions, next } = kind === "weak"
    ? { title: "Weak spots", questions: (await api("GET", "weak")).flatMap((s) => s.questions) }
    : await api("GET", daily ? "review" : `${kind}s/${id}/questions`);
  if (mine !== app.opened) return;
  const back = kind === "weak" ? "#/weak" : daily ? "#/" : `#/${kind}/${id}`;
  // Only the first try of each question counts for the day it comes back.
  const remember = (q, knew) => {
    if (q.counted) return;
    q.counted = true;
    api("POST", "review", { lesson: q.lesson, question: q.question, known: knew }).catch((error) => toast(error.message));
  };
  let queue = questions.map((q) => ({ ...q, order: Math.random() })).sort((a, b) => a.order - b.order);
  let known = 0;
  const first = new Set();
  const card = h("section", { className: "now quiz" });
  card.setAttribute("aria-live", "polite");
  const count = h("p", { className: "meta" });
  const ask = () => {
    count.textContent = `${known} of ${questions.length} known`;
    if (!queue.length) {
      const again = first.size;
      card.replaceChildren(
        h("h2", {}, questions.length ? "You know them all" : daily ? "Nothing to review today" : "No questions yet"),
        h("p", {}, questions.length
          ? (again ? `${again} of ${questions.length} needed another try.` : "Every answer was right the first time.") +
            " The questions come back in Daily review: tomorrow at first, later after days and weeks."
          : daily && next ? `The next questions are due on ${new Date(`${next}T12:00`).toLocaleDateString("en-GB", { weekday: "long", day: "numeric", month: "long" })}.`
          : "Questions come with a note. Write the note first."),
        h("div", { className: "bar" },
          questions.length > 0 && button(kind === "review" ? "More questions" : "Start again", () => testPage(kind, id), "primary"),
          h("a", { href: back }, kind === "weak" ? "Back to your weak spots" : daily ? "Back to your lessons" : "Back to the notes")));
      return;
    }
    const [q, ...rest] = queue;
    const answer = h("p", { hidden: true }, q.answer, h("br"), h("small", {}, h("a", { href: `#/lesson/${q.lesson}` }, q.title)));
    const rate = h("div", { className: "bar", hidden: true },
      button("I knew it", () => {
        remember(q, true);
        known += 1;
        queue = rest;
        ask();
      }, "primary"),
      button("Ask me again", () => {
        remember(q, false);
        first.add(q);
        queue = [...rest, q];
        ask();
      }));
    const show = h("div", { className: "bar" }, button("Show the answer", () => {
      answer.hidden = rate.hidden = false;
      show.hidden = true;
      rate.querySelector("button").focus();
    }, "primary"));
    card.replaceChildren(h("h2", {}, q.question), answer, show, rate);
    show.querySelector("button").focus();
  };
  view.replaceChildren(
    h("h1", {}, kind === "review" ? "Daily review" : "Test yourself"),
    h("p", { className: "lead" }, h("a", { href: back }, title), ". Say the answer to yourself first, then look."),
    count, card);
  ask();
}

/** Topics whose questions were missed, with the place in the lesson that explains them. */
export async function weakPage() {
  const mine = ++app.opened;
  const spots = await api("GET", "weak");
  if (mine !== app.opened) return;
  view.replaceChildren(
    h("h1", {}, "Weak spots"),
    h("p", { className: "lead" }, spots.length
      ? "Questions you missed, by topic. One leaves this page when you know it twice in a row in Daily review."
      : "Nothing here. When you press Ask me again on a question, or miss one in a mock exam, its topic appears here."),
    ...(spots.length ? [h("div", { className: "bar" }, button("Practise these", () => (location.hash = "#/test/weak"), "primary"))] : []),
    h("div", { className: "library" }, ...spots.map((s) => h("section", {},
      h("h2", {}, s.topic),
      h("p", { className: "meta" }, `Missed ${s.missed} time${s.missed === 1 ? "" : "s"}`),
      ...s.questions.map((q) => h("details", {}, h("summary", {}, q.question),
        h("p", {}, q.answer, h("br"), h("small", {}, placeNode(q)))))))));
}

/** A timed exam. Every question asks which term belongs to a definition from the notes. */
export async function mockPage(id) {
  const mine = ++app.opened;
  const size = h("select", {}, ...[10, 20, 40, 90].map((n) => h("option", { value: n, selected: n === 20 }, `${n} questions, ${n} minutes`)));
  const start = async () => {
    const { questions } = await api("GET", `exams/${id}/mock?count=${size.value}`);
    if (mine !== app.opened) return;
    if (questions.length < 5) {
      throw new Error("There are not enough notes on this exam yet. It needs lessons with at least five key concepts.");
    }
    run(questions);
  };
  view.replaceChildren(
    h("h1", {}, "Mock exam"),
    h("p", { className: "lead" }, "Pick the term that fits each definition. The questions come from your own notes, so this tests what you have covered, not the whole exam."),
    field("Length", size),
    h("div", { className: "bar" }, button("Start", start, "primary"), h("a", { href: `#/exam/${id}` }, "Back to the exam")));

  function run(questions) {
    const end = Date.now() + questions.length * 60000;
    const chosen = questions.map(() => null);
    let at = 0;
    const left = h("p", { className: "meta" });
    const card = h("section", { className: "now quiz" });
    const tell = () => {
      if (mine !== app.opened) return clearInterval(tick);
      const seconds = Math.max(0, Math.round((end - Date.now()) / 1000));
      left.textContent = `Question ${at + 1} of ${questions.length}. ${clock(seconds)} left.`;
      if (!seconds) finish();
    };
    const tick = setInterval(tell, 250);
    const show = () => {
      const q = questions[at];
      const go = (step) => {
        at += step;
        show();
      };
      card.replaceChildren(
        h("p", { className: "meta" }, q.section),
        h("h2", {}, q.question),
        h("div", { className: "options", role: "radiogroup" }, ...q.options.map((text, n) =>
          h("label", {}, h("input", { type: "radio", name: "option", checked: chosen[at] === n, onchange: () => (chosen[at] = n) }), text))),
        h("div", { className: "bar" },
          at > 0 && button("Back", () => go(-1)),
          at < questions.length - 1 && button("Next", () => go(1), "primary"),
          button("Finish", () => {
            const open = chosen.filter((c) => c === null).length;
            if (!open || confirm(`${open} question${open === 1 ? " has" : "s have"} no answer yet. Finish anyway?`)) finish();
          }, at === questions.length - 1 ? "primary" : "")));
      tell();
    };
    const finish = () => {
      clearInterval(tick);
      const right = questions.map((q, n) => chosen[n] === q.answer);
      questions.forEach((q, n) => {
        if (q.card && chosen[n] !== null) api("POST", "review", { lesson: q.lesson, question: q.card, known: right[n] }).catch(() => {});
      });
      if (chosen.some((c) => c !== null)) {
        api("POST", `exams/${id}/score`, { right: right.filter(Boolean).length, asked: questions.length }).catch(() => {});
      }
      const score = (list) => `${list.filter((n) => right[n]).length} of ${list.length}`;
      const all = questions.map((_, n) => n);
      const wrong = all.filter((n) => !right[n]);
      view.replaceChildren(
        h("h1", {}, `${Math.round((100 * (all.length - wrong.length)) / all.length)}% right`),
        h("p", { className: "lead" }, `${score(all)} questions from your own notes. The real exam asks more, and differently.`),
        h("div", { className: "table" }, h("table", {}, h("tbody", {}, ...[...Map.groupBy(all, (n) => questions[n].section)].map(([name, list]) =>
          h("tr", {}, h("td", {}, name || "All objectives"), h("td", {}, score(list))))))),
        h("div", { className: "bar" }, button("Another mock exam", () => mockPage(id), "primary"), h("a", { href: `#/exam/${id}` }, "Back to the exam")),
        ...(wrong.length ? [h("h2", {}, "What to look at again")] : []),
        h("div", { className: "library" }, ...wrong.map((n) => {
          const q = questions[n];
          return h("section", {}, h("p", {}, q.question),
            h("p", {}, h("strong", {}, q.options[q.answer]), chosen[n] === null ? ". You gave no answer." : `. You chose ${q.options[chosen[n]]}.`),
            h("p", {}, h("small", {}, placeNode(q))));
        })));
      window.scrollTo(0, 0);
    };
    view.replaceChildren(h("h1", {}, "Mock exam"), left, card);
    show();
  }
}
