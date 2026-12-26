/** Shown to a browser without the key. */
import { app, field, h, takeKey, view } from "../ui.js";

let tried = false; // a key was entered, and it did not fit

/** Shown when the dashboard was opened without its key, for example by typing the address into another browser. */
export function keyPage() {
  const address = h("input", { id: "key-address", type: "password", autocomplete: "off", required: true });
  const wrong = h("p", { role: "alert", className: "problem" },
    tried ? "That key does not fit. Copy the address from the start window that is open now." : "");
  tried = false;
  view.replaceChildren(
    h("h1", {}, "Open your notes in this browser"),
    h("p", { className: "lead" }, "JotAlong is running. This browser only needs the key to your notes, once."),
    h("ol", {},
      h("li", {}, "Find the JotAlong start window, the one with text in it."),
      h("li", {}, "Copy the whole line that starts with ", h("code", {}, `${location.origin}/#token=`), "."),
      h("li", {}, "Paste it here.")),
    h("form", {
      onsubmit: (event) => {
        event.preventDefault();
        tried = takeKey(address.value);
        if (tried) app.route();
        else wrong.textContent = "That is not the whole address. It must include #token= and everything after it.";
      },
    },
    field("Address from the start window", address, "It is the key to your notes, so do not share it."),
    wrong,
    h("div", { className: "bar" }, h("button", { className: "primary" }, "Open my notes"))));
  address.focus();
}
