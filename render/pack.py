"""Reading packs: static tables from which a client with no engine computes the page view (render.page, schema 5) of
any rāwī, page and choice by lookup and substitution alone.

    .venv/bin/python -m render.pack build [--ruwat …] [--pages A-B] [--jobs N]
    .venv/bin/python -m render.pack prove [--ruwat …] [--pages …] [--draws 20]
    .venv/bin/python -m render.pack vectors
    .venv/bin/python -m render.pack --out build/stage2/pack build …

`--out` is the directory written instead of build/pack/.

This module knows no qirāʾāt rule and writes no text of its own: every text, wajh, cite and constraint below is read
from `mushaf_model.api` and data/. Output, under build/pack/:

    madinah15/{rawi}/{bundle}.json   one bundle of page packs ({"schema", "rawi", "bundle", "pages": {"19": pack}})
    madinah15/index.json             the bundles: per rāwī, which pages each holds; the hash of its files
    options/{rawi}.json              the options catalogue (below)
    vectors/{rawi}.json              test cases for another resolver
    proof.json                       `prove`'s result

A page pack (one rāwī, one page) is self-contained:

    {"page", "rawi",
     "view":  the default page view in pack form (below),
     "keys":  [[name, [wajh, …], kind], …]  every choice key the page's reading has, the default wajh first:
              kind "u": an uṣūl key (Mushaf.prepare's `avail`, in its order: the order `allowed` sees them in; single-
              wajh keys included, since a constraint binds on presence), "f": a farsh khulf (`farsh:{slot}`, its texts as
              Mushaf.choices gives them), "w": the waqf form at the page's stop word (`waqf`, the labels
              Mushaf.choices gives: the model's forms of the default reading; Ḥamzah's ruwāt and Hishām, where >1)
     "tied":  {key: parent}  a finer case read with the category it refines (api.tied): never offered, takes the parent's
     "as_base": {key: category}  the page's keys that a constraint written for `category` also binds (constraints.as_base)
     "constraints": [{"id", "cats", "allowed", "cite"}]  the enforced implications of data/relations that
              can bind on this page (each named key or category present); one on a key the stop adds
              (`waqf_al`) is written on the page's `waqf` key, its rows the engine's verdicts. `as_base` and these rows
              are the relation's (render/validity.py, the same rows), and the catalogue adds `relations`, the rows of
              the whole reading (docs/render.md §4)
     "var":   {slot: [[key index, …], {"i.j…": item, …}]}  per word that a choice can change: the keys it depends on
              (`deps`, indices into `keys`) and, per combination of their wujūh (indices into each key's list, joined
              by "."), the word item in pack form, only where it differs from the default's}

Pack form of a view: the page view (schema 5) with the top-level `rules` and `notes` moved into the word that owns them (a rule's
`slot`): a word item carries `rules` (its rules in order, without `id` and `slot`) and `notes` (the notes those rules
raised, in order); a rule `off_page` (its owner a word read before the page, its letters on it: al-Sūsī p355, 24:36:14)
is carried first by the page's first word and keeps its `slot`, and every rule reference (`marks[].rule`, `bars[]`, `notes[].rule`) is the stable id
"{owner slot}#{k}", k the rule's index among its owner's rules. `choice` is left out. Resolving (`resolve`): pick each
word's item, then number the rules 1, 2, … in reading order of their owners (the order of the word items; a rule's
`slot` is its word's unless it carries its own) and put the numbers back in. That is the whole client.

Choice semantics (`resolve`, the same as Mushaf.read): a key not on the page is ignored; an uṣūl or farsh key on the
page must name one of its wujūh there, a farsh key also by its bare text (`wajh_index`; else ValueError); a tied key takes its parent's wajh; with no `waqf` label, or one
the stop word doesn't have, the stop takes its first form the page's constraints allow with the other keys, else its
first (Mushaf.read the same: Khallād with no sakt on al- stops on ٱلۡأَرۡضِ with naql, ruled 2026-12-05). The resolved
uṣūl wujūh (every "u" key, in `keys` order, and the "w" key's label) are put through `as_base` (a finer key's wajh also
counts as its category's where the page doesn't have the category itself; the first such key in `keys` order wins) and must satisfy every constraint whose `cats` are all present: their wujūh, in `cats`
order, one of `allowed`. Otherwise `Disallowed` (a ValueError) names the constraints. Two differences from the engine:
a `farsh:` key for a slot on another page is not checked against that slot's texts (the catalogue lists them); and a
`waqf` label the page's stop word doesn't have, which Mushaf.read refuses (ValueError, since the API thaw of 2026-12-03),
is read as if no label were given (above), so one global waqf choice still resolves on every page.

Span: a page is read as `render.page` reads it (`page_span`, ruled 2026-12-12): its covering āyahs begun one āyah before
the page, the last word read in waṣl into the next page's first (the API reads the word after the span as context), a
stop only on the last word of a sūrah. The words before the page and the word after are context: the page's keys are those
with a site on a page word or beside one (`PageReader`), not the context's. The stop forms (waqf, madd ʿāriḍ at the stop,
…) are those of a sūrah's last word, so only the pages that end a sūrah have a `waqf` key. A global choice holds on every
page; only the keys a page has matter there, and the stop-only ones only on the page whose last word asks for them.

How the tables are made (`find_deps`, `fill`): a word's `deps` are the keys whose switch changes its item, found by
reading the page with each key's wujūh compared two at a time, from the default reading and from every single switch of
another key (a key may change a word only when another is switched: Qālūn's munfaṣil on a ṣilah before a hamzah, which
single switches from the default missed: 230 failures in the first proof). Where a constraint refuses a comparison, the
first assignment of the constraint's other keys that allows both readings is taken. Each word's table is then every
allowed combination of its deps, read whole. That the item depends on nothing else is not derived but tested:
`prove` draws random many-key choices on 40+ pages per rāwī and compares with the engine.

Incremental: a page is built again when an edit since the last build reaches it (mushaf_core/reach.py: the engine lines its
build ran, the words it reads; kept in build/pack/state.json.gz), or the code of this file that makes a pack changed; a
rāwī's catalogue, vectors and validity vectors when his bundles or what else they are made from changed (made.json).
`build --force` builds every page. `prove` reads the pages built since they were last proved and a few others; `--all`, its
whole choice of pages.

Canonical JSON (vectors, proofs): the view without its `choice` key, `json.dumps(v, ensure_ascii=False,
sort_keys=True, separators=(",", ":"))`, encoded as UTF-8; sha256 of those bytes, hex. Numbers in a view are integers
or the line widths (floats < 1 written by Python's shortest repr, the same digits JavaScript's JSON.stringify writes).
"""
from __future__ import annotations

import argparse
import gc
import gzip
import hashlib
import inspect
import itertools
import json
import os
import random
import sys
import time
from functools import lru_cache
from pathlib import Path

PACK_SCHEMA = 5   # 5: the views inside are render.page's schema 5 (a farsh word's `farsh` only where its reading differs,
#                      its `diff` letters; both are word-item fields, carried as they are);
#                   4: the views inside are render.page's schema 4 (the `ruku` mark set, passed through as it is);
#                   3: the views inside are render.page's schema 3 (ḥizb items, the sajdah sign out of `text`);
#                   2: schema 2 (the pause sign out of `text`)
ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "build" / "pack"
LAYOUT = "madinah15"
BUNDLE = 8          # pages per bundle file
PRODUCT_CAP = 4096  # combinations enumerated for one word's table at most


class Disallowed(ValueError):
    """A choice a taḥrīr constraint rules out (`ids`: the constraints)."""

    def __init__(self, ids: list[str]):
        super().__init__(f"taḥrīr: not allowed by {', '.join(ids)}")
        self.ids = ids


# --- the client (pure: no engine) ----------------------------------------------------------------

def canonical(v: dict) -> bytes:
    return json.dumps({k: x for k, x in v.items() if k != "choice"}, ensure_ascii=False, sort_keys=True,
                      separators=(",", ":")).encode("utf-8")


def digest(v: dict) -> str:
    return hashlib.sha256(canonical(v)).hexdigest()


def wajh_index(wujuh: list, kind: str, wajh: str) -> int:
    """The index of `wajh` among a key's wujūh, -1 if none. A farsh key's bare text (a choice saved before two groups
    of the same letters were told apart by a feature, "text +taqlil@3") names the first with that text, as
    mushaf_model.span `pick` and web/src/pack.ts `wajhIndex` read it."""
    if wajh in wujuh:
        return wujuh.index(wajh)
    if kind == "f":
        return next((i for i, w in enumerate(wujuh) if w.split(" +")[0] == wajh), -1)
    return -1


def indices(pack: dict, choice: dict) -> list[int]:
    """The wajh index of every key of the page under `choice` (ValueError for a wajh the page's key doesn't have). The
    stop's form, where the choice names none the page has, is the first the page's constraints allow with the other
    keys, else the first (as Mushaf.read)."""
    out = []
    free = None   # the waqf key's index when the choice leaves the stop form to the page
    for name, wujuh, kind in pack["keys"]:
        if kind == "w":
            v = choice.get("waqf")
            if v not in wujuh:
                free = len(out)
            out.append(wujuh.index(v) if v in wujuh else 0)
        elif name in choice:
            i = wajh_index(wujuh, kind, choice[name])
            if i < 0:
                raise ValueError(f"{pack['rawi']} has no {name}={choice[name]} on page {pack['page']}; has {wujuh}")
            out.append(i)
        else:
            out.append(0)
    pos = {k[0]: i for i, k in enumerate(pack["keys"])}
    for k, p in pack["tied"].items():
        out[pos[k]] = out[pos[p]]
    if free is not None and violated(pack, out):
        for j in range(1, len(pack["keys"][free][1])):
            if not violated(pack, out[:free] + [j] + out[free + 1:]):
                out[free] = j
                break
    return out


