/** The dashboard. No framework and no build step: each page is a file in `pages`, and this one chooses. */
import { coursePage } from "./pages/course.js";
import { documentPage, documentsPage } from "./pages/documents.js";
import { examPage, examsPage } from "./pages/exams.js";
import { home } from "./pages/home.js";
import { keyPage } from "./pages/key.js";
import { labPage, scenarioPage } from "./pages/lab.js";
import { lessonPage } from "./pages/lesson.js";
import { LIBRARY, libraryPage } from "./pages/library.js";
import { livePage } from "./pages/live.js";
import { mapPage } from "./pages/map.js";
import { progressPage } from "./pages/progress.js";
import { askPage, search } from "./pages/search.js";
import { sidePage } from "./pages/side.js";
import { settingsPage } from "./pages/settings.js";
import { mockPage, testPage, weakPage } from "./pages/test.js";
import { refreshSide } from "./side.js";
import { $, app, beside, h, NoKey, takeKey, view } from "./ui.js";

takeKey(location.hash);

let latest = 0;
async function route() {
  const mine = ++latest;
  app.opened++;
  app.leave?.();
  app.leave = null;
  if (!location.hash.startsWith("#/search/") && document.activeElement !== $("q")) $("q").value = "";
  const [, page = "", arg = "", number = ""] = location.hash.split("/");
  try {
    const lessons = await refreshSide();
    if (mine !== latest) return;
    if (page === "live" || (beside && !page)) await livePage();
    else if (page === "lesson") await lessonPage(Number(arg));
    else if (page === "side" || page === "learn") await sidePage(Number(arg), number ? Number(number) : undefined);
    else if (page === "map") await mapPage(decodeURIComponent(arg));
    else if (page === "course") await coursePage(Number(arg));
    else if (page === "documents") await documentsPage(Number(arg));
    else if (page === "document") await documentPage(Number(arg));
    else if (page === "test") await testPage(["course", "weak"].includes(arg) ? arg : "lesson", Number(number));
    else if (page === "lab") await labPage(Number(arg));
    else if (page === "scenarios") await scenarioPage(arg === "course" ? "course" : "lesson", Number(number));
    else if (page === "progress") await progressPage();
    else if (page === "review") await testPage("review");
    else if (page === "ask") await askPage(decodeURIComponent(arg), Number(number));
    else if (page === "weak") await weakPage();
    else if (page === "mock") await mockPage(Number(arg));
    else if (page === "exams") await examsPage();
    else if (page === "exam") await examPage(Number(arg));
    else if (page === "library") await libraryPage(LIBRARY[arg] ? arg : "concepts");
    else if (page === "search") await search(decodeURIComponent(arg));
    else if (page === "settings") await settingsPage();
    else await home(lessons);
  } catch (error) {
    if (mine !== latest) return;
    if (error instanceof NoKey) return keyPage();
    view.replaceChildren(h("h1", {}, "Something is in the way"), h("p", { className: "lead" }, error.message));
  }
}
app.route = route;

// The window beside the video keeps showing the live notes, so a link opens in the browser itself.
if (beside) {
  document.addEventListener("click", (event) => {
    const link = event.target.closest('a[href^="#/"]');
    if (!link) return;
    event.preventDefault();
    window.open(`/${link.getAttribute("href")}`, "_blank", "noopener");
  });
}

window.addEventListener("hashchange", () => {
  takeKey(location.hash); // pasted into a tab that already shows the dashboard, which does not load it again
  app.route();
  view.focus();
  window.scrollTo(0, 0);
});
document.addEventListener("keydown", (event) => {
  if (event.key !== "/" || event.ctrlKey || event.metaKey || event.altKey || event.target.closest("input, select, textarea")) return;
  if (!$("q").checkVisibility()) return;
  event.preventDefault();
  $("q").focus();
});
setInterval(() => {
  if (!beside && !document.hidden && !$("key-address") && (location.hash === "#/" || !location.hash)) app.route();
}, 4000);
app.route();
