/** The side bar: courses, lessons and the pause button. */
import { $, api, app, h, lessonName } from "./ui.js";

export async function refreshSide() {
  const [next, lessons, known] = await Promise.all([api("GET", "status"), api("GET", "lessons"), api("GET", "courses")]);
  const ids = new Map(known.map((c) => [c.name, c.id]));
  app.status = next;
  $("pause").textContent = app.status.paused ? "Resume note-taking" : "Pause note-taking";
  $("review").textContent = app.status.review ? `Daily review (${app.status.review})` : "Daily review";
  $("edition").textContent = `${app.status.edition} · version ${app.status.version}`;
  const courses = Map.groupBy(lessons, (l) => l.course || "Other lessons");
  const entry = (href, label, className = "") => {
    const link = h("a", { href, className }, label);
    if (link.hash === location.hash) link.setAttribute("aria-current", "page");
    return link;
  };
  $("courses").replaceChildren(
    ...[...courses].flatMap(([course, items]) => [
      h("h2", {}, course),
      ids.has(course) && entry(`#/course/${ids.get(course)}`, "Whole course", "guide"),
      ...items
        .toSorted((a, b) => (a.number ?? 1e9) - (b.number ?? 1e9) || a.id - b.id)
        .map((l) => entry(`#/lesson/${l.id}`, lessonName(l))),
    ].filter(Boolean)),
  );
  return lessons;
}

$("pause").onclick = async () => {
  await api("POST", "pause", { paused: !app.status.paused });
  await app.route();
};
$("search").onsubmit = (event) => {
  event.preventDefault();
  location.hash = `#/search/${encodeURIComponent($("q").value.trim())}`;
};
