/**
 * The live notes in the side panel of the browser, which stays open beside the page whatever is clicked there.
 * The notes themselves are a page of the app. This one shows it, and says why when there is nothing to show.
 */
const state = document.getElementById("state");
let shown = "";
let frame = null;

async function look() {
  const { url, error } = await chrome.runtime.sendMessage({ type: "panel" });
  // Once the notes are there, they say themselves when the app stops, and go on when it is back.
  if (error === "offline" && frame) return;
  state.hidden = !error;
  if (error) {
    state.textContent =
      error === "unpaired"
        ? "This browser is not connected yet. Open the JotAlong dashboard and choose Connect."
        : "JotAlong is not running on this computer. Start it, and your notes appear here.";
    frame?.remove();
    frame = null;
    shown = "";
  } else if (url !== shown) {
    frame?.remove();
    frame = Object.assign(document.createElement("iframe"), { src: url, title: "Live notes" });
    shown = url;
    document.body.append(frame);
  }
}

const again = async () => {
  await look().catch(() => {});
  setTimeout(again, 3000);
};
again();
