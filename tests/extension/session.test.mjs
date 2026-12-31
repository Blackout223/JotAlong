import assert from "node:assert/strict";
import { test } from "node:test";

await import("../../extension/content/session.js");
const { Session } = globalThis.JotAlong;

test("a pause drops what was watched and read, and keeps the caption file", () => {
  const file = { source: "track", start: 0, end: 2, text: "a" };
  const session = { cues: [file, { source: "dom", start: 5, end: 6, text: "b" }], ranges: [[0, 9]] };
  Session.prototype.forget.call(session);
  assert.deepEqual(session, { cues: [file], ranges: [] });
});
