"""Generates extension/test-vectors.json so the TypeScript verifier is tested against
tokens signed by the real Python signer (cross-language compatibility)."""

import base64
import json
import os
import sys
from pathlib import Path

from cryptography.hazmat.primitives import serialization as s
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

k = Ed25519PrivateKey.generate()
os.environ["LICENSE_SIGNING_KEY"] = base64.urlsafe_b64encode(
    k.private_bytes(s.Encoding.Raw, s.PrivateFormat.Raw, s.NoEncryption())).rstrip(b"=").decode()

from backend import licensing  # noqa: E402

NOW = 1_800_000_000
good = licensing.sign_token("KEY-12345678", "inst-1", now=NOW)
body, sig = good.split(".")
other = Ed25519PrivateKey.generate()
vec = {
    "now": NOW,
    "publicKey": licensing.public_key_b64(),
    "good": good,
    "tampered": licensing._b64u(json.dumps({"v": 1, "lk": "x", "iid": "evil", "iat": NOW, "exp": NOW + 10**9}).encode()) + "." + sig,
    "expiredAt": NOW + licensing.TOKEN_TTL_SECONDS + 1,
    "wrongKeyPublic": licensing._b64u(other.public_key().public_bytes(s.Encoding.Raw, s.PublicFormat.Raw)),
}
out = Path(__file__).resolve().parent.parent / "extension" / "test-vectors.json"
out.write_text(json.dumps(vec, indent=2))
print("wrote", out)
