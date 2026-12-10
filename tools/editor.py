"""The farsh editor: a page in your browser to read a sūrah's farsh beside the book's pages and correct it.

    .venv/bin/python tools/editor.py                 # http://127.0.0.1:8765, opened in the browser
    .venv/bin/python tools/editor.py --port 9000 --no-open

Pick a sūrah and a place: the page shows Ḥafṣ's word in its āyah, what al-Wāfī and al-Īḍāḥ say there (the statements of
data/farsh_books), how each group of ruwāt reads it (data/farsh_text) with KFGQPC's word for the eight ruwāt it prints,
and the cited book page. Three corrections: a text, the statements, or no farsh here. Each is checked as you type
(the edits file's rules and the writers' checks: the rasm, the marks a reading names) and saved to
data/farsh_edits/SSS.yaml (pipeline/farsh_edits.py), never to the built files. "Apply" rebuilds the sūrah with its edits
and "Check" runs tools/check.py, both shown in the page.

Book pages come from books/ (tools/fetch_books.py): an image with PyMuPDF (the repo's .venv has it), else the text.
Local only: it listens on 127.0.0.1 and answers no other host or origin.
"""
from __future__ import annotations

import argparse
import json
import re
import subprocess
import sys
import tempfile
import threading
import time
import unicodedata
import webbrowser
from functools import lru_cache
from itertools import takewhile
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlparse

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from mushaf_data import yamlio  # noqa: E402
from mushaf_data.paths import BOOKS, DATA, SOURCES  # noqa: E402
from mushaf_data.ruwat import QARI, RUWAT  # noqa: E402
from pipeline import farsh_edits as FE  # noqa: E402

STATIC = ROOT / "tools" / "editor"
FONT = SOURCES / "kfgqpc" / "mirror" / "hafs" / "hafs.18.ttf"
RAWI_AR = dict(zip(RUWAT, ["قالون", "ورش", "البزي", "قنبل", "الدوري", "السوسي", "هشام", "ابن ذكوان", "شعبة", "حفص",
                           "خلف", "خلاد", "أبو الحارث", "دوري الكسائي", "ابن وردان", "ابن جماز", "رويس", "روح", "إسحاق",
                           "إدريس"]))
QARI_AR = dict(zip(QARI, ["نافع", "ابن كثير", "أبو عمرو", "ابن عامر", "عاصم", "حمزة", "الكسائي", "أبو جعفر", "يعقوب",
                          "خلف العاشر"]))
BOOK_AR = {"wafi": "الوافي", "idah": "الإيضاح"}
CITE = re.compile(r"(wafi|idah) (\d+)")


# --- what the page shows ----------------------------------------------------------------------------------------------

@lru_cache(maxsize=1)
def sura_names() -> dict[int, tuple[str, str]]:
    """sūrah → (Arabic name, English name), from KFGQPC's Ḥafṣ file (sources/)."""
    f = SOURCES / "kfgqpc" / "mirror" / "hafs" / "hafsData_v18.json"
    out = {}
    if f.exists():
        for a in json.loads(f.read_text(encoding="utf-8")):
            out.setdefault(a["sora"], (a["sora_name_ar"], a["sora_name_en"]))
    return out


def suras() -> list[dict]:
    """The built sūrahs, with their places and edits counted."""
    from pipeline.farsh_books import built
    names = sura_names()
    out = []
    for n in built():
        books, texts = FE._book_files(n)
        eds, probs = FE.load(n)
        out.append({"n": n, "ar": names.get(n, ("", ""))[0], "en": names.get(n, ("", ""))[1],
                    "places": len({str(s) for e in books for s in e["place"]}), "edits": len(eds),
                    "pending": sum(not FE.applied(e, books, texts) for e in eds) + len(leftovers(n, texts, eds)),
                    "problems": len(probs)})
    return out


# sūrah → (when, slots): `remove` edits taken out while the editor runs. The built file keeps no trace of a removed
# place, so only this tells that it is to come back (until an Apply of the sūrah that started after).
REMOVED: dict[int, tuple[float, set[str]]] = {}


