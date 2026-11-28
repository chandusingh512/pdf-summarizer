import * as vscode from "vscode";
import * as fs from "node:fs";
import * as path from "node:path";
import { analyze, EngineError, warmUp } from "./engine";
import { evaluate, postJson, Stored } from "./license";

const SECRET_KEY = "pdfSummarizer.license";
const FREE_PAGES = 20;
const PRO_PAGES = 200;

let panel: vscode.WebviewPanel | undefined;
let lastText = "";

export function activate(ctx: vscode.ExtensionContext) {
  const cfg = () => vscode.workspace.getConfiguration("pdfSummarizer");

  async function loadStored(): Promise<Stored | undefined> {
    const raw = await ctx.secrets.get(SECRET_KEY);
    try {
      return raw ? (JSON.parse(raw) as Stored) : undefined;
    } catch {
      return undefined;
    }
  }

  async function licenseState() {
    const stored = await loadStored();
    const st = evaluate(stored);
    // Silent background refresh; failure is fine because the cached token still works offline.
    if (st.pro && st.refreshDue && stored) {
      postJson(`${cfg().get("apiBaseUrl")}/api/license/refresh`, {
        license_key: stored.licenseKey,
        instance_id: stored.instanceId,
      }).then(async (r) => {
        if (r.ok) await ctx.secrets.store(SECRET_KEY, JSON.stringify({ ...stored, token: r.token }));
      });
    }
    return { st, stored };
  }

  async function postStatus() {
    const { st } = await licenseState();
    panel?.webview.postMessage({ type: "license", pro: st.pro, reason: st.pro ? "" : st.reason });
  }

  async function activateLicense() {
    const key = await vscode.window.showInputBox({
      title: "Activate PDF Summarizer",
      prompt: "Paste your license key",
      password: true,
      ignoreFocusOut: true,
      validateInput: (v) => (v.trim().length >= 8 ? undefined : "That doesn't look like a license key"),
    });
    if (!key) return;
    const licenseKey = key.trim();
    const result = await vscode.window.withProgress(
      { location: vscode.ProgressLocation.Notification, title: "Activating license…" },
      () =>
        postJson(`${cfg().get("apiBaseUrl")}/api/license/activate`, {
          license_key: licenseKey,
          instance_name: `${vscode.env.appName} (${vscode.env.machineId.slice(0, 8)})`,
        }),
    );
    if (!result.ok) {
      const retry = result.retryable ? "Retry" : undefined;
      const pick = await vscode.window.showErrorMessage(result.message, ...(retry ? [retry] : []));
      if (pick === "Retry") return activateLicense();
      return;
    }
    const stored: Stored = { token: result.token, instanceId: result.instanceId, licenseKey };
    if (!evaluate(stored).pro) {
      vscode.window.showErrorMessage("The server returned a token that failed verification. Contact support.");
      return;
    }
    await ctx.secrets.store(SECRET_KEY, JSON.stringify(stored));
    vscode.window.showInformationMessage("License activated. Thank you!");
    postStatus();
  }

  async function summarizeBytes(data: Uint8Array, name: string, mode: string) {
    const { st } = await licenseState();
    try {
      const r = await analyze(ctx.extensionPath, data, mode, st.pro ? PRO_PAGES : FREE_PAGES);
      lastText = r.text;
      panel?.webview.postMessage({
        type: "result",
        name,
        summary: r.summary,
        info: r.pdf_info,
        capped: !st.pro && r.pdf_info.total_pages > FREE_PAGES,
      });
    } catch (e: any) {
      const code = e instanceof EngineError ? e.code : "INTERNAL";
      panel?.webview.postMessage({ type: "error", code, message: e?.message ?? "Unexpected error." });
    }
  }

  async function summarizeUri(uri: vscode.Uri, mode = "detailed") {
    openPanel();
    panel?.webview.postMessage({ type: "busy", name: path.basename(uri.fsPath) });
    try {
      const stat = await vscode.workspace.fs.stat(uri);
      if (stat.size > 50 * 1024 * 1024) throw new EngineError("FILE_TOO_LARGE", "The file exceeds the 50 MB limit.");
      const data = await vscode.workspace.fs.readFile(uri);
      await summarizeBytes(data, path.basename(uri.fsPath), mode);
    } catch (e: any) {
      panel?.webview.postMessage({
        type: "error",
        code: e?.code ?? "READ_FAILED",
        message: e instanceof EngineError ? e.message : "Couldn't read that file (moved, locked or no permission).",
      });
    }
  }

  async function onlineAi(mode: string) {
    const { st, stored } = await licenseState();
    if (!st.pro || !stored) return panel?.webview.postMessage({ type: "error", code: "PRO_ONLY", message: "Online AI summaries need a license." });
    if (!lastText) return;
    const ok = await vscode.window.showWarningMessage(
      "Online AI summary sends this document's TEXT to our server and Google Gemini. Continue?",
      { modal: true },
      "Send",
    );
    if (ok !== "Send") return;
    try {
      const res = await fetch(`${cfg().get("apiBaseUrl")}/api/summarize-text`, {
        method: "POST",
        headers: { Authorization: `Bearer ${stored.token}`, "Content-Type": "application/json" },
        body: JSON.stringify({ text: lastText, summary_type: mode }),
        signal: AbortSignal.timeout(60000),
      });
      const json: any = await res.json();
      if (!res.ok) throw new Error(json?.error?.message ?? `Server error ${res.status}`);
      panel?.webview.postMessage({ type: "ai", summary: json.data.summary });
    } catch (e: any) {
      panel?.webview.postMessage({
        type: "error",
        code: "NETWORK",
        message: e?.name === "TimeoutError" ? "The online request timed out. Local results are unaffected." : "Online request failed. Local results are unaffected.",
      });
    }
  }

  function openPanel() {
    if (panel) return panel.reveal();
    panel = vscode.window.createWebviewPanel("pdfSummarizer", "PDF Summarizer", vscode.ViewColumn.Beside, {
      enableScripts: true,
      localResourceRoots: [vscode.Uri.joinPath(ctx.extensionUri, "media")],
    });
    panel.onDidDispose(() => {
      panel = undefined;
      lastText = "";
    });
    panel.webview.html = html(panel.webview, ctx.extensionUri);
    panel.webview.onDidReceiveMessage(async (m) => {
      if (m.type === "ready") postStatus();
      else if (m.type === "pick") {
        const [uri] =
          (await vscode.window.showOpenDialog({ canSelectMany: false, filters: { PDF: ["pdf"] } })) ?? [];
        if (uri) summarizeUri(uri, m.mode);
      } else if (m.type === "activate") activateLicense();
      else if (m.type === "buy") vscode.env.openExternal(vscode.Uri.parse(String(cfg().get("purchaseUrl"))));
      else if (m.type === "ai") onlineAi(m.mode);
      else if (m.type === "copy") vscode.env.clipboard.writeText(String(m.text ?? ""));
    });
    warmUp(ctx.extensionPath).catch(() =>
      panel?.webview.postMessage({ type: "error", code: "ENGINE", message: "Local engine failed to start. Reinstall the extension." }),
    );
  }

  ctx.subscriptions.push(
    vscode.commands.registerCommand("pdfSummarizer.open", openPanel),
    vscode.commands.registerCommand("pdfSummarizer.summarizeFile", (uri?: vscode.Uri) => uri && summarizeUri(uri)),
    vscode.commands.registerCommand("pdfSummarizer.activateLicense", activateLicense),
    vscode.commands.registerCommand("pdfSummarizer.deactivateLicense", async () => {
      await ctx.secrets.delete(SECRET_KEY);
      postStatus();
      vscode.window.showInformationMessage("License removed from this device.");
    }),
  );
}

function html(webview: vscode.Webview, root: vscode.Uri): string {
  const css = webview.asWebviewUri(vscode.Uri.joinPath(root, "media", "glass.css"));
  const js = webview.asWebviewUri(vscode.Uri.joinPath(root, "media", "panel.js"));
  const nonce = Math.random().toString(36).slice(2) + Date.now().toString(36);
  // Strict CSP: no remote anything. The webview itself can't make network calls.
  const csp = `default-src 'none'; style-src ${webview.cspSource}; script-src 'nonce-${nonce}'; img-src ${webview.cspSource} data:;`;
  const body = fs.readFileSync(path.join(root.fsPath, "media", "panel.html"), "utf8");
  return `<!doctype html><html lang="en"><head><meta charset="utf-8">
<meta http-equiv="Content-Security-Policy" content="${csp}">
<meta name="viewport" content="width=device-width,initial-scale=1">
<link rel="stylesheet" href="${css}"></head><body>${body}
<script nonce="${nonce}" src="${js}"></script></body></html>`;
}

export function deactivate() {}
