"""The button "Offer a pack of pasta": it opens the PayPal page of whoever makes NSS, in the browser. NSS never sees the payment.

Without an address here the button does not exist anywhere. The phone app has its own copy of the address (PAYPAL in app.js).
"""
import time

import settings

PAYPAL = "https://www.paypal.com/donate/?hosted_button_id=39GDXY6BY2QYQ"  # for example "https://paypal.me/yourname": everybody can read it
WEEK = 7 * 24 * 3600


def on() -> bool:
    return PAYPAL.startswith(("https://paypal.me/", "https://www.paypal.com/"))


def due() -> bool:
    """A week since the notice was last shown? The first week starts at the first use."""
    at, now = settings.get("pay_at"), time.time()
    if not isinstance(at, (int, float)) or at > now:
        settings.save(pay_at=int(now))
        return False
    return now - at >= WEEK