def leftovers(n: int, texts: dict, eds: list) -> set[str]:
    """Slots the built files still give an edit that the edits file no longer has (taken out or moved since the last
    Apply): a data/farsh_text case with `status: edited`, a data/farsh_books entry under `# edited in`, or a `remove`
    taken out while the editor runs."""
    out = {s for s, c in texts.items() if isinstance(c, dict) and c.get("status") == "edited"}
    f = DATA / "farsh_books" / f"{n:03d}.yaml"
    lines = f.read_text(encoding="utf-8").splitlines(keepends=True) if f.exists() else []
    for i, ln in enumerate(lines):
        if ln.startswith("# edited in ") and i + 1 < len(lines):
            body = takewhile(lambda x: not x.startswith(("#", "- ")), lines[i + 2:])
            out |= {FE.slot_id(p) for e in yamlio.safe_load(lines[i + 1] + "".join(body)) for p in e["place"]}
    when, slots = REMOVED.get(n, (0.0, set()))
    j = JOBS.get(f"apply-{n}")
    if j and not j["running"] and j["code"] == 0 and j["started"] > when:
        REMOVED.pop(n, None)
    else:
        out |= slots
    return out - {s for e in eds for s in e["at"]}


def _edit_json(e: dict, hafs: str | None) -> dict:
    """A loaded edit as the page edits it: readers as lists of rāwī ids."""
    x = {"at": e["at"], "note": e["note"], "kind": e["kind"]}
    if e["kind"] == "text":
        x["text"] = [{"readers": rs, "text": t} for rs, t in e["text"]]
    elif e["kind"] == "options":
        x["options"] = [{"readers": p["readers"], "khulf": p["khulf"], "reading": p["reading"], "cite": p["cite"],
                         "text": "" if p["base"] and p["text"] == hafs else (p["text"] or ""),
                         **({"feature": p["feature"]} if p["feature"] else {})} for p in e["options"]]
    else:
        x["cite"] = e["cite"]
    return x


def _row(s: str, h: dict, books: list, texts: dict, edit: dict | None) -> dict:
    d = FE.draft(s, books, texts)
    return {"slot": s, "hafs": h.get(s), "split": d["split"], "text": d["text"], "draft": d["options"],
            "entries": [{"index": i, "where": e["where"], "places": [str(p) for p in e["place"]], "options": e["options"],
                         **({"usul": e["usul"]} if e.get("usul") else {})} for i, e in d["entries"]],
            "edit": _edit_json(edit, h.get(s)) if edit else None,
            "applied": FE.applied(edit, books, texts) if edit else None}


def sura(n: int) -> dict:
    """A sūrah's farsh places in the order of the text, each with its entries, texts and edit; the āyāt they are in."""
    from mushaf_data.spine import wid, words
    h = words()
    books, texts = FE._book_files(n)
    eds, probs = FE.load(n)
    by_slot = {s: e for e in eds for s in e["at"]}
    left = leftovers(n, texts, eds)
    slots = sorted({str(p) for e in books for p in e["place"] if str(p).split(":")[0] == str(n)} | set(by_slot) | left,
                   key=wid)
    want = {s.rsplit(":", 1)[0] for s in slots}
    ayat: dict[str, list] = {}
    for w, t in h.items():
        if w.rsplit(":", 1)[0] in want:
            ayat.setdefault(w.rsplit(":", 1)[0], []).append([w, t])
    return {"n": n, "ar": sura_names().get(n, ("", ""))[0], "en": sura_names().get(n, ("", ""))[1],
            "rows": [{**_row(s, h, books, texts, by_slot.get(s)), "unbuilt": s in left} for s in slots], "ayat": ayat,
            "problems": [f"{w}: {m}" for w, m in probs]}