def violated(pack: dict, ix: list[int]) -> list[str]:
    """The constraints the resolved wujūh break."""
    ch = {name: wujuh[i] for (name, wujuh, kind), i in zip(pack["keys"], ix) if kind in ("u", "w")}
    for k, v in list(ch.items()):
        to = pack["as_base"].get(k)
        if to and to not in ch:
            ch[to] = v
    return [c["id"] for c in pack["constraints"]
            if all(k in ch for k in c["cats"]) and [ch[k] for k in c["cats"]] not in c["allowed"]]


def resolve(pack: dict, choice: dict | None = None) -> dict:
    """The page view (schema 5) of `choice` on the pack's page: equal to render.page.page_view's."""
    choice = dict(choice or {})
    ix = indices(pack, choice)
    bad = violated(pack, ix)
    if bad:
        raise Disallowed(bad)
    v = pack["view"]
    out_lines, words = [], []
    for ln in v["lines"]:
        if "items" not in ln:
            out_lines.append(ln)
            continue
        items = []
        for it in ln["items"]:
            if it["t"] == "word" and it["slot"] in pack["var"]:
                deps, table = pack["var"][it["slot"]]
                it = table.get(".".join(str(ix[d]) for d in deps), it)
            items.append(it)
            if it["t"] == "word":
                words.append(it)
        out_lines.append({**ln, "items": items})
    ids, rules, notes = {}, [], []
    for w in words:
        for k, r in enumerate(w.get("rules", [])):
            ids[f"{w['slot']}#{k}"] = len(rules) + 1
            rules.append({"id": len(rules) + 1, "slot": w["slot"], **r})   # an off-page rule keeps its own slot
    for w in words:
        notes += [{**n, "rule": ids[n["rule"]]} for n in w.get("notes", [])]
    for ln in out_lines:
        if "items" in ln:
            ln["items"] = [_numbered(it, ids) for it in ln["items"]]
    view = {k: x for k, x in v.items() if k != "lines"}
    return {**view, "choice": {k: choice[k] for k in sorted(choice)}, "lines": out_lines, "rules": rules,
            "notes": notes}


def _numbered(it: dict, ids: dict) -> dict:
    if it["t"] != "word":
        return it
    it = {k: x for k, x in it.items() if k not in ("rules", "notes")}
    if "marks" in it:
        it["marks"] = [{**m, "rule": ids[m["rule"]]} for m in it["marks"]]
    if "bars" in it:
        it["bars"] = [ids[b] for b in it["bars"]]
    return it


# --- views to pack form --------------------------------------------------------------------------

def pack_form(v: dict) -> dict:
    """A schema-1 view in pack form (the module's docstring)."""
    ref, own = {}, {}
    first = next((it["slot"] for ln in v["lines"] for it in ln.get("items", []) if it["t"] == "word"), None)
    on_page = False
    for r in v["rules"]:
        if r.get("off_page"):
            # owned by a word read before the page (render.page.page_span: a verse run over from the page before),
            # its letters on this page: carried by the page's first word, ahead of its own rules, its owner kept as
            # `slot`. The engine numbers it before every rule of the page, and so does `resolve`.
            if on_page:
                raise ValueError(f"page {v['page']}: off-page rule {r['id']} of {r['slot']} after a rule of the page")
            lst = own.setdefault(first, [])
            ref[r["id"]] = f"{first}#{len(lst)}"
            lst.append({k: x for k, x in r.items() if k != "id"})
            continue
        on_page = True
        lst = own.setdefault(r["slot"], [])
        ref[r["id"]] = f"{r['slot']}#{len(lst)}"
        lst.append({k: x for k, x in r.items() if k not in ("id", "slot")})
    notes: dict[str, list] = {}
    for n in v["notes"]:
        rid = ref[n["rule"]]
        notes.setdefault(rid.rsplit("#", 1)[0], []).append({**n, "rule": rid})
    seen, lines = set(), []
    for ln in v["lines"]:
        if "items" not in ln:
            lines.append(ln)
            continue
        items = []
        for it in ln["items"]:
            if it["t"] == "word":
                it = dict(it)
                seen.add(it["slot"])
                if "marks" in it:
                    it["marks"] = [{**m, "rule": ref[m["rule"]]} for m in it["marks"]]
                if "bars" in it:
                    it["bars"] = [ref[b] for b in it["bars"]]
                if it["slot"] in own:
                    it["rules"] = own[it["slot"]]
                if it["slot"] in notes:
                    it["notes"] = notes[it["slot"]]
            items.append(it)
        lines.append({**ln, "items": items})
    lost = set(own) - seen
    if lost:
        raise ValueError(f"page {v['page']}: rules owned by words not on the page: {sorted(lost)[:5]}")
    return {k: x for k, x in v.items() if k not in ("choice", "rules", "notes", "lines")} | {"lines": lines}


def word_items(pv: dict) -> dict[str, dict]:
    return {it["slot"]: it for ln in pv["lines"] for it in ln.get("items", []) if it["t"] == "word"}


def _skeleton(pv: dict) -> str:
    """The pack-form view with every word item blanked to its slot: what no choice may change."""
    return json.dumps({**pv, "lines": [{**ln, "items": [{"t": "word", "slot": it["slot"]} if it["t"] == "word" else it
                                                        for it in ln["items"]]} if "items" in ln else ln
                                       for ln in pv["lines"]]}, ensure_ascii=False, sort_keys=True)


def _cj(x) -> str:
    return json.dumps(x, ensure_ascii=False, sort_keys=True, separators=(",", ":"))


# --- building (the engine) -----------------------------------------------------------------------

def _page_keys(rawi: str, avail: dict, own: set) -> set:
    """The keys of a page: `own`, those with a site on a page word or beside one, and the keys of the context a row of the
    relation couples to them. The engine judges a read in span scope (a row binds where the span holds every key it
    names, a finer case counting as its parent), and the span runs into the āyah before the page and the word after it;
    a row over a page key and a key that only the context has binds there, so the pack must hold that key for its rows
    to bind as the engine's do (Warsh p62: 3:91's imala_ya and the page's badal, `warsh_badal_dhawat_ya`)."""
    from . import validity
    R = validity._R()
    ab = R.as_base(rawi)
    rows = [[p["key"] for p in r["over"] if "key" in p] for r in R.rows(rawi)[0]]
    cat = lambda k: {k, ab.get(k, k)}
    keep = set(own)
    grew = True
    while grew:
        grew = False
        for names in rows:
            if not names or not all(any(n in cat(k) for k in avail) for n in names):
                continue   # the span lacks a key of the row: it does not bind
            if not any(n in cat(k) for n in names for k in keep):
                continue   # no key of the page in it
            for k in avail:
                if k not in keep and any(n in cat(k) for n in names):
                    keep.add(k)
                    grew = True
    return keep


class PageReader:
    """One rāwī's page read by the engine, any choice; reads cached."""

    def __init__(self, m, rawi: str, page: int):
        from mushaf_model.api import tied
        from . import page as P, validity

        self.m, self.rawi, self.page, self.P = m, rawi, page, P
        self.lines = P.page_lines(page)
        self.ref, stop = P.page_span(rawi, self.lines)   # as render.page.view reads the page
        self.hafs = P.hafs_read(m, rawi, self.lines)
        sl, ws, st, sub, farsh, occs, avail = m.prepare(rawi, self.ref, stop)
        # the span runs one āyah before the page and reads the word after it as context (render.page.page_span): a key
        # whose every site is on those words, and none beside a word of the page, is not the page's
        on_page = {b for ln in P.text_words(self.lines) for b in ln}
        seen: dict[str, bool] = {}
        for o in occs:
            seen[o.key or o.cat] = seen.get(o.key or o.cat, False) or P.base(o.word) in on_page \
                or (o.nxt is not None and P.base(o.nxt) in on_page)
        avail = {k: v for k, v in avail.items() if k in _page_keys(rawi, avail, {k for k in avail if seen.get(k, True)})}
        sl = [x for x in sl if P.base(x) in on_page]
        self.avail = avail
        keys = [[k, list(v), "u"] for k, v in avail.items()]
        self.cites = {k: {w: list(c or []) for w, c in v.items()} for k, v in avail.items()}
        for s in sl:
            ts = m.farsh_texts(rawi, s)
            if len(ts) > 1:
                keys.append([f"farsh:{s}", list(ts), "f"])
                self.cites[f"farsh:{s}"] = {t: list(o) for t, o in ts.items()}
        self.stop = st
        self.default_words = m.read(rawi, self.ref, stop=stop, marks=True)
        waqf = m.choices(rawi, self.ref, stop=stop).get("waqf")  # the default reading's forms at the stop word, where >1
        if waqf:
            keys.append(["waqf", list(waqf), "w"])
        self.keys = keys
        self.tied = tied(occs, avail)
        # the relation's rows (render/validity.py; docs/history-usul-model.md, "Stage 3")
        self.as_base, self.constraints = validity.page_rows(m, rawi, keys, self.ref, stop)
        self.default = self.view({})
        self._cache: dict[str, dict | None] = {}

    @property
    def meta(self) -> dict:
        return {"page": self.page, "rawi": self.rawi, "keys": self.keys, "tied": self.tied, "as_base": self.as_base,
                "constraints": self.constraints}

    def view(self, choice: dict) -> dict:
        words = self.default_words if not choice else None
        return self.P.view(self.m, self.rawi, self.lines, page=self.page, choice=choice, hafs=self.hafs, words=words)

    def choice_of(self, assign: dict[int, int]) -> dict:
        """key index → wajh index, as an engine choice (default wujūh left out)."""
        out = {}
        for i, j in assign.items():
            name, wujuh, _ = self.keys[i]
            if j:
                out[name] = wujuh[j]
        return out

    def allowed(self, assign: dict[int, int]) -> bool:
        ix = [assign.get(i, 0) for i in range(len(self.keys))]
        pos = {k[0]: i for i, k in enumerate(self.keys)}
        for k, p in self.tied.items():
            ix[pos[k]] = ix[pos[p]]
        return not violated(self.meta, ix)

    def items(self, assign: dict[int, int]) -> dict[str, dict] | None:
        """Pack-form word items of the reading (None: the engine refuses it)."""
        ch = self.choice_of(assign)
        key = _cj(ch)
        if key not in self._cache:
            try:
                pv = pack_form(self.view(ch))
            except ValueError as e:
                if "taḥrīr" not in str(e):
                    raise
                self._cache[key] = None
            else:
                if _skeleton(pv) != _skeleton(self.default_pf):
                    raise ValueError(f"{self.rawi} p{self.page} {ch}: a choice changed more than word items")
                self._cache[key] = word_items(pv)
        return self._cache[key]

    @property
    def default_pf(self) -> dict:
        if not hasattr(self, "_dpf"):
            self._dpf = pack_form(self.default)
        return self._dpf


