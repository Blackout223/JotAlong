/**
 * Takes a screenshot when the picture changed in a meaningful way and then held still, such as a new
 * slide or a finished command. A presenter's moving face does not count as a change.
 */
"use strict";
var JotAlong = globalThis.JotAlong || {};
globalThis.JotAlong = JotAlong;

(() => {
  const W = 48;
  const H = 27;
  const LEVEL = 12; // brightness difference that counts, of 255
  // Share of the picture that must differ from the last screenshot, by how many the person wants.
  const CHANGED = { few: 0.05, normal: 0.012, many: 0.005 };
  const STILL = 0.004; // share that may still move while we call the picture settled
  const BUSY = 0.35; // cells that move this often belong to a webcam or animation

  class Frames {
    constructor(video) {
      this.video = video;
      this.small = new OffscreenCanvas(W, H).getContext("2d", { willReadFrequently: true });
      this.last = null; // cells of the last screenshot
      this.previous = null; // cells a moment ago
      this.motion = new Float32Array(W * H);
      this.blocked = false;
      this.wanted = "normal";
      this.gap = 0; // seconds of video between two screenshots
      this.takenAt = null;
    }

    /** Is it too early for another automatic screenshot? Going back in the video does not count as early. */
    early() {
      const since = this.takenAt === null ? Infinity : this.video.currentTime - this.takenAt;
      return since >= 0 && since < this.gap;
    }

    sample() {
      this.small.drawImage(this.video, 0, 0, W, H);
      const { data } = this.small.getImageData(0, 0, W, H); // throws when the video is cross-origin
      const cells = new Uint8Array(W * H);
      for (let i = 0; i < cells.length; i++) {
        cells[i] = (data[i * 4] * 3 + data[i * 4 + 1] * 6 + data[i * 4 + 2]) / 10;
      }
      return cells;
    }

    differs(a, b) {
      let changed = 0;
      let counted = 0;
      for (let i = 0; i < a.length; i++) {
        if (this.motion[i] > BUSY) continue;
        counted++;
        if (Math.abs(a[i] - b[i]) > LEVEL) changed++;
      }
      // When nearly everything moves it is a film scene, not teaching material.
      return counted < a.length * 0.25 ? 0 : changed / counted;
    }

    /** Called about once a second while playing. Returns true when a screenshot is worth taking. */
    check() {
      if (this.blocked || !this.video.videoWidth) return false;
      let cells;
      try {
        cells = this.sample();
      } catch {
        this.blocked = true;
        return false;
      }
      const previous = this.previous;
      this.previous = cells;
      if (!previous) return false;
      for (let i = 0; i < cells.length; i++) {
        const moved = Math.abs(cells[i] - previous[i]) > LEVEL ? 1 : 0;
        this.motion[i] = this.motion[i] * 0.9 + moved * 0.1;
      }
      if (this.differs(cells, previous) > STILL) return false;
      if (this.last && this.differs(cells, this.last) < (CHANGED[this.wanted] ?? CHANGED.normal)) return false;
      if (this.early()) return false; // it is still new later, unless the picture went back
      this.last = cells;
      this.takenAt = this.video.currentTime;
      return true;
    }

    /** The full picture as a JPEG data URL, or null when the browser does not allow reading it. */
    async grab() {
      const { videoWidth: w, videoHeight: h } = this.video;
      if (!w) return null;
      const scale = Math.min(1, 1920 / w);
      const canvas = new OffscreenCanvas(Math.round(w * scale), Math.round(h * scale));
      try {
        canvas.getContext("2d").drawImage(this.video, 0, 0, canvas.width, canvas.height);
        const blob = await canvas.convertToBlob({ type: "image/jpeg", quality: 0.85 });
        return await new Promise((resolve, reject) => {
          const reader = new FileReader();
          reader.onload = () => resolve(reader.result);
          reader.onerror = () => reject(reader.error);
          reader.readAsDataURL(blob);
        });
      } catch {
        this.blocked = true;
        return null;
      }
    }
  }

  JotAlong.Frames = Frames;
})();
