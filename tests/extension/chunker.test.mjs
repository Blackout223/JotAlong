import assert from "node:assert/strict";
import { test } from "node:test";
import { Chunker, RATE, wav } from "../../extension/chunker.js";

const BLOCK = 1600; // a tenth of a second
const loud = () => new Float32Array(BLOCK).fill(0.2);
const quiet = () => new Float32Array(BLOCK);

/** Feed blocks from `at` on, and return the time after the last one. */
function feed(chunker, make, seconds, at) {
  for (let i = 0; i < seconds * 10; i++) chunker.push(make(), (at += 100));
  return at;
}

function setup() {
  const chunks = [];
  return { chunks, chunker: new Chunker((c) => chunks.push(c)) };
}

const playing = { rate: 1, playing: true, captions: false };

test("cuts at the first pause after the minimum length", () => {
  const { chunks, chunker } = setup();
  chunker.move({ t: 100, ...playing }, 0);
  let at = feed(chunker, loud, 14, 0);
  assert.equal(chunks.length, 0);
  feed(chunker, quiet, 1, at);
  assert.equal(chunks.length, 1);
  assert.ok(Math.abs(chunks[0].t - 100) < 0.01);
  assert.ok(Math.abs(chunks[0].samples.length / RATE - 14.3) < 0.01);
});

test("cuts endless speech at the maximum length, and times follow on", () => {
  const { chunks, chunker } = setup();
  chunker.move({ t: 0, ...playing }, 0);
  feed(chunker, loud, 60, 0);
  assert.equal(chunks.length, 2);
  assert.ok(Math.abs(chunks[1].t - 28) < 0.01);
});

test("a jump starts a new piece at the new position", () => {
  const { chunks, chunker } = setup();
  chunker.move({ t: 0, ...playing }, 0);
  const at = feed(chunker, loud, 5, 0);
  chunker.move({ t: 300, ...playing }, at);
  feed(chunker, loud, 28, at);
  assert.deepEqual(chunks.map((c) => Math.round(c.t)), [0, 300]);
  assert.equal(chunks[0].samples.length, 5 * RATE);
});

test("double speed is taken into account", () => {
  const { chunks, chunker } = setup();
  chunker.move({ t: 10, ...playing, rate: 2 }, 0);
  feed(chunker, loud, 56, 0);
  assert.equal(chunks[0].rate, 2);
  assert.ok(Math.abs(chunks[1].t - (10 + 56)) < 0.01);
});

test("nothing is kept while paused, in silence, or when captions work", () => {
  const { chunks, chunker } = setup();
  let at = feed(chunker, loud, 30, 0);
  chunker.move({ t: 0, ...playing, captions: true }, at);
  at = feed(chunker, loud, 30, at);
  chunker.move({ t: 0, ...playing }, at);
  feed(chunker, quiet, 60, at);
  assert.equal(chunks.length, 0);
});

test("writes a valid WAV header", () => {
  const view = new DataView(wav(new Int16Array([1, -2, 3])));
  assert.equal(view.byteLength, 50);
  assert.equal(view.getUint32(24, true), RATE);
  assert.equal(view.getUint32(40, true), 6);
  assert.equal(view.getInt16(46, true), -2);
});