def _partners(r: PageReader) -> list[int]:
    """Switchable uṣūl keys a constraint on the page names (itself or as its category)."""
    named = {k for c in r.constraints for k in c["cats"]}
    return [i for i, (k, w, kind) in enumerate(r.keys)
            if kind in ("u", "w") and len(w) > 1 and k not in r.tied and (k in named or r.as_base.get(k) in named)]


def _bases(r: PageReader, fixed: dict[int, int], cap: int = 256):
    """Assignments of the constraint partners outside `fixed`, default first (the empty one first of all)."""
    free = [i for i in _partners(r) if i not in fixed]
    for n, combo in enumerate(itertools.product(*[range(len(r.keys[i][1])) for i in free])):
        if n >= cap:
            return
        yield {i: j for i, j in zip(free, combo) if j}


def switchable(r: PageReader) -> list[int]:
    return [i for i, (k, w, kind) in enumerate(r.keys) if len(w) > 1 and k not in r.tied]


def find_deps(r: PageReader, widen: int = 0, pairs: bool = True) -> tuple[dict[str, set[int]], list[dict]]:
    """slot → the keys whose switch changes its item. A key's wujūh are compared two at a time (a wajh against the
    default, else against another wajh, until every wajh is joined to the default), from the default reading and, with
    `pairs`, from every single switch of another key too (an item a key changes only when another is switched: Qālūn's
    munfaṣil on a ṣilah before a hamzah). Each comparison takes the first assignment of the constraint partners under
    which both readings are allowed. `widen` > 0 adds each key to the words within that many items of a word it
    changes. Also the wujūh no comparison reached."""
    deps: dict[str, set[int]] = {}
    unread = []
    order = list(word_items(r.default_pf))
    pos = {s: n for n, s in enumerate(order)}
    sw = switchable(r)
    starts = [{}] + ([{k: j} for k in sw for j in range(1, len(r.keys[k][1]))] if pairs else [])
    for start in starts:
        for i in sw:
            if i in start:
                continue
            comp = list(range(len(r.keys[i][1])))   # the wujūh joined so far (union-find)

            def root(x):
                while comp[x] != x:
                    x = comp[x]
                return x
            for j0, j in itertools.combinations(range(len(r.keys[i][1])), 2):
                if root(j0) == root(j):
                    continue
                for b in _bases(r, {**start, i: j}):
                    x, y = {**b, **start, i: j0}, {**b, **start, i: j}
                    if r.allowed(x) and r.allowed(y):
                        a, c = r.items(x), r.items(y)
                        if a is not None and c is not None:
                            break
                else:
                    continue
                comp[root(j)] = root(j0)
                changed = [s for s in order if _cj(a[s]) != _cj(c[s])]
                for s in changed:
                    deps.setdefault(s, set()).add(i)
                    for t in order[max(0, pos[s] - widen): pos[s] + widen + 1] if widen else ():
                        deps.setdefault(t, set()).add(i)
            if not start:
                unread += [{"key": r.keys[i][0], "wajh": r.keys[i][1][j]} for j in range(1, len(r.keys[i][1]))
                           if root(j) != root(0)]
    return deps, unread


def fill(r: PageReader, deps: dict[str, set[int]]) -> tuple[dict, list[dict]]:
    """slot → [deps, table]: every allowed combination of the word's deps whose item differs from the default."""
    var, over = {}, []
    base = word_items(r.default_pf)
    for s, ds in deps.items():
        ds = sorted(ds)
        sizes = [len(r.keys[i][1]) for i in ds]
        n = 1
        for x in sizes:
            n *= x
        if n > PRODUCT_CAP:
            over.append({"slot": s, "keys": [r.keys[i][0] for i in ds], "product": n})
            raise ValueError(f"{r.rawi} p{r.page} {s}: {n} combinations over {[r.keys[i][0] for i in ds]}")
        table = {}
        for combo in itertools.product(*[range(x) for x in sizes]):
            if not any(combo):
                continue
            want = dict(zip(ds, combo))
            items = None
            for b in _bases(r, want):
                full = {**b, **want}
                if r.allowed(full):
                    items = r.items(full)
                    if items is not None:
                        break
            if items is None:
                continue   # no allowed reading has this combination
            if _cj(items[s]) != _cj(base[s]):
                table[".".join(map(str, combo))] = items[s]
        if table:
            var[s] = [ds, table]
    return var, over


def build_page(m, rawi: str, page: int, widen: int = 0) -> tuple[dict, dict]:
    """(the page pack, facts for the catalogue)."""
    r = PageReader(m, rawi, page)
    deps, unread = find_deps(r, widen)
    var, over = fill(r, deps)
    pack = {**r.meta, "view": r.default_pf, "var": var}
    return pack, facts(r, deps, unread)


def facts(r: PageReader, deps: dict, unread: list) -> dict:
    """What the catalogue needs from the page: each key's category table and case, its cites, the place word's
    text; which keys changed something; the reads done."""
    rules = {}
    for w in r.default_words:
        for ru in w.rules:
            if ru.cat == "farsh_feature":
                continue
            k = f"{ru.cat}@{w.slot}" if f"{ru.cat}@{w.slot}" in r.avail else ru.cat
            rules.setdefault(k, {"cat": ru.cat, "table": ru.table, "case": ru.case, "slots": []})["slots"].append(w.slot)
    texts = {w.slot: w.text for w in r.default_words}
    used = sorted({r.keys[i][0] for ds in deps.values() for i in ds})
    largest = max((len(ds) for ds in deps.values()), default=0)
    return {"rules": rules, "cites": r.cites, "texts": {s: texts.get(s) for k in r.keys for s in [_place(k[0])] if s},
            "stop": r.stop, "stop_text": texts.get(r.stop), "visible": used, "unread": unread, "reads": len(r._cache),
            "largest": largest}


def _place(key: str) -> str | None:
    if key.startswith("farsh:"):
        return key[6:]
    return key.split("@", 1)[1] if "@" in key else None


# --- the catalogue -------------------------------------------------------------------------------

# The pages the stop forms rest on, per form label (a label "a+b" is a word with two hamzahs: both forms' pages): the
# pages of mushaf_model/waqf.py's rules (ibdal_* / tashil_rawm_* "wafi 114-115", the mid and prefixed cases "wafi 116, 118",
# "wafi 123"). A label not here is published without a cite.
WAQF_CITES = {
    "tahqiq": ["wafi 122-123"],                         # made mid by a prefix: taḥqīq or takhfīf (forms, pp. 122-123)
    "ibdal_madd": ["wafi 114-115"], "ibdal_qasr": ["wafi 114-115"],     # after an alif at the end (_options_)
    "tashil_rawm_madd": ["wafi 125-127"], "tashil_rawm_qasr": ["wafi 125-127"],
    "rasm_madd": ["budur 91-92", "budur 209", "wafi 119-120"], "rasm_qasr": ["budur 91-92", "budur 209", "wafi 119-120"],
    "rasm_rawm_qasr": ["budur 91-92", "budur 209", "wafi 119-120"],
    "rasm_ishmam_madd": ["budur 91-92", "wafi 119-120"], "rasm_ishmam_qasr": ["budur 91-92", "wafi 119-120"],
    "ibdal": ["wafi 110-112"], "tashil_rawm": ["wafi 126"],             # after a ḥarakah
    "rasm": ["budur 142, 171, 218"], "rasm_rawm": ["budur 142, 171, 218"],
    "tashil_madd": ["wafi 114"], "tashil_qasr": ["wafi 114"],           # mid, after an alif
    "naql": ["wafi 112-113"], "naql_rawm": ["wafi 112-113", "wafi 126"],  # after a sākin letter
    "idgham": ["wafi 115", "wafi 125"], "idgham_rawm": ["wafi 115", "wafi 125", "wafi 126"],
    "ibdal_ya": ["wafi 116", "wafi 120"], "ibdal_waw": ["wafi 116", "wafi 120"],   # mutaḥarrik after mutaḥarrik
    "tashil": ["wafi 116"], "hadhf": ["wafi 121", "budur 34"],
}
# The table the waqf forms are the wujūh of (its `what` and labels), for every waqf rāwī.
WAQF_TABLE = "hamz_waqf"
# The categories read from a table's listed entries only (a rule of them names no table), with that table.
LISTED_ONLY = {"ya_zaida_listed": "ya_zaida", "imala_listed": "imala", "naql_listed": "naql"}
# Labels for wujūh no table of data/labels.yaml labels under the same id. Empty while every wajh in scope has one; an entry
# needs its term's source beside it (render.pack labels lists what is missing).
LABELS: dict[str, dict[str, str]] = {}


