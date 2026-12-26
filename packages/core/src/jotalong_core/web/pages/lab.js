/** Practise: the lab of a lesson, and questions that put you in a situation. */
import { render } from "../markdown.js";
import { api, app, block, button, clock, consentBox, h, placeNode, toast, view } from "../ui.js";

const tabs = (id, page) => h("div", { className: "tabs" },
  ...[["lab", "Lab", `#/lab/${id}`], ["scenarios", "Scenarios", `#/scenarios/lesson/${id}`]].map(([key, label, href]) => {
    const link = h("a", { href }, label);
    if (key === page) link.setAttribute("aria-current", "page");
    return link;
  }));

/** A step with a box to tick. What was ticked stays, also when the note is written again. */
function tickable(id, one, done, title, changed, more = null) {
  const box = h("input", { type: "checkbox", id: `s-${one.key}`, checked: done.has(one.key) });
  box.onchange = async () => {
    try {
      await api("PUT", `lessons/${id}/lab/done`, { key: one.key, done: box.checked });
      done[box.checked ? "add" : "delete"](one.key);
    } catch (error) {
      box.checked = !box.checked;
      toast(error.message);
    }
    changed();
  };
  const label = h("label", { for: box.id });
  label.append(...inline(title));
  return h("div", { className: "tick" }, box, label, more);
}

/** A line of Markdown without the paragraph around it. */
const inline = (text) => {
  const made = render(text);
  return [...(made.querySelector?.("p") || made).childNodes];
};

const list = (items) => render(items.map((x) => `- ${x}`).join("\n"));

export async function labPage(id) {
  const mine = ++app.opened;
  const { lesson, lab, done: ticked, task, consent } = await api("GET", `lessons/${id}/lab`);
  if (mine !== app.opened) return;
  const done = new Set(ticked);
  const reload = () => labPage(id);
  const count = h("p", { className: "meta", role: "status" });
  const tell = () => {
    const steps = lab.steps.filter((s) => done.has(s.key)).length;
    const left = lab.clean.filter((c) => !done.has(c.key)).length;
    const made = lab.steps.some((s) => s.kind !== "look" && done.has(s.key));
    count.textContent = `${steps} of ${lab.steps.length} steps done` +
      (steps === lab.steps.length && left && made ? ". Now clean up." : steps && !left ? ", and cleaned up." : ".");
  };
  const nodes = [
    h("h1", {}, lesson.title),
    h("p", { className: "lead" }, lab
      ? "What the lesson did, for you to repeat. JotAlong runs none of it: you copy each command after reading it."
      : "This lesson showed no commands and no files, so there is no lab for it."),
    tabs(id, "lab"),
    consentBox(`lessons/${id}`, consent, lesson.course ? "course" : "lesson", reload) || "",
    h("div", { className: "bar" },
      lab && button("Download the lab folder", async () => {
        const response = await fetch(`/api/lessons/${id}/lab.zip`, {
          headers: { Authorization: `Bearer ${localStorage.getItem("jotalong-token")}` },
        });
        if (!response.ok) throw new Error("The folder could not be made.");
        h("a", { href: URL.createObjectURL(await response.blob()), download: `Lab ${lesson.title}.zip` }).click();
      }, "primary"),
      app.status.ai && button(task ? "Write another task with AI" : "Practice task with AI", async () => {
        toast("The model is writing a task. This can take a few minutes, and you can go on meanwhile.");
        const { message } = await api("POST", `lessons/${id}/practice`);
        toast(message || "The task is ready. It is also in the note, under Practice.");
        if (mine === app.opened) await reload();
      }),
      lab && ticked.length > 0 && button("Start again", async () => {
        if (!confirm("Take all ticks of this lab away?")) return;
        for (const key of done) await api("PUT", `lessons/${id}/lab/done`, { key, done: false });
        await reload();
      }),
      h("a", { href: `#/lesson/${id}` }, "Back to the note")),
  ];
  if (lab) {
    nodes.push(...lab.careful.map((x) => h("p", { className: "problem" }, x)));
    nodes.push(h("h2", {}, "Before you begin"));
    if (lab.needs.length) nodes.push(list(lab.needs));
    if (lab.yours.length) nodes.push(h("h3", {}, "Change these to your own"), list(lab.yours));
    if (lab.missing.length) nodes.push(h("h3", {}, "Files that this lesson used and did not show"), list(lab.missing));
    nodes.push(h("p", { className: "meta" }, lab.packages
      ? "The lab folder has a small practice Linux for Docker, so nothing has to be installed on your computer."
      : `There is no practice container in the lab folder: ${lab.no_container}`.replaceAll("`", "")));
    nodes.push(h("h2", {}, "Steps"), count);
    let topic = "";
    lab.steps.forEach((step, n) => {
      if (step.topic && step.topic !== topic) nodes.push(h("h3", {}, (topic = step.topic)));
      nodes.push(h("section", { className: "step" },
        tickable(id, step, done, `**${n + 1}.** ${step.title}`, tell,
          step.t !== null && h("a", { className: "watch", href: `#/side/${id}/${Math.floor(step.t)}` }, `See it at ${clock(step.t)}`)),
        h("div", { className: "note" }, render(step.body))));
    });
    nodes.push(h("h2", {}, "Clean up"));
    if (lab.clean.length) nodes.push(h("p", {}, "The last thing first. These commands delete things, so read them."));
    for (const one of lab.clean) {
      const title = one.shown ? "The lesson showed this" : one.text || "Take this back";
      nodes.push(h("section", { className: "step" }, tickable(id, one, done, title, tell), one.code && block(one.code)));
    }
    if (lab.unknown.length) {
      nodes.push(h("p", { className: "problem" }, "JotAlong knows no clean-up for these. Look at what they made, and take it back yourself:"),
        block(lab.unknown.join("\n")));
    }
    if (!lab.clean.length && !lab.unknown.length) {
      nodes.push(h("p", {}, "The commands of this lesson only look at things, or work inside the lab folder."));
    }
    tell();
  }
  if (task) nodes.push(h("h2", {}, "Practice task"), h("div", { className: "note" }, render(task)));
  view.replaceChildren(...nodes);
}

