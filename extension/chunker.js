/**
 * Cuts a stream of sound into pieces that end in a pause, so no word is cut in half, and remembers which
 * moment of the video each piece belongs to. Has no browser dependencies, so it can be tested alone.
 */
export const RATE = 16000;

const MIN = 12 * RATE;
const MAX = 28 * RATE;
const QUIET_BLOCKS = 3;
const QUIET = 0.006;

export class Chunker {
  /** @param {(chunk: { t: number, rate: number, samples: Int16Array }) => void} emit */
  constructor(emit) {
    this.emit = emit;
    this.position = null;
    this.reset();
  }

  reset() {
    this.parts = [];
    this.length = 0;
    this.quiet = 0;
    this.loud = false;
  }

  /** The player reported where it is. `at` is the time of the report, in milliseconds. */
  move({ t, rate, playing, captions }, at) {
    const now = this.where(at);
    const jumped = now === null || Math.abs(now - t) > 1.5 || rate !== this.position.rate;
    if (this.length && (!playing || captions || jumped)) this.flush();
    this.position = playing && !captions ? { t, rate, at } : null;
  }

  where(at) {
    return this.position && this.position.t + ((at - this.position.at) / 1000) * this.position.rate;
  }

  /** @param {Float32Array} block @param {number} at when the block ended, in milliseconds */
  push(block, at) {
    if (!this.position) return;
    if (!this.length) {
      const started = at - (block.length / RATE) * 1000;
      this.start = Math.max(0, this.where(started));
      this.rate = this.position.rate;
    }
    let energy = 0;
    for (const v of block) energy += v * v;
    const silent = Math.sqrt(energy / block.length) < QUIET;
    this.quiet = silent ? this.quiet + 1 : 0;
    this.loud ||= !silent;
    this.parts.push(block);
    this.length += block.length;
    if (this.length >= MAX || (this.length >= MIN && this.quiet >= QUIET_BLOCKS)) this.flush();
  }

  flush() {
    const { parts, length, loud, start, rate } = this;
    this.reset();
    if (!loud || length < RATE / 2) return; // silence is not worth transcribing
    const samples = new Int16Array(length);
    let i = 0;
    for (const part of parts) for (const v of part) samples[i++] = Math.max(-1, Math.min(1, v)) * 32767;
    this.emit({ t: start, rate, samples });
  }
}

/** @param {Int16Array} samples */
export function wav(samples) {
  const buffer = new ArrayBuffer(44 + samples.length * 2);
  const view = new DataView(buffer);
  const word = (at, text) => [...text].forEach((c, i) => view.setUint8(at + i, c.charCodeAt(0)));
  word(0, "RIFF");
  view.setUint32(4, 36 + samples.length * 2, true);
  word(8, "WAVEfmt ");
  view.setUint32(16, 16, true);
  view.setUint16(20, 1, true);
  view.setUint16(22, 1, true);
  view.setUint32(24, RATE, true);
  view.setUint32(28, RATE * 2, true);
  view.setUint16(32, 2, true);
  view.setUint16(34, 16, true);
  word(36, "data");
  view.setUint32(40, samples.length * 2, true);
  for (let i = 0; i < samples.length; i++) view.setInt16(44 + i * 2, samples[i], true);
  return buffer;
}
