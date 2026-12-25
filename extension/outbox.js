/**
 * Keeps what the desktop app could not take because it was not running, until it can. This is stored on disk by the
 * browser, so it survives a closed tab, a closed browser and a crash. Used by the background script, which hands
 * everything over, and by the page that listens to a tab.
 */
const STORE = "waiting";
const MOST = 300 * 2 ** 20; // bytes. About a day of video with screenshots, or two hours of sound.
const TRIES = 5; // for something that the app keeps refusing

let opening;
const database = () =>
  (opening ||= new Promise((resolve, reject) => {
    const request = indexedDB.open("jotalong-outbox", 1);
    request.onupgradeneeded = () => request.result.createObjectStore(STORE, { keyPath: "n", autoIncrement: true });
    request.onsuccess = () => resolve(request.result);
    request.onerror = () => {
      opening = undefined;
      reject(request.error);
    };
  }));

async function run(mode, work) {
  const transaction = (await database()).transaction(STORE, mode);
  const request = work(transaction.objectStore(STORE));
  return new Promise((resolve, reject) => {
    transaction.oncomplete = () => resolve(request.result);
    transaction.onerror = transaction.onabort = () => reject(transaction.error);
  });
}

/**
 * @param {{ info: object, what: string, body?: any, type?: string }} entry `info` describes the lesson the way
 *   platforms.js does, because the app may not know it yet. `what` is the end of the address.
 * @returns {Promise<boolean>} whether there was room for it
 */
export async function keep(entry) {
  const { usage = 0 } = await navigator.storage.estimate();
  if (usage > MOST) return false;
  await run("readwrite", (store) => store.add(entry));
  return true;
}

export const waiting = () => run("readonly", (store) => store.count());

let busy = null;

/**
 * Hand over everything in the order it came in. Calls that overlap share one run.
 * @param {(method: string, path: string, body?: any, type?: string) => Promise<any>} send
 * @returns {Promise<boolean>} whether nothing is left
 */
export const handOver = (send) => (busy ||= deliver(send).finally(() => (busy = null)));

async function deliver(send) {
  const lessons = new Map();
  for (;;) {
    const [entry] = await run("readonly", (store) => store.getAll(null, 1));
    if (!entry) return true;
    const { n, info, what, body, type, tries = 0 } = entry;
    let answer = {};
    if (!lessons.has(info?.key)) {
      answer = await send("POST", "capture/lesson", info);
      if (!answer.error) lessons.set(info.key, answer.id);
    }
    if (!answer.error) answer = await send("POST", `capture/${lessons.get(info.key)}/${what}`, body, type);
    if (answer.error === "gone") lessons.delete(info.key); // deleted in the dashboard a moment ago
    if (answer.error === "refused" && tries < TRIES) {
      await run("readwrite", (store) => store.put({ ...entry, tries: tries + 1 }));
      return false;
    }
    if (answer.error && !["invalid", "gone", "refused"].includes(answer.error)) return false;
    await run("readwrite", (store) => store.delete(n));
  }
}