/** One question at a time, with the answer right after the choice. */
export async function scenarioPage(kind, id) {
  const mine = ++app.opened;
  const { title, questions } = await api("GET", `${kind}s/${id}/scenarios`);
  if (mine !== app.opened) return;
  const order = questions.map((q) => ({ q, at: Math.random() })).sort((a, b) => a.at - b.at).map((x) => x.q);
  const wrong = [];
  let at = 0;
  const count = h("p", { className: "meta" });
  const card = h("section", { className: "now quiz" });
  card.setAttribute("aria-live", "polite");
  const write = kind === "lesson" && app.status.ai && button("Write scenarios with AI", async () => {
    toast("The model is writing. This can take a few minutes, and you can go on meanwhile.");
    const { made } = await api("POST", `lessons/${id}/scenarios`);
    toast(`${made} scenario${made === 1 ? "" : "s"} added.`);
    if (mine === app.opened) await scenarioPage(kind, id);
  });

  const end = () => {
    count.textContent = "";
    card.replaceChildren(
      h("h2", {}, order.length ? `${order.length - wrong.length} of ${order.length} right` : "No scenarios yet"),
      h("p", {}, order.length
        ? (wrong.length ? "Look at these again:" : "You know what to do in every one of them.")
        : "They are made from the commands of your notes, and need at least three different ones." +
          (write ? " An AI model can write some about anything the lesson taught." : "")),
      ...wrong.map((q) => h("p", {}, h("strong", {}, q.options[q.answer]), " ", h("small", {}, placeNode(q)))),
      h("div", { className: "bar" }, order.length > 0 && button("Start again", () => scenarioPage(kind, id), "primary"),
        h("a", { href: "#/progress" }, "Your progress")));
  };
  const ask = () => {
    if (at >= order.length) return end();
    const q = order[at];
    count.textContent = `Scenario ${at + 1} of ${order.length}`;
    const result = h("div", { hidden: true });
    const options = h("div", { className: "options", role: "radiogroup" });
    const choose = (n) => {
      const right = n === q.answer;
      if (!right) wrong.push(q);
      api("POST", "scenarios", { lesson: q.lesson, key: q.key, right }).catch((error) => toast(error.message));
      options.querySelectorAll("label").forEach((label, i) => {
        label.classList.toggle("right", i === q.answer);
        label.classList.toggle("wrong", i === n && !right);
        label.querySelector("input").disabled = true;
      });
      const next = button(at + 1 < order.length ? "Next" : "See how it went", () => ((at += 1), ask()), "primary");
      result.replaceChildren(
        h("p", {}, h("strong", {}, right ? "Right. " : "Not this one. "), right ? "" : `It is: ${q.options[q.answer]}`),
        ...(q.why ? [h("p", {}, q.why)] : []),
        h("p", {}, h("small", {}, placeNode(q), q.by_ai ? ". Written by AI, so compare it with the lesson." : "")),
        h("div", { className: "bar" }, next));
      result.hidden = false;
      next.focus();
    };
    options.append(...q.options.map((text, n) =>
      h("label", {}, h("input", { type: "radio", name: "option", onchange: () => choose(n) }), h("code", {}, text))));
    if (q.kind === "risk" || q.by_ai) options.classList.add("words");
    card.replaceChildren(h("h2", {}, q.question), ...(q.code ? [block(q.code)] : []), options, result);
  };
  view.replaceChildren(
    h("h1", {}, title),
    h("p", { className: "lead" }, "You are in a situation, and choose what to do."),
    kind === "lesson" ? tabs(id, "scenarios") : "",
    h("div", { className: "bar" }, write, h("a", { href: `#/${kind}/${id}` }, "Back to the notes")),
    count, card);
  ask();
}
