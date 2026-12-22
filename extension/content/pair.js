/** Runs on the AutoNotes dashboard only, and connects this browser to it when the person asks. */
"use strict";

document.documentElement.dataset.autonotesExtension = chrome.runtime.getManifest().version;
document.dispatchEvent(new Event("autonotes-extension"));

document.addEventListener("click", async (event) => {
  // isTrusted keeps a script on the page from pressing the button itself.
  if (!event.isTrusted || !event.target.closest?.("#connect-extension")) return;
  const token = localStorage.getItem("autonotes-token");
  const answer = await chrome.runtime.sendMessage({ type: "pair", token });
  document.documentElement.dataset.autonotesPaired = answer?.ok ? "yes" : "no";
  document.dispatchEvent(new Event("autonotes-extension"));
});
