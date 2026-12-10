"""Reading packs: static tables from which a client with no engine computes the page view (render.page, schema 5) of
any rāwī, page and choice by lookup and substitution alone.

    .venv/bin/python -m render.pack build [--ruwat …] [--pages A-B] [--jobs N]
    .venv/bin/python -m render.pack prove [--ruwat …] [--pages …] [--draws 20]
    .venv/bin/python -m render.pack vectors
    .venv/bin/python -m render.pack --engine model --out build/stage2/pack_model build …

`--engine` (or MUSHAF_ENGINE) picks the engine read (render.engine: `old`, mushaf_data.api, the default; `model`,
mushaf_model.api); `--out` the directory written instead of build/pack/.

This module knows no qirāʾāt rule and writes no text of its own: every text, wajh, cite and constraint below is read
from `mushaf_data.api` and data/. Output, under build/pack/:

    madinah15/{rawi}/{bundle}.json   one bundle of page packs ({"schema", "rawi", "bundle", "pages": {"19": pack}})
    madinah15/index.json             the bundles: per rāwī, which pages each holds; the input hash of each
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
              Mushaf.choices gives: mushaf_data.waqf.forms of the default reading; Ḥamzah's ruwāt and Hishām, where >1)
     "tied":  {key: parent}  a finer case read with the category it refines (api.tied): never offered, takes the parent's
     "as_base": {key: category}  the page's keys that a constraint written for `category` also binds (constraints.as_base)
     "constraints": [{"id", "cats", "allowed", "cite"}]  the enforced taḥrīr constraints of data/constraints.yaml that
              can bind on this page (each named key or category present); one on a key the stop adds
              (constraints.at_stop: `waqf_al`) is written on the page's `waqf` key, its rows the engine's verdicts.
              Built from the model, `as_base` and these rows are the relation's (render/validity.py, the same rows), and
              the catalogue adds `relations`, the rows of the whole reading (docs/render.md §4)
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
page must name one of its wujūh there (else ValueError); a tied key takes its parent's wajh; with no `waqf` label, or one
the stop word doesn't have, the stop takes its first form the page's constraints allow with the other keys, else its
first (Mushaf.read the same: Khallād with no sakt on al- stops on ٱلۡأَرۡضِ with naql, Eisa 2026-12-05). The resolved
uṣūl wujūh (every "u" key, in `keys` order, and the "w" key's label) are put through `as_base` (a finer key's wajh also
counts as its category's where the page doesn't have the category itself; the first such key in `keys` order wins) and must satisfy every constraint whose `cats` are all present: their wujūh, in `cats`
order, one of `allowed`. Otherwise `Disallowed` (a ValueError) names the constraints. Two differences from the engine:
a `farsh:` key for a slot on another page is not checked against that slot's texts (the catalogue lists them); and a
`waqf` label the page's stop word doesn't have, which Mushaf.read refuses (ValueError, since the API thaw of 2026-12-03),
is read as if no label were given (above), so one global waqf choice still resolves on every page.

Span: a page is read as `render.page` reads it, its covering āyahs with a stop on the page's last word, unless the
rāwī's own verse runs on over the page (`render.page.page_span`: then no stop, the word read in waṣl, and the next page
read from that verse's start, its keys those of the whole span); the stop forms
(waqf, madd ʿāriḍ at the stop, …) are those of that word. A global choice holds on every page; only the keys a page has
matter there, and the stop-only ones only on the page whose last word asks for them.

How the tables are made (`find_deps`, `fill`): a word's `deps` are the keys whose switch changes its item, found by
reading the page with each key's wujūh compared two at a time, from the default reading and from every single switch of
another key (a key may change a word only when another is switched: Qālūn's munfaṣil on a ṣilah before a hamzah, which
single switches from the default missed: 230 failures in the first proof). Where a constraint refuses a comparison, the
first assignment of the constraint's other keys that allows both readings is taken. Each word's table is then every
allowed combination of its deps, read whole. That the item depends on nothing else is not derived but tested:
`prove` draws random many-key choices on 40+ pages per rāwī and compares with the engine.

Incremental: a bundle is rebuilt when its input hash (`input_hash`: data/, mushaf_data/*.py, render/page.py and
lines.py, render/engine.py and, for the model, mushaf_model/*.py and the engine's name, the spine, the font, and the
code of this file that makes a pack) changed; the catalogue is remade each run.

Canonical JSON (vectors, proofs): the view without its `choice` key, `json.dumps(v, ensure_ascii=False,
sort_keys=True, separators=(",", ":"))`, encoded as UTF-8; sha256 of those bytes, hex. Numbers in a view are integers
or the line widths (floats < 1 written by Python's shortest repr, the same digits JavaScript's JSON.stringify writes).
"""
from __future__ import annotations

