// Build-time only (needs network). Copies the shared Python core and fetches the
// pypdf wheel so the packaged extension works fully offline.
import { cpSync, mkdirSync, rmSync, existsSync } from "node:fs";
import { execFileSync } from "node:child_process";
import { dirname, join } from "node:path";
import { fileURLToPath } from "node:url";

const root = join(dirname(fileURLToPath(import.meta.url)), "..");
const repo = join(root, "..");

rmSync(join(root, "python"), { recursive: true, force: true });
mkdirSync(join(root, "python"), { recursive: true });
cpSync(join(repo, "core"), join(root, "python", "core"), {
  recursive: true,
  filter: (p) => !p.includes("__pycache__"),
});

const wheels = join(root, "wheels");
rmSync(wheels, { recursive: true, force: true });
mkdirSync(wheels, { recursive: true });
execFileSync("python", ["-m", "pip", "download", "pypdf==6.15.0", "--no-deps", "--only-binary=:all:", "-d", wheels], {
  stdio: "inherit",
});

if (!existsSync(join(root, "node_modules", "pyodide", "pyodide.asm.wasm"))) {
  console.error("Run `npm install` first (pyodide runtime missing).");
  process.exit(1);
}
console.log("Assets ready.");
