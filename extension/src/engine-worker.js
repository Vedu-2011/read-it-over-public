/* Runs the Read It Over engine (Python) with Pyodide, entirely from files inside this extension.
   No code is downloaded: Pyodide, pypdf and the engine are all bundled (Chrome's Manifest V3 rule). */
const base = new URL("./", self.location.href);
const PYODIDE_DIR = new URL("vendor/pyodide/", base).href;
const PYPDF_WHEEL = new URL("py/pypdf-7.4.2-py3-none-any.whl", base).href;
const NUMPY_WHEEL = new URL("py/numpy-2.4.6-cp314-cp314-pyemscripten_2026_0_wasm32.whl", base).href; // the finder and model need numpy

let ready = null;

function progress(id, step, total, label) {
  self.postMessage({ id, type: "progress", step, total, label });
}

async function boot(id) {
  const total = 3;
  progress(id, 1, total, "Starting Python");
  const { loadPyodide } = await import(PYODIDE_DIR + "pyodide.mjs");
  const pyodide = await loadPyodide({ indexURL: PYODIDE_DIR });
  progress(id, 2, total, "Loading the PDF library");
  await pyodide.loadPackage([PYPDF_WHEEL, NUMPY_WHEEL]);
  progress(id, 3, total, "Loading the math reader");
  const manifest = await (await fetch(new URL("engine/manifest.json", base))).json();
  pyodide.FS.mkdirTree("/home/pyodide/engine/model");
  await Promise.all(
    manifest.files.map(async (f) => {
      const res = await fetch(new URL("engine/" + f, base));
      if (!res.ok) throw new Error("Could not load the engine file " + f);
      pyodide.FS.writeFile("/home/pyodide/engine/" + f, await res.text());
    }),
  );
  await pyodide.runPythonAsync(`
import sys, json
sys.path.insert(0, "/home/pyodide")
import engine
from engine.fix import fix as _fix
`);
  return { pyodide, engineSha: manifest.sha };
}

function ensureBoot(id) {
  if (!ready) ready = boot(id).catch((err) => { ready = null; throw err; });
  return ready;
}

async function handle(msg) {
  if (msg.cmd === "net") return self.performance.getEntriesByType("resource").map((e) => e.name);
  const { pyodide, engineSha } = await ensureBoot(msg.id);
  if (msg.cmd === "boot") return { engineSha }; // the fix page starts the reader as soon as it opens
  if (msg.cmd === "read") {
    pyodide.globals.set("pdf_js", msg.bytes);
    pyodide.globals.set("doc_name", msg.name || "");
    pyodide.globals.set("fraction_style", msg.style === "over" ? "over" : "teacher");
    const out = await pyodide.runPythonAsync(
      `json.dumps(engine.read(bytes(pdf_js.to_py()), doc=doc_name, fraction_style=fraction_style), ensure_ascii=False)`,
    );
    return { readings: JSON.parse(out), engineSha };
  }
  if (msg.cmd === "fix") {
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
    return { bytes, report: JSON.parse(pyodide.globals.get("_out_report_json")), engineSha };
  }
  throw new Error("Unknown command " + msg.cmd);
}

self.onmessage = async (event) => {
  const msg = event.data;
  try {
    self.postMessage({ id: msg.id, type: "done", result: await handle(msg) });
  } catch (err) {
    self.postMessage({ id: msg.id, type: "error", message: String((err && err.message) || err) });
  }
};