def slot(s: str) -> dict:
    """Any word of the spine, farsh place or not (to add a place where the rows missed one)."""
    from mushaf_data.spine import words
    h = words()
    s = FE.slot_id(s.strip())
    if s not in h:
        raise ValueError(f"{s} is not a word of the Ḥafṣ spine (sūrah:āyah:word)")
    n = int(s.split(":")[0])
    books, texts = FE._book_files(n)
    eds, _ = FE.load(n)
    a = ":".join(s.split(":")[:2])
    return {"row": {**_row(s, h, books, texts, next((e for e in eds if s in e["at"]), None)),
                    "unbuilt": s in leftovers(n, texts, eds)},
            "ayah": [[w, t] for w, t in h.items() if w.startswith(a + ":")]}


@lru_cache(maxsize=1)
def marks() -> list[dict]:
    """The marks the spine writes, most used first: the palette for typing a text (a text may use no other character)."""
    from collections import Counter

    from mushaf_data.spine import words
    c = Counter(ch for w in words().values() for ch in w if unicodedata.category(ch) == "Mn")
    return [{"ch": ch, "name": unicodedata.name(ch, hex(ord(ch))).lower(), "uses": k} for ch, k in c.most_common()]


def names() -> dict:
    return {"ruwat": RUWAT, "qari": QARI, "rawi_ar": RAWI_AR, "qari_ar": QARI_AR, "book_ar": BOOK_AR}


# --- checking and saving an edit --------------------------------------------------------------------------------------

def _slots(edit: dict) -> list[str]:
    at = edit.get("at")
    return [FE.slot_id(x) for x in (at if isinstance(at, list) else [at] if at is not None else [])]


def deep(n: int, e: dict) -> list[str]:
    """The writers' checks on an edit's texts (pipeline.farsh_text.check: the rasm, the marks a reading names, the
    characters), before it is built: a text edit on the place's written groups, a statements edit with texts on its own
    statements."""
    from pipeline import farsh_text as FT
    from mushaf_data.spine import words
    h = words()
    books, texts = FE._book_files(n)
    out = []
    for s in e["at"]:
        def at(m: str, s=s) -> str:  # (the slot named once, and only when the edit has several)
            m = m[len(s) + 2:] if m.startswith(s + ": ") else m
            return f"{s}: {m}" if len(e["at"]) > 1 else m
        if e["kind"] == "text":
            c = FT.case_at(s, books)
            if c is None or s not in texts:
                out.append(at("no written text here to correct: give the statements with their texts instead"))
                continue
            groups, errs = FE.retext(FT.case_groups(c, texts[s])["groups"], e)
            out += [at(m) for m in errs or FT.check(c, {"groups": groups})]
        elif e["kind"] == "options" and all(p["text"] for p in e["options"]):
            entry = FE.entry(e, h)
            c = FT.case_at(s, [entry])
            x = FE.written_case(c, e)
            out += [at(m) for m in FT.check(c, x)] if x else [at("the statements and texts do not line up")]
    return list(dict.fromkeys(out))


def unmarked(hafs: str, text: str) -> list[str]:
    """A warning, not a refusal: two or more letters of the text that carry no mark where Ḥafṣ's word marks the same
    letter. The writers' check reads a bare letter as sākin (farsh_marks._has), so a word typed without its marks
    would pass it. One bare letter is common and right (a madd letter, an ikhfāʾ nūn: 25 of the 1270 written texts),
    so it takes two."""
    from mushaf_data.text import clusters
    a, b = clusters(hafs), clusters(text)
    if len(a) != len(b):
        return []
    lost = [y[0] for x, y in zip(a, b) if len(x) > 1 and len(y) == 1 and x[0] == y[0]]
    return [f"{text}: {len(lost)} letters with no mark ({' '.join(lost)}) where Ḥafṣ's word "
            "has one; a bare letter is read as sākin. Meant?"] if len(lost) > 1 else []


def warnings(e: dict) -> list[str]:
    from mushaf_data.spine import words
    hafs = words().get(e["at"][0], "")
    texts = [t for _, t in e["text"]] if e["kind"] == "text" else \
        [p["text"] for p in e["options"] if p["text"] and p["text"] != hafs] if e["kind"] == "options" else []
    return [w for t in texts for w in unmarked(hafs, t)]


