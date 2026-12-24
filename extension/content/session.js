/**
 * One lesson being watched: follows playback, collects captions and screenshots, and hands them over in
 * small batches. A batch is only forgotten once the desktop app has confirmed it, so nothing is lost
 * while that app restarts.
 */
"use strict";
var JotAlong = globalThis.JotAlong || {};
globalThis.JotAlong = JotAlong;

(() => {
  const SEND_EVERY = 4; // ticks, about seconds
  const MAX_WAITING = 20000;
  const RETRY = 10000; // milliseconds
  const LONGEST = 7 * 86400; // seconds that the desktop app accepts
  const sleep = (ms) => new Promise((resolve) => setTimeout(resolve, ms));

  const ask = async (message) => {
    try {
      return (await chrome.runtime.sendMessage(message)) || { error: "offline" };
    } catch {
      return { error: "offline" }; // the extension was updated or reloaded
    }
  };

  class Session {
    constructor(video, info, platform) {
      Object.assign(this, { video, info, platform });
      this.id = null;
      this.status = "connecting";
      this.settings = {};
      this.cues = [];
      this.ranges = [];
      this.last = null;
      this.ticks = 0;
      this.sending = false;
      this.loaded = { src: video.currentSrc, duration: video.duration, since: 0 };
      this.counts = { cues: 0, frames: 0 };
      this.captions = new JotAlong.Captions(
        video,
        JotAlong.captionSelector(info.url),
        document.documentElement.lang,
        (source, found) => {
          const cues = found
            .filter((cue) => cue.end > 0 && cue.end < LONGEST)
            .map(({ start, end, text }) => ({ start: Math.max(0, start), end, text: text.slice(0, 4000) }));
          this.counts.cues += cues.length;
          this.cues.push(...cues.map((cue) => ({ ...cue, source })));
          this.cues.splice(0, this.cues.length - MAX_WAITING);
        },
        () => Boolean(platform?.isAd?.(document)),
      );
      this.frames = new JotAlong.Frames(video);
      this.onSeek = () => {
        this.last = null;
        this.captions.seeked();
        this.tellPosition();
      };
      this.onChange = () => {
        this.follow();
        this.tellPosition();
      };
      this.onTime = () => this.follow();
      video.addEventListener("seeking", this.onSeek);
      video.addEventListener("timeupdate", this.onTime);
      for (const event of ["play", "pause", "ratechange", "seeked"]) video.addEventListener(event, this.onChange);
      this.open();
    }

    async open() {
      const answer = await ask({
        type: "open",
        lesson: { ...this.info, duration: Number.isFinite(this.video.duration) ? this.video.duration : null },
      });
      if (answer.id) {
        this.id = answer.id;
        this.settings = answer;
        this.status = "recording";
        this.tellPosition();
      } else {
        this.status = answer.error === "invalid" ? "refused" : answer.error;
      }
    }

    /** Remember what the player shows, and when that last changed. Returns whether it just did. */
    noteSource() {
      const { currentSrc: src, duration } = this.video;
      const changed = src !== this.loaded.src;
      if (changed) this.loaded = { src, duration, since: Date.now() };
      this.loaded.duration = duration;
      return changed;
    }

    get playing() {
      const v = this.video;
      return !v.paused && !v.ended && !v.seeking && v.readyState > 2 && !this.platform?.isAd?.(document);
    }

    /** Speech recognition needs to know which moment of the video it is hearing. */
    tellPosition() {
      if (!this.id) return;
      const { currentTime: t, playbackRate: rate } = this.video;
      ask({ type: "position", lesson: this.id, t, rate, playing: this.playing, captions: this.captions.working });
    }

    async tick() {
      this.ticks++;
      if (this.playing) {
        this.captions.poll();
        if (this.settings.capture_frames && this.status === "recording") await this.picture();
      }
      if (this.ticks % SEND_EVERY === 0) {
        if (this.playing) this.tellPosition();
        await this.send();
      }
    }

    /** Keep track of which parts were really watched. */
    follow() {
      if (this.video.seeking || this.platform?.isAd?.(document)) {
        this.last = null;
        return;
      }
      const now = { wall: performance.now() / 1000, t: this.video.currentTime };
      if (this.last) {
        const moved = now.t - this.last.t;
        const expected = (now.wall - this.last.wall) * this.video.playbackRate;
        // Playback that ran on normally. Anything else was a jump.
        if (moved > 0 && moved < expected + 2) this.addRange(this.last.t, now.t);
      }
      this.last = now;
    }

    addRange(a, b) {
      const current = this.ranges.at(-1);
      if (current && Math.abs(current[1] - a) < 0.5) current[1] = b;
      else this.ranges.push([a, b]);
    }

    async picture() {
      if (this.frames.blocked) {
        // The browser protects this picture from the page. A picture of the visible tab still works
        // when the player is not inside another site's frame.
        if (window === window.top && !document.hidden && this.ticks % 10 === 0) await this.tabPicture("scene");
        return;
      }
      if (!this.frames.check()) return;
      const t = this.video.currentTime;
      const image = await this.frames.grab();
      if (image) this.sendFrame(t, image, "scene");
    }

    async sendFrame(t, image, reason) {
      const answer = await ask({ type: "frame", lesson: this.id, t, image, reason });
      if (answer.result === "saved") this.counts.frames++;
      return answer;
    }

    tabPicture(reason) {
      const box = this.video.getBoundingClientRect();
      const inTop = window === window.top;
      const rect = inTop ? { x: box.x, y: box.y, w: box.width, h: box.height, view: innerWidth } : null;
      return ask({ type: "tab-frame", lesson: this.id, t: this.video.currentTime, rect, reason });
    }

    async send() {
      if (this.sending) return;
      this.sending = true;
      try {
        if (!this.id) await this.open();
        if (!this.id) return;
        const source = this.cues[0]?.source;
        const cues = this.cues.filter((c) => c.source === source).slice(0, 1000);
        if (cues.length) {
          const body = { source, cues: cues.map(({ start, end, text }) => ({ start, end, text })) };
          if (!this.accepted(await ask({ type: "cues", lesson: this.id, body }))) return;
          const done = new Set(cues);
          this.cues = this.cues.filter((c) => !done.has(c));
        }
        if (this.ranges.length) {
          const ranges = this.ranges.slice(0, 500).map((r) => [...r]);
          if (!this.accepted(await ask({ type: "progress", lesson: this.id, ranges, silent: this.captions.stopped }))) return;
          this.ranges = this.ranges.filter((r, i) => !ranges[i] || r[1] !== ranges[i][1]);
        }
      } finally {
        this.sending = false;
      }
    }

    accepted(answer) {
      // Something the app can never accept is dropped, or everything after it would wait forever.
      if (!answer.error || answer.error === "invalid") {
        this.status = "recording";
        return true;
      }
      this.status = answer.error;
      if (answer.error === "gone") this.id = null; // deleted in the dashboard, so start again
      if (answer.error === "paused") {
        // Paused means "do not keep this", not "keep it for later".
        this.cues = [];
        this.ranges = [];
      }
      return false;
    }

    async rename(info) {
      this.info = info;
      await this.open();
    }

    mark(kind, text = "") {
      return ask({ type: "mark", lesson: this.id, t: this.video.currentTime, kind, text });
    }

    async screenshot() {
      const image = await this.frames.grab();
      return image ? this.sendFrame(this.video.currentTime, image, "manual") : this.tabPicture("manual");
    }

    summary() {
      return {
        title: this.info.title,
        course: this.info.course,
        t: this.video.currentTime,
        duration: Number.isFinite(this.video.duration) ? this.video.duration : null,
        playing: this.playing,
        status: this.status,
        captions: this.captions.working,
        stopped: this.captions.stopped,
        speech_ready: Boolean(this.settings.speech_ready),
        lesson: this.id,
        ...this.counts,
      };
    }

    async finish() {
      this.follow();
      this.stop();
      if (!(await this.handOver())) this.keepTrying();
    }

    /** Send what is left and ask for the note. Returns false when the desktop app does not answer. */
    async handOver() {
      for (let i = 0; i < 50 && (this.sending || this.cues.length || this.ranges.length); i++) {
        if (this.sending) {
          await sleep(100);
          continue;
        }
        await this.send();
        if (this.status !== "recording") break;
      }
      if (this.status === "offline") return false;
      return !this.id || (await ask({ type: "finish", lesson: this.id })).error !== "offline";
    }

    /** The app may be starting again. Try for ten minutes, without holding up the next lesson. */
    async keepTrying() {
      for (let i = 0; i < 60; i++) {
        await sleep(RETRY);
        if (await this.handOver()) return;
      }
    }

    stop() {
      this.captions.stop();
      this.video.removeEventListener("seeking", this.onSeek);
      this.video.removeEventListener("timeupdate", this.onTime);
      for (const event of ["play", "pause", "ratechange", "seeked"]) {
        this.video.removeEventListener(event, this.onChange);
      }
    }
  }

  JotAlong.Session = Session;
  JotAlong.ask = ask;
})();
