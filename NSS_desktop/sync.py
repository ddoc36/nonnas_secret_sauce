"""Merging two copies of the accounts (this computer and Google Drive). Pure functions: no network, no files, no windows.
The phone app does the same in sync.js, and tests/sync_cases.json checks that both give the same answers.

Every account has:
    id     never changes                     mod    when it was last changed (milliseconds)
    use    {"device": [copies, fills]}: each device counts only its own, so counts are never lost or doubled
    pasta  its pasta format                  color  0-15, an index into COLORS (new ones only at the end)
Deleted accounts leave {"id": when} in data["gone"], so they do not come back from the other device.
"""
import hashlib
import json
import secrets
import time

PASTA = ["penne", "rigatoni", "mezze", "ditali", "fusilli", "cavatappi", "farfalle", "conchiglie",
         "orecchiette", "lumache", "casarecce", "mafalda", "gnocchetti", "radiatori"]
PASTA_NAMES = ["Penne rigate", "Rigatoni", "Mezze maniche", "Ditali rigati", "Fusilli", "Cavatappi", "Farfalle",
               "Conchiglie rigate", "Orecchiette", "Lumache rigate", "Casarecce", "Mafalda corta", "Gnocchetti sardi", "Radiatori"]
# The two that have to be found first: never given to a new account on their own.
HIDDEN = ["panzerotto", "stellina", "medaglione"]
ALL_PASTA = PASTA + HIDDEN
# NSS 2.1.0 drops a format it does not know, and keeps a field it does not know. So in the file a found format is written as
# "found", next to one of the old formats as "pasta"; in memory "pasta" is the found one.
STAND_IN = {"panzerotto": "conchiglie", "stellina": "farfalle", "medaglione": "orecchiette"}
ALL_PASTA_NAMES = PASTA_NAMES + ["Panzerotto", "Stelline", "Medaglione"]
COLORS = ["#E0452E", "#8A6BB8", "#7DB046", "#F09A2E", "#C43A60", "#EBC23C", "#3F9A68", "#F0A89C",
          "#4C7FC0", "#6DB9D8", "#2F9A92", "#DD7FA6", "#A9539B", "#9C6644", "#9B9A92", "#EFE4CE"]
MAX_INT = 2 ** 53 - 1
GROW_FROM = 5                                    # until the most used account has this many uses, all the tiles are equal


def now_ms() -> int:
    return int(time.time() * 1000)


def _count(v) -> bool:
    return isinstance(v, int) and not isinstance(v, bool) and 0 <= v <= MAX_INT


def clean(e: dict) -> None:
    """Drops the fields of this file that are not well formed (a crafted vault must not crash NSS)."""
    if not (isinstance(e.get("id"), str) and 8 <= len(e["id"]) <= 64 and e["id"] != "__proto__"):
        e.pop("id", None)
    if not _count(e.get("mod")):
        e.pop("mod", None)
    found = e.get("found")
    if found in HIDDEN:
        if e.get("pasta") == STAND_IN[found]:
            e["pasta"] = found
        del e["found"]                                  # otherwise another format was chosen on a 2.1.0 device: that one counts
    if e.get("pasta") not in ALL_PASTA:
        e.pop("pasta", None)
    if not (_count(e.get("color")) and e["color"] < len(COLORS)):
        e.pop("color", None)
    use = e.get("use")
    if use is not None:
        ok = {k: v for k, v in use.items() if len(k) <= 64 and k != "__proto__" and isinstance(v, list) and len(v) == 2 and all(map(_count, v))} if isinstance(use, dict) else {}
        e["use"] = ok
        if not ok:
            e.pop("use")


def pack(e: dict) -> dict:
    """The account as it is written in the file (see STAND_IN)."""
    p = e.get("pasta")
    return {**e, "pasta": STAND_IN[p], "found": p} if p in STAND_IN else e


def clean_gone(g) -> dict:
    return {k: v for k, v in g.items() if len(k) <= 64 and k != "__proto__" and _count(v)} if isinstance(g, dict) else {}


def least_used(taken: list, choices) -> object:
    """The choice that appears least often; the first one if there are several."""
    return min(choices, key=taken.count)