def preview(n: int, edit: dict) -> dict:
    """What saving this edit would write, and its problems: the edits file's rules for it (`problems`), the writers'
    checks on its texts (`deep`), and any problem of the file's other edits (`others`)."""
    slots = _slots(edit)
    if not slots:
        return {"yaml": "", "problems": ["no `at`: which word?"], "deep": [], "warnings": [], "others": [], "file": ""}
    y = FE.block(edit)
    f = FE.files().get(n)
    new = FE.put(f.read_text(encoding="utf-8") if f else "", n, y, slots)
    with tempfile.TemporaryDirectory() as d:
        p = Path(d) / "farsh_edits" / f"{n:03d}.yaml"
        p.parent.mkdir()
        p.write_text(new, encoding="utf-8")
        eds, probs = FE.load(n, Path(d))
    mine = lambda w: bool(set(w.split(" ", 1)[1].split(", ") if " " in w else []) & set(slots))  # noqa: E731
    problems = [m for w, m in probs if mine(w)]
    e = next((e for e in eds if set(e["at"]) & set(slots)), None)
    return {"yaml": y, "problems": problems, "deep": deep(n, e) if e and not problems else [],
            "warnings": warnings(e) if e else [], "others": [f"{w}: {m}" for w, m in probs if not mine(w)], "file": new}


def save(n: int, edit: dict) -> dict:
    """Write the edit to data/farsh_edits/SSS.yaml if it has no problem (the file's other edits keep their comments)."""
    r = preview(n, edit)
    if r["problems"] or r["deep"]:
        return {**r, "saved": False}
    f = FE.DIR / f"{n:03d}.yaml"
    f.parent.mkdir(parents=True, exist_ok=True)
    f.write_text(r["file"], encoding="utf-8")
    return {**r, "saved": True}


def delete(n: int, s: str) -> dict:
    """Take the edit at this slot out of the sūrah's edits file (the file goes when it has none left)."""
    f = FE.DIR / f"{n:03d}.yaml"
    if not f.exists():
        return {"deleted": False}
    s = FE.slot_id(s)
    gone = [e for e in FE.load(n)[0] if s in e["at"] and e["kind"] == "remove"]
    if gone:
        REMOVED[n] = (time.time(), REMOVED.get(n, (0.0, set()))[1] | set(gone[0]["at"]))
    t = FE.drop(f.read_text(encoding="utf-8"), s)
    if t:
        f.write_text(t, encoding="utf-8")
    else:
        f.unlink()
    return {"deleted": True}


# --- book pages ---------------------------------------------------------------------------------------------------------

_DOCS: dict = {}
_PAGES: dict = {}


def page_image(book: str, n: int) -> bytes | None:
    """The PDF page as a JPEG (PyMuPDF), or None without it or the book."""
    if book not in BOOK_AR:
        return None
    k = (book, n)
    if k not in _PAGES:
        try:
            import pymupdf
        except ImportError:
            return None
        f = BOOKS / f"{book}.pdf"
        if not f.exists():
            return None
        doc = _DOCS.setdefault(book, pymupdf.open(f))
        if not 1 <= n <= len(doc):
            return None
        _PAGES[k] = doc[n - 1].get_pixmap(matrix=pymupdf.Matrix(2, 2)).tobytes("jpg", jpg_quality=80)
        if len(_PAGES) > 48:
            _PAGES.pop(next(iter(_PAGES)))
    return _PAGES[k]


def page_text(book: str, n: int) -> str | None:
    f = BOOKS / f"{book}.txt"
    if book not in BOOK_AR or not f.exists():
        return None
    pages = re.split(r"\n?^PAGE_SEPARATOR$\n?", f.read_text(encoding="utf-8"), flags=re.M)
    return pages[n - 1] if 1 <= n <= len(pages) else None


