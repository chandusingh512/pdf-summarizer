// Pure license logic (no `vscode` import) so it can be unit-tested with node:test.
import { createPublicKey, verify } from "node:crypto";

// Ed25519 public key (base64url, raw 32 bytes) printed by `python -m backend.print_pubkey`.
// Public keys are safe to embed; only the backend can sign.
export const PUBLIC_KEY_B64U = "REPLACE_WITH_PUBLIC_KEY_FROM_BACKEND";

export type TokenPayload = { v: number; lk: string; iid: string; iat: number; exp: number };
export type TokenResult =
  | { ok: true; payload: TokenPayload }
  | { ok: false; reason: "malformed" | "bad-signature" | "expired" | "unsupported" };

const SPKI_ED25519_PREFIX = Buffer.from("302a300506032b6570032100", "hex");

const b64uDecode = (s: string): Buffer => Buffer.from(s.replace(/-/g, "+").replace(/_/g, "/"), "base64");

export function verifyToken(
  token: string,
  publicKeyB64u: string = PUBLIC_KEY_B64U,
  nowSec: number = Math.floor(Date.now() / 1000),
): TokenResult {
  try {
    const parts = token.split(".");
    if (parts.length !== 2) return { ok: false, reason: "malformed" };
    const [body, sig] = parts;
    const raw = b64uDecode(publicKeyB64u);
    if (raw.length !== 32) return { ok: false, reason: "malformed" };
    const key = createPublicKey({
      key: Buffer.concat([SPKI_ED25519_PREFIX, raw]),
      format: "der",
      type: "spki",
    });
    if (!verify(null, Buffer.from(body), key, b64uDecode(sig))) return { ok: false, reason: "bad-signature" };
    const payload = JSON.parse(b64uDecode(body).toString("utf8")) as TokenPayload;
    if (payload.v !== 1) return { ok: false, reason: "unsupported" };
    // Clock rolled back more than a day before issue time => treat as tampering.
    if (nowSec < payload.iat - 86400) return { ok: false, reason: "expired" };
    if (nowSec >= payload.exp) return { ok: false, reason: "expired" };
    return { ok: true, payload };
  } catch {
    return { ok: false, reason: "malformed" };
  }
}

export type ActivationResult =
  | { ok: true; token: string; instanceId: string }
  | { ok: false; code: string; message: string; retryable: boolean };

export async function postJson(
  url: string,
  body: unknown,
  fetchImpl: typeof fetch = fetch,
  timeoutMs = 15000,
): Promise<ActivationResult> {
  const ctl = new AbortController();
  const timer = setTimeout(() => ctl.abort(), timeoutMs);
  try {
    const res = await fetchImpl(url, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(body),
      signal: ctl.signal,
    });
    let json: any;
    try {
      json = await res.json();
    } catch {
      return { ok: false, code: "BAD_RESPONSE", message: "Unreadable response from server.", retryable: res.status >= 500 };
    }
    if (res.ok && json?.data?.token) {
      return { ok: true, token: json.data.token, instanceId: String(json.data.instance_id) };
    }
    return {
      ok: false,
      code: json?.error?.code ?? "ERROR",
      message: json?.error?.message ?? `Request failed (${res.status}).`,
      retryable: res.status >= 500,
    };
  } catch (e: any) {
    // Offline, DNS failure, connection reset, or timeout/abort.
    return {
      ok: false,
      code: e?.name === "AbortError" ? "TIMEOUT" : "NETWORK",
      message: "Couldn't reach the license server. Check your connection and try again.",
      retryable: true,
    };
  } finally {
    clearTimeout(timer);
  }
}

export type Stored = { token: string; instanceId: string; licenseKey: string };

export type LicenseState =
  | { pro: true; payload: TokenPayload; refreshDue: boolean }
  | { pro: false; reason: string };

/** Offline check: no network involved. */
export function evaluate(stored: Stored | undefined, nowSec = Math.floor(Date.now() / 1000)): LicenseState {
  if (!stored) return { pro: false, reason: "no-license" };
  const r = verifyToken(stored.token, PUBLIC_KEY_B64U, nowSec);
  if (!r.ok) return { pro: false, reason: r.reason };
  // Try a silent refresh when under 30 days of validity remain.
  return { pro: true, payload: r.payload, refreshDue: r.payload.exp - nowSec < 30 * 86400 };
}
