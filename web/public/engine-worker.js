/* Runs the Read It Over engine (Python) inside this browser with Pyodide. The PDF never leaves the computer:
   the only network requests are for code (Pyodide from jsDelivr, the engine and pypdf from this site). */
const PYODIDE_VERSION = "314.0.8"; // the version fh1's browser check passed with (engine/browser_check)
const PYODIDE_URL = `https://cdn.jsdelivr.net/pyodide/v${PYODIDE_VERSION}/full/`;
const PYPDF_WHEEL = "/py/pypdf-7.4.2-py3-none-any.whl";
const NUMPY_WHEEL = "/py/numpy-2.4.6-cp314-cp314-pyemscripten_2026_0_wasm32.whl"; // same file and sha256 as Pyodide 314.0.8's lock; the finder and model need numpy

let pyodideReady = null;

function progress(id, step, total, label, percent) {
  self.postMessage({ id, type: "progress", step, total, label, percent });
}

/** The big files: [size once unpacked, size on the way here], in bytes. Only for the "40%" a slow line shows. */
const BIG = {
  "pyodide.asm.wasm": [9597892, 3439687],
  "python_stdlib.zip": [2545550, 2505155],
  [PYPDF_WHEEL.split("/").pop()]: [441183, 441183],
  [NUMPY_WHEEL.split("/").pop()]: [2960568, 2960568],
};

/** Reports how much of the big files is here while they come down, and any file that did not come down.
 *  Returns the way back to the plain fetch. */
function countDownloads(onPercent, onLost) {
  const plain = self.fetch;
  const here = {};
  const all = Object.values(BIG).reduce((sum, [, sent]) => sum + sent, 0);
  let last = -1;
  self.fetch = async (what, options) => {
    const name = String(what?.url ?? what).split("/").pop();
    const res = await plain.call(self, what, options).catch((err) => {
      onLost(name);
      throw err;
    });
    if (!res.ok) onLost(name);
    if (!BIG[name] || !res.ok || !res.body) return res;
    here[name] = 0;
    // counts a copy; Pyodide gets the real answer from the network, address and headers and all
    void (async () => {
      const reader = res.clone().body.getReader();
      for (let part = await reader.read(); !part.done; part = await reader.read()) {
        here[name] += part.value.byteLength;
        const got = Object.entries(here).reduce((sum, [n, bytes]) => sum + BIG[n][1] * Math.min(1, bytes / BIG[n][0]), 0);
        const percent = Math.min(99, Math.floor((100 * got) / all));
        if (percent > last) onPercent((last = percent));
      }
    })().catch(() => onLost(name)); // it broke off on the way
    return res;
  };
  return () => { self.fetch = plain; };
}

async function boot(id) {
  let now = [];
  let percent;
  let lost = "";
  // Pyodide never answers when its biggest file breaks off or can't start: it only prints a warning. So don't wait for it.
  let giveUp;
  const broken = new Promise((_, reject) => (giveUp = reject));
  const startWasm = WebAssembly.instantiateStreaming;
  WebAssembly.instantiateStreaming = (...given) => {
    const started = startWasm.apply(WebAssembly, given);
    started.catch(giveUp);
    return started;
  };
  const say = (...step) => progress(id, ...(now = step), step[0] < 3 ? percent : undefined);
  const stop = countDownloads((n) => {
    percent = n;
    if (now[0] < 3) say(...now); // the count can end a moment after the files are in use
  }, (name) => {
    lost = name;
    giveUp(new Error("Could not load " + name));
  });
  try {
    return await Promise.race([start(say), broken]);
  } catch (err) {
    await new Promise((r) => setTimeout(r, 50)); // the count hears of a broken download a moment later
    if (!lost && /memory/i.test(String(err))) throw err; // the device is full; no download is missing
    // Every browser words a lost connection its own way, and Pyodide goes on without a missing package and trips over it
    // later. Nothing here has touched the teacher's file yet, so it is never the file. The page ends this worker when it
    // hears "Could not load", so a new try never meets the leftovers of this one.
    console.error("The math reader did not come down", err);
    throw new Error("Could not load " + (lost || "the math reader"));
  } finally {
    stop();
    WebAssembly.instantiateStreaming = startWasm;
  }
}

/** One small file from this site, or an error that says it did not come down. */
async function text(url) {
  try {
    const res = await fetch(url);
    if (res.ok) return await res.text();
  } catch {} // said below
  throw new Error("Could not load " + url);
}

async function start(say) {
  const total = 3;
  say(1, total, "Downloading the Python runtime");
  // Module worker: Pyodide 314's classic pyodide.js fails under importScripts, the ES module works.
  const { loadPyodide } = await import(PYODIDE_URL + "pyodide.mjs").catch(() => {
    throw new Error("Could not load pyodide.mjs");
  });
  const pyodide = await loadPyodide({ indexURL: PYODIDE_URL });
  say(2, total, "Installing the PDF library");
  await pyodide.loadPackage([PYPDF_WHEEL, NUMPY_WHEEL].map((w) => new URL(w, self.location.href).href));
  say(3, total, "Loading the math reader");
  const manifest = JSON.parse(await text("/engine/manifest.json"));
  pyodide.FS.mkdirTree("/home/pyodide/engine/model");
  await Promise.all(
    manifest.files.map(async (f) => {
      pyodide.FS.writeFile("/home/pyodide/engine/" + f, await text("/engine/" + f));
    }),
  );
  await Promise.all(
    ["session.py", "unread.py"].map(async (f) => {
      pyodide.FS.writeFile("/home/pyodide/" + f, await text("/py/" + f));
    }),
  );
  await pyodide.runPythonAsync(`
import sys, json
sys.path.insert(0, "/home/pyodide")
import engine
from engine.fix import fix as _fix
import session
`);
  return { pyodide, engineSha: manifest.sha };
}

