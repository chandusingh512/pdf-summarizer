// Runs the shared Python core (core/engine.py) inside Pyodide in the extension host.
// No network: Pyodide, the core sources and the pypdf wheel are all bundled.
import * as fs from "node:fs";
import * as path from "node:path";

export type EngineResult = {
  summary: string;
  text: string;
  mode: string;
  pdf_info: { total_pages: number; pages_read: number; unreadable_pages: number; char_count: number };
};
export class EngineError extends Error {
  constructor(public code: string, message: string) {
    super(message);
  }
}

let pyPromise: Promise<any> | undefined;

async function boot(extRoot: string) {
  const { loadPyodide } = await import("pyodide");
  const py = await loadPyodide({ indexURL: path.join(extRoot, "node_modules", "pyodide") });

  const wheelDir = path.join(extRoot, "wheels");
  const wheel = fs.readdirSync(wheelDir).find((f) => f.startsWith("pypdf-") && f.endsWith(".whl"));
  if (!wheel) throw new Error("pypdf wheel missing. Run `npm run prepare:assets`.");
  py.unpackArchive(fs.readFileSync(path.join(wheelDir, wheel)), "wheel");

  const coreDir = path.join(extRoot, "python", "core");
  py.FS.mkdirTree("/home/pyodide/core");
  for (const f of fs.readdirSync(coreDir).filter((n) => n.endsWith(".py"))) {
    py.FS.writeFile(`/home/pyodide/core/${f}`, fs.readFileSync(path.join(coreDir, f), "utf8"));
  }
  py.runPython("import sys; sys.path.insert(0, '/home/pyodide')");
  py.runPython(`
import json
from core import analyze_pdf, PdfError

def run(data, summary_type, max_pages):
    try:
        r = analyze_pdf(bytes(data), summary_type, max_pages)
        return json.dumps({"ok": True, "result": r})
    except PdfError as e:
        return json.dumps({"ok": False, "code": e.code.value, "message": e.message})
    except Exception as e:  # never let Python internals escape unlabeled
        return json.dumps({"ok": False, "code": "INTERNAL", "message": type(e).__name__})
`);
  return py;
}

export function warmUp(extRoot: string) {
  pyPromise ??= boot(extRoot).catch((e) => {
    pyPromise = undefined; // allow retry after a failed boot
    throw e;
  });
  return pyPromise;
}

export async function analyze(
  extRoot: string,
  data: Uint8Array,
  summaryType: string,
  maxPages: number,
): Promise<EngineResult> {
  const py = await warmUp(extRoot);
  const run = py.globals.get("run");
  const proxy = py.toPy(data);
  try {
    const out = JSON.parse(run(proxy, summaryType, maxPages));
    if (!out.ok) throw new EngineError(out.code, out.message);
    return out.result as EngineResult;
  } finally {
    proxy.destroy?.();
    run.destroy?.();
  }
}
