// What the compositor really holds for each layer, read from a cc trace: the GPU memory of its tiles and the scale they
// are drawn at. Used by tests/e2e/paint.spec.ts and scripts/paint-lib.mjs.
// A layer drawn at a high scale can hold far more memory than its size on the page suggests: in Dec 2026 the Question 16
// page sheet kept the 8.5x scale of its close-up after the camera pulled back and held about 490 MB of tiles, so Chrome
// (512 MB for tiles) dropped tiles all over the screen.

/** One screen of tiles in bytes: width x height x devicePixelRatio^2 x 4 bytes. */
export const screenBytes = (w, h, dpr) => w * h * dpr * dpr * 4;

/** @param {import("@playwright/test").CDPSession} cdp
 *  @param {() => Promise<void>} nudge makes the page draw a frame (a snapshot is only written when a frame is drawn)
 *  @returns {Promise<{ id: number, w: number, h: number, bytes: number, scale: number }[]>} largest first */
export async function traceLayers(cdp, nudge, timeoutMs = 20000) {
  const chunks = [];
  const onData = (e) => chunks.push(...e.value);
  let timer;
  const done = new Promise((resolve, reject) => {
    cdp.once("Tracing.tracingComplete", resolve);
    timer = setTimeout(() => reject(new Error("the cc trace never finished")), timeoutMs);
  });
  cdp.on("Tracing.dataCollected", onData);
  try {
    await cdp.send("Tracing.start", { traceConfig: { includedCategories: ["disabled-by-default-devtools.timeline.layers", "disabled-by-default-cc.debug"] }, transferMode: "ReportEvents" });
    await nudge();
    await cdp.send("Tracing.end");
    await done;
  } finally {
    clearTimeout(timer);
    cdp.off("Tracing.dataCollected", onData);
  }
  // the newest snapshot of the busiest layer tree (this page's renderer), by trace time
  const snaps = chunks.filter((e) => /LayerTreeHostImpl/.test(e.name) && e.args?.snapshot?.active_tree?.layers);
  const pid = snaps.reduce((m, e) => m.set(e.pid, (m.get(e.pid) || 0) + 1), new Map());
  const main = [...pid.entries()].sort((a, b) => b[1] - a[1])[0]?.[0];
  const snap = snaps.filter((e) => e.pid === main).sort((a, b) => a.ts - b.ts).pop()?.args.snapshot;
  if (!snap) return [];
  const scale = new Map();
  for (const t of snap.active_tiles || []) scale.set(t.layer_id, Math.max(scale.get(t.layer_id) || 0, t.contents_scale || 0));
  return snap.active_tree.layers
    .filter((l) => l.gpu_memory_usage > 0)
    .map((l) => ({ id: l.layer_id, w: l.bounds.width, h: l.bounds.height, bytes: l.gpu_memory_usage, scale: scale.get(l.layer_id) || 0 }))
    .sort((a, b) => b.bytes - a.bytes);
}
