/** Settings, backups and the other devices. */
import { connectCard } from "./home.js";
import { reportButton } from "./lesson.js";
import { dataBox, modelBox, pluginBox, startBox } from "./system.js";
import { refreshSide } from "../side.js";
import { api, app, button, field, h, toast, view } from "../ui.js";

export async function settingsPage() {
  const mine = ++app.opened;
  const { values, notes_dir, vaults, data_dir } = await api("GET", "settings");
  const inputs = {};
  const pick = h("input", { type: "file", accept: ".zip", hidden: true, onchange: async () => {
    const [file] = pick.files;
    pick.value = "";
    if (!file || !confirm(`Go back to ${file.name}? It replaces all lessons and notes in JotAlong when you start it the next time. What is here now is kept in the backups folder.`)) return;
    const response = await fetch("/api/restore", { method: "POST", body: file, headers: { Authorization: `Bearer ${localStorage.getItem("jotalong-token") || ""}` } });
    const answer = await response.json().catch(() => ({}));
    toast(response.ok ? "The backup is ready. Close JotAlong and start it again to use it." : answer.detail || "That did not work.");
  } });
  pick.setAttribute("aria-label", "Backup file");
  const use = (key, input) => ((inputs[key] = input), (input.id = `s-${key}`), input);
  const text = (key, props = {}) => use(key, h("input", { value: values[key], ...props }));
  const check = (key, label, help) =>
    h("div", { className: "field" },
      h("div", { className: "check" }, use(key, h("input", { type: "checkbox", checked: values[key] })), h("label", { for: `s-${key}` }, label)),
      help && h("small", {}, help));
  const choose = (key, options) =>
    use(key, h("select", { value: values[key] }, ...options.map(([value, label, disabled = false]) =>
      h("option", { value, disabled, selected: value === values[key] }, label))));
  const plugins = (items) => [
    ["auto", "Automatic"],
    ...items.map((p) => [p.name, p.available ? p.name : `${p.name} (not installed)`, !p.available]),
    ["off", "Off"],
  ];
  const ai = app.status.engines.some((e) => e.uses_ai);

  const only = {
    markdown: [field("Notes folder", text("notes_dir", { placeholder: notes_dir }), "Leave empty to use the folder shown.")],
    obsidian: [
      field("Obsidian vault", text("obsidian_vault", { placeholder: vaults[0] || "/path/to/your/vault" }),
        vaults.length ? `Found on this computer: ${vaults.join(", ")}` : "The folder that Obsidian opens."),
      check("link_own_notes", "Link to my own notes",
        "When a note of yours is named after something in the lesson, such as Phishing, the new note links to it. Your notes are not changed."),
    ],
    logseq: [field("Logseq graph folder", text("logseq_graph"), "File graphs only. Database graphs are not supported yet.")],
    joplin: [
      field("Joplin address", text("joplin_url")),
      field("Joplin token", text("joplin_token", { type: "password" }), "In Joplin: Settings, Web Clipper, turn on the service and copy the token."),
    ],
  };
  const groups = Object.entries(only).map(([name, fields]) => [name, h("div", { className: "field" }, ...fields)]);
  const destination = choose("destination", app.status.exporters.map((e) => [e.name, e.label]));
  const showDestination = () => groups.forEach(([name, node]) => (node.hidden = name !== destination.value));
  destination.onchange = showDestination;
  if (!values.obsidian_vault && vaults.length === 1) inputs.obsidian_vault.value = vaults[0];

  const save = async () => {
    const changes = {};
    for (const [key, input] of Object.entries(inputs)) {
      changes[key] = input.type === "checkbox" ? input.checked : typeof values[key] === "number" ? Number(input.value) : input.value.trim();
    }
    await api("PUT", "settings", changes);
  };
  const test = (group, label) => {
    // The answer can say what to enter instead, so it stays on the page.
    const answer = h("p", { role: "status" });
    const work = async () => {
      answer.textContent = "Checking…";
      try {
        await save();
        const { ok, message, example, missing, instead } = await api("POST", `check/${group}`);
        answer.className = ok ? "" : "problem";
        answer.textContent = message || (ok ? "Saved. This works." : "This does not work yet.");
        if (example) answer.append(h("br"), "A note goes to ", h("code", {}, example));
        if (missing) {
          const them = missing === 1 ? "it" : "them";
          answer.append(h("br"), `${missing} of your notes ${missing === 1 ? "is" : "are"} not there yet. `,
            button(`Save ${them} there now`, async () => {
              const { saved, problem } = await api("POST", "save-missing");
              answer.textContent = `${saved} note${saved === 1 ? "" : "s"} saved. ${problem}`;
            }));
        }
        if (Object.keys(instead || {}).length) {
          answer.append(h("br"), button("Use these settings", async () => {
            for (const [key, value] of Object.entries(instead)) inputs[key].value = value;
            await work();
          }, "primary"));
        }
      } catch (error) {
        answer.textContent = "";
        throw error;
      }
    };
    return h("div", {}, button(label, work), answer);
  };

  const form = h("form", {
    onsubmit: async (event) => {
      event.preventDefault();
      try {
        await save();
        toast("Settings saved.");
        await refreshSide();
      } catch (error) {
        toast(error.message);
      }
    },
  },
  h("fieldset", {},
    h("legend", {}, "How notes are written"),
    ai && field("Write notes", choose("engine", app.status.engines.map((e) => [e.name, e.label])),
      "Without AI, fixed rules pick and sort what was said. With AI, the model below explains it. If the model is unavailable, the note is written without AI."),
    field("Template", choose("template", app.status.templates.map((t) => [t.name, t.name[0].toUpperCase() + t.name.slice(1)])),
      app.status.templates.map((t) => `${t.name}: ${t.description}`).join(" ")),
    field("Length", choose("note_length", [["short", "Short: every fact once, for learning"], ["full", "Full: everything, for looking things up"]]),
      "You can switch a single note on its page. The full version is always kept."),
    check("timestamps", "Show timestamps",
      "Times in the video that you can click. Without them, notes are cleaner."),
    field("Screenshot size", choose("screenshot_size", [["small", "Small"], ["medium", "Medium"], ["original", "Original size"]]),
      "In Obsidian, Joplin and Logseq. In JotAlong itself, click a screenshot to enlarge it."),
    h("div", {}, button("Use this look for all my notes", async () => {
      await save();
      const { changed, kept } = await api("POST", "look");
      toast(`${changed} note${changed === 1 ? "" : "s"} changed.${kept ? ` ${kept} that you edited ${kept === 1 ? "was" : "were"} left alone.` : ""}`);
    })),
    field("Cover", choose("notes_scope", [["watched", "Only the parts I watched"], ["full", "The whole lesson when captions allow it"]])),
    check("auto_generate", "Write the note when a lesson ends"),
    check("course_guides", "Also add a Course guide to my notes",
      "This puts an extra file, called Course guide, next to your lesson notes. It sums up all lessons of a course, and is written once a course has two notes. " +
      "Without this, you only get your lesson notes. Unticking it leaves files that are already there, so delete those yourself."),
    field("Minutes without playback before a lesson counts as ended", text("idle_minutes", { type: "number", min: 1, max: 120 }))),
  ai && h("fieldset", {},
    h("legend", {}, "AI model"),
    field("Service", choose("provider", app.status.providers.map((p) => [p, { ollama: "Ollama", "openai-compatible": "OpenAI-compatible server" }[p] || p]))),
    field("Address", text("provider_url")),
    field("Model", text("model"), "Small and quick: qwen3.5:2b. Balanced: qwen3.5:4b. Best on a good graphics card: qwen3.5:9b."),
    field("Model for describing screenshots", text("vision_model"), "Leave empty to skip this. It adds about a minute per screenshot without a graphics card."),
    field("Key", text("provider_key", { type: "password" }), "Only needed for some services."),
    check("allow_external", "Allow an AI service outside this computer",
      "Off by default. JotAlong then still asks once for each course before it sends anything of it to the address above."),
    field("Model for searching by meaning", text("search_model"),
      "Leave empty to search by words only. With embeddinggemma, Ask your notes also finds parts that use other words than your question. " +
      "You can download it below. It only works with a model on this computer."),
    modelBox((name) => {
      const key = /embed/.test(name) ? "search_model" : "model";
      inputs[key].value = name;
      toast(`${name} is entered as the ${key === "model" ? "model" : "model for searching by meaning"}. Press Save settings to use it.`);
    }),
    test("provider", "Save and test the model")),
  h("fieldset", {},
    h("legend", {}, "Where notes go"),
    field("Notes app", destination),
    ...groups.map(([, node]) => node),
    field("Name of each note", text("path_template"), "To save into a folder, new or existing, put it first: Study/Security+/{title}. You can use {course}, {lesson}, {title}, {platform} and {date}."),
    field("Folder for screenshots", text("attachments_template")),
    test("destination", "Save and test this destination")),
  h("fieldset", {},
    h("legend", {}, "What is captured"),
    check("capture_frames", "Take screenshots when the picture changes"),
    field("How many screenshots", choose("screenshot_changes", [["few", "Few: only when most of the picture is new"], ["normal", "Normal"], ["many", "Many: also after a small change, such as one line of code"]]),
      "More screenshots help to put long files together, and take more space and time to read."),
    field("Least seconds between two screenshots", text("screenshot_gap", { type: "number", min: 0, max: 600 }), "0 takes one whenever the picture changed. The screenshots you take yourself always count."),
    field("Most screenshots in one note", text("max_screenshots", { type: "number", min: 0, max: 50 })),
    field("Reading text on screen", choose("ocr", plugins(app.status.ocr))),
    field("Speech to text for videos without captions", choose("speech", plugins(app.status.transcribers)),
      app.status.speech_ready ? "Sound is turned into text on this computer and then deleted." : "Not installed. To add it, start JotAlong again and answer y when it asks about videos without captions."),
    field("Whisper model", choose("whisper_model", ["tiny", "base", "small", "medium", "large-v3-turbo"].map((m) => [m, m])),
      "Larger models make fewer mistakes and need more memory and time."),
    field("Language of your courses", text("language", { maxLength: 10 }), "A code such as en, es or de.")),
  h("fieldset", {},
    h("legend", {}, "Backup"),
    h("p", {}, "One file with all lessons, notes, screenshots and settings. Keys and passwords are left out."),
    h("div", { className: "bar" },
      button("Save a backup", async () => toast(`Saved ${(await api("POST", "backup")).file}`)),
      button("Go back to a backup", () => pick.click())), pick),
  h("p", { className: "meta" }, `Everything is stored in ${data_dir}. JotAlong sends nothing anywhere unless you allow it above.`),
  h("div", { className: "bar" }, h("button", { className: "primary" }, "Save settings")),
  reportButton());
  showDestination();
  const [start, plugged] = await Promise.all([startBox(), pluginBox()]);
  if (mine !== app.opened) return;
  view.replaceChildren(h("h1", {}, "Settings"), connectCard(document.documentElement.dataset.jotalongExtension), form, start, dataBox(), plugged);
}
