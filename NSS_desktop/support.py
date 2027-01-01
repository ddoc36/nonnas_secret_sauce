"""The button "Offer a pack of pasta": it opens the PayPal page of whoever makes NSS, in the browser. NSS never sees the payment.

Without an address here the button does not exist anywhere. The phone app has its own copy of the address (PAYPAL in app.js).
"""
import base64
import re
import time

from cryptography.exceptions import InvalidSignature
from cryptography.hazmat.primitives import hashes
from cryptography.hazmat.primitives.asymmetric import ec
from cryptography.hazmat.primitives.asymmetric.utils import encode_dss_signature

import settings

PAYPAL = "https://www.paypal.com/donate/?hosted_button_id=39GDXY6BY2QYQ"  # for example "https://paypal.me/yourname": everybody can read it
WEEK = 7 * 24 * 3600
# The public part of the key that signs the thank-you codes (the phone has the same in app.js). Empty: no place to write a code.
CODE_KEY = ""


def good_code(text: str) -> bool:
    """A thank-you code for a donation: "NSS-<reference>.<signature>"."""
    m = re.fullmatch(r"NSS-([A-Z0-9]{4,24})\.([A-Za-z0-9_-]{86})", "".join(text.split()))
    if not (m and CODE_KEY):
        return False
    unb64 = lambda s: base64.urlsafe_b64decode(s + "=" * (-len(s) % 4))
    sig = unb64(m[2])
    try:
        ec.EllipticCurvePublicKey.from_encoded_point(ec.SECP256R1(), unb64(CODE_KEY)).verify(
            encode_dss_signature(int.from_bytes(sig[:32], "big"), int.from_bytes(sig[32:], "big")),
            ("nss-donazione-1|" + m[1]).encode(), ec.ECDSA(hashes.SHA256()))
        return True
    except (InvalidSignature, ValueError):
        return False


def on() -> bool:
    return PAYPAL.startswith(("https://paypal.me/", "https://www.paypal.com/"))


def due() -> bool:
    """A week since the notice was last shown? The first week starts at the first use."""
    at, now = settings.get("pay_at"), time.time()
    if not isinstance(at, (int, float)) or at > now:
        settings.save(pay_at=int(now))
        return False
    return now - at >= WEEK