import argparse
import gzip
import hashlib
import itertools
import json
import os
import random
import sys
import time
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
            if choice[name] not in wujuh:
                raise ValueError(f"{pack['rawi']} has no {name}={choice[name]} on page {pack['page']}; has {wujuh}")
            out.append(wujuh.index(choice[name]))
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

class PageReader:
    """One rāwī's page read by the engine, any choice; reads cached."""

    def __init__(self, m, rawi: str, page: int):
        from . import engine, page as P

        self.m, self.rawi, self.page, self.P = m, rawi, page, P
        self.lines = P.page_lines(page)
        self.ref, stop = P.page_span(rawi, self.lines)   # as render.page.view reads the page
        self.hafs = P.hafs_read(m, rawi, self.lines)
        sl, ws, st, sub, farsh, occs, avail = m.prepare(rawi, self.ref, stop)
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
        self.tied = engine.tied(occs, avail)
        if engine.name() == "model":   # the relation's rows (render/validity.py; docs/usul-model.md, "Stage 3")
            from . import validity
            self.as_base, self.constraints = validity.page_rows(m, rawi, keys, self.ref, stop)
        else:
            self.as_base, self.constraints = self._old_rows(m, rawi, keys, waqf)
        self.default = self.view({})
        self._cache: dict[str, dict | None] = {}

    def _old_rows(self, m, rawi: str, keys: list, waqf) -> tuple[dict, list[dict]]:
        """(as_base, constraints) from mushaf_data.constraints: the old engine's build."""
        from mushaf_data.constraints import CONSTRAINTS
        from mushaf_data.cases import SUBCATS
        names = {k for k, _, kind in keys if kind == "u"}
        # in `keys` order: a dict made from the set would follow the process's string hash seed, and a bundle's bytes
        # (its published sha256, docs/packs.md) would change on a rebuild that changes nothing in it
        as_base = {k: SUBCATS[k][2] for k, _, kind in keys if kind == "u" and k in SUBCATS and SUBCATS[k][2]}
        have = names | set(as_base.values())
        live = [c for c in CONSTRAINTS if "cats" in c and c.get("enforced") is not False and rawi in c["rawi"]]
        constraints = [{"id": c.get("id"), "cats": list(c["cats"]), "allowed": [list(t) for t in c["allowed"]],
                        "cite": c.get("cite")}
                       for c in live if all(k in have for k in c["cats"])]
        constraints += self._at_stop(m, rawi, [c for c in live if not all(k in have for k in c["cats"])], waqf)
        return as_base, constraints

    def _at_stop(self, m, rawi: str, cons: list[dict], waqf) -> list[dict]:
        """A constraint on a key the stop adds (constraints.at_stop: `waqf_al` on ٱلۡأَرۡضِ), written on the page's own keys:
        its other categories and `waqf`, each row a pair of their wujūh and the stop's labels the engine allows
        (Mushaf.read checks the same). No rule here: the engine's `at_stop` and `allowed` decide every row."""
        from mushaf_data.constraints import allowed, at_stop
        word = m.stop_word(rawi, self.ref) if waqf else None
        if not word:
            return []
        u = {k: w for k, w, kind in self.keys if kind == "u"}
        labels = list(waqf)
        added = set(at_stop({k: v[0] for k, v in u.items()}, word, labels[0])) - set(u)
        out = []
        for c in cons:
            own = [k for k in c["cats"] if k not in added]
            if not set(c["cats"]) & added or not all(k in u for k in own):
                continue
            rows = [[*combo, lab] for combo in itertools.product(*[u[k] for k in own]) for lab in labels
                    if allowed(rawi, at_stop({**dict(zip(own, combo)), "waqf": lab}, word, lab), [c])]
            out.append({"id": c.get("id"), "cats": own + ["waqf"], "allowed": rows, "cite": c.get("cite")})
        return out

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