def label_of(wajh: str, table: str | None, tables: dict) -> tuple[dict | None, str | None]:
    """(the labels of a wajh id, the table they come from): its own table's; else the first other table of
    data/labels.yaml (in name order) that labels the same id; else this module's LABELS; a label "a+b" (a waqf form with
    two hamzahs) joins its parts'. (None, None) when nothing labels it."""
    def one(w):
        for t in [table] + sorted(x for x in tables if x != table):
            for x in (tables.get(t) or {}).get("wujuh") or []:
                if x.get("id") == w and (x.get("ar") or x.get("en")):
                    return {k: x[k] for k in ("ar", "en") if k in x}, t
        if w in LABELS:
            return dict(LABELS[w]), "render.pack.LABELS"
        return None, None
    if "+" in wajh:
        parts = [one(w) for w in wajh.split("+")]
        if any(lb is None for lb, _ in parts):
            return None, None
        return ({k: " + ".join(lb.get(k, "") for lb, _ in parts) for k in ("ar", "en")},
                ", ".join(dict.fromkeys(t for _, t in parts)))
    return one(wajh)

def catalogue(rawi: str, packs: dict[int, dict], fx: dict[int, dict]) -> dict:
    """The options catalogue of one rāwī over the built pages (see `options` in the report)."""
    from . import numbering, validity
    from mushaf_core import yamlio
    from mushaf_model.api import Mushaf
    from mushaf_model.relations import load as relations
    from mushaf_core.paths import DATA

    as_base = relations().as_base()   # the relation's (render/validity.py; docs/history-usul-model.md, "Stage 3")
    tables = yamlio.safe_load((DATA / "labels.yaml").read_text(encoding="utf-8"))   # per table: what, wujuh
    places = [p for p in (Mushaf().places or []) if p["rawi"] == rawi]
    keys: dict[str, dict] = {}
    tied: dict[str, set] = {}
    for p in sorted(packs):
        pk, f = packs[p], fx[p]
        for name, wujuh, kind in pk["keys"]:
            e = keys.setdefault(name, {"key": name, "kind": {"u": "usul", "f": "farsh", "w": "waqf"}[kind],
                                       "wujuh_seen": {}, "pages": [], "visible_on": [], "tied_to": None})
            e["pages"].append(p)
            e["wujuh_seen"].setdefault(_cj(wujuh), []).append(p)
            if name in f["visible"]:
                e["visible_on"].append(p)
            if name in pk["tied"]:
                tied.setdefault(name, set()).add(pk["tied"][name])
            ru = f["rules"].get(name)
            if ru:
                e.setdefault("tables", {}).setdefault(_cj([ru["table"], ru["case"], ru["cat"]]), []).append(p)
            cites = f["cites"].get(name, {})
            for w in wujuh:
                e.setdefault("cites", {}).setdefault(w, [])
                for c in cites.get(w, []):
                    if c not in e["cites"][w]:
                        e["cites"][w].append(c)
            s = _place(name)
            if s and "word" not in e:
                e["slot"], e["word"] = s, f["texts"].get(s)
            if kind == "w":
                e.setdefault("stops", []).append({"page": p, "slot": f["stop"], "text": f["stop_text"],
                                                  "labels": wujuh})
    out = []
    for name, e in keys.items():
        seen = sorted(e.pop("wujuh_seen").items(), key=lambda kv: -len(kv[1]))
        wujuh = json.loads(seen[0][0])
        row = {"key": name, "kind": e["kind"]}
        if e["kind"] == "usul":
            tbls = sorted(e.pop("tables", {}).items(), key=lambda kv: -len(kv[1]))
            cat = name.split("@", 1)[0]
            row["category"] = cat
            if tbls:
                t, case, _c = json.loads(tbls[0][0])
                # "": the Rule names no table; a category read from a table's listed entries only names it in LISTED_ONLY
                t = t or LISTED_ONLY.get(cat) or ""
                row["table"], row["case"] = t or None, case or None
                row["what"] = (tables.get(t) or {}).get("what")
                if len(tbls) > 1:
                    row["tables_seen"] = [{"table": json.loads(k)[0], "case": json.loads(k)[1], "pages": v[:5]}
                                          for k, v in tbls]
            else:
                row["table"] = None   # no rule of the key on the default reading of its pages
            to = as_base.get(name)
            if to:
                row["as_base"] = to
            fixed = [{"slot": pl["word"], "wujuh": pl["wujuh"], "cite": pl.get("cite")} for pl in places
                     if pl["category"] == cat]
            if fixed:
                row["place_fixed"] = fixed
        if e["kind"] == "waqf":
            row["table"], row["what"] = WAQF_TABLE, (tables.get(WAQF_TABLE) or {}).get("what")
            for w in {w for k in seen for w in json.loads(k[0])}:
                e["cites"][w] = list(dict.fromkeys(c for part in w.split("+") for c in WAQF_CITES.get(part, [])))
        if e["kind"] in ("usul", "waqf"):
            every = list(dict.fromkeys(w for k in seen for w in json.loads(k[0])))
            labels, came = {}, {}
            for w in every:
                lb, t = label_of(w, row.get("table"), tables)
                if lb:
                    labels[w] = lb
                    if t != row.get("table"):
                        came[w] = t
            row["labels"] = labels
            if came:
                row["labels_from"] = came   # the table (or render.pack.LABELS) a label was taken from, where not the key's
        row["scope"] = ("stop" if e["kind"] == "waqf" else "place" if _place(name) else "rawi")
        if "slot" in e:
            row["slot"], row["word"] = e["slot"], e["word"]
            # the place's verse in the rāwī's own numbering (render.numbering; the slot's own is Ḥafṣ's)
            row["verse"] = numbering.verses(rawi)[e["slot"].rstrip("abcdefgh")]
        row["wujuh"] = [{"wajh": w, "cites": e["cites"].get(w, [])} for w in wujuh]
        if len(seen) > 1:
            row["wujuh_vary"] = [{"wujuh": json.loads(k), "pages": v} for k, v in seen]
        row["switchable"] = len(wujuh) > 1 and name not in tied
        if name in tied:
            row["tied_to"] = sorted(tied[name])
        row["pages"] = e["pages"]
        row["visible_on"] = e["visible_on"]
        if "stops" in e:
            row["stops"] = e["stops"]
        out.append(row)
    out.sort(key=lambda x: ({"usul": 0, "farsh": 1, "waqf": 2}[x["kind"]], x["key"]))
    binds = bindings(packs)
    cons_part = validity.catalogue_constraints(rawi, binds, CONS_RULE, CONS_WHOLE)
    return {"schema": PACK_SCHEMA, "rawi": rawi, "layout": LAYOUT, "pages": [min(packs), max(packs)],
            "keys": out, "tied": {k: sorted(v) for k, v in sorted(tied.items())},
            "constraints": cons_part,
            "relations": validity.reading(rawi, out),
            "sources": {"what": "data/labels.yaml `what` of the key's table",
                        "labels": "data/labels.yaml {table}.wujuh (ar, en); else the same wajh id in another table of "
                                  "data/labels.yaml (`labels_from`), else render.pack.LABELS",
                        "waqf": "table hamz_waqf of data/labels.yaml; cites per form: render.pack.WAQF_CITES",
                        "cites": "Mushaf.prepare avail (uṣūl), data/farsh_text `from` (farsh)",
                        "place_fixed": "data/statements/place_wujuh.yaml (Mushaf.places)"}}


CONS_RULE = ("a constraint binds on a page when every key or category in `cats` is present there (a key also counts as "
             "its `as_base` category where the page lacks that category; the first such key in the page's key order "
             "wins); the reading's wujūh for `cats`, in order, must be one of `allowed`")
CONS_WHOLE = ("a choice for the whole muṣḥaf (one choice per rāwī, as the site keeps it) is refused when a constraint is "
              "broken on some page: `binds` lists, per constraint, every distinct way it binds on a built page (the "
              "page's keys that supply its `cats`, with their wujūh there, default first, and their `tied` and "
              "`as_base`), with the pages; a client resolves each as a page (pack.py `indices` and `violated`, a wajh "
              "the page's key lacks read at its default), after the choice is made whole: every key of `tied` not set "
              "by the user takes its parent's wajh")


def bindings(packs: dict[int, dict]) -> dict[str, list[dict]]:
    """Per constraint id: every distinct way it binds on the built pages, as a small pack the client's `indices` and
    `violated` read like a page: {"keys": [[name, wujuh], …] (the uṣūl keys that supply the constraint's categories on
    the page, the first `as_base` key where the page lacks the category itself, as `violated` takes them, and those
    keys' tied parents, in name order), "tied", "as_base" (restricted to them), "pages"}."""
    out: dict[str, dict[str, dict]] = {}
    for p in sorted(packs):
        pk = packs[p]
        u = [(k, w) for k, w, kind in pk["keys"] if kind in ("u", "w")]
        names = [k for k, _ in u]
        for c in pk["constraints"]:
            sup = []
            for cat in c["cats"]:
                if cat in names:
                    sup.append(cat)
                    continue
                by = next((k for k in names if pk["as_base"].get(k) == cat), None)
                if by is None:
                    raise ValueError(f"{pk['rawi']} p{p}: {c['id']} binds but no key supplies {cat}")
                sup.append(by)
            need = set(sup) | {pk["tied"][k] for k in sup if k in pk["tied"]}
            ctx = {"keys": sorted([k, w] for k, w in u if k in need),
                   "tied": {k: v for k, v in sorted(pk["tied"].items()) if k in need},
                   "as_base": {k: pk["as_base"][k] for k in sorted(need) if k in pk["as_base"]}}
            if "waqf" in c["cats"]:  # written on the page's keys (render/validity.py `page_rows`): the binding carries its rows
                ctx["at_stop"] = {"cats": c["cats"], "allowed": c["allowed"]}
            out.setdefault(c["id"], {}).setdefault(_cj(ctx), {**ctx, "pages": []})["pages"].append(p)
    return {cid: list(v.values()) for cid, v in out.items()}


