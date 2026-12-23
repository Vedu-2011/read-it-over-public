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
export async function traceLayers(cdp, nudge) {
  const chunks = [];
  const done = new Promise((resolve) => cdp.once("Tracing.tracingComplete", resolve));
  const onData = (e) => chunks.push(...e.value);
  cdp.on("Tracing.dataCollected", onData);
  await cdp.send("Tracing.start", { traceConfig: { includedCategories: ["disabled-by-default-devtools.timeline.layers", "disabled-by-default-cc.debug"] }, transferMode: "ReportEvents" });
  await nudge();
  await cdp.send("Tracing.end");
  await done;
  cdp.off("Tracing.dataCollected", onData);
  const snap = chunks.filter((e) => /LayerTreeHostImpl/.test(e.name) && e.args?.snapshot?.active_tree).pop()?.args.snapshot;
  if (!snap) return [];
  const scale = new Map();
  for (const t of snap.active_tiles || []) scale.set(t.layer_id, Math.max(scale.get(t.layer_id) || 0, t.contents_scale || 0));
  return snap.active_tree.layers
    .filter((l) => l.gpu_memory_usage > 0)
    .map((l) => ({ id: l.layer_id, w: l.bounds.width, h: l.bounds.height, bytes: l.gpu_memory_usage, scale: scale.get(l.layer_id) || 0 }))
    .sort((a, b) => b.bytes - a.bytes);
}
