/** Runs on the JotAlong dashboard only, and connects this browser to it when the person asks. */
"use strict";

document.documentElement.dataset.jotalongExtension = chrome.runtime.getManifest().version;
document.dispatchEvent(new Event("jotalong-extension"));

// An extension that was installed again starts without a connection, so the page must ask instead of remembering.
chrome.runtime.sendMessage({ type: "is-paired" }).then((answer) => {
  if (!answer?.ok) return;
  document.documentElement.dataset.jotalongPaired = "already";
  document.dispatchEvent(new Event("jotalong-extension"));
});

document.addEventListener("click", async (event) => {
  // isTrusted keeps a script on the page from pressing the button itself.
  if (!event.isTrusted || !event.target.closest?.("#connect-extension")) return;
  const token = localStorage.getItem("jotalong-token");
  const answer = await chrome.runtime.sendMessage({ type: "pair", token });
  document.documentElement.dataset.jotalongPaired = answer?.ok ? "yes" : "no";
  document.dispatchEvent(new Event("jotalong-extension"));
});