def label_report() -> dict:
    """From the catalogues on disk: per rāwī, the uṣūl and waqf keys with no `what`, the wujūh with no label, and the
    labels taken from another table than the key's (`labels_from`)."""
    out = {"missing": {}, "from_other_table": {}}
    for f in sorted((OUT / "options").glob("*.json")):
        c = json.loads(f.read_text())
        for k in c["keys"]:
            if k["kind"] == "farsh":
                continue   # a farsh wajh is its word's text
            every = [w["wajh"] for w in k["wujuh"]] + [w for v in k.get("wujuh_vary", []) for w in v["wujuh"]]
            gone = [w for w in dict.fromkeys(every) if w not in (k.get("labels") or {})]
            if gone or not k.get("what"):
                out["missing"].setdefault(f.stem, []).append({"key": k["key"], "table": k.get("table"),
                                                              **({"no_what": True} if not k.get("what") else {}),
                                                              "wujuh": gone})
            for w, t in (k.get("labels_from") or {}).items():
                out["from_other_table"].setdefault(f"{k.get('table')} {w}", {"from": t, "ruwat": []})["ruwat"].append(f.stem)
    return out


# --- the build -----------------------------------------------------------------------------------

def last_surah() -> int:
    """The last sūrah of the run 1..n whose farsh is built (data/farsh_books/NNN.yaml, the engine's farsh)."""
    n = 0
    while (ROOT / "data" / "farsh_books" / f"{n + 1:03}.yaml").exists():
        n += 1
    return n


def pages_in_scope(last: int | None = None) -> list[int]:
    """Every page that holds a word of sūrahs 1..last (data/layout/madinah15.json; default `last_surah()`).

    A page shared with the next sūrah is packed whole, its words of that sūrah read with no farsh built (page 267
    held 16:1-6 while 1-15 were packed; page 293 holds 18:1-4)."""
    from . import lines as L
    last = last_surah() if last is None else last
    out = []
    for p in range(1, 605):
        rows = [r for r in L.page_rows(p) if r["type"] == "text"]
        if rows and int(rows[0]["first"].split(":")[0]) <= last:
            out.append(p)
        elif out:
            break
    return out


def _own_code() -> str:
    """This file's code that makes or reads a page pack, and the files no tracer sees opened: a change to any makes every
    kept page stale (the catalogue, vectors and proof have their own, `_made`)."""
    from mushaf_core import reach
    from mushaf_core.paths import SPINE
    from . import page as P
    h = [hashlib.sha256(f.read_bytes()).hexdigest() for f in (SPINE, P.FONT) if f.exists()]
    return reach.source_of(h, PACK_SCHEMA, PRODUCT_CAP, canonical, indices, violated, _numbered, pack_form, word_items,
                           _skeleton, _cj, PageReader, _page_keys, _partners, _bases, switchable, find_deps, fill,
                           build_page, facts, _place)


def _holds():
    """Whether a page's unit reads any of some slots: the words of its span (render.page.page_span) and the word after it."""
    from mushaf_model import span as SP
    from . import page as P
    order, pos = P._order()

    @lru_cache(maxsize=None)
    def around(rawi: str, page: int) -> frozenset:
        ref, _ = P.page_span(rawi, P.page_lines(page))
        ws = SP.span(rawi, ref)
        i, j = pos[P.base(ws[0])], pos[P.base(ws[-1])]
        return frozenset(order[max(0, i - 1):j + 2])

    def holds(unit: str, slots, ruwat) -> bool:
        rawi, _, page = unit.partition(":")
        if ruwat is not None and rawi not in ruwat:
            return False
        return slots is None or not around(rawi, int(page)).isdisjoint({P.base(s) for s in slots})
    return holds


def _state_file() -> Path:
    return OUT / "state.json.gz"


def bundle_of(page: int) -> str:
    a = (page - 1) // BUNDLE * BUNDLE + 1
    return f"p{a:03}-{a + BUNDLE - 1:03}"


_M = None


_T = None


def _init_worker() -> None:
    """What a build process reads with, made before the processes are forked: every file the engine opens from here on is seen (mushaf_core/reach.py)."""
    global _M, _T
    from mushaf_core import reach
    _T = _T or reach.Tracer()
    _warm()


def _warm() -> None:
    """The engine and what every page reads loaded once, before the processes are forked."""
    global _M
    from mushaf_model import sources, statements
    from mushaf_model.api import Mushaf
    if _M is None:
        _M = Mushaf()
        sources.words(), sources.farsh_texts(), statements.load()
        build_page(_M, "hafs", 604)
        gc.collect()
        gc.freeze()


def _worker(job):
    """One page for some ruwāt: [(rāwī, pack, facts, error, the lines it ran)], the files used, seconds."""
    from mushaf_core import reach
    from mushaf_model import records
    page, ruwat, widen = job
    t0 = time.time()
    out = []
    gc.disable()
    for rawi in ruwat:
        reach.fresh_unit(_M)
        records._HAFS.clear()
        pack = fx = err = None
        with _T as ran:
            try:
                pack, fx = build_page(_M, rawi, page, widen)
            except Exception as e:   # noqa: BLE001 - reported
                err = {"rawi": rawi, "page": page, "error": f"{type(e).__name__}: {e}"}
        out.append((rawi, pack and _dump(pack), fx and _dump(fx), err, ran))
    gc.collect()
    return page, out, _T.opened | reach.loaded(), time.time() - t0


def _dump(x) -> str:
    return json.dumps(x, ensure_ascii=False, separators=(",", ":"))


def _sha(f: Path) -> str | None:
    return hashlib.sha256(f.read_bytes()).hexdigest()[:16] if f.exists() else None


def _bundle_files(rawi: str, b: str) -> tuple[Path, Path]:
    return OUT / LAYOUT / rawi / f"{b}.json", OUT / "facts" / rawi / f"{b}.json"


def build(ruwat: list[str], pages: list[int], jobs: int, widen: int = 0, force: bool = False) -> dict:
    """Builds the pages the edits since the last build reach (mushaf_core/reach.py: the lines each page ran, the slots it
    reads), and those never built; `force`: all. A bundle whose files are not as the build left them is built again."""
    from concurrent.futures import ProcessPoolExecutor
    from multiprocessing import get_context

    from mushaf_core import reach
    t0 = time.time()
    root = OUT / LAYOUT
    idx_f = root / "index.json"
    index = json.loads(idx_f.read_text()) if idx_f.exists() else {"schema": PACK_SCHEMA, "bundles": {}}
    extra = f"{_own_code()}:{widen}"
    st, why = None if force else reach.State.load(_state_file()), ["everything" if force else "nothing kept from an earlier build"]
    proved = set()   # the pages proved as they stood before this build
    if st is None:
        st = reach.State(extra=extra)
    else:
        proved = {k for k, u in st.units.items() if u["got"].get("proved") or u["got"].get("same")}
        _, why, st = st.reached(_holds(), extra=extra)
    wanted = [(r, p) for r in ruwat for p in pages]
    for k in {(r, bundle_of(p)) for r, p in wanted}:
        cur = index["bundles"].get("/".join(k))
        if not cur or cur.get("files") != [_sha(f) for f in _bundle_files(*k)]:
            a = int(k[1][1:4])
            for p in range(a, a + BUNDLE):
                st.units.pop(f"{k[0]}:{p}", None)
    by: dict[int, list[str]] = {}
    for r, p in wanted:
        if f"{r}:{p}" not in st.units:
            by.setdefault(p, []).append(r)
    todo = [(p, rs[i:i + 5], widen) for p, rs in sorted(by.items()) for i in range(0, len(rs), 5)]
    n = sum(len(rs) for rs in by.values())
    if n:
        print(f"building {n} of {len(wanted)} pages ({'; '.join(why)[:300]})", file=sys.stderr, flush=True)
    errors, secs, changed, used = [], 0.0, [], set()
    fresh: dict[tuple, dict[int, tuple]] = {}
    if todo:
        _init_worker()
        with ProcessPoolExecutor(min(jobs, len(todo)), mp_context=get_context("fork")) as ex:
            for i, (page, rows, files, dt) in enumerate(ex.map(_worker, todo), 1):
                secs += dt
                used |= files
                for rawi, pack, fx, err, ran in rows:
                    if err:
                        errors.append(err)
                        continue
                    fresh.setdefault((rawi, bundle_of(page)), {})[page] = (pack, fx)
                    st.add(f"{rawi}:{page}", ran, {"read": round(t0), "proved": False})
                print(f"\r{i}/{len(todo)} jobs", end="", file=sys.stderr, flush=True)
        print(file=sys.stderr)
        reach.add_inputs(st, used)
    for (rawi, b), got in sorted(fresh.items()):
        f, ff = _bundle_files(rawi, b)
        a = int(b[1:4])
        old = json.loads(f.read_text())["pages"] if f.exists() else {}
        oldf = json.loads(ff.read_text()) if ff.exists() else {}
        text = {int(p): _dump(v) for p, v in old.items() if int(p) in range(a, a + BUNDLE) and p in oldf}
        textf = {int(p): _dump(v) for p, v in oldf.items() if int(p) in text}
        changed += [[rawi, p] for p, (pack, _) in sorted(got.items()) if text.get(p) != pack]
        for p, (pack, _) in got.items():   # a proved page built again to the same bytes: `prove` gives it fewer draws
            st.units[f"{rawi}:{p}"]["got"]["same"] = text.get(p) == pack and f"{rawi}:{p}" in proved
        text.update({p: x for p, (x, _) in got.items()})
        textf.update({p: x for p, (_, x) in got.items()})
        body = ",".join(f'"{p}":{text[p]}' for p in sorted(text))
        head = _dump({"schema": PACK_SCHEMA, "rawi": rawi, "layout": LAYOUT, "bundle": b,
                      "hash": hashlib.sha256(body.encode()).hexdigest()})
        for x, t in ((f, f'{head[:-1]},"pages":{{{body}}}}}\n'),
                     (ff, "{" + ",".join(f'"{p}":{textf[p]}' for p in sorted(textf)) + "}\n")):
            x.parent.mkdir(parents=True, exist_ok=True)
            x.write_text(t, encoding="utf-8")
        index["bundles"][f"{rawi}/{b}"] = {"pages": sorted(text), "widen": widen, "bytes": f.stat().st_size,
                                           "files": [_sha(f), _sha(ff)]}
    if fresh or not idx_f.exists():
        root.mkdir(parents=True, exist_ok=True)
        index["bundles"] = dict(sorted(index["bundles"].items()))
        idx_f.write_text(json.dumps(index, indent=1) + "\n")
    st.save(_state_file())
    t1 = time.time()
    _each("options", ruwat, jobs, index)
    return {"pages_built": n, "why": why[:20], "changed": changed, "errors": errors, "worker_seconds": round(secs, 1),
            "catalogue_seconds": round(time.time() - t1, 1), "wall_seconds": round(time.time() - t0, 1)}