# The pages the forms of mushaf_data.waqf rest on, per form label (a label "a+b" is a word with two hamzahs: both
# forms' pages). Copied from that module's comments, which cite the page of each rule (the line of waqf.py after
# each); data/usul/hamz_waqf.yaml cites the same pages for ibdal_* / tashil_rawm_* ("wafi 114-115") and the mid and
# prefixed cases ("wafi 116, 118", "wafi 123"). A label not here is published without a cite.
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
# Labels for wujūh no table of data/usul labels under the same id. Empty while every wajh in scope has one; an entry
# needs its term's source beside it (render.pack labels lists what is missing).
LABELS: dict[str, dict[str, str]] = {}


def label_of(wajh: str, table: str | None, tables: dict) -> tuple[dict | None, str | None]:
    """(the labels of a wajh id, the table they come from): its own table's; else the first other table of
    data/usul (in name order) that labels the same id; else this module's LABELS; a label "a+b" (a waqf form with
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
    from . import numbering
    from mushaf_data import yamlio
    from . import engine
    from .engine import Mushaf
    from mushaf_data import usul_tables
    from mushaf_data.usul_tables import LISTED_ONLY
    from mushaf_data.paths import DATA

    model = engine.name() == "model"
    if model:   # the relation's (render/validity.py; docs/usul-model.md, "Stage 3")
        from mushaf_model.relations import load as relations
        as_base = relations().as_base()
    else:
        from mushaf_data.cases import SUBCATS
        as_base = {k: v[2] for k, v in SUBCATS.items() if v[2]}
    cats_yaml = yamlio.safe_load((DATA / "categories.yaml").read_text(encoding="utf-8"))
    tables = usul_tables.tables()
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
                # "": the API's Rule names no table; a category read from a table's listed entries only names it in
                # usul_tables.LISTED_ONLY
                t = t or LISTED_ONLY.get(cat) or ""
                row["table"], row["case"] = t or None, case or None
                row["what"] = (cats_yaml.get(t) or {}).get("what")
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
            row["table"], row["what"] = WAQF_TABLE, (cats_yaml.get(WAQF_TABLE) or {}).get("what")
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
    if model:
        from . import validity
        cons_part = validity.catalogue_constraints(rawi, binds, CONS_RULE, CONS_WHOLE)
    else:
        from mushaf_data.constraints import CONSTRAINTS
        cons = [{"id": c.get("id"), "cats": c["cats"], "allowed": c["allowed"], "cite": c.get("cite"),
                 **({"cond": c["cond"]} if c.get("cond") else {}), "binds": binds.get(c.get("id"), [])}
                for c in CONSTRAINTS if "cats" in c and c.get("enforced") is not False and rawi in (c.get("rawi") or [])]
        not_data = [{"id": c.get("id"), "why": ("no cats: " + str(c.get("note") or "")) if "cats" not in c
                     else "enforced: false"}
                    for c in CONSTRAINTS if rawi in (c.get("rawi") or []) and ("cats" not in c or c.get("enforced") is False)]
        cons_part = {"rule": CONS_RULE, "whole": CONS_WHOLE, "enforced": cons, "as_base": as_base,
                     "not_evaluated": not_data}
    return {"schema": PACK_SCHEMA, "rawi": rawi, "layout": LAYOUT, "pages": [min(packs), max(packs)],
            "keys": out, "tied": {k: sorted(v) for k, v in sorted(tied.items())},
            "constraints": cons_part,
            **({"relations": validity.reading(rawi, out)} if model else {}),
            "sources": {"what": "data/categories.yaml `what` of the key's data/usul table",
                        "labels": "data/usul/{table}.yaml `wujuh` (ar, en); else the same wajh id in another table of "
                                  "data/usul (`labels_from`), else render.pack.LABELS",
                        "waqf": "table data/usul/hamz_waqf.yaml; cites per form: render.pack.WAQF_CITES, the pages "
                                "mushaf_data/waqf.py's comments give",
                        "cites": "Mushaf.prepare avail (uṣūl), data/farsh_text `from` (farsh)",
                        "place_fixed": "data/place_wujuh.yaml (Mushaf.places)"}}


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
            if "waqf" in c["cats"]:  # written on the page's keys (PageReader._at_stop): the binding carries its rows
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


def input_hash() -> str:
    """Everything a pack is made from: data/, the engine, render's page code and this file, the spine."""
    from mushaf_data.paths import SPINE
    from . import engine
    h = hashlib.sha256()
    if engine.name() != "old":   # (the engine read: render.engine)
        h.update(f"engine={engine.name()}".encode())
    files = sorted(p for p in (ROOT / "data").rglob("*") if p.is_file())
    files += sorted((ROOT / "mushaf_data").glob("*.py"))
    files += engine.hash_files()
    files += [ROOT / "render" / f for f in ("page.py", "lines.py", "numbering.py", "marks.py", "ruku_marks.py")]
    files += [SPINE] if SPINE.exists() else []
    from . import page as P
    files += [P.FONT] if P.FONT.exists() else []
    for f in files:
        h.update(str(f.relative_to(ROOT) if f.is_relative_to(ROOT) else f.name).encode())
        h.update(hashlib.sha256(f.read_bytes()).digest())
    import inspect   # this file's code that makes a pack (the catalogue, proof and vectors are remade every run)
    for x in (PACK_SCHEMA, PRODUCT_CAP, BUNDLE, canonical, indices, violated, pack_form, word_items, _skeleton, _cj,
              PageReader, _partners, _bases, switchable, find_deps, fill, build_page, facts, _place):
        h.update((inspect.getsource(x) if callable(x) else repr(x)).encode())
    return h.hexdigest()