def fill(entries: list, old: bool) -> None:
    """Gives every account the fields it lacks. old=True (a vault just opened): the id comes from the content, so two copies of
    the same old vault get the same ids and are not doubled when they meet."""
    seen = {e["id"] for e in entries if "id" in e}
    colors, shapes = [e["color"] for e in entries if "color" in e], [e["pasta"] for e in entries if "pasta" in e]
    done = set()
    for e in entries:
        if e.get("id") in done:                                    # the same id twice: the second one is another account
            e.pop("id")
        if "id" not in e:
            n = 0
            while True:
                raw = "\0".join((e["site"], e["user"], e.get("url", ""), e["pass"], str(n)))
                e["id"] = hashlib.sha256(raw.encode("utf-8", "replace")).hexdigest()[:24] if old else secrets.token_hex(12)
                if e["id"] not in seen:
                    break
                n += 1
            seen.add(e["id"])
        done.add(e["id"])
        if "mod" not in e:
            e["mod"] = 1 if old else now_ms()
        if "color" not in e:
            e["color"] = least_used(colors, range(len(COLORS)))
            colors.append(e["color"])
        if "pasta" not in e:
            e["pasta"] = least_used(shapes, PASTA)
            shapes.append(e["pasta"])


def canon(e: dict) -> str:
    """The account as text, always in the same order, without its use counts and its date."""
    return json.dumps({k: v for k, v in e.items() if k not in ("use", "mod")}, sort_keys=True, ensure_ascii=False, separators=(",", ":"))


def merge_use(a, b) -> dict:
    a, b = a or {}, b or {}
    return {d: [max(x) for x in zip(a.get(d, [0, 0]), b.get(d, [0, 0]))] for d in {**a, **b}}


def merge(mine: dict, theirs: dict) -> dict:
    """{"entries", "gone"} of two copies put together. The newer version of an account wins; on a tie both devices choose the same one."""
    gone = dict(mine.get("gone", {}))
    for k, v in theirs.get("gone", {}).items():
        gone[k] = max(v, gone.get(k, 0))
    out = {e["id"]: e for e in mine["entries"]}
    for e in theirs["entries"]:
        m = out.get(e["id"])
        if m is None:
            out[e["id"]] = e
            continue
        rank = lambda x: (x["mod"], canon(x).encode("utf-8", "replace"))
        best = dict(max(m, e, key=rank))
        use = merge_use(m.get("use"), e.get("use"))
        if use:
            best["use"] = use
        out[e["id"]] = best
    return {"entries": [e for e in out.values() if gone.get(e["id"], 0) < e["mod"]], "gone": gone}


def state(data: dict) -> str:
    """The same text for the same content, whatever the order of the accounts: tells if something has to be sent."""
    ents = sorted(({**e, "use": dict(sorted(e.get("use", {}).items()))} for e in data["entries"]), key=lambda e: e["id"])
    return json.dumps([ents, data.get("gone", {}), data["totp"], data["last_step"], data.get("head", 0)], sort_keys=True, ensure_ascii=False)


# --- how big a tile is ---------------------------------------------------------
def uses(e: dict) -> int:
    return sum(sum(v) for v in e.get("use", {}).values())


def fills(e: dict) -> int:
    return sum(v[1] for v in e.get("use", {}).values())


def count_use(e: dict, device: str, by_browser: bool = False) -> None:
    v = e.setdefault("use", {}).setdefault(device, [0, 0])
    v[1 if by_browser else 0] += 1


def ranking(entries: list, grow: bool = True) -> list:
    """[(index, size)] from the most used account down. Sizes: 2 = the large tile (one), 1 = medium (two), 0 = small.
    The large one is the maximum: it never gets bigger than that, however much the account is used."""
    order = sorted(range(len(entries)), key=lambda i: (-uses(entries[i]), i))
    if not grow or not order or uses(entries[order[0]]) < GROW_FROM:
        return [(i, 0) for i in range(len(entries))]
    return [(i, 2 if n == 0 else 1 if n < 3 else 0) for n, i in enumerate(order)]
