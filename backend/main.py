"""FastAPI backend: runs locally (uvicorn) or on AWS Lambda (Mangum)."""

from __future__ import annotations

import os
import sys
from pathlib import Path

from fastapi import FastAPI, File, Form, Header, HTTPException, UploadFile
from fastapi.responses import JSONResponse
from pydantic import BaseModel

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))  # make `core` importable

from core import PdfError, analyze_pdf  # noqa: E402

from . import ai, licensing  # noqa: E402
from .licensing import LicenseError  # noqa: E402

FREE_MAX_PAGES = 20
PRO_MAX_PAGES = 200
# Lambda payload cap is 6 MB (sync invoke); reject early with a clear message.
MAX_UPLOAD = int(os.getenv("MAX_UPLOAD_BYTES", 5 * 1024 * 1024))

app = FastAPI(title="PDF Summarizer API")


@app.exception_handler(LicenseError)
async def _license_err(_, exc: LicenseError):
    return JSONResponse({"success": False, "error": {"code": exc.code, "message": exc.message}},
                        status_code=exc.status)


@app.exception_handler(PdfError)
async def _pdf_err(_, exc: PdfError):
    status = 413 if exc.code.value == "FILE_TOO_LARGE" else 422
    return JSONResponse({"success": False, "error": {"code": exc.code.value, "message": exc.message}},
                        status_code=status)


class ActivateReq(BaseModel):
    license_key: str
    instance_name: str = "device"


class RefreshReq(BaseModel):
    license_key: str
    instance_id: str


@app.get("/api/health")
def health():
    return {"ok": True}


@app.post("/api/license/activate")
def activate(req: ActivateReq):
    return {"success": True, "data": licensing.activate(req.license_key, req.instance_name)}


@app.post("/api/license/refresh")
def refresh(req: RefreshReq):
    return {"success": True, "data": licensing.refresh(req.license_key, req.instance_id)}


def _is_pro(authorization: str | None) -> bool:
    if not authorization or not authorization.lower().startswith("bearer "):
        return False
    licensing.verify_token(authorization[7:].strip())  # raises 401 on bad/expired
    return True


@app.post("/api/summarize")
async def summarize(
    file: UploadFile = File(...),
    summary_type: str = Form("detailed"),
    custom_prompt: str = Form(""),
    authorization: str | None = Header(default=None),
):
    pro = _is_pro(authorization)
    data = await file.read(MAX_UPLOAD + 1)
    if len(data) > MAX_UPLOAD:
        raise HTTPException(413, {"code": "FILE_TOO_LARGE", "message": f"Max upload is {MAX_UPLOAD // 1024 // 1024} MB online."})

    result = analyze_pdf(data, summary_type, max_pages=PRO_MAX_PAGES if pro else FREE_MAX_PAGES)

    out = {"summary": result["summary"], "model": "extractive-local", "pdf_info": result["pdf_info"], "pro": pro}
    if pro:
        try:
            ai_res = ai.summarize(result["text"], summary_type, custom_prompt)
            out.update(summary=ai_res["summary"], model=ai_res["model"])
        except Exception:
            # AI outage must not lose the user's work: fall back to the local summary.
            out["ai_unavailable"] = True
    return {"success": True, "data": out}


class TextReq(BaseModel):
    text: str
    summary_type: str = "detailed"
    custom_prompt: str = ""


@app.post("/api/summarize-text")
def summarize_text(req: TextReq, authorization: str | None = Header(default=None)):
    """Pro-only. Used by the editor extension for opt-in AI summaries (text already extracted locally)."""
    if not _is_pro(authorization):
        raise LicenseError("LICENSE_REQUIRED", "A license is required for online AI summaries.", 402)
    text = req.text.strip()
    if not text:
        raise HTTPException(422, {"code": "NO_TEXT", "message": "Nothing to summarize."})
    if len(text) > 1_000_000:
        raise HTTPException(413, {"code": "TEXT_TOO_LARGE", "message": "Text is too large."})
    try:
        res = ai.summarize(text, req.summary_type, req.custom_prompt)
    except Exception:
        raise HTTPException(503, {"code": "AI_UNAVAILABLE", "message": "AI service is unavailable. Try again."})
    return {"success": True, "data": {"summary": res["summary"], "model": res["model"]}}


# AWS Lambda entry point (Function URL or API Gateway).
try:
    from mangum import Mangum
    handler = Mangum(app, lifespan="off")
except ImportError:  # local dev without mangum
    handler = None
