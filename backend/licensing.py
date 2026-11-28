"""License activation (Lemon Squeezy) and signed offline tokens (Ed25519).

Flow:
  client -> POST /api/license/activate {license_key, instance_name}
  backend -> Lemon Squeezy /v1/licenses/activate
  backend -> signs a token with its PRIVATE key and returns it
  client caches token; verifies offline with the embedded PUBLIC key.

The private key never leaves the backend. The client can't forge tokens.
"""

from __future__ import annotations

import base64
import hashlib
import json
import os
import time

import httpx
from cryptography.exceptions import InvalidSignature
from cryptography.hazmat.primitives.asymmetric.ed25519 import (
    Ed25519PrivateKey,
    Ed25519PublicKey,
)

LS_BASE = "https://api.lemonsqueezy.com/v1/licenses"
TOKEN_TTL_SECONDS = 90 * 24 * 3600  # offline validity; refreshed whenever online
TOKEN_VERSION = 1


class LicenseError(Exception):
    def __init__(self, code: str, message: str, status: int = 400):
        super().__init__(message)
        self.code, self.message, self.status = code, message, status


def _b64u(b: bytes) -> str:
    return base64.urlsafe_b64encode(b).rstrip(b"=").decode()


def _b64u_dec(s: str) -> bytes:
    return base64.urlsafe_b64decode(s + "=" * (-len(s) % 4))


def _private_key() -> Ed25519PrivateKey:
    raw = os.getenv("LICENSE_SIGNING_KEY")
    if not raw:
        raise LicenseError("SERVER_MISCONFIGURED", "License signing is not configured.", 500)
    return Ed25519PrivateKey.from_private_bytes(_b64u_dec(raw))


def public_key_b64() -> str:
    from cryptography.hazmat.primitives import serialization as s
    pub = _private_key().public_key().public_bytes(s.Encoding.Raw, s.PublicFormat.Raw)
    return _b64u(pub)


def sign_token(license_key: str, instance_id: str, now: int | None = None) -> str:
    now = int(now if now is not None else time.time())
    payload = {
        "v": TOKEN_VERSION,
        # Hash only: the raw key is never embedded in the token.
        "lk": hashlib.sha256(license_key.encode()).hexdigest()[:16],
        "iid": instance_id,
        "iat": now,
        "exp": now + TOKEN_TTL_SECONDS,
    }
    body = _b64u(json.dumps(payload, separators=(",", ":")).encode())
    sig = _b64u(_private_key().sign(body.encode()))
    return f"{body}.{sig}"


def verify_token(token: str, public_key: str | None = None, now: int | None = None) -> dict:
    """Return payload if signature is valid and unexpired, else raise LicenseError."""
    try:
        body, sig = token.split(".")
        pub = Ed25519PublicKey.from_public_bytes(_b64u_dec(public_key or public_key_b64()))
        pub.verify(_b64u_dec(sig), body.encode())
        payload = json.loads(_b64u_dec(body))
    except (ValueError, InvalidSignature, json.JSONDecodeError, UnicodeError):
        raise LicenseError("INVALID_TOKEN", "License token is invalid.", 401)
    if payload.get("v") != TOKEN_VERSION:
        raise LicenseError("INVALID_TOKEN", "Unsupported token version.", 401)
    if int(now if now is not None else time.time()) >= int(payload.get("exp", 0)):
        raise LicenseError("TOKEN_EXPIRED", "License token expired. Reconnect to refresh it.", 401)
    return payload


def _client(transport: httpx.BaseTransport | None = None) -> httpx.Client:
    return httpx.Client(timeout=10.0, transport=transport, headers={"Accept": "application/json"})


def _call_ls(path: str, data: dict, transport=None) -> dict:
    try:
        with _client(transport) as c:
            r = c.post(f"{LS_BASE}/{path}", data=data)
    except httpx.HTTPError:
        # Interrupted / timed-out / DNS failure. Caller must treat as retryable.
        raise LicenseError("GATEWAY_UNAVAILABLE", "Could not reach the payment provider. Try again.", 503)
    try:
        body = r.json()
    except ValueError:
        raise LicenseError("GATEWAY_BAD_RESPONSE", "Payment provider returned an unreadable response.", 502)
    if r.status_code >= 500:
        raise LicenseError("GATEWAY_UNAVAILABLE", "Payment provider is having problems. Try again.", 503)
    return body


def _check_product(body: dict) -> None:
    expected = os.getenv("LEMON_SQUEEZY_PRODUCT_ID")
    if expected and str(body.get("meta", {}).get("product_id")) != expected:
        # A valid key from a different product/store must not unlock ours.
        raise LicenseError("WRONG_PRODUCT", "This key is not for this product.", 403)


def activate(license_key: str, instance_name: str, transport=None) -> dict:
    key = (license_key or "").strip()
    if not (8 <= len(key) <= 100):
        raise LicenseError("INVALID_KEY", "That license key doesn't look right.", 400)
    body = _call_ls("activate", {"license_key": key, "instance_name": instance_name[:100] or "device"}, transport)
    if not body.get("activated"):
        raise LicenseError("ACTIVATION_FAILED", body.get("error") or "Activation failed.", 403)
    _check_product(body)
    iid = str(body["instance"]["id"])
    return {"token": sign_token(key, iid), "instance_id": iid}


def refresh(license_key: str, instance_id: str, transport=None) -> dict:
    body = _call_ls("validate", {"license_key": license_key, "instance_id": instance_id}, transport)
    if not body.get("valid"):
        raise LicenseError("LICENSE_INVALID", body.get("error") or "License is no longer valid.", 403)
    _check_product(body)
    return {"token": sign_token(license_key, instance_id), "instance_id": instance_id}
