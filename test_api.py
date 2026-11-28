"""End-to-end API tests for PDF Summarizer."""

import requests
import json
import sys

BASE = "http://127.0.0.1:5000"
PDF_PATH = "test.pdf"
PASS = 0
FAIL = 0


def report(name, ok, detail=""):
    global PASS, FAIL
    if ok:
        PASS += 1
        print(f"  PASS  {name}")
    else:
        FAIL += 1
        print(f"  FAIL  {name}  — {detail}")


# ── Test 1: Landing page loads ───────────────────────────────────────
r = requests.get(f"{BASE}/")
report("Landing page loads", r.status_code == 200 and "PDF Summarizer AI" in r.text, f"status={r.status_code}")

# ── Test 2: App page loads ───────────────────────────────────────────
r = requests.get(f"{BASE}/app")
report("App page loads", r.status_code == 200 and "Summarize a PDF" in r.text, f"status={r.status_code}")

# ── Test 3: CSS files load ───────────────────────────────────────────
for css in ["variables.css", "layout.css", "components.css"]:
    r = requests.get(f"{BASE}/css/{css}")
    report(f"CSS {css} loads", r.status_code == 200, f"status={r.status_code}")

# ── Test 4: JS file loads ───────────────────────────────────────────
r = requests.get(f"{BASE}/js/app.js")
report("JS app.js loads", r.status_code == 200, f"status={r.status_code}")

# ── Test 5: Usage endpoint ───────────────────────────────────────────
r = requests.get(f"{BASE}/api/usage")
data = r.json()
report("Usage endpoint returns data",
       r.status_code == 200 and data["success"] and "remaining" in data["data"],
       f"status={r.status_code}")

# ── Test 6: Summarize without file ───────────────────────────────────
r = requests.post(f"{BASE}/api/summarize")
report("Rejects request with no file", r.status_code == 400, f"status={r.status_code}")

# ── Test 7: Summarize with non-PDF ───────────────────────────────────
r = requests.post(f"{BASE}/api/summarize",
                  files={"file": ("test.txt", b"hello", "text/plain")})
report("Rejects non-PDF file", r.status_code == 400, f"status={r.status_code}")

# ── Test 8: Summarize with real PDF (quick mode) ────────────────────
print("\n  Testing AI summarization (this takes 10-30 seconds)...")
with open(PDF_PATH, "rb") as f:
    r = requests.post(f"{BASE}/api/summarize",
                      files={"file": ("test.pdf", f, "application/pdf")},
                      data={"summary_type": "quick"},
                      timeout=120)
data = r.json()
report("Summarize PDF (quick) succeeds",
       r.status_code == 200 and data.get("success") and len(data["data"]["summary"]) > 50,
       f"status={r.status_code}, msg={data.get('message', '')}")

if data.get("success"):
    print(f"\n  Summary preview: {data['data']['summary'][:200]}...")
    print(f"  Model: {data['data']['model']}")
    print(f"  Tokens: {data['data']['tokens_used']}")
    print(f"  Pages: {data['data']['pdf_info']['total_pages']}")

# ── Test 9: Usage counter incremented ────────────────────────────────
r = requests.get(f"{BASE}/api/usage")
data = r.json()
report("Usage counter incremented after summarize",
       data["data"]["used"] >= 1,
       f"used={data['data']['used']}")

# ── Summary ──────────────────────────────────────────────────────────
print(f"\n{'='*50}")
print(f"  Results: {PASS} passed, {FAIL} failed out of {PASS + FAIL}")
print(f"{'='*50}")
sys.exit(1 if FAIL > 0 else 0)
