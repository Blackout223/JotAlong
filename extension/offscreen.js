/** Listens to one tab for lessons without captions. Runs in a hidden page, because a service worker cannot. */
import { Chunker, RATE, wav } from "./chunker.js";

let active = null;

async function listen({ stream: streamId, tabId, server, token }) {
  stop();
  const stream = await navigator.mediaDevices.getUserMedia({
    audio: { mandatory: { chromeMediaSource: "tab", chromeMediaSourceId: streamId } },
  });
  // Capturing a tab silences it, so play the sound back. This uses its own context, because the one
  // for speech recognition runs at telephone quality.
  const speakers = new AudioContext();
  speakers.createMediaStreamSource(stream).connect(speakers.destination);
  const ears = new AudioContext({ sampleRate: RATE });
  await ears.audioWorklet.addModule("pcm-worklet.js");
  const tap = new AudioWorkletNode(ears, "tap", { channelCount: 1, channelCountMode: "explicit" });
  // The tap writes silence. It is connected because browsers skip nodes that lead nowhere.
  ears.createMediaStreamSource(stream).connect(tap).connect(ears.destination);

  const session = { tabId, stream, speakers, ears, lesson: null, sent: 0, failed: 0 };
  session.chunker = new Chunker(({ t, rate, samples }) => upload(session, server, token, t, rate, wav(samples)));
  tap.port.onmessage = ({ data }) => session.chunker.push(data, Date.now());
  stream.getAudioTracks()[0].addEventListener("ended", stop);
  active = session;
}

async function upload(session, server, token, t, rate, body) {
  const { lesson } = session;
  if (!lesson) return;
  for (let wait = 1000; wait < 60000; wait *= 3) {
    try {
      const response = await fetch(`${server}/api/capture/${lesson}/audio?t=${t}&rate=${rate}`, {
        method: "POST",
        headers: { Authorization: `Bearer ${token}`, "Content-Type": "audio/wav" },
        body,
      });
      if (response.ok) session.sent++;
      if (response.status < 500) return;
    } catch {
      // The desktop app is restarting. Try again shortly.
    }
    await new Promise((resolve) => setTimeout(resolve, wait));
  }
  session.failed++;
}

function stop() {
  if (!active) return;
  active.chunker.flush();
  active.stream.getTracks().forEach((track) => track.stop());
  active.speakers.close();
  active.ears.close();
  active = null;
}

chrome.runtime.onMessage.addListener((message, sender, reply) => {
  if (message.type === "position" && active && sender.tab?.id === active.tabId) {
    if (active.lesson && active.lesson !== message.lesson) active.chunker.flush();
    active.lesson = message.lesson;
    active.chunker.move(message, Date.now());
    return;
  }
  if (message.target !== "offscreen" || sender.tab) return;
  if (message.type === "listen") {
    listen(message).then(
      () => reply({ ok: true }),
      () => reply({ error: "failed" }),
    );
    return true;
  }
  if (message.type === "stop") stop();
  reply({ tabId: active?.tabId ?? null, sent: active?.sent ?? 0 });
});
