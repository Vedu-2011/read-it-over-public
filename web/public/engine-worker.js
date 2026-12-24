/* Runs the Read It Over engine (Python) inside this browser with Pyodide. The PDF never leaves the computer:
   the only network requests are for code (Pyodide from jsDelivr, the engine and pypdf from this site). */
const PYODIDE_VERSION = "314.0.8"; // the version fh1's browser check passed with (engine/browser_check)
const PYODIDE_URL = `https://cdn.jsdelivr.net/pyodide/v${PYODIDE_VERSION}/full/`;
const PYPDF_WHEEL = "/py/pypdf-7.4.2-py3-none-any.whl";
const NUMPY_WHEEL = "/py/numpy-2.4.6-cp314-cp314-pyemscripten_2026_0_wasm32.whl"; // same file and sha256 as Pyodide 314.0.8's lock; the finder and model need numpy

let pyodideReady = null;

function progress(id, step, total, label) {
  self.postMessage({ id, type: "progress", step, total, label });
}

async function boot(id) {
  const total = 3;
  progress(id, 1, total, "Downloading the Python runtime");
  // Module worker: Pyodide 314's classic pyodide.js fails under importScripts, the ES module works.
  const { loadPyodide } = await import(PYODIDE_URL + "pyodide.mjs");
  const pyodide = await loadPyodide({ indexURL: PYODIDE_URL });
  progress(id, 2, total, "Installing the PDF library");
  await pyodide.loadPackage([PYPDF_WHEEL, NUMPY_WHEEL].map((w) => new URL(w, self.location.href).href));
  progress(id, 3, total, "Loading the math reader");
  const manifest = await (await fetch("/engine/manifest.json")).json();
  pyodide.FS.mkdirTree("/home/pyodide/engine/model");
  await Promise.all(
    manifest.files.map(async (f) => {
      const res = await fetch("/engine/" + f);
      if (!res.ok) throw new Error("Could not load the engine file " + f);
      pyodide.FS.writeFile("/home/pyodide/engine/" + f, await res.text());
    }),
  );
  await Promise.all(
    ["session.py", "unread.py"].map(async (f) => {
      const res = await fetch("/py/" + f);
      if (!res.ok) throw new Error("Could not load the file /py/" + f);
      pyodide.FS.writeFile("/home/pyodide/" + f, await res.text());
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
