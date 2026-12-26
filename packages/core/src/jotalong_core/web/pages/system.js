/** Parts of the settings page about this installation: AI models, plugins, the start of JotAlong, and its data. */
import { api, app, button, field, h, toast } from "../ui.js";

const gigabytes = (bytes) => (bytes < 1e9 ? `${Math.round(bytes / 1e6)} MB` : `${(bytes / 1e9).toFixed(1)} GB`);
const short = (name) => name.replace(/:latest$/, "");
const named = (node, label) => (node.setAttribute("aria-label", label), node);

/** Models that Ollama has, and downloading one. `use` puts a name into the settings. */
export function modelBox(use) {
  const box = h("div", { className: "models" });
  let timer;
  const show = async () => {
    clearTimeout(timer);
    const { possible, problem, installed, suggested, memory, download } = await api("GET", "models");
    if (!possible) return box.replaceChildren(h("p", { className: "meta" }, "Models can be managed here when the service is Ollama."));
    const run = (work) => async () => { await work(); await show(); };
    const get = (name) => run(() => api("POST", "models", { name }));
    const other = named(h("input", { placeholder: "Another model, such as gemma3:4b", autocomplete: "off" }), "Name of another model");
    const have = installed.map((m) => short(m.name));
    const percent = download.total ? Math.floor((100 * download.done) / download.total) : 0;
    const wanting = (m) => memory > 0 && memory < m.memory * 0.9 &&
      h("span", { className: "problem" }, ` Wants ${m.memory} GB of memory, and this computer has ${Math.round(memory)}.`);
    box.replaceChildren(...[
      problem && h("p", { className: "problem" }, problem, " ",
        h("a", { href: "https://ollama.com/download", target: "_blank", rel: "noreferrer" }, "Get Ollama"), " ", button("Look again", show, "small")),
      download.running && h("div", { className: "now" },
        h("p", { role: "status" }, `Downloading ${download.name}: ${percent}%${download.total ? ` of ${gigabytes(download.total)}` : ""}`),
        h("progress", { max: 100, value: percent, "aria-label": `Download of ${download.name}` }),
        h("div", { className: "bar" }, button("Stop", run(() => api("POST", "models/stop"))))),
      !download.running && download.message && h("p", { role: "status" }, download.message),
      !problem && h("ul", { className: "kinds" },
        ...installed.map((m) => h("li", {},
          h("div", {}, h("strong", {}, short(m.name)), " ", h("small", {}, `${gigabytes(m.size)}, on this computer`)),
          h("div", { className: "pair" },
            named(button("Use", () => use(short(m.name)), "small"), `Use ${short(m.name)}`),
            named(button("Remove", run(async () => {
              if (confirm(`Remove ${m.name} from this computer? Other programs that use Ollama lose it too.`)) await api("DELETE", `models/${m.name}`);
            }), "small danger"), `Remove ${short(m.name)}`)))),
        ...suggested.filter((m) => !have.includes(m.name)).map((m) => h("li", {},
          h("div", {}, h("strong", {}, m.name), " ", h("small", {}, m.size), h("p", {}, m.text, wanting(m))),
          !download.running && named(button("Download", get(m.name), "small"), `Download ${m.name}`)))),
      !problem && !download.running && h("div", { className: "ask" }, other,
        button("Download", async () => { if (other.value.trim()) await get(other.value)(); })),
    ].filter(Boolean));
    if (download.running) {
      const opened = app.opened;
      timer = setTimeout(() => opened === app.opened && box.isConnected && show().catch(() => {}), 1000);
    }
  };
  box.append(button("Show the models on this computer", show));
  return h("div", { className: "field" }, h("strong", {}, "Models on this computer"),
    h("small", {}, "Ollama downloads a model from its own library, once, and only when you press Download."), box);
}

const GROUPS = {
  engines: "Writing notes", providers: "AI service", transcribers: "Speech to text", ocr: "Reading text on screen",
  exporters: "Notes app", documents: "Kind of document", formats: "File format",
};

