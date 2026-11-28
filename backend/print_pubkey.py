"""Print the public key to embed in the extension (extension/src/license.ts).
Also: `python -m backend.print_pubkey --generate` makes a fresh signing keypair."""

import base64
import sys

from cryptography.hazmat.primitives import serialization as s
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey

from . import licensing

if "--generate" in sys.argv:
    k = Ed25519PrivateKey.generate()
    priv = base64.urlsafe_b64encode(k.private_bytes(s.Encoding.Raw, s.PrivateFormat.Raw, s.NoEncryption())).rstrip(b"=").decode()
    print("LICENSE_SIGNING_KEY=" + priv + "   <- secret, set as backend env var, never commit")
    print("PUBLIC_KEY=" + licensing._b64u(k.public_key().public_bytes(s.Encoding.Raw, s.PublicFormat.Raw)))
else:
    print(licensing.public_key_b64())
