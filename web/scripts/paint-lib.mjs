// Shared by scripts/paint-probe.mjs and scripts/paint-attrib.mjs: opens the home page in Playwright's Chromium WITH the
// Mac's graphics chip (Metal), and reads what the compositor really holds: layers (CDP LayerTree), tile and GPU memory
// (memory-infra dump) and the screen stream (CDP screencast, which is what was really shown, not a fresh repaint).
import { chromium } from "playwright";
import { launchSilent } from "../tests/silent-browser.mjs";

export const GPU_ARGS = ["--use-angle=metal", "--enable-gpu", "--ignore-gpu-blocklist", "--enable-gpu-rasterization"];

/** @param {{ url: string, w?: number, h?: number, dpr?: number, gpuMb?: number|string, css?: string }} o */
export async function openProbe(o) {
  const W = o.w ?? 1512, H = o.h ?? 860, DPR = o.dpr ?? 2;
  const args = [...GPU_ARGS];
  if (o.gpuMb) args.push(`--force-gpu-mem-available-mb=${o.gpuMb}`);
  const browser = await launchSilent(chromium, { channel: "chromium", headless: true, args });
  const ctx = await browser.newContext({ viewport: { width: W, height: H }, deviceScaleFactor: DPR });
  if (o.css) await ctx.addInitScript((css) => { addEventListener("DOMContentLoaded", () => { const s = document.createElement("style"); s.textContent = css; document.head.append(s); }); }, o.css);
  const page = await ctx.newPage();
  const errors = [];
  page.on("pageerror", (e) => errors.push(String(e)));
  const cdp = await ctx.newCDPSession(page);

  let lastFrame = null;
  let frames = 0;
  cdp.on("Page.screencastFrame", ({ data, sessionId }) => {
    lastFrame = data; frames++;
    cdp.send("Page.screencastFrameAck", { sessionId }).catch(() => {});
  });
  let layers = [];
  cdp.on("LayerTree.layerTreeDidChange", (e) => { if (e.layers) layers = e.layers; });

  await page.goto(o.url, { waitUntil: "load", timeout: 60000 });
  await cdp.send("DOM.enable");
  await cdp.send("LayerTree.enable");
  await cdp.send("Page.startScreencast", { format: "jpeg", quality: 80, maxWidth: W * DPR, maxHeight: H * DPR, everyNthFrame: 1 });
  const gpu = await page.evaluate(() => {
    const gl = document.createElement("canvas").getContext("webgl2");
    const ext = gl?.getExtension("WEBGL_debug_renderer_info");
    return ext ? gl.getParameter(ext.UNMASKED_RENDERER_WEBGL) : "unknown";
  });

  const names = new Map();
  async function nameOf(id) {
    if (!id) return "(no node)";
    if (names.has(id)) return names.get(id);
    let n = `#${id}`;
    try {
      const { node } = await cdp.send("DOM.describeNode", { backendNodeId: id });
      const cls = (node.attributes || []).reduce((a, v, i, arr) => (v === "class" ? arr[i + 1] : a), "");
      n = `${node.localName || node.nodeName}${cls ? "." + cls.trim().split(/\s+/).slice(0, 2).join(".") : ""}${node.pseudoType ? "::" + node.pseudoType : ""}`;
    } catch { /* gone */ }
    names.set(id, n);
    return n;
  }

  /** Layers that draw, largest first, with the device pixels each one covers. */
  async function layerTable() {
    const rows = [];
    for (const l of layers) {
      if (!l.drawsContent) continue;
      rows.push({ name: await nameOf(l.backendNodeId), w: Math.round(l.width), h: Math.round(l.height), px: Math.round(l.width * l.height * DPR * DPR), paints: l.paintCount });
    }
    return rows.sort((a, b) => b.px - a.px);
  }

  /** The browser's own numbers: cc tile memory and GPU shared images, in MB. */
  async function memoryDump() {
    const chunks = [];
    const done = new Promise((resolve) => cdp.once("Tracing.tracingComplete", resolve));
    const onData = (e) => chunks.push(...e.value);
    cdp.on("Tracing.dataCollected", onData);
    await cdp.send("Tracing.start", { traceConfig: { includedCategories: ["disabled-by-default-memory-infra"], memoryDumpConfig: { triggers: [] } }, transferMode: "ReportEvents" });
    await cdp.send("Tracing.requestMemoryDump", { levelOfDetail: "detailed" }).catch(() => {});
    await cdp.send("Tracing.end");
    await done;
    cdp.off("Tracing.dataCollected", onData);
    const sum = { tileMB: 0, gpuMB: 0 };
    for (const ev of chunks) {
      const all = ev?.args?.dumps?.allocators;
      if (!all) continue;
      for (const [k, v] of Object.entries(all)) {
        const size = v?.attrs?.size ? parseInt(v.attrs.size.value, 16) : 0;
        if (k === "cc/tile_memory") sum.tileMB += size / 2 ** 20;
        if (k === "gpu/shared_images") sum.gpuMB += size / 2 ** 20;
      }
    }
    return { tileMB: Math.round(sum.tileMB * 10) / 10, gpuMB: Math.round(sum.gpuMB * 10) / 10 };
  }

  /** The compositor's own view of every layer (cc trace): the GPU memory its tiles hold and the scale they are drawn
   *  at. A layer drawn at a high scale holds far more memory than its size on the page suggests. Largest first. */
  async function ccLayers() {
    const chunks = [];
    const done = new Promise((resolve) => cdp.once("Tracing.tracingComplete", resolve));
    const onData = (e) => chunks.push(...e.value);
    cdp.on("Tracing.dataCollected", onData);
    await cdp.send("Tracing.start", { traceConfig: { includedCategories: ["disabled-by-default-devtools.timeline.layers", "disabled-by-default-cc.debug"] }, transferMode: "ReportEvents" });
    // a frame has to be drawn for the compositor to write its snapshot: nudge the mouse by one pixel and back
    for (let i = 0; i < 6; i++) { await page.mouse.move(W * 0.62 + (i % 2), H * 0.55); await page.waitForTimeout(60); }
    await cdp.send("Tracing.end");
    await done;
    cdp.off("Tracing.dataCollected", onData);
    const snap = chunks.filter((e) => /LayerTreeHostImpl/.test(e.name) && e.args?.snapshot?.active_tree).pop()?.args.snapshot;
    if (!snap) return [];
    const scale = new Map();
    for (const t of snap.active_tiles || []) scale.set(t.layer_id, Math.max(scale.get(t.layer_id) || 0, t.contents_scale || 0));
    const byId = new Map(layers.map((l) => [String(l.layerId), l]));
    const rows = [];
    for (const l of snap.active_tree.layers) {
      if (!l.gpu_memory_usage) continue;
      const cdpLayer = byId.get(String(l.layer_id));
      rows.push({ id: l.layer_id, name: cdpLayer ? await nameOf(cdpLayer.backendNodeId) : l.layer_name || `layer ${l.layer_id}`, w: l.bounds.width, h: l.bounds.height, mb: Math.round((l.gpu_memory_usage / 2 ** 20) * 10) / 10, scale: Math.round((scale.get(l.layer_id) || 0) * 100) / 100 });
    }
    return rows.sort((a, b) => b.mb - a.mb);
  }

  /** A resting place in every scene; the Question 16 film at its main moments. */
  async function stops() {
    return page.evaluate(() => {
      const top = (el) => el.getBoundingClientRect().top + window.scrollY;
      const end = document.documentElement.scrollHeight - innerHeight;
      const list = [{ name: "hero", y: 0 }];
      const qs = document.querySelector(".qs");
      if (qs) {
        const span = qs.offsetHeight - innerHeight;
        for (const [name, p] of [["q16-page", 0.0], ["q16-zoomed", 0.085], ["q16-file", 0.3], ["q16-file-end", 0.6], ["q16-gathered", 0.73], ["q16-one", 0.86], ["q16-fixed", 0.975]]) list.push({ name, y: top(qs) + p * span });
      }
      for (const s of document.querySelectorAll("main > section")) {
        const name = String(s.className || "section").split(/\s+/)[0];
        if (name === "qs" || top(s) < innerHeight) continue;
        list.push({ name: `${name}-top`, y: top(s) });
        if (s.offsetHeight > innerHeight * 2) list.push({ name: `${name}-mid`, y: top(s) + (s.offsetHeight - innerHeight) / 2 });
      }
      list.push({ name: "end", y: end });
      return list.map((s) => ({ ...s, y: Math.max(0, Math.min(end, Math.round(s.y))) })).sort((a, b) => a.y - b.y);
    });
  }

  /** Wheel like a trackpad: small steps of `speed` px until the page is there. */
  async function scrollTo(y, speed) {
    for (let i = 0; i < 600; i++) {
      const now = await page.evaluate(() => window.scrollY);
      const left = y - now;
      if (Math.abs(left) < 3) break;
      await page.mouse.wheel(0, Math.sign(left) * Math.min(Math.abs(left), speed));
      await page.waitForTimeout(16);
    }
  }

  return { browser, ctx, page, cdp, gpu, errors, W, H, DPR, layerTable, ccLayers, memoryDump, stops, scrollTo, frame: () => lastFrame, frames: () => frames };
}