# --- one file per rāwī, made from his bundles --------------------------------------------------------------------------

def _sources(kind: str) -> str:
    """What else than his bundles a rāwī's file of this kind is made from: the code and data beside the engine's."""
    from mushaf_core import reach
    h = hashlib.sha256()
    rel = [ROOT / "render" / "validity.py", ROOT / "mushaf_model" / "relations.py", *sorted((ROOT / "data" / "relations").rglob("*.yaml"))]
    files = {"vectors": [], "validity": rel}.get(kind)   # (vectors: his packs alone, resolved)
    if kind == "options":   # (its place list, Mushaf.places, and the pages in scope: data/farsh_books' names)
        files = [*rel, ROOT / "mushaf_model" / "api.py", *(ROOT / "render" / f for f in ("numbering.py", "page.py", "lines.py")),
                 *(f for f in sorted((ROOT / "data").glob("*.yaml")) if f.name != "kfgqpc_explained.yaml"),
                 *sorted((ROOT / "data" / "statements").glob("*.yaml"))]
        h.update(str(last_surah()).encode())
    for f in files:
        h.update(f.name.encode() + hashlib.sha256(f.read_bytes()).digest())
    own = {"options": (catalogue, bindings, label_of, WAQF_CITES, WAQF_TABLE, LISTED_ONLY, CONS_RULE, CONS_WHOLE),
           "vectors": _called(vectors), "validity": ()}[kind]
    h.update(reach.source_of(*own).encode())
    return h.hexdigest()


def _make(job: tuple) -> str:
    """Makes one rāwī's catalogue, vectors or validity vectors."""
    kind, r = job
    if kind == "options":
        packs, fx = load_rawi(r)
        out = catalogue(r, packs, fx) if packs else None
    elif kind == "vectors":
        out = vectors(r)
    else:
        from mushaf_model.api import Mushaf
        from . import validity
        f = OUT / "options" / f"{r}.json"
        out = validity.vectors(Mushaf(), r, json.loads(f.read_text())) if f.exists() else None
    return _dump(out)


def _each(kind: str, ruwat: list[str], jobs: int, index: dict | None = None) -> dict[str, str]:
    """`_make` for every rāwī whose bundles, or the code and data the file is made from, changed since it was made
    (build/pack/made.json); returns the text of each remade."""
    from multiprocessing import get_context

    from mushaf_core import reach
    index = index or json.loads((OUT / LAYOUT / "index.json").read_text())
    made_f = OUT / "made.json"
    made = json.loads(made_f.read_text()) if made_f.exists() else {}
    src = _sources(kind)
    st = reach.State.load(_state_file()) if kind == "validity" else None
    key, out = {}, {}
    for r in ruwat:
        h = hashlib.sha256(src.encode())
        if kind != "validity":
            h.update(_dump({k: b.get("files", [])[:1 if kind == "vectors" else 2] for k, b in sorted(index["bundles"].items()) if k.startswith(r + "/")}).encode())
        else:   # (his catalogue, and the stop forms the engine gives on the pages it names: remade when one was read again)
            f = OUT / "options" / f"{r}.json"
            cat = json.loads(f.read_text()) if f.exists() else {"keys": []}
            stops = [x["page"] for k in cat["keys"] if k["kind"] == "waqf" for x in k.get("stops") or []]
            h.update(_dump([_sha(f), [st.units.get(f"{r}:{p}", {}).get("got", {}).get("read") if st else None for p in stops]]).encode())
        key[r] = h.hexdigest()
    d = OUT / ("parts" if kind == "validity" else kind)
    d.mkdir(parents=True, exist_ok=True)
    todo = [r for r in ruwat if made.get(f"{kind}/{r}") != [key[r], _sha(d / f"{r}.json")]]
    if todo:
        if kind != "options":
            _warm()
        with get_context("fork").Pool(min(jobs, len(todo))) as pool:
            for r, t in zip(todo, pool.imap(_make, [(kind, r) for r in todo])):
                out[r] = t
                (d / f"{r}.json").write_text(t + "\n", encoding="utf-8")
                made[f"{kind}/{r}"] = [key[r], _sha(d / f"{r}.json")]
        made_f.write_text(json.dumps(made, indent=1, sort_keys=True) + "\n")
    return out


def load_rawi(rawi: str) -> tuple[dict[int, dict], dict[int, dict]]:
    packs, fx = {}, {}
    for f in sorted((OUT / LAYOUT / rawi).glob("*.json")):
        packs.update({int(p): v for p, v in json.loads(f.read_text())["pages"].items()})
    for f in sorted((OUT / "facts" / rawi).glob("*.json")):
        fx.update({int(p): v for p, v in json.loads(f.read_text()).items()})
    return packs, fx


def load_pack(rawi: str, page: int) -> dict:
    f = OUT / LAYOUT / rawi / f"{bundle_of(page)}.json"
    return json.loads(f.read_text())["pages"][str(page)]


def sizes() -> dict:
    out = {}
    for name, d in (("packs", OUT / LAYOUT), ("options", OUT / "options"), ("vectors", OUT / "vectors")):
        fs = [f for f in d.rglob("*.json")] if d.exists() else []
        raw = [f.stat().st_size for f in fs]
        gz = [len(gzip.compress(f.read_bytes(), 9)) for f in fs]
        out[name] = {"files": len(fs), "raw": sum(raw), "gzip": sum(gz), "max_raw": max(raw, default=0)}
    return out


# --- the proof -----------------------------------------------------------------------------------

def random_choice(pack: dict, rng: random.Random, p_switch: float = 0.6) -> dict:
    """A choice over the page's switchable keys, each switched with probability `p_switch` to a random other wajh."""
    out = {}
    for name, wujuh, kind in pack["keys"]:
        if len(wujuh) > 1 and name not in pack["tied"] and rng.random() < p_switch:
            out[name] = rng.choice(wujuh[1:])
    return out


def _engine(m, rawi, page, choice):
    from . import page as P
    try:
        return P.page_view(m, rawi, page, choice=choice), None
    except ValueError as e:
        return None, str(e)


def check(m, pack: dict, choice: dict) -> dict:
    """One comparison: the resolver against the engine (both refusing counts as equal when the engine's reason is
    taḥrīr)."""
    v, err = _engine(m, pack["rawi"], pack["page"], choice)
    try:
        got, gerr = resolve(pack, choice), None
    except ValueError as e:
        got, gerr = None, str(e)
    if v is None or got is None:
        ok = v is None and got is None and ("taḥrīr" in err) == isinstance_dis(gerr)
        return {"ok": ok, "engine": err, "resolver": gerr}
    return {"ok": canonical(v) == canonical(got) and v["choice"] == got["choice"]}


def isinstance_dis(msg: str | None) -> bool:
    return bool(msg) and msg.startswith("taḥrīr")


def _prove_job(job):
    global _M
    rawi, pages, draws, seed = job
    from mushaf_model.api import Mushaf
    if _M is None:
        _M = Mushaf()
    rng = random.Random(f"{seed}:{rawi}:{pages[0]}")
    res = {"cases": 0, "refused": 0, "failures": []}
    for p in pages:
        pack = load_pack(rawi, p)
        tries = 0
        n = 0
        while n < draws and tries < draws * 5:
            tries += 1
            ch = random_choice(pack, rng)
            c = check(_M, pack, ch)
            if c.get("engine"):
                res["refused"] += 1
                if not c["ok"]:
                    res["failures"].append({"page": p, "choice": ch, **c})
                continue
            n += 1
            res["cases"] += 1
            if not c["ok"]:
                res["failures"].append({"page": p, "choice": ch, "diff": _first_diff(_M, pack, ch)})
    return rawi, res


