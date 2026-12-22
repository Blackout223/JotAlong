/** Hands over the sound in blocks of about a tenth of a second. */
class Tap extends AudioWorkletProcessor {
  constructor() {
    super();
    this.block = new Float32Array(1600);
    this.used = 0;
  }

  process([input]) {
    const channel = input[0];
    if (channel) {
      for (const value of channel) {
        this.block[this.used++] = value;
        if (this.used === this.block.length) {
          this.port.postMessage(this.block, [this.block.buffer]);
          this.block = new Float32Array(1600);
          this.used = 0;
        }
      }
    }
    return true;
  }
}

registerProcessor("tap", Tap);
