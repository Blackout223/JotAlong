/**
 * One lesson being watched: follows playback, collects captions and screenshots, and hands them over in
 * small batches. A batch is only forgotten once the desktop app has it, or the browser keeps it on disk for
 * that app, so nothing is lost while the app is not running.
 */
"use strict";
var JotAlong = globalThis.JotAlong || {};
globalThis.JotAlong = JotAlong;

(() => {
  const SEND_EVERY = 4; // ticks, about seconds
  const MAX_WAITING = 20000;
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
      this.length = video.duration; // of the lesson. The player may show something else later.
      this.held = false; // the player loaded something, and it is not clear yet if that is still this lesson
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
      this.onEmptied = () => this.hold();
      video.addEventListener("seeking", this.onSeek);
      video.addEventListener("timeupdate", this.onTime);
      video.addEventListener("emptied", this.onEmptied);
      for (const event of ["play", "pause", "ratechange", "seeked"]) video.addEventListener(event, this.onChange);
      this.open();
    }

    get about() {
      return { ...this.info, duration: Number.isFinite(this.length) ? this.length : null };
    }

    /** Hand over something of this lesson. The app may not know the lesson yet, so its description goes along. */
    tell(type, more) {
      return ask({ type, lesson: this.id, info: this.about, ...more });
    }

    /** While the app is not running the browser keeps everything, so note-taking goes on. */
    get recording() {
      return this.status === "recording" || this.status === "offline";
    }

    async open() {
      const answer = await ask({ type: "open", lesson: this.about });
      if (answer.id) {
        this.id = answer.id;
        this.settings = answer;
        this.frames.wanted = answer.screenshot_changes;
        this.frames.gap = answer.screenshot_gap || 0;
        this.status = "recording";
        this.tellPosition();
      } else {
        this.status = answer.error === "invalid" ? "refused" : answer.error;
      }
    }

    /** The player loads something. Nothing is filed under this lesson until it is known what that is. */
    hold() {
      this.held = this.captions.held = true;
      this.last = null;
      this.captions.flush();
      this.loaded.since = Date.now();
    }

    release() {
      this.held = this.captions.held = false;
    }

    /** Notice a new source, also when the player announced none. */
    noteSource() {
      const { currentSrc: src, duration } = this.video;
      if (src !== this.loaded.src && !this.held) this.hold();
      Object.assign(this.loaded, { src, duration });
    }

    /** Whether the player shows a video of another length. A change of quality keeps the length. */
    get replaced() {
      const { duration } = this.video;
      const known = Number.isFinite(duration) && Number.isFinite(this.length);
      return known && Math.abs(duration - this.length) > Math.max(5, this.length * 0.02);
    }

    get playing() {
      const v = this.video;
      return !v.paused && !v.ended && !v.seeking && v.readyState > 2 && !this.platform?.isAd?.(document);
    }

    /** Speech recognition needs to know which moment of the video it is hearing. */
    tellPosition() {
      if (!this.recording || this.held) return;
      const { currentTime: t, playbackRate: rate } = this.video;
      this.tell("position", { t, rate, playing: this.playing, captions: this.captions.working });
    }

    async tick() {
      this.ticks++;
      if (this.playing) {
        this.captions.poll();
        if ((this.settings.capture_frames ?? true) && this.recording) await this.picture();
      }
      if (this.ticks % SEND_EVERY === 0) {
        if (this.playing) this.tellPosition();
        await this.send();
      }
    }

    /** Keep track of which parts were really watched. */
    follow() {
      if (this.held || this.video.seeking || this.platform?.isAd?.(document)) {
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
        if (window === window.top && !document.hidden && this.ticks % 10 === 0 && !this.frames.early()) {
          this.frames.takenAt = this.video.currentTime;
          await this.tabPicture("scene");
        }
        return;
      }
      if (!this.frames.check()) return;
      const t = this.video.currentTime;
      const image = await this.frames.grab();
      if (image) this.sendFrame(t, image, "scene");
    }

    async sendFrame(t, image, reason) {
      const answer = await this.tell("frame", { t, image, reason });
      if (answer.result === "saved") this.counts.frames++;
      return answer;
    }

    tabPicture(reason) {
      const box = this.video.getBoundingClientRect();
      const inTop = window === window.top;
      const rect = inTop ? { x: box.x, y: box.y, w: box.width, h: box.height, view: innerWidth } : null;
      return this.tell("tab-frame", { t: this.video.currentTime, rect, reason });
    }

    async send() {
      if (this.sending) return;
      this.sending = true;
      try {
        // A lesson that only played during a pause is not a lesson that was watched, so wait until it plays again.
        if (!this.id && this.status === "paused" && !this.playing) return this.forget();
        if (!this.id) await this.open();
        if (this.status === "paused") this.forget();
        if (!this.id && this.status !== "offline") return;
        const source = this.cues[0]?.source;
        const cues = this.cues.filter((c) => c.source === source).slice(0, 1000);
        if (cues.length) {
          const body = { source, cues: cues.map(({ start, end, text }) => ({ start, end, text })) };
          if (!this.accepted(await this.tell("cues", { body }))) return;
          const done = new Set(cues);
          this.cues = this.cues.filter((c) => !done.has(c));
        }
        if (this.ranges.length) {
          const ranges = this.ranges.slice(0, 500).map((r) => [...r]);
          if (!this.accepted(await this.tell("progress", { ranges, silent: this.captions.stopped }))) return;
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
      if (answer.kept) return true;
      if (answer.error === "gone") this.id = null; // deleted in the dashboard, so start again
      if (answer.error === "paused") this.forget();
      return false;
    }

    /**
     * Paused means "do not keep this", not "keep it for later". The caption file of the player is no trace of what
     * was watched, and it is read only once, so without it the rest of the lesson would have no transcript.
     */
    forget() {
      this.cues = this.cues.filter((c) => c.source === "track");
      this.ranges = [];
    }

    async rename(info) {
      this.info = info;
      await this.open();
    }

    mark(kind, text = "") {
      return this.tell("mark", { t: this.video.currentTime, kind, text });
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

    /** The page goes away. There is no time to wait for an answer, and what arrives twice is stored once. */
    leave() {
      this.follow();
      this.captions.flush();
      if (!this.recording) return;
      const { cues, ranges } = this;
      for (const source of new Set(cues.map((c) => c.source))) {
        const last = cues.filter((c) => c.source === source).slice(-1000);
        this.tell("cues", { body: { source, cues: last.map(({ start, end, text }) => ({ start, end, text })) } });
      }
      if (ranges.length) this.tell("progress", { ranges: ranges.slice(-500) });
    }

    async finish() {
      this.follow();
      this.stop();
      await this.handOver();
    }

    /** Send what is left, and ask for the note unless the lesson goes on. */
    async handOver(done = true) {
      for (let i = 0; i < 50 && (this.sending || this.cues.length || this.ranges.length); i++) {
        if (this.sending) {
          await sleep(100);
          continue;
        }
        await this.send();
        if (!this.recording) break;
      }
      if (done && this.recording) await this.tell("finish");
    }

    stop() {
      this.captions.stop();
      this.video.removeEventListener("seeking", this.onSeek);
      this.video.removeEventListener("timeupdate", this.onTime);
      this.video.removeEventListener("emptied", this.onEmptied);
      for (const event of ["play", "pause", "ratechange", "seeked"]) {
        this.video.removeEventListener(event, this.onChange);
      }
    }
  }

  JotAlong.Session = Session;
  JotAlong.ask = ask;
})();