/** The settings that one plugin added, with a button of their own. */
function pluginForm(p) {
  const inputs = p.fields.map((f) => {
    const type = typeof f.default;
    const input = f.choices.length
      ? h("select", {}, ...f.choices.map((c) => h("option", { value: c, selected: c === f.value }, c)))
      : type === "boolean"
        ? h("input", { type: "checkbox", checked: f.value })
        : h("input", { type: type === "number" ? "number" : f.secret ? "password" : "text", value: f.value });
    input.id = `p-${p.group}-${p.name}-${f.key}`;
    return [f, input, () => (type === "boolean" ? input.checked : type === "number" ? Number(input.value) : input.value)];
  });
  return h("section", {}, h("h3", {}, p.label),
    ...inputs.map(([f, input]) => (input.type === "checkbox"
      ? h("div", { className: "field" }, h("div", { className: "check" }, input, h("label", { for: input.id }, f.label)), f.help && h("small", {}, f.help))
      : field(f.label, input, f.help))),
    h("div", { className: "bar" }, button(`Save ${p.label}`, async () => {
      await api("PUT", `plugins/${p.group}/${p.name}`, Object.fromEntries(inputs.map(([f, , read]) => [f.key, read()])));
      toast("Saved.");
    })));
}

/** What is installed, with a form for each plugin that has settings. */
export async function pluginBox() {
  const all = await api("GET", "plugins");
  const own = all.filter((p) => !p.built_in);
  const list = (items) => h("ul", { className: "plugins" }, ...items.map((p) =>
    h("li", {}, h("strong", {}, p.label), `. ${GROUPS[p.group] || p.group}. `, h("small", {}, `${p.package} ${p.version}`),
      !p.ready && h("span", { className: "meta" }, ` ${p.message || "Not ready."}`))));
  return h("section", { className: "system" }, h("h2", {}, "Plugins"),
    own.length ? list(own)
      : h("p", { className: "meta" }, "You added none. A plugin can add a notes app, a kind of document, a file format or something else."),
    h("p", { className: "meta" }, "To add one, stop JotAlong and use the start file with ", h("code", {}, "plugins add"),
      " and its folder or name. A plugin can do everything that you can do on this computer, so add only what you trust."),
    ...all.filter((p) => p.fields.length).map(pluginForm),
    h("details", {}, h("summary", {}, "Built-in parts"), list(all.filter((p) => p.built_in))));
}

/** A shortcut, starting with the computer, and stopping JotAlong. */
export async function startBox() {
  const state = await api("GET", "startup");
  const tick = (what, label, help) => {
    const input = h("input", { type: "checkbox", id: `start-${what}`, checked: state[what] });
    input.onchange = async () => {
      try {
        await api("PUT", `startup/${what}`, { on: input.checked });
        toast(input.checked ? "Added." : "Removed.");
      } catch (error) {
        input.checked = !input.checked;
        toast(error.message);
      }
    };
    return h("div", { className: "field" }, h("div", { className: "check" }, input, h("label", { for: input.id }, label)), h("small", {}, help));
  };
  if (!state.possible && !state.stop) return "";
  return h("section", { className: "system" }, h("h2", {}, "Starting JotAlong"),
    state.possible && tick("menu", "Add JotAlong to my programs", "You can then open it like any other program, without a window that has to stay open."),
    state.possible && tick("login", "Start JotAlong with this computer", "It waits in the background, so the extension always finds it."),
    state.stop && h("div", { className: "bar" }, button("Stop JotAlong", async () => {
      if (!confirm("Stop JotAlong? No notes are taken until you start it again.")) return;
      await api("POST", "stop");
      app.opened++; // nothing is asked of it any more
      document.getElementById("view").replaceChildren(
        h("h1", {}, "JotAlong has stopped"), h("p", { className: "lead" }, "Start it again to go on. You can close this page."));
    })));
}

/** Is everything whole, and how long does the work take here? */
export function dataBox() {
  const answer = h("div", { role: "status" });
  const look = async () => {
    answer.replaceChildren("Checking…");
    const { problems, speed } = await api("GET", "health");
    answer.replaceChildren(...[
      problems.length ? h("ul", {}, ...problems.map((p) => h("li", { className: "problem" }, p.text))) : h("p", {}, "Everything is whole."),
      problems.some((p) => p.repair) && button("Put the search right", async () => {
        await api("POST", "health/repair");
        await look();
      }),
      speed.length > 0 && h("div", { className: "table" }, h("table", {},
        h("thead", {}, h("tr", {}, ...["Work on this computer", "Usual time", "For each minute of video"].map((x) => h("th", {}, x)))),
        h("tbody", {}, ...speed.map((s) => h("tr", {}, h("td", {}, s.work), h("td", {}, `${s.seconds} s`),
          h("td", {}, s.for_each_minute === null ? "" : `${s.for_each_minute} s`)))))),
    ].filter(Boolean));
  };
  return h("section", { className: "system" }, h("h2", {}, "Your data"),
    h("p", {}, "Looks for damage, lost screenshots and notes that the search misses, and shows how fast JotAlong works here."),
    h("div", { className: "bar" }, button("Check my data", look)), answer);
}