function ensureBoot(id) {
  if (!pyodideReady) {
    pyodideReady = boot(id).catch((err) => {
      pyodideReady = null;
      throw err;
    });
  }
  return pyodideReady;
}

/** The file that is open now: { doc, session (Python), pages }. One at a time, so memory never holds two worksheets. */
let open = null;

function sessionFor(doc) {
  if (!open || open.doc !== doc) throw new Error("That file is no longer open.");
  return open.session;
}

async function handle(msg) {
  const { id, cmd } = msg;
  const { pyodide, engineSha } = await ensureBoot(id);
  if (cmd === "load") return { engineSha };
  if (cmd === "open") {
    pyodide.globals.set("_session", null); // let go of the last file
    open?.session.destroy();
    open = null;
    pyodide.globals.set("pdf_js", msg.bytes);
    pyodide.globals.set("doc_name", msg.name || "");
    pyodide.globals.set("skip_json", JSON.stringify(msg.skip || []));
    pyodide.globals.set("added_json", JSON.stringify(msg.added || []));
    try {
      const session = await pyodide.runPythonAsync(`session.open_pdf(bytes(pdf_js.to_py()), doc_name, json.loads(skip_json))`);
      open = { doc: msg.doc, session };
      return { pages: session.count, engineSha };
    } finally {
      pyodide.globals.delete("pdf_js"); // Python has its own copy now
    }
  }
  if (cmd === "readPage") {
    pyodide.globals.set("_session", sessionFor(msg.doc));
    pyodide.globals.set("page_n", msg.page);
    pyodide.globals.set("fraction_style", msg.style === "over" ? "over" : "teacher");
    const out = await pyodide.runPythonAsync(`json.dumps(_session.read(page_n, fraction_style), ensure_ascii=False)`);
    return { ...JSON.parse(out), page: msg.page, engineSha };
  }
  if (cmd === "look") {
    pyodide.globals.set("_session", sessionFor(msg.doc));
    pyodide.globals.set("look_json", JSON.stringify({
      n: msg.page, box: msg.box, readings: msg.readings, answers: msg.answers || {}, added: msg.added || [],
      style: msg.style === "over" ? "over" : "teacher",
    }));
    const out = await pyodide.runPythonAsync(`json.dumps(_session.look(**json.loads(look_json)), ensure_ascii=False)`);
    return JSON.parse(out);
  }
  if (cmd === "phrase") {
    pyodide.globals.set("_session", sessionFor(msg.doc));
    pyodide.globals.set("look_json", JSON.stringify({ kind: msg.kind, parts: msg.parts, style: msg.style === "over" ? "over" : "teacher" }));
    return { words: await pyodide.runPythonAsync(`_session.phrase(**json.loads(look_json))`) };
  }
  if (cmd === "fixOpen") {
    pyodide.globals.set("_session", sessionFor(msg.doc));
    pyodide.globals.set("readings_json", JSON.stringify(msg.readings));
    pyodide.globals.set("answers_json", JSON.stringify(msg.answers || {}));
    pyodide.globals.set("skip_json", JSON.stringify(msg.skip || []));
    pyodide.globals.set("added_json", JSON.stringify(msg.added || []));
    const pair = await pyodide.runPythonAsync(`
_out_bytes, _out_report = _session.fix(json.loads(readings_json), json.loads(answers_json), json.loads(skip_json), json.loads(added_json))
[_out_bytes, json.dumps(_out_report, ensure_ascii=False)]
`);
    const proxy = pair.get(0);
    const result = { bytes: proxy.toJs(), report: JSON.parse(pair.get(1)), engineSha };
    proxy.destroy();
    pair.destroy();
    pyodide.globals.delete("_out_bytes");
    return result;
  }
  if (cmd === "read") {
    pyodide.globals.set("pdf_js", msg.bytes);
    pyodide.globals.set("doc_name", msg.name || "");
    pyodide.globals.set("fraction_style", msg.style === "over" ? "over" : "teacher");
    const out = await pyodide.runPythonAsync(
      `json.dumps(engine.read(bytes(pdf_js.to_py()), doc=doc_name, fraction_style=fraction_style), ensure_ascii=False)`,
    );
    return { readings: JSON.parse(out), engineSha };
  }
  if (cmd === "fix") {
    pyodide.globals.set("pdf_js", msg.bytes);
    pyodide.globals.set("readings_json", JSON.stringify(msg.readings));
    pyodide.globals.set("answers_json", JSON.stringify(msg.answers || {}));
    await pyodide.runPythonAsync(`
_out_bytes, _out_report = _fix(bytes(pdf_js.to_py()), json.loads(readings_json), json.loads(answers_json))
_out_report_json = json.dumps(_out_report, ensure_ascii=False)
`);
    const proxy = pyodide.globals.get("_out_bytes");
    const bytes = proxy.toJs();
    proxy.destroy();
    const report = JSON.parse(pyodide.globals.get("_out_report_json"));
    return { bytes, report, engineSha };
  }
  throw new Error("Unknown command " + cmd);
}

async function answer(msg) {
  try {
    const result = await handle(msg);
    self.postMessage({ id: msg.id, type: "done", result });
  } catch (err) {
    self.postMessage({ id: msg.id, type: "error", message: String((err && err.message) || err) });
  }
}

/** One command at a time: they share Python's globals, so two at once could mix up their pages. */
let queue = Promise.resolve();
self.onmessage = (event) => {
  queue = queue.then(() => answer(event.data));
};
