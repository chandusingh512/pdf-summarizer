import json

import httpx
import pytest
from fastapi.testclient import TestClient

from backend import licensing
from backend.main import app

client = TestClient(app)


def ls_transport(handler):
    return httpx.MockTransport(handler)


def ls_ok(request):
    return httpx.Response(200, json={"activated": True, "valid": True, "instance": {"id": "inst-1"},
                                     "meta": {"product_id": 42}})


# ---------- tokens ----------
def test_token_roundtrip_and_tamper():
    t = licensing.sign_token("KEY-12345678", "i1")
    assert licensing.verify_token(t)["iid"] == "i1"
    body, sig = t.split(".")
    forged = licensing._b64u(json.dumps({"v": 1, "iid": "x", "exp": 9999999999}).encode()) + "." + sig
    with pytest.raises(licensing.LicenseError):
        licensing.verify_token(forged)
    with pytest.raises(licensing.LicenseError):
        licensing.verify_token("garbage")
    with pytest.raises(licensing.LicenseError):
        licensing.verify_token("")


def test_token_expiry():
    t = licensing.sign_token("KEY-12345678", "i1", now=1000)
    with pytest.raises(licensing.LicenseError) as e:
        licensing.verify_token(t, now=1000 + licensing.TOKEN_TTL_SECONDS + 1)
    assert e.value.code == "TOKEN_EXPIRED"


def test_token_from_other_key_rejected(monkeypatch):
    t = licensing.sign_token("KEY-12345678", "i1")
    pub = licensing.public_key_b64()
    from cryptography.hazmat.primitives import serialization as s
    from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
    other = Ed25519PrivateKey.generate().public_key().public_bytes(s.Encoding.Raw, s.PublicFormat.Raw)
    with pytest.raises(licensing.LicenseError):
        licensing.verify_token(t, public_key=licensing._b64u(other))
    assert licensing.verify_token(t, public_key=pub)


# ---------- activation / gateway failures ----------
def test_activate_success():
    r = licensing.activate("KEY-12345678", "laptop", transport=ls_transport(ls_ok))
    assert r["instance_id"] == "inst-1" and licensing.verify_token(r["token"])


def test_activate_rejected_by_gateway():
    h = lambda req: httpx.Response(400, json={"activated": False, "error": "license_key not found"})
    with pytest.raises(licensing.LicenseError) as e:
        licensing.activate("KEY-12345678", "x", transport=ls_transport(h))
    assert e.value.code == "ACTIVATION_FAILED"


def test_activate_network_interrupted():
    def boom(req):
        raise httpx.ConnectError("connection reset")
    with pytest.raises(licensing.LicenseError) as e:
        licensing.activate("KEY-12345678", "x", transport=ls_transport(boom))
    assert e.value.code == "GATEWAY_UNAVAILABLE" and e.value.status == 503


def test_activate_timeout():
    def slow(req):
        raise httpx.ReadTimeout("timeout")
    with pytest.raises(licensing.LicenseError) as e:
        licensing.activate("KEY-12345678", "x", transport=ls_transport(slow))
    assert e.value.code == "GATEWAY_UNAVAILABLE"


def test_activate_gateway_5xx_and_garbage():
    with pytest.raises(licensing.LicenseError) as e:
        licensing.activate("KEY-12345678", "x", transport=ls_transport(lambda r: httpx.Response(502, json={})))
    assert e.value.code == "GATEWAY_UNAVAILABLE"
    with pytest.raises(licensing.LicenseError) as e:
        licensing.activate("KEY-12345678", "x", transport=ls_transport(lambda r: httpx.Response(200, text="<html>")))
    assert e.value.code == "GATEWAY_BAD_RESPONSE"


def test_wrong_product(monkeypatch):
    monkeypatch.setenv("LEMON_SQUEEZY_PRODUCT_ID", "999")
    with pytest.raises(licensing.LicenseError) as e:
        licensing.activate("KEY-12345678", "x", transport=ls_transport(ls_ok))
    assert e.value.code == "WRONG_PRODUCT"


@pytest.mark.parametrize("key", ["", "short", "x" * 500])
def test_invalid_key_shape(key):
    with pytest.raises(licensing.LicenseError) as e:
        licensing.activate(key, "x", transport=ls_transport(ls_ok))
    assert e.value.code == "INVALID_KEY"


# ---------- HTTP API ----------
def post_pdf(data, headers=None, **form):
    return client.post("/api/summarize", files={"file": ("a.pdf", data, "application/pdf")},
                       data=form, headers=headers or {})


def test_api_free_summarize(good_pdf):
    r = post_pdf(good_pdf, summary_type="quick")
    assert r.status_code == 200
    d = r.json()["data"]
    assert d["pro"] is False and d["model"] == "extractive-local"


def test_api_malformed_returns_422_json():
    r = post_pdf(b"%PDF-1.4 broken")
    assert r.status_code == 422 and r.json()["error"]["code"] == "MALFORMED_PDF"


def test_api_not_pdf_and_empty():
    assert post_pdf(b"hello").json()["error"]["code"] == "NOT_A_PDF"
    assert post_pdf(b"").json()["error"]["code"] == "EMPTY_FILE"


def test_api_upload_too_large(monkeypatch, good_pdf):
    monkeypatch.setattr("backend.main.MAX_UPLOAD", 100)
    assert post_pdf(good_pdf).status_code == 413


def test_api_bad_token_is_401(good_pdf):
    r = post_pdf(good_pdf, headers={"Authorization": "Bearer nope"})
    assert r.status_code == 401 and r.json()["error"]["code"] == "INVALID_TOKEN"


def test_api_pro_falls_back_when_ai_down(good_pdf):
    tok = licensing.sign_token("KEY-12345678", "i1")
    r = post_pdf(good_pdf, headers={"Authorization": f"Bearer {tok}"})  # no GEMINI key set -> AI fails
    d = r.json()["data"]
    assert r.status_code == 200 and d["pro"] and d["ai_unavailable"] and d["summary"]


def test_summarize_text_requires_license():
    r = client.post("/api/summarize-text", json={"text": "hello world"})
    assert r.status_code == 402 and r.json()["error"]["code"] == "LICENSE_REQUIRED"


def test_summarize_text_ai_down_is_503():
    tok = licensing.sign_token("KEY-12345678", "i1")
    r = client.post("/api/summarize-text", json={"text": "hello world"}, headers={"Authorization": f"Bearer {tok}"})
    assert r.status_code == 503


def test_api_missing_file():
    assert client.post("/api/summarize").status_code == 422
