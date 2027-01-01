"""Is there a newer NSS? Only for whoever said yes, or presses "Check now".

GitHub is asked for the number of the last release. It sees the internet address of this computer, like every website, and nothing
about the vault. Nothing is downloaded or installed: the button opens the page of the releases in the browser.
"""
import json
import re
import time
import urllib.error
import urllib.request

import gdrive
import settings

PAGE = "https://github.com/ddoc36/nonnas_secret_sauce/releases/latest"          # never an address taken from the answer
API = "https://api.github.com/repos/ddoc36/nonnas_secret_sauce/releases/latest"
EVERY = 24 * 3600


def number(tag):
    """"v2.10.0" -> (2, 10, 0), or None if it is not a version."""
    m = re.fullmatch(r"v?(\d{1,4})\.(\d{1,4})(?:\.(\d{1,4}))?", tag) if isinstance(tag, str) else None
    return tuple(int(x or 0) for x in m.groups()) if m else None


def newer(tag, current):
    """The number to show if "tag" is newer than "current", otherwise ""."""
    n = number(tag)
    return ".".join(map(str, n)) if n and n > number(current) else ""


def due() -> bool:
    """More than a day since the last answer?"""
    at = settings.get("news_at")
    return not isinstance(at, (int, float)) or not 0 <= time.time() - at < EVERY


def starred(user) -> bool:
    """Is the project among the ones this GitHub user has starred? A public list; only the name goes to GitHub.
    Raises OSError or ValueError. Waits for the network: call it from a thread."""
    if not isinstance(user, str) or not re.fullmatch(r"[A-Za-z0-9-]{1,39}", user):
        return False
    for page in range(1, 11):
        req = urllib.request.Request(f"https://api.github.com/users/{user}/starred?per_page=100&page={page}",
                                     headers={"Accept": "application/vnd.github+json", "User-Agent": "NSS"})
        try:
            with gdrive._open(req, 15) as r:
                repos = json.loads(r.read(1 << 22))
        except urllib.error.HTTPError as e:
            if e.code == 404:                                     # no such user
                return False
            raise
        if not isinstance(repos, list):
            raise ValueError("unexpected answer")
        if any(str(x.get("full_name", "")).lower() == "ddoc36/nonnas_secret_sauce" for x in repos if isinstance(x, dict)):
            return True
        if len(repos) < 100:
            break
    return False


def latest() -> str:
    """Asks GitHub. Raises OSError or ValueError. Waits for the network: call it from a thread."""
    req = urllib.request.Request(API, headers={"Accept": "application/vnd.github+json", "User-Agent": "NSS"})
    with gdrive._open(req, 15) as r:
        data = json.loads(r.read(1 << 20))
    tag = data.get("tag_name") if isinstance(data, dict) else None
    if not number(tag):
        raise ValueError("unexpected answer")
    return tag