def bundle_of(page: int) -> str:
    a = (page - 1) // BUNDLE * BUNDLE + 1
    return f"p{a:03}-{a + BUNDLE - 1:03}"


_M = None


def _worker(job):
    global _M
    rawi, pages, widen = job
    from . import engine
    if _M is None:
        _M = engine.Mushaf()
    t0 = time.time()
    packs, fx, errors = {}, {}, []
    for p in pages:
        try:
            packs[p], fx[p] = build_page(_M, rawi, p, widen)
        except Exception as e:   # noqa: BLE001 - reported
            errors.append({"rawi": rawi, "page": p, "error": f"{type(e).__name__}: {e}"})
    return rawi, pages, packs, fx, errors, time.time() - t0


def _dump(x) -> str:
    return json.dumps(x, ensure_ascii=False, separators=(",", ":"))


def build(ruwat: list[str], pages: list[int], jobs: int, widen: int = 0, force: bool = False) -> dict:
    from multiprocessing import get_context
    t0 = time.time()
    h = input_hash()
    root = OUT / LAYOUT
    idx_f = root / "index.json"
    index = json.loads(idx_f.read_text()) if idx_f.exists() else {"schema": PACK_SCHEMA, "bundles": {}}
    facts_dir = OUT / "facts"
    todo = []
    by_bundle: dict[str, list[int]] = {}
    for p in pages:
        by_bundle.setdefault(bundle_of(p), []).append(p)
    for r in ruwat:
        for b, ps in by_bundle.items():
            cur = index["bundles"].get(f"{r}/{b}")
            if not force and cur and cur["hash"] == h and cur["widen"] == widen and set(ps) <= set(cur["pages"]) \
                    and (root / r / f"{b}.json").exists():
                continue
            todo.append((r, ps, widen))
    errors, secs = [], 0.0
    done = 0
    with get_context("fork").Pool(jobs) as pool:
        for rawi, ps, packs, fx, errs, dt in pool.imap_unordered(_worker, todo):
            errors += errs
            secs += dt
            b = bundle_of(ps[0])
            f = root / rawi / f"{b}.json"
            f.parent.mkdir(parents=True, exist_ok=True)
            old = json.loads(f.read_text()) if f.exists() else {"pages": {}}
            if old.get("hash") != h:
                old = {"pages": {}}
            allp = {**old["pages"], **{str(p): packs[p] for p in packs}}
            f.write_text(_dump({"schema": PACK_SCHEMA, "rawi": rawi, "layout": LAYOUT, "bundle": b, "hash": h,
                                "pages": dict(sorted(allp.items(), key=lambda kv: int(kv[0])))}) + "\n",
                         encoding="utf-8")
            ff = facts_dir / rawi / f"{b}.json"
            ff.parent.mkdir(parents=True, exist_ok=True)
            oldf = json.loads(ff.read_text()) if ff.exists() and old["pages"] else {}
            ff.write_text(_dump({**oldf, **{str(p): fx[p] for p in fx}}) + "\n", encoding="utf-8")
            index["bundles"][f"{rawi}/{b}"] = {"pages": sorted(int(p) for p in allp), "hash": h, "widen": widen,
                                               "bytes": f.stat().st_size}
            done += 1
            print(f"\r{done}/{len(todo)} bundles", end="", file=sys.stderr, flush=True)
    print(file=sys.stderr)
    root.mkdir(parents=True, exist_ok=True)
    idx_f.write_text(json.dumps(index, indent=1) + "\n")
    cat_dir = OUT / "options"
    cat_dir.mkdir(parents=True, exist_ok=True)
    for r in ruwat:
        packs, fx = load_rawi(r)
        if packs:
            (cat_dir / f"{r}.json").write_text(_dump(catalogue(r, packs, fx)) + "\n", encoding="utf-8")
    from . import engine
    return {"engine": engine.name(), "bundles_built": len(todo), "errors": errors, "worker_seconds": round(secs, 1),
            "wall_seconds": round(time.time() - t0, 1), "hash": h}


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
    from .engine import Mushaf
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


