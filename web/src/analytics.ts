// Anonymous, cookie-free usage counting for the player.
//
// The build adds GoatCounter's count.js only when the owner sets ANALYTICS_URL
// (see web/scripts/prerender.mjs and docs/discoverability.md). Without that
// script every call here is a no-op, so clones, forks and local development
// send nothing at all. GoatCounter uses no cookies and builds no visitor
// profiles; a view carries the path and an event its name, nothing else.
//
// Pages whose app counts its own route load the counter with `no_onload`, so
// this module reports one view per route instead of letting count.js report the
// canonical URL on load. The static landing pages count themselves.

interface Counter {
  count?: (call: { path: string; event?: boolean }) => void;
}

declare global {
  interface Window {
    goatcounter?: Counter;
  }
}

const SCRIPT = "script[data-goatcounter]";
const ONCE_KEY = "hrp:tracked:";
const RETRY_MS = 500;
const RETRIES = 20;

const queue: { path: string; event?: boolean }[] = [];
let retries = 0;
let timer: ReturnType<typeof setTimeout> | undefined;

/** Whether the build added the counter script, so an unconfigured site stays silent. */
function enabled(): boolean {
  return document.querySelector(SCRIPT) !== null;
}

/** The path to count for a route: a puzzle's canonical `/p/<id>/`, or the index. */
export function viewPath(base: string, id?: string): string {
  const relative = id === undefined ? "." : `p/${encodeURIComponent(id)}/`;
  try {
    return new URL(relative, base).pathname;
  } catch {
    return "/";
  }
}

function flush(): void {
  timer = undefined;
  const count = window.goatcounter?.count;
  if (!count) {
    if (++retries > RETRIES) {
      queue.length = 0;
      return;
    }
    timer = setTimeout(flush, RETRY_MS);
    return;
  }
  for (const call of queue.splice(0)) count(call);
}

function send(call: { path: string; event?: boolean }): void {
  if (!enabled()) return;
  const count = window.goatcounter?.count;
  if (count) {
    count(call);
    return;
  }
  // count.js is async: hold the first views until it defines window.goatcounter.count.
  queue.push(call);
  if (timer === undefined) {
    retries = 0;
    timer = setTimeout(flush, RETRY_MS);
  }
}

/** Count one anonymous page view for a puzzle, or for the index without an id. */
export function trackView(id?: string): void {
  send({ path: viewPath(document.baseURI, id) });
}

/** Count an anonymous game event such as `puzzle-solved/<id>`. With `once` the event
 * is recorded at most once per browser, so repeated Checks do not inflate it. */
export function trackEvent(name: string, { once = false } = {}): void {
  if (!enabled()) return;
  if (once) {
    const key = ONCE_KEY + name;
    try {
      if (localStorage.getItem(key)) return;
      localStorage.setItem(key, "1");
    } catch {
      // Storage can be unavailable; the event still goes out once for this load.
    }
  }
  send({ path: name, event: true });
}
