import assert from "node:assert/strict";
import { test } from "node:test";

let shade = 0; // how many of the 48 × 27 cells are bright
globalThis.OffscreenCanvas = class {
  getContext() {
    return {
      drawImage() {},
      getImageData: () => ({ data: new Uint8ClampedArray(48 * 27 * 4).fill(255, 0, shade * 4) }),
    };
  }
};
await import("../../extension/content/frames.js");

/** Show a picture for three seconds and say whether a screenshot was wanted. */
function show(frames, cells, t) {
  shade = cells;
  let taken = false;
  for (let i = 0; i < 3; i++) {
    frames.video.currentTime = t + i;
    taken = frames.check() || taken;
  }
  return taken;
}

const start = (wanted, gap = 0) => {
  const frames = new globalThis.JotAlong.Frames({ videoWidth: 1280, videoHeight: 720, currentTime: 0 });
  Object.assign(frames, { wanted, gap });
  assert.ok(show(frames, 100, 0));
  return frames;
};

test("a small change counts by how many screenshots are wanted", () => {
  const cells = 48 * 27;
  const small = 100 + Math.ceil(cells * 0.007);
  const middle = 100 + Math.ceil(cells * 0.02);
  assert.deepEqual(["few", "normal", "many"].map((x) => show(start(x), small, 10)), [false, false, true]);
  assert.deepEqual(["few", "normal", "many"].map((x) => show(start(x), middle, 10)), [false, true, true]);
  assert.equal(show(start(undefined), middle, 10), true); // while the app is off, its settings are unknown
});

test("a change that came too early is taken later", () => {
  const frames = start("normal", 30);
  assert.equal(show(frames, 400, 10), false);
  assert.equal(show(frames, 400, 40), true);
  assert.equal(show(frames, 100, 5), true); // somebody went back in the video
});