# --- long jobs: apply, check, KFGQPC's verdicts ---------------------------------------------------------------------------

class Jobs:
    """Commands run in their own process (so they read today's files), one at a time per name; the page polls them."""

    def __init__(self):
        self.lock = threading.Lock()
        self.jobs: dict[str, dict] = {}

    def start(self, name: str, args: list[str], keep_stdout: bool = False) -> dict:
        with self.lock:
            j = self.jobs.get(name)
            if j and j["running"]:
                return j
            j = self.jobs[name] = {"name": name, "running": True, "lines": [], "code": None, "out": "",
                                   "started": time.time(), "seconds": 0}
        threading.Thread(target=self._run, args=(j, args, keep_stdout), daemon=True).start()
        return j

    def _run(self, j: dict, args: list[str], keep_stdout: bool) -> None:
        p = subprocess.Popen([sys.executable, *args], cwd=ROOT, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)

        def lines(stream, keep):
            for ln in stream:
                if keep:
                    j["out"] += ln
                else:
                    j["lines"].append(ln.rstrip("\n"))
        t = threading.Thread(target=lines, args=(p.stderr, False), daemon=True)
        t.start()
        lines(p.stdout, keep_stdout)
        t.join()
        j["code"] = p.wait()
        j["seconds"] = round(time.time() - j["started"])
        j["running"] = False

    def get(self, name: str) -> dict | None:
        j = self.jobs.get(name)
        if j and j["running"]:
            j["seconds"] = round(time.time() - j["started"])
        return j


JOBS = Jobs()


def kfgqpc(n: int) -> dict:
    """slot → rāwī → [agree|differ, KFGQPC's word] at the sūrah's farsh places, for the eight ruwāt KFGQPC prints
    (checks.api: the engine's reading, uṣūl included, against KFGQPC's; the engine render.engine picks, the model by
    default). Cached by the inputs and the engine (mushaf_data.cache)."""
    from checks.api import check
    from checks.kfgqpc import FILES
    from mushaf_data import cache
    from render import engine

    def run():
        books, _ = FE._book_files(n)
        places = {str(p) for e in books for p in e["place"]}
        m = engine.Mushaf()
        out: dict = {}
        for r in FILES:
            for s, v in check(r, n, m)["status"].items():
                if s in places:
                    out.setdefault(s, {})[r] = list(v)
        return out
    return cache.get("editor_kfgqpc", (engine.name(), n), run)


# --- the server -------------------------------------------------------------------------------------------------------

TYPES = {".html": "text/html; charset=utf-8", ".js": "text/javascript; charset=utf-8", ".css": "text/css; charset=utf-8"}


