"""Real photographs for a deck, found by a few words, from Openverse (the index of openly licensed pictures run by the
people behind WordPress).

Off until the owner switches pictures on (the "pictures" switch; the engine also wants web search on, and never looks in
kids mode). What leaves the home is the few words that say what the slide shows, and nothing else. One host is spoken
to, api.openverse.org: the search and the picture both come from it, and a redirect anywhere else is refused.

Only pictures anyone may use, in a business too, are taken: CC0, the public domain mark, and CC BY, whose one condition
(credit) is met by the credit line the slide carries. Share-alike and non-commercial licenses are left alone. Openverse
reports what a picture's source says its license is; it can be wrong, and the credit line says where it came from so
the owner can check before something is published.

What comes back is treated as untrusted: at most 6 MB, opened and written out again as a plain JPEG by Pillow (so only
pixels are kept), into the project's own pictures folder. Nothing fetched is ever run.
"""
from __future__ import annotations

import hashlib
import io
import json
import re
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

HOST = "api.openverse.org"
LICENSES = {"cc0": "CC0", "pdm": "public domain", "by": "CC BY"}
MAX_BYTES = 6_000_000
TIMEOUT = 8


def words(query):
    """What's sent: up to six plain words. Digits, addresses and anything that isn't a word are dropped."""
    found = re.findall(r"[A-Za-z][A-Za-z'-]{1,24}", str(query or ""))
    return " ".join(found[:6])


class _SameHost(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        if urllib.parse.urlsplit(newurl).hostname != HOST or not newurl.startswith("https://"):
            raise urllib.error.HTTPError(newurl, code, "A redirect away from Openverse was refused.", headers, fp)
        return super().redirect_request(req, fp, code, msg, headers, newurl)


def _get(url, limit, opener=None):
    if urllib.parse.urlsplit(url).hostname != HOST or not url.startswith("https://"):
        raise ValueError("Only Openverse is asked.")
    opener = opener or urllib.request.build_opener(_SameHost)
    request = urllib.request.Request(url, headers={"User-Agent": "Luma/1.0 (a home device; pictures for a slide)", "Accept": "*/*"})
    with opener.open(request, timeout=TIMEOUT) as reply:
        data = reply.read(limit + 1)
    if len(data) > limit:
        raise ValueError("Too large.")
    return data


def credit(item):
    title = " ".join(str(item.get("title") or "Untitled").split())[:60]
    creator = " ".join(str(item.get("creator") or "").split())[:40]
    return f"Photo: {title}" + (f" by {creator}" if creator else "") + f" ({LICENSES[item['license']]}, via Openverse)"


def search(query, fetch=_get):
    """Candidates for a few words: [{"id", "thumbnail", "license", "title", "creator"}], only the licenses above."""
    q = words(query)
    if not q:
        return []
    url = f"https://{HOST}/v1/images/?" + urllib.parse.urlencode({"q": q, "license": ",".join(LICENSES), "page_size": 5, "mature": "false"})
    results = json.loads(fetch(url, 400_000)).get("results") or []
    out = []
    for r in results:
        if not isinstance(r, dict) or r.get("license") not in LICENSES or r.get("mature"):
            continue
        ident = str(r.get("id") or "")
        if re.fullmatch(r"[0-9a-f-]{8,64}", ident):
            # the picture itself is asked of Openverse's own thumbnail route, never of the site it was found on
            out.append({"id": ident, "thumbnail": f"https://{HOST}/v1/images/{ident}/thumb/", "license": r["license"], "title": r.get("title"), "creator": r.get("creator")})
    return out


def find(query, folder, fetch=_get):
    """One picture for these words, saved under `folder`: {"path", "credit"}; None when there's none to be had."""
    try:
        from PIL import Image
    except ImportError:
        return None
    try:
        candidates = search(query, fetch)
    except Exception:
        return None
    folder = Path(folder)
    for item in candidates[:3]:
        try:
            raw = fetch(item["thumbnail"], MAX_BYTES)
            with Image.open(io.BytesIO(raw)) as picture:
                picture.verify()
            with Image.open(io.BytesIO(raw)) as picture:
                if picture.width < 300 or picture.height < 200 or picture.width * picture.height > 40_000_000:
                    continue
                clean = picture.convert("RGB")
                folder.mkdir(parents=True, exist_ok=True)
                target = folder / (hashlib.sha256(raw).hexdigest()[:16] + ".jpg")
                clean.save(target, "JPEG", quality=88)
            return {"path": str(target), "credit": credit(item)}
        except Exception:
            continue
    return None