def _first_diff(m, pack, ch):
    from . import page as P
    v = P.page_view(m, pack["rawi"], pack["page"], choice=ch)
    got = resolve(pack, ch)
    a, b = word_items(pack_form(v)), word_items(pack_form(got))
    return [s for s in a if _cj(a[s]) != _cj(b.get(s))][:5]


def built_pages(rawi: str) -> list[int]:
    """The pages build/pack holds for the rāwī (its bundles in index.json)."""
    f = OUT / LAYOUT / "index.json"
    if not f.exists():
        return []
    bundles = json.loads(f.read_text())["bundles"]
    return sorted(p for k, b in bundles.items() if k.split("/")[0] == rawi for p in b["pages"])


def prove_pages(ruwat: list[str]) -> dict[str, list[int]]:
    """Per rāwī: pages spread over what is built for him (42, or one page in 7 where more are built), and every built
    page where a word depends on 3+ keys.

    The pages come from the built packs, not from `pages_in_scope()`: the scope follows data/farsh_books and runs ahead
    of the packs whenever a batch of farsh lands before its packs are built (with the farsh of 18-114 it went from 293
    pages to 604, and `prove` asked for bundles that were never built: FileNotFoundError). `prove` lists the scope's
    pages that have no pack as `unbuilt`."""
    out = {}
    for r in ruwat:
        built = built_pages(r)
        if not built:
            out[r] = []
            continue
        n = max(42, len(built) // 7 + 1)
        spread = {built[int(i * (len(built) - 1) / (n - 1))] for i in range(n)}
        _, fx = load_rawi(r)
        big = {p for p, f in fx.items() if f["largest"] >= 3} & set(built)
        out[r] = sorted(spread | big)
    return out


SAMPLE = 3   # pages per rāwī proved again at every `prove`, whatever was built


def _called(*fns) -> list:
    """The functions given and all of this file's they call, however deep: a helper split off one of them is in what is
    hashed without being listed. `_warm` is left out: it only loads, and it calls the whole build."""
    out, todo = {}, list(fns)
    while todo:
        f = todo.pop()
        g = inspect.unwrap(f)
        if g.__name__ in out:
            continue
        out[g.__name__] = f
        names, codes = set(), [g.__code__] if hasattr(g, "__code__") else []
        while codes:
            c = codes.pop()
            names |= set(c.co_names)
            codes += [x for x in c.co_consts if hasattr(x, "co_names")]
        todo += [x for n in names if n != "_warm" and callable(x := globals().get(n)) and getattr(x, "__module__", None) == __name__]
    return [out[n] for n in sorted(out)]


def _proof_code() -> str:
    from mushaf_core import reach
    return reach.source_of(*_called(resolve, check, _engine, random_choice, _prove_job, constraint_proof, _relation_proof))


def to_prove(ruwat: list[str], seed: int, everything: bool = False) -> tuple[dict[str, list[int]], "State | None"]:
    """Per rāwī the pages to prove, and the build's state: every page built since it was last proved (where more than
    `prove_pages` chooses were, its choice), and SAMPLE others drawn by the seed. `everything`: `prove_pages`."""
    from mushaf_core import reach
    st = reach.State.load(_state_file())
    if st is None or everything or _proof_code() != (json.loads((OUT / "made.json").read_text()).get("prove")):
        return prove_pages(ruwat), st
    out = {}
    for r in ruwat:
        built = built_pages(r)
        new = [p for p in built if not st.units.get(f"{r}:{p}", {}).get("got", {}).get("proved")]
        if len(new) >= 42:   # (the least `prove_pages` gives)
            full = prove_pages([r])[r]
            if len(new) >= len(full):
                out[r] = full
                continue
        rest = sorted(set(built) - set(new))
        out[r] = sorted({*new, *random.Random(f"{seed}:{r}").sample(rest, min(SAMPLE, len(rest)))})
    return out, st


def split_draws(st, rawi: str, pages: list[int], draws: int) -> list[tuple[list[int], int]]:
    """The pages with the draws each gets: `draws`, and a quarter of them for a proved page an edit reached that was built
    again to the same bytes. A changed proof or resolver gives every page the whole number."""
    same = set()
    if st is not None and _proof_code() == json.loads((OUT / "made.json").read_text()).get("prove"):
        got = {p: st.units.get(f"{rawi}:{p}", {}).get("got", {}) for p in pages}
        same = {p for p, g in got.items() if g.get("same") and not g.get("proved")}
    return [([p for p in pages if p not in same], draws), (sorted(same), max(1, draws // 4))]


def prove(ruwat: list[str], draws: int, jobs: int, seed: int = 1, everything: bool = False) -> dict:
    from multiprocessing import get_context
    t0 = time.time()
    sel, st = to_prove(ruwat, seed, everything)
    todo = [(r, ps[i:i + 4], n, seed) for r, all_ps in sel.items() for ps, n in split_draws(st, r, all_ps, draws)
            for i in range(0, len(ps), 4)]
    _warm()
    out = {r: {"pages": sel[r], "cases": 0, "refused": 0, "failures": []} for r in ruwat}
    with get_context("fork").Pool(jobs) as pool:
        for k, (r, res) in enumerate(pool.imap_unordered(_prove_job, todo), 1):
            o = out[r]
            o["cases"] += res["cases"]
            o["refused"] += res["refused"]
            o["failures"] += res["failures"]
            print(f"\r{k}/{len(todo)}", end="", file=sys.stderr, flush=True)
    print(file=sys.stderr)
    with get_context("fork").Pool(jobs) as pool:
        whole = {r: everything or st is None or len(sel[r]) >= 42 for r in ruwat}
        cons = dict(zip(ruwat, pool.starmap(constraint_proof, [(r, 4096, 2000, None if whole[r] else sel[r]) for r in ruwat],
                                            chunksize=1)))
    scope = pages_in_scope()
    unbuilt = {r: sorted(set(scope) - set(built_pages(r))) for r in ruwat}
    total = {"cases": sum(o["cases"] for o in out.values()), "refused": sum(o["refused"] for o in out.values()),
             "failures": sum(len(o["failures"]) for o in out.values()),
             "constraint_mismatches": sum(c["mismatches"] for c in cons.values()),
             "unbuilt": sum(len(u) for u in unbuilt.values())}
    if st is not None and not total["failures"] and not total["constraint_mismatches"]:
        for k, u in st.units.items():
            if k.split(":")[0] in ruwat:
                u["got"]["proved"] = True
        st.save(_state_file())
        made = json.loads((OUT / "made.json").read_text())
        (OUT / "made.json").write_text(json.dumps({**made, "prove": _proof_code()}, indent=1, sort_keys=True) + "\n")
    return {"seconds": round(time.time() - t0, 1), "draws_per_page": draws, "seed": seed, "total": total,
            "ruwat": out, "constraints": cons, "unbuilt": {r: u for r, u in unbuilt.items() if u}}


def constraint_proof(rawi: str, limit: int = 4096, samples: int = 2000, pages=None) -> dict:
    """`violated` (the page's rows) against the relation's verdict (`_relation_proof`) on every built page of the rāwī
    (`pages`: those only): every combination of the page's switchable uṣūl and waqf keys where there are at most `limit`,
    else `samples` random ones."""
    from mushaf_model.api import Mushaf
    m = Mushaf()
    packs, _ = load_rawi(rawi)
    if pages is not None:
        packs = {p: x for p, x in packs.items() if p in set(pages)}
    return _relation_proof(m, rawi, packs, limit, samples)


def _combos(pack: dict, limit: int, samples: int, rng):
    """constraint_proof's enumeration: (index list, tied copied) for every combination of the page's switchable uṣūl
    and waqf keys up to `limit`, else `samples` random ones."""
    sw = [i for i, (k, w, kind) in enumerate(pack["keys"]) if kind in ("u", "w") and len(w) > 1 and k not in pack["tied"]]
    sizes = [len(pack["keys"][i][1]) for i in sw]
    total = 1
    for s in sizes:
        total *= s
    combos = (itertools.product(*[range(s) for s in sizes]) if total <= limit
              else (tuple(rng.randrange(s) for s in sizes) for _ in range(samples)))
    pos = {k[0]: i for i, k in enumerate(pack["keys"])}
    for combo in combos:
        ix = [0] * len(pack["keys"])
        for i, j in zip(sw, combo):
            ix[i] = j
        for k, par in pack["tied"].items():
            ix[pos[k]] = ix[pos[par]]
        yield ix


def _relation_proof(m, rawi: str, packs: dict, limit: int, samples: int, R=None) -> dict:
    """constraint_proof for a pack built from the model: `violated` (the page's rows) against the relation's
    implications in span scope (mushaf_model.relations: the page's uṣūl keys as the span, the stop label's derivations,
    from the facade's forms, as the stop form)."""
    from mushaf_model import relations as RL
    from . import page as P
    R = R or RL.load()
    rel = RL.Relations(R.rows(rawi)[0], [])
    rng = random.Random(rawi)
    n = bad = 0
    examples = []
    for p, pack in sorted(packs.items()):
        span = [k for k, _, kind in pack["keys"] if kind == "u"]
        forms = {}
        if any(kind == "w" for _, _, kind in pack["keys"]):
            ref, stop = P.page_span(rawi, P.page_lines(p))
            forms = dict(m.choices_of(rawi, ref, stop).forms)
        for ix in _combos(pack, limit, samples, rng):
            ch = {name: wujuh[i] for (name, wujuh, kind), i in zip(pack["keys"], ix) if kind == "u"}
            lab = next((wujuh[i] for (_, wujuh, kind), i in zip(pack["keys"], ix) if kind == "w"), None)
            a = not rel.check(rawi, ch, scope="span", span=span, waqf=forms.get(lab) if lab else None)
            d = not violated(pack, ix)
            n += 1
            if a != d:
                bad += 1
                if len(examples) < 5:
                    examples.append({"page": p, "choice": ch, "waqf": lab, "relation": a, "data": d})
    return {"compared": n, "mismatches": bad, "examples": examples}


# --- test vectors --------------------------------------------------------------------------------

def vectors(rawi: str, n: int = 64, full: int = 10, seed: int = 7) -> dict:
    """At least `n` cases for one rāwī: the default, single switches, multi-key random choices, farsh khulf
    choices, a disallowed one where the rāwī has a constraint; `full` of them with the whole expected view."""
    _warm()
    m = _M
    packs, _ = load_rawi(rawi)
    rng = random.Random(f"{seed}:{rawi}")
    pages = sorted(packs)
    cases: list[dict] = []

    def add(kind, p, ch):
        pack = packs[p]
        try:
            v = resolve(pack, ch)
        except Disallowed as e:
            v2, err = _engine(m, rawi, p, ch)
            assert v2 is None and "taḥrīr" in err, (rawi, p, ch)
            cases.append({"kind": kind, "page": p, "choice": ch, "expect": {"disallowed": e.ids}})
            return True
        v2, err = _engine(m, rawi, p, ch)
        assert v2 is not None and canonical(v2) == canonical(v), (rawi, p, ch, err)
        cases.append({"kind": kind, "page": p, "choice": ch, "expect": {"sha256": digest(v)}, "_v": v})
        return True

    add("default", pages[min(18, len(pages) - 1)], {})
    for p in pages:   # a wajh the page's key doesn't have: refused (ValueError), like the engine
        k = next((k for k, w, kind in packs[p]["keys"] if kind == "u" and k not in packs[p]["tied"]), None)
        if k:
            ch = {k: "no_such_wajh"}
            v2, err = _engine(m, rawi, p, ch)
            assert v2 is None and "taḥrīr" not in err
            cases.append({"kind": "error", "page": p, "choice": ch, "expect": {"error": "no such wajh on the page"}})
            break
    singles = [(p, k, w) for p in pages for k, ws, kind in packs[p]["keys"] if len(ws) > 1
               and k not in packs[p]["tied"] for w in ws[1:]]
    farsh = [x for x in singles if x[1].startswith("farsh:")]
    usul = [x for x in singles if not x[1].startswith("farsh:")]
    rng.shuffle(usul)
    rng.shuffle(farsh)
    # disallowed: a combination of the constraint partners that some page refuses
    for p in pages:
        pack = packs[p]
        if not pack["constraints"]:
            continue
        sw = [i for i, (k, w, kind) in enumerate(pack["keys"]) if kind == "u" and len(w) > 1 and k not in pack["tied"]]
        hit = None
        for _ in range(200):
            ch = random_choice(pack, rng, 0.8)
            ch = {k: v for k, v in ch.items() if not k.startswith("farsh:") and k != "waqf"}
            try:
                violated_ids = violated(pack, indices(pack, ch))
            except ValueError:
                continue
            if violated_ids and any(pack["keys"][i][0] in ch for i in sw):
                hit = ch
                break
        if hit:
            add("disallowed", p, hit)
            break
    seen = set()
    for p, k, w in farsh[:12]:
        if add("farsh", p, {k: w}):
            seen.add((p, k))
    for p, k, w in usul:
        if sum(c["kind"] == "single" for c in cases) >= 20:
            break
        try:
            add("single", p, {k: w})
        except AssertionError:
            raise
    multi = 0
    while len(cases) < n and multi < 400:
        multi += 1
        p = rng.choice(pages)
        ch = random_choice(packs[p], rng)
        if len(ch) < 2:
            continue
        try:
            resolve(packs[p], ch)
        except Disallowed:
            continue
        add("multi", p, ch)
    for p, k, w in usul[20:]:   # a rāwī with few options: more single switches, on other pages
        if len(cases) >= n:
            break
        add("single", p, {k: w})
    # whole views for the first `full` allowed cases of differing kinds
    order = sorted([c for c in cases if "_v" in c], key=lambda c: ["default", "farsh", "multi", "single"].index(c["kind"]))
    keep = {id(c) for c in order[:full]}
    out = []
    for c in cases:
        v = c.pop("_v", None)
        if id(c) in keep:
            c["expect"]["view"] = v
        out.append(c)
    return {"schema": PACK_SCHEMA, "rawi": rawi, "canonical": "json.dumps(view minus 'choice', ensure_ascii=False, "
            "sort_keys=True, separators=(',', ':')) as UTF-8; sha256 hex", "pack": f"{LAYOUT}/{rawi}/<bundle>.json",
            "cases": out}


# --- CLI -----------------------------------------------------------------------------------------

def _pages(spec: str | None) -> list[int]:
    scope = pages_in_scope()
    if not spec:
        return scope
    out = set()
    for x in spec.split(","):
        a, _, b = x.partition("-")
        out.update(range(int(a), int(b or a) + 1))
    return sorted(p for p in out if p in scope)


def main(argv=None):
    global OUT
    from mushaf_core.ruwat import RUWAT
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--out", type=Path, default=None, help=f"the output directory (default {OUT.relative_to(ROOT)})")
    sub = ap.add_subparsers(dest="cmd", required=True)
    b = sub.add_parser("build")
    b.add_argument("--ruwat", nargs="+", default=list(RUWAT))
    b.add_argument("--pages", default=None, metavar="A-B")
    b.add_argument("--jobs", type=int, default=os.cpu_count())
    b.add_argument("--widen", type=int, default=0, help="add each key to the words within N of a word it changes")
    b.add_argument("--force", action="store_true")
    pr = sub.add_parser("prove")
    pr.add_argument("--ruwat", nargs="+", default=list(RUWAT))
    pr.add_argument("--draws", type=int, default=20)
    pr.add_argument("--jobs", type=int, default=os.cpu_count())
    pr.add_argument("--seed", type=int, default=None, help="default: from the packs, so each build draws others")
    pr.add_argument("--all", action="store_true", help="the full choice of pages (prove_pages), whatever was built")
    ve = sub.add_parser("vectors")
    ve.add_argument("--ruwat", nargs="+", default=list(RUWAT))
    ve.add_argument("--jobs", type=int, default=os.cpu_count())
    va = sub.add_parser("validity", help="validity vectors (vectors/validity.json): every selection of the keys the "
                                         "relation's rows name, judged by the whole reading")
    va.add_argument("--ruwat", nargs="+", default=list(RUWAT))
    va.add_argument("--jobs", type=int, default=os.cpu_count())
    sub.add_parser("sizes")
    ca = sub.add_parser("catalogue", help="remake the options catalogues from the built packs (no engine)")
    ca.add_argument("--ruwat", nargs="+", default=list(RUWAT))
    sub.add_parser("labels", help="per rāwī: every catalogue key or wajh with no label, and labels taken from "
                                  "another table")
    a = ap.parse_args(argv)
    if a.out is not None:
        OUT = a.out.resolve()
    if a.cmd == "build":
        s = build(a.ruwat, _pages(a.pages), a.jobs, a.widen, a.force)
        (OUT / "build.json").write_text(json.dumps(s, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
        print(json.dumps({k: v for k, v in s.items() if k != "errors"}, ensure_ascii=False, indent=1))
        for e in s["errors"][:20]:
            print("ERROR", e)
        print(f"{len(s['errors'])} errors")
    elif a.cmd == "prove":
        seed = a.seed if a.seed is not None else int(_sha(OUT / LAYOUT / "index.json"), 16) % 10 ** 6
        s = prove(a.ruwat, a.draws, a.jobs, seed, a.all)
        (OUT / "proof.json").write_text(json.dumps(s, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
        print(json.dumps({"seconds": s["seconds"], "total": s["total"], "unbuilt": s["unbuilt"],
                          "per_rawi": {r: [o["cases"], o["refused"], len(o["failures"])] for r, o in s["ruwat"].items()},
                          "constraints": {r: [c["compared"], c["mismatches"]] for r, c in s["constraints"].items()}},
                         ensure_ascii=False))
    elif a.cmd == "vectors":
        for r, t in _each("vectors", a.ruwat, a.jobs).items():
            print(r, len(json.loads(t)["cases"]))
    elif a.cmd == "validity":
        from mushaf_core.ruwat import RUWAT as ALL_RUWAT
        from . import validity
        for r, t in _each("validity", a.ruwat, a.jobs).items():
            v = json.loads(t)
            if v:
                print(r, v["count"], "selections,", v["refused"].count("1"), "refused")
        parts = {r: OUT / "parts" / f"{r}.json" for r in ALL_RUWAT}
        rows = {r: json.loads(f.read_text()) for r, f in parts.items() if f.exists()}
        out = {"schema": 1, "what": validity.vectors.__doc__.split("\n\n")[0].replace("\n    ", " "),
               "ruwat": {r: v for r, v in rows.items() if v is not None}}
        (OUT / "vectors").mkdir(parents=True, exist_ok=True)
        (OUT / "vectors" / "validity.json").write_text(_dump(out) + "\n", encoding="utf-8")
    elif a.cmd == "sizes":
        print(json.dumps(sizes(), indent=1))
    elif a.cmd == "catalogue":
        for r in a.ruwat:
            packs, fx = load_rawi(r)
            if packs:
                (OUT / "options" / f"{r}.json").write_text(_dump(catalogue(r, packs, fx)) + "\n", encoding="utf-8")
        print(f"{len(a.ruwat)} catalogues")
    elif a.cmd == "labels":
        print(json.dumps(label_report(), ensure_ascii=False, indent=1))


if __name__ == "__main__":
    main()
