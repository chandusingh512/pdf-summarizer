# Dual-platform architecture

```
core/        Pure-Python engine (pypdf). One source of truth.
backend/     FastAPI: summarize, license activate/refresh, Pro AI. Lambda via Mangum.
extension/   VS Code extension (TypeScript). Runs core/ in Pyodide, offline.
static/      Existing glassmorphic website (served from any static host).
app.py ...   Original Flask MVP (untouched).
tests/       pytest suite (core + backend). extension/src/test has the TS suite.
```

## Privacy model
- **Extension, local mode:** PDF bytes go into Pyodide in the extension host. No network calls. The webview CSP is `default-src 'none'`, so the UI can't call out either.
- **Only two things ever touch the network from the extension:** license activate/refresh (sends the license key + a device label), and the opt-in "AI summary (online)" button, which shows a modal warning first.
- Local summaries are *extractive* (best sentences picked by frequency). Generative AI summaries are online-only, Pro-only.

## Licensing (Lemon Squeezy, one-time key)
1. User buys; Lemon Squeezy emails a key.
2. Extension → `POST /api/license/activate` → backend calls Lemon Squeezy `/v1/licenses/activate` → backend signs an Ed25519 token.
3. Extension stores token in VS Code SecretStorage and verifies it offline with the embedded public key.
4. Token is valid 90 days offline; silently refreshed when online with <30 days left. If a license is refunded/revoked, refresh fails and it lapses at expiry.

The gateway is called by *our backend*, not directly by the client, because only the backend holds the private key that makes a token unforgeable.

## Setup
```bash
# 1. Keys
python -m backend.print_pubkey --generate     # prints secret + public key
#    -> paste PUBLIC_KEY into extension/src/license.ts (PUBLIC_KEY_B64U)
#    -> set LICENSE_SIGNING_KEY as backend env var

# 2. Backend (local)
pip install -r backend/requirements.txt
uvicorn backend.main:app --reload

# 3. Backend (AWS, free tier)
sam build && sam deploy --guided     # needs AWS SAM CLI; set the 3 parameters
#    Build on Linux/Docker (`sam build --use-container`) so `cryptography` gets Linux wheels.

# 4. Extension
cd extension && npm install && npm run prepare:assets && npm test && npm run package
```
Set `pdfSummarizer.apiBaseUrl` to your Function URL, and `purchaseUrl` to your Lemon Squeezy checkout.

## Tests
`python -m pytest tests` (33) and `cd extension && npm test`.
Covers: truncated/corrupt/fuzzed/encrypted/blank/empty/oversized PDFs; forged, tampered, expired and wrong-key tokens; gateway timeout, connection reset, 5xx, HTML garbage; wrong-product keys; AI outage fallback; cross-language token verification (Python signs, TypeScript verifies).

## Hosting cost
AWS Lambda's always-free tier is 1M requests + 400k GB-seconds per month, and Function URLs have no extra charge, so this is effectively free at low volume. Cloudflare Workers' free plan caps CPU at 10 ms per request, and Python Workers are beta, so it's a poor fit for PDF parsing.
