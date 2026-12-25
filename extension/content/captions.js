/**
 * Reads captions two ways: from the video's text tracks, which hold the whole transcript with exact
 * times, or from the caption text the player draws on the page while it plays.
 */
"use strict";
var JotAlong = globalThis.JotAlong || {};
globalThis.JotAlong = JotAlong;

(() => {
  /** The best text track: what the person is watching with, else their language, else any. */
  const pickTrack = (video, language) => {
    const tracks = [...video.textTracks].filter((t) => t.kind === "subtitles" || t.kind === "captions");
    const short = (language || "").slice(0, 2).toLowerCase();
    return (
      tracks.find((t) => t.mode === "showing") ||
      tracks.find((t) => t.language.toLowerCase().startsWith(short)) ||
      tracks[0]
    );
  };

  // YouTube shows this in place of a caption when captions are turned on.
  const HINT = /\bclick\b.{0,8}\bfor settings$/i;

  class Captions {
    /** @param {(source: "track" | "dom", cues: {start: number, end: number, text: string}[]) => void} emit */
    constructor(video, selector, language, emit, isAd = () => false) {
      Object.assign(this, { video, selector, language, emit, isAd });
      this.sent = new Set();
      this.track = null;
      this.line = null;
      this.lastSeen = 0;
      this.held = false; // while it is unclear which lesson the player shows
      this.observer = new MutationObserver(() => this.readPage());
      const root = video.getRootNode(); // a player inside a web component has a small document of its own
      this.places = root === document ? [document] : [root, document];
      for (const place of this.places) {
        this.observer.observe(place, { childList: true, subtree: true, characterData: true });
      }
    }

    /** True when captions arrived in the last half minute of watching, so audio is not needed. */
    get working() {
      return Date.now() - this.lastSeen < 30000;
    }

    /** True when captions came in earlier and then stopped, for example because they were turned off. */
    get stopped() {
      return this.lastSeen > 0 && !this.video.paused && Date.now() - this.lastSeen > 45000;
    }

    /** Called every second. Text tracks load late and change with the language, so keep looking. */
    poll() {
      const track = pickTrack(this.video, this.language);
      if (!track) return;
      this.track = track;
      // "hidden" loads the cues without drawing them, so nothing changes on screen.
      if (track.mode === "disabled") track.mode = "hidden";
      const fresh = [];
      for (const cue of track.cues || []) {
        const text = cue.text || "";
        const id = `${cue.startTime}|${text}`;
        if (!text.trim() || this.sent.has(id) || !Number.isFinite(cue.endTime)) continue;
        this.sent.add(id);
        fresh.push({ start: cue.startTime, end: cue.endTime, text });
      }
      if (track.cues?.length) this.lastSeen = Date.now();
      for (let i = 0; i < fresh.length; i += 1000) this.emit("track", fresh.slice(i, i + 1000));
    }

    readPage() {
      if (this.held || this.track?.cues?.length || this.video.paused || this.video.seeking) return;
      if (this.isAd()) {
        this.line = null;
        return;
      }
      const parts = this.places.flatMap((place) => [...place.querySelectorAll(this.selector)]).map((e) => e.textContent.trim()).filter(Boolean);
      const text = parts.join(" ").replace(/\s+/g, " ");
      const now = this.video.currentTime;
      if (!text || HINT.test(text)) return this.flush(now);
      this.lastSeen = Date.now();
      if (!this.line) {
        this.line = { start: now, end: now, text };
      } else if (text.startsWith(this.line.text)) {
        this.line.text = text; // the same line, still growing word by word
      } else if (text !== this.line.text) {
        this.flush(now);
        this.line = { start: now, end: now, text };
      }
    }

    /** The line on screen is complete. Overlap between rolling lines is removed by the desktop app. */
    flush(now = this.video.currentTime) {
      if (!this.line) return;
      const { start, text } = this.line;
      this.line = null;
      const end = now > start && now - start < 30 ? now : start + Math.max(1, text.length / 15);
      this.emit("dom", [{ start, end, text }]);
    }

    /** After a jump the old line has no usable end time. */
    seeked() {
      this.line = null;
    }

    stop() {
      this.flush();
      this.observer.disconnect();
    }
  }

  JotAlong.Captions = Captions;
})();