def prove(ruwat: list[str], draws: int, jobs: int, seed: int = 1) -> dict:
    from multiprocessing import get_context
    t0 = time.time()
    sel = prove_pages(ruwat)
    todo = [(r, ps[i:i + 4], draws, seed) for r, ps in sel.items() for i in range(0, len(ps), 4)]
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
        cons = dict(zip(ruwat, pool.map(constraint_proof, ruwat)))
    scope = pages_in_scope()
    unbuilt = {r: sorted(set(scope) - set(built_pages(r))) for r in ruwat}
    total = {"cases": sum(o["cases"] for o in out.values()), "refused": sum(o["refused"] for o in out.values()),
             "failures": sum(len(o["failures"]) for o in out.values()),
             "constraint_mismatches": sum(c["mismatches"] for c in cons.values()),
             "unbuilt": sum(len(u) for u in unbuilt.values())}
    return {"seconds": round(time.time() - t0, 1), "draws_per_page": draws, "seed": seed, "total": total,
            "ruwat": out, "constraints": cons, "unbuilt": {r: u for r, u in unbuilt.items() if u}}


def constraint_proof(rawi: str, limit: int = 4096, samples: int = 2000, pages=None) -> dict:
    """`violated` (the data) against mushaf_data.constraints.allowed on every built page of the rāwī (`pages`: those
    only): every combination of the page's switchable uṣūl and waqf keys where there are at most `limit`, else
    `samples` random ones; the engine's side with the keys the stop adds (constraints.at_stop, the page's stop word as
    Mushaf reads it). Built from the model: against the relation instead (`_relation_verdict`)."""
    from . import engine
    from .engine import Mushaf
    from . import page as P
    m = Mushaf()
    packs, _ = load_rawi(rawi)
    if pages is not None:
        packs = {p: x for p, x in packs.items() if p in set(pages)}
    if engine.name() == "model":
        return _relation_proof(m, rawi, packs, limit, samples)
    from mushaf_data.constraints import allowed, at_stop
    rng = random.Random(rawi)
    n = bad = 0
    examples = []
    for p, pack in sorted(packs.items()):
        sw = [i for i, (k, w, kind) in enumerate(pack["keys"]) if kind in ("u", "w") and len(w) > 1
              and k not in pack["tied"]]
        word = (m.stop_word(rawi, P.covering_ref(P.page_lines(p)))
                if any(kind == "w" for _, _, kind in pack["keys"]) else None)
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
            ch = {name: wujuh[i] for (name, wujuh, kind), i in zip(pack["keys"], ix) if kind == "u"}
            lab = next((wujuh[i] for (_, wujuh, kind), i in zip(pack["keys"], ix) if kind == "w"), None)
            a = allowed(rawi, at_stop(ch, word, lab))
            d = not violated(pack, ix)
            n += 1
            if a != d:
                bad += 1
                if len(examples) < 5:
                    examples.append({"page": p, "choice": ch, "allowed": a, "data": d})
    return {"compared": n, "mismatches": bad, "examples": examples}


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
    from .engine import Mushaf
    m = Mushaf()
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
    from mushaf_data.ruwat import RUWAT
    from . import engine
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--engine", choices=engine.ENGINES, default=None,
                    help=f"the engine read (render.engine; default ${engine.VAR}, else old)")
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
    pr.add_argument("--seed", type=int, default=1)
    ve = sub.add_parser("vectors")
    ve.add_argument("--ruwat", nargs="+", default=list(RUWAT))
    va = sub.add_parser("validity", help="validity vectors (vectors/validity.json): every selection of the keys the "
                                         "relation's rows name, judged by the whole reading (built from the model)")
    va.add_argument("--ruwat", nargs="+", default=list(RUWAT))
    sub.add_parser("sizes")
    ca = sub.add_parser("catalogue", help="remake the options catalogues from the built packs (no engine)")
    ca.add_argument("--ruwat", nargs="+", default=list(RUWAT))
    sub.add_parser("labels", help="per rāwī: every catalogue key or wajh with no label, and labels taken from "
                                  "another table")
    a = ap.parse_args(argv)
    engine.use(a.engine)
    if a.out is not None:
        OUT = a.out.resolve()
    if a.cmd == "build":
        s = build(a.ruwat, _pages(a.pages), a.jobs, a.widen, a.force)
        s["sizes"] = sizes()
        (OUT / "build.json").write_text(json.dumps(s, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
        print(json.dumps({k: v for k, v in s.items() if k != "errors"}, ensure_ascii=False, indent=1))
        for e in s["errors"][:20]:
            print("ERROR", e)
        print(f"{len(s['errors'])} errors")
    elif a.cmd == "prove":
        s = prove(a.ruwat, a.draws, a.jobs, a.seed)
        (OUT / "proof.json").write_text(json.dumps(s, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
        print(json.dumps({"seconds": s["seconds"], "total": s["total"], "unbuilt": s["unbuilt"],
                          "per_rawi": {r: [o["cases"], o["refused"], len(o["failures"])] for r, o in s["ruwat"].items()},
                          "constraints": {r: [c["compared"], c["mismatches"]] for r, c in s["constraints"].items()}},
                         ensure_ascii=False))
    elif a.cmd == "vectors":
        d = OUT / "vectors"
        d.mkdir(parents=True, exist_ok=True)
        for r in a.ruwat:
            v = vectors(r)
            (d / f"{r}.json").write_text(_dump(v) + "\n", encoding="utf-8")
            kinds = {}
            for c in v["cases"]:
                kinds[c["kind"]] = kinds.get(c["kind"], 0) + 1
            print(r, len(v["cases"]), kinds)
    elif a.cmd == "validity":
        if engine.name() != "model":
            raise SystemExit("validity: the vectors are the relation's: --engine model")
        from . import validity
        m = engine.Mushaf()
        out = {"schema": 1, "what": validity.vectors.__doc__.split("\n\n")[0].replace("\n    ", " "), "ruwat": {}}
        for r in a.ruwat:
            f = OUT / "options" / f"{r}.json"
            if not f.exists():
                continue
            v = validity.vectors(m, r, json.loads(f.read_text()))
            if v is not None:
                out["ruwat"][r] = v
                print(r, v["count"], "selections,", v["refused"].count("1"), "refused")
        d = OUT / "vectors"
        d.mkdir(parents=True, exist_ok=True)
        (d / "validity.json").write_text(_dump(out) + "\n", encoding="utf-8")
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
