"""Website matching for the browser extension: the same strict rule as the phone app (match.js).

A saved login is offered only if the saved address and the page belong to the same owner (same registrable domain) AND
one is the other or a subdomain of it: "accounts.example.com" gets the login of "example.com", while
"example.com.evil.net" and "evil-example.com" get nothing."""
import re

from vault import normalize_host

# common two-part endings where the owner's domain needs three labels (example.co.uk)
TWO_PART = frozenset("""
    co.uk org.uk ac.uk gov.uk me.uk ltd.uk plc.uk com.au net.au org.au edu.au gov.au co.nz org.nz net.nz co.jp
    ne.jp or.jp ac.jp com.br net.br org.br com.ar com.mx com.tr com.cn net.cn org.cn com.hk com.sg com.tw
    com.my com.ph co.kr or.kr co.in net.in org.in co.za org.za com.ua com.pl co.il com.es com.pt com.gr com.ru
    co.id co.th com.vn com.co com.pe com.ve com.eg com.sa com.ng co.ke
""".split())
# shared hosting: every customer has a subdomain, so the owner's domain needs three labels (alice.github.io)
SHARED = frozenset("""
    github.io gitlab.io netlify.app vercel.app pages.dev workers.dev web.app firebaseapp.com herokuapp.com
    appspot.com blogspot.com azurewebsites.net cloudfront.net onrender.com fly.dev glitch.me wordpress.com
    wixsite.com myshopify.com s3.amazonaws.com ngrok.io ngrok-free.app surge.sh translate.goog duckdns.org
    no-ip.org repl.co replit.app framer.app webflow.io
""".split())


def registrable(host: str) -> str:
    if re.fullmatch(r"\d{1,3}(\.\d{1,3}){3}", host):
        return host
    if host in SHARED:
        return ""                                   # the bare shared suffix is nobody's site: it never matches
    parts = host.split(".")
    last2 = ".".join(parts[-2:])
    return ".".join(parts[-(3 if last2 in TWO_PART or last2 in SHARED else 2):])


def site_matches(entry_url: str, page_host: str) -> bool:
    a, b = normalize_host(entry_url), normalize_host(page_host)
    if not a or not b or not registrable(a) or not registrable(b):
        return False
    return a == b or (registrable(a) == registrable(b) and (b.endswith("." + a) or a.endswith("." + b)))