class Handler(BaseHTTPRequestHandler):
    server_version = "farsh-editor"

    def log_message(self, fmt, *args):  # quiet: the page shows what matters
        pass

    def _host_ok(self) -> bool:
        port = self.server.server_address[1]
        ok = {f"127.0.0.1:{port}", f"localhost:{port}"}
        origin = self.headers.get("Origin")
        return self.headers.get("Host") in ok and (origin is None or origin.split("//", 1)[-1] in ok)

    def _send(self, code: int, body: bytes, ctype: str) -> None:
        self.send_response(code)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(body)

    def _json(self, obj, code: int = 200) -> None:
        self._send(code, json.dumps(obj, ensure_ascii=False).encode(), "application/json; charset=utf-8")

    def do_GET(self):
        if not self._host_ok():
            return self._send(403, b"local only", "text/plain")
        u = urlparse(self.path)
        q = {k: v[0] for k, v in parse_qs(u.query).items()}
        try:
            if u.path == "/":
                return self._send(200, (STATIC / "index.html").read_bytes(), TYPES[".html"])
            if u.path in ("/app.js", "/style.css"):
                f = STATIC / u.path[1:]
                return self._send(200, f.read_bytes(), TYPES[f.suffix])
            if u.path == "/font.ttf":
                return self._send(200, FONT.read_bytes(), "font/ttf") if FONT.exists() else self._send(404, b"", "text/plain")
            if u.path == "/api/suras":
                return self._json({"suras": suras(), "names": names(), "marks": marks()})
            if u.path == "/api/sura":
                return self._json(sura(int(q["n"])))
            if u.path == "/api/slot":
                return self._json(slot(q["s"]))
            if u.path == "/api/page":
                img = page_image(q.get("book", ""), int(q.get("n", 0)))
                if img:
                    return self._send(200, img, "image/jpeg")
                return self._json({"text": page_text(q.get("book", ""), int(q.get("n", 0)))}, 404)
            if u.path == "/api/report":
                return self._json(report())
            if u.path == "/api/job":
                return self._json(JOBS.get(q["name"]) or {"name": q["name"], "running": False, "code": None})
            if u.path == "/api/kfgqpc":
                j = JOBS.get(f"kfgqpc-{q['n']}")
                if j is None or (not j["running"] and j["code"] != 0 and q.get("retry")):
                    j = JOBS.start(f"kfgqpc-{q['n']}", ["tools/editor.py", "_kfgqpc", q["n"]], keep_stdout=True)
                if j["running"]:
                    return self._json({"ready": False})
                if j["code"]:
                    return self._json({"ready": True, "error": "\n".join(j["lines"][-5:])})
                return self._json({"ready": True, "verdicts": json.loads(j["out"] or "{}")})
            return self._send(404, b"not found", "text/plain")
        except (KeyError, ValueError) as ex:
            return self._json({"error": str(ex)}, 400)

    def do_POST(self):
        if not self._host_ok() or not self.headers.get("Content-Type", "").startswith("application/json"):
            return self._send(403, b"local only", "text/plain")
        try:
            body = json.loads(self.rfile.read(int(self.headers.get("Content-Length") or 0)) or b"{}")
            path = urlparse(self.path).path
            if path == "/api/preview":
                return self._json(preview(int(body["n"]), body["edit"]))
            if path == "/api/save":
                return self._json(save(int(body["n"]), body["edit"]))
            if path == "/api/delete":
                return self._json(delete(int(body["n"]), body["slot"]))
            if path == "/api/apply":
                n = int(body["n"])
                JOBS.jobs.pop(f"kfgqpc-{n}", None)  # the readings change: KFGQPC's verdicts are read again
                return self._json(JOBS.start(f"apply-{n}", ["-m", "pipeline.farsh_edits", "apply", str(n)]))
            if path == "/api/check":
                return self._json(JOBS.start("check", ["tools/check.py", "--json"], keep_stdout=True))
            return self._send(404, b"not found", "text/plain")
        except (KeyError, ValueError, TypeError) as ex:
            return self._json({"error": str(ex)}, 400)


def report() -> dict:
    """The last check's report (build/check/report.md and .json)."""
    out = ROOT / "build" / "check"
    md = out / "report.md"
    js = out / "report.json"
    return {"md": md.read_text(encoding="utf-8") if md.exists() else "",
            "ok": json.loads(js.read_text(encoding="utf-8")).get("ok") if js.exists() else None}


def main(argv=None) -> int:
    if (argv or sys.argv[1:])[:1] == ["_kfgqpc"]:  # the KFGQPC job, in its own process
        print(json.dumps(kfgqpc(int((argv or sys.argv[1:])[1])), ensure_ascii=False))
        return 0
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--port", type=int, default=8765)
    ap.add_argument("--no-open", action="store_true", help="don't open the browser")
    a = ap.parse_args(argv)
    srv = ThreadingHTTPServer(("127.0.0.1", a.port), Handler)
    url = f"http://127.0.0.1:{a.port}/"
    print(f"The farsh editor: {url} (Ctrl-C to stop)")
    if not a.no_open:
        threading.Timer(0.5, webbrowser.open, args=(url,)).start()
    try:
        srv.serve_forever()
    except KeyboardInterrupt:
        pass
    return 0


if __name__ == "__main__":
    sys.exit(main())
