"""The engine's call surface (docs/usul-model.md): `Mushaf` takes the calls render/ and the pack build make and answers
them from the model (span.py, choices.py, records.py).

    m = Mushaf()                                   # edition "sughra", no options, farsh "books": the only ones modelled
    m.read(rawi, ref, choice=None, stop=None, marks=False)   # [Word], as Mushaf.read (records.run_records)
    m.prepare(rawi, ref, stop=None, choice=None)   # Prepared(slots, words, stop, sub, farsh, occs, avail)
    m.choices(rawi, ref, stop=None)                # key → {value: cites}; `farsh:<slot>`; `waqf` where it has >1 form
    m.farsh_texts(rawi, slot)                      # group key → the options it realises
    m.stop_word(rawi, ref, stop=None)              # the stop word as the default reading reads it, before its stop form
    m.switches(rawi, ref, stop=None)(choice)       # {slot: text} where the choice's reading differs from the default
    m.switched(rawi, ref, choice, stop=None)       # [Word] of the choice's reading that may differ from the default's
    m.places                                       # data/statements/place_wujuh.yaml's place statements
    tied(occs, avail)                              # {key: the key it follows}

**What each answer is.**

- `read`: the reading's words with their rule records (records.py). `marks` False gives each rule `at == []` but a
  farsh feature's (always given: the letter it sits on, in the word before its stop form); the records are the same.
- `prepare`: the passage (span.py: `slots`, `words` the texts before the uṣūl with the context word, `stop`, `sub`,
  `farsh`) and the choices of its default reading under the `farsh:` part of `choice` (choices.of: `avail`, every key
  asked, one value or more). `occs` is an
  `Occs` list of one `Occ` per site of a choice key (choices.Choices.sites: cat, word, nxt, key, base) that carries the
  relation's ties (`Occs.tied`); `tied(occs, avail)` reads them. An `Occ`'s `base` is the key it is tied to.
- `choices`: choices.Choices.choices(): the untied keys of `avail`, the `farsh:` keys, `waqf` (each label's cites are the pages of
  its derivations) — less the keys
  HIDE hides (below; so are `prepare`'s).
- `stop_word`: the stop word's segments after strata a-e of the default reading (choices.Choices.stop_text), written with
  the spine's signs; None where the rāwī chooses no stop form there (span.Span.stop_word).
- `switches`: the reading under the choice (`switched`) compared with the default reading.
- `switched`: the words of `read(rawi, ref, choice, stop)` (no marks) that may differ from the default reading's, from the
  default reading's walk (walk.py, docs/usul-model.md §8 "The fast path"): only the rules a changed value reaches are run
  again. A `farsh:` choice is read whole. `read` without marks reads a choice this way; `read_whole` is the full pass,
  the reference (and `read` with `m.fast = False`).

**Not here** (no caller in render/ or the pack build): `count`, `who`, `explain`; the kubrā
edition, options and al-Budūr's farsh table (`Mushaf(edition=..., options=..., farsh=...)` other than the default
raise ValueError: the model's choices and records read the sughrā statements and the books' farsh only).

**HIDE.** A key the model asks but that is not offered as a choice is hidden where the span gives it more than one
value and every site of it is one the model's own reading shows to be none (`hidden`; each case with its condition in
HIDE): it is not in `choices()`, nor in `prepare`'s `avail` and `occs` (render.pack lists a page's keys from `avail`),
and a choice of it is ignored, as a key the span lacks is. The
rules still read it at its first value, and its records stay (their `wujuh` list its values).
"""
from __future__ import annotations

import copy
import gc
from collections import OrderedDict
from contextlib import contextmanager
from dataclasses import dataclass
from typing import NamedTuple

from . import choices as CH
from . import records as RM
from . import span as SP
from . import walk as WK
from .records import FARSH_FEATURE, Rule, Word, map_cluster
from .signs import spine
from .sources import load_yaml
from .statements import DIR
from .text import clusters
from .write import write

__all__ = ["Mushaf", "Word", "Rule", "Prepared", "Occ", "Occs", "tied", "parse_ref", "span", "hafs_text",
           "FARSH_FEATURE", "HIDE", "hidden"]

parse_ref = SP.parse_ref
hafs_text = SP.hafs_text
FARSH_SOURCES = ("books",)
EDITIONS = ("sughra",)


def span(rawi: str, ref: str) -> list[str]:
    """The rāwī's slots in the reference, in order."""
    return list(SP.span(rawi, ref))


class Prepared(NamedTuple):
    """What `Mushaf.prepare` returns (a 7-tuple)."""
    slots: list
    words: list
    stop: str | None
    sub: dict
    farsh: dict
    occs: list
    avail: dict


@dataclass
class Occ:
    """One site of a choice key in the span (choices.Site), in the shape render/ reads: `cat` the
    category (statements.Answer.base), `word` its slot, `nxt` the slot after it, `key` the choice key where it is not the
    category (`cat@slot`), `base` the key it is tied to (the relation's tie) or None."""
    cat: str
    word: str
    nxt: str | None = None
    key: str | None = None
    base: str | None = None


class Occs(list):
    """`prepare`'s occurrences: a list of Occ with the span's ties (`tied`: key → the key it follows)."""
    tied: dict = {}


def tied(occs, avail: dict) -> dict[str, str]:
    """{key: the key it follows} over `avail` : the ties `prepare` read from the relation."""
    t = getattr(occs, "tied", None)
    if t is None:   # (a plain list of occurrences)
        return {o.cat: o.base for o in occs if o.base and not o.key and o.cat in avail and o.base in avail
                and set(avail[o.cat]) == set(avail[o.base])}
    return {k: p for k, p in t.items() if k in avail and p in avail}


# --- HIDE: keys new in the model kept out of choices() ----------------------------------------------------------------

def _hits_on(C, i: int, rules, near=(0,), touched: bool = False) -> bool:
    want = {i + d for d in near}
    return any(h.rule in rules and (h.word in want or h.word + h.ask in want
                                    or (touched and any(w in want for w, _ in h.touched)))
               and (not touched or h.touched) for h in C.hits)


def _at_stop(C, s) -> bool:
    """A munfaṣil on the stop word: the madd before the next āyah's hamzah read as a stop (no munfaṣil site is offered
    at a stop)."""
    return s.stop


def _hamzatayn_seam(C, s) -> bool:
    """A munfaṣil left by the second hamzah across words (hamzatayn_kal), where a muttaṣil is offered: the site
    is the segment the rule touched (the madd letter its dropped hamzah leaves at the word's end: 7:34:5). Not another
    munfaṣil of the word or the word before, which is offered as well: the inner munfaṣil of the hāʾ al-tanbīh
    (25:17:12) or of the vocative (27:29:2), a ṣilah before the seam's word (46:32:13)."""
    return any(h.rule == "hamzatayn_kal" and (s.i, s.seg) in h.touched for h in C.hits)


# the conditions on a site that keys.yaml `hidden` names
HIDDEN_WHEN = {"stop": _at_stop, "hamzatayn_kal": _hamzatayn_seam}
# key (statements.Answer.base) → [(case, condition on a site)], from keys.yaml `hidden`: a multi-valued key whose every
# site meets one of its conditions is hidden from choices() (module docstring)
HIDE = {k: [(f"{k}:{c}", HIDDEN_WHEN[c]) for c in v["hidden"]]
        for k, v in (load_yaml(DIR / "keys.yaml") or {}).items() if v.get("hidden")}


def hidden(C) -> dict[str, str]:
    """{key: case} of the keys `choices()` hides for the span's Choices `C` (HIDE)."""
    out = {}
    by_key: dict[str, list] = {}
    for s in C.sites:
        by_key.setdefault(s.answer.key, []).append(s)
    for k, sites in by_key.items():
        conds = HIDE.get(sites[0].answer.base)
        if not conds or k not in C.avail or len(C.avail[k]) < 2 or k in C.tied:
            continue
        cases = []
        for s in sites:
            c = next((name for name, f in conds if f(C, s)), None)
            if c is None:
                break
            cases.append(c)
        else:
            out[k] = cases[0] if len(set(cases)) == 1 else "+".join(sorted(set(cases)))
    return out


# --- the facade -------------------------------------------------------------------------------------------------------

@contextmanager
def _no_gc():
    """The cyclic garbage collector paused for one run of the rules (it allocates many short-lived objects that hold no
    cycle; the collector's passes over the caches cost a fifth of a run). Restored as it was, also on an exception."""
    was = gc.isenabled()
    gc.disable()
    try:
        yield
    finally:
        if was:
            gc.enable()


_ATOMS = (str, int, float, bool, type(None))


def _dc(x):
    """copy.deepcopy for the plain data a Word holds (str, numbers, lists, dicts, tuples); anything else deepcopied."""
    t = type(x)
    if t in _ATOMS:
        return x
    if t is list:
        return [_dc(y) for y in x]
    if t is dict:
        return {_dc(k): _dc(v) for k, v in x.items()}
    if t is tuple:
        return tuple(_dc(y) for y in x)
    return copy.deepcopy(x)


def _copy_rule(r: Rule) -> Rule:
    return Rule(r.cat, r.table, _dc(r.case), _dc(r.wujuh), _dc(r.chosen), _dc(r.text_visible), _dc(r.at), _dc(r.feature))


def _copy_word(w: Word) -> Word:
    """A copy of a run's Word that shares nothing a caller could change with the cached run (`read` hands these out)."""
    return Word(w.slot, w.hafs, w.text, _dc(w.farsh), [_copy_rule(r) for r in w.rules], _dc(w.stop), _dc(w.waqf),
                _dc(w.tahrir), w.source, _dc(w.wanted))


def _unmark(w: Word, before, P) -> None:
    """A word of `read` without marks: every rule's `at` emptied but a farsh feature's, which in the stop form is the
    letter in the word before it (`before()`: the word written after strata a-e); the marks move to the stop form only
    with `marks`."""
    for r in w.rules:
        if r.cat != FARSH_FEATURE:
            r.at = []
        elif w.waqf is not None and w.text is not None:
            g = P.sub[w.slot][2]
            r.at = [{"slot": w.slot, "clusters": [map_cluster(clusters(g["text"]), clusters(before()), g["feature"]["at"])]}]


def _key(rawi, ref, stop, choice) -> tuple:
    return rawi, ref, stop, tuple(sorted((k, str(v)) for k, v in (choice or {}).items()))


class Mushaf:
    """The call surface over the model (module docstring)."""

    CACHE = 16
    WALKS = 2   # (a walk keeps every word's state at every stratum: a long sūrah's is tens of MB)

    def __init__(self, edition: str = "sughra", options=(), farsh: str = "books"):
        if edition not in EDITIONS or tuple(options) or farsh not in FARSH_SOURCES:
            raise ValueError(f"the model reads edition {EDITIONS[0]!r}, no options, farsh {FARSH_SOURCES[0]!r} only; "
                             f"asked edition={edition!r}, options={tuple(options)!r}, farsh={farsh!r}")
        self.edition, self.options, self.source = edition, tuple(options), farsh
        self._runs: OrderedDict = OrderedDict()
        self._ofs: OrderedDict = OrderedDict()
        self._walks: OrderedDict = OrderedDict()
        self.fast = True   # `read` of a choice from the default reading's walk (`switched`); False: always `read_whole`

    # -- caches --------------------------------------------------------------------------------------------------------
    def _put(self, cache: OrderedDict, k, v):
        cache[k] = v
        cache.move_to_end(k)
        while len(cache) > self.CACHE:
            cache.popitem(last=False)
        return v

    def run(self, rawi: str, ref: str, choice: dict | None = None, stop: bool | None = None,
            marks: bool = True) -> RM.Run:
        """The model's run of the reading (records.run_records), cached; raises as Mushaf.read. Callers must not change
        it (`read` hands out copies). `marks` False: a run without the marks (records.run_records), or a cached one with."""
        choice = self._unhidden(rawi, ref, stop, choice)
        k = _key(rawi, ref, stop, choice)
        for kk in ((k, True), (k, False)) if not marks else ((k, True),):
            if kk in self._runs:
                self._runs.move_to_end(kk)
                return self._runs[kk]
        with _no_gc():
            # (the default reading without marks keeps its steps: they are its walk, which `walk` would run again)
            R = self._put(self._runs, (k, marks), RM.run_records(rawi, ref, choice, stop, marks, walk=self.fast))
        if R.walk is not None:
            self._put_walk((rawi, ref, stop), R.walk)
            R.walk = None
        fk = _key(rawi, ref, stop, {c: v for c, v in choice.items() if c.startswith("farsh:")})
        if fk not in self._ofs:
            self._put(self._ofs, fk, R.choices)
        return R

    def _unhidden(self, rawi: str, ref: str, stop, choice: dict | None) -> dict:
        """`choice` without the keys HIDE hides in the span (a key the span does not have is ignored)."""
        choice = dict(choice or {})
        if not any(k.split("@")[0] in HIDE for k in choice):
            return choice
        h = hidden(self.choices_of(rawi, ref, stop, choice))
        return {k: v for k, v in choice.items() if k not in h}

    def choices_of(self, rawi: str, ref: str, stop: bool | None = None, choice: dict | None = None) -> CH.Choices:
        """The passage's Choices (choices.of) under the `farsh:` part of `choice`, cached."""
        fc = {c: v for c, v in (choice or {}).items() if c.startswith("farsh:")}
        k = _key(rawi, ref, stop, fc)
        if k in self._ofs:
            self._ofs.move_to_end(k)
            return self._ofs[k]
        try:   # (the default reading's run gives the same Choices; read will want it next: render.pack's order)
            return self.run(rawi, ref, fc, stop).choices
        except ValueError:
            if k in self._ofs:
                return self._ofs[k]
            with _no_gc():
                return self._put(self._ofs, k, CH.of(rawi, ref, stop, fc))

    # -- the calls -----------------------------------------------------------------------------------------------------
    def read(self, rawi: str, ref: str, choice: dict | None = None, stop: bool | None = None,
             marks: bool = False) -> list[Word]:
        """One reading of the span: per word its text and the records that made it (Mushaf.read). Without marks, a
        choice is read by `switched` over the default reading (the same words, word for word:
        tests/test_model_incremental.py), a `farsh:` one where it changes only its words' text; otherwise, and with
        `fast` off, `read_whole`."""
        if self.fast and choice and not marks:
            ch = self._unhidden(rawi, ref, stop, choice)
            if ch and (not any(k.startswith("farsh:") for k in ch) or self._farsh_walks(rawi, ref, stop, ch)):
                new = {w.slot: w for w in self.switched(rawi, ref, ch, stop)}
                return [new.get(w.slot, w) for w in self.read_whole(rawi, ref, None, stop)]
        return self.read_whole(rawi, ref, choice, stop, marks)

    def read_whole(self, rawi: str, ref: str, choice: dict | None = None, stop: bool | None = None,
                   marks: bool = False) -> list[Word]:
        """`read` by the full pass: every rule on every word under the choice (records.run_records), the reference the
        fast path is held to."""
        R = self.run(rawi, ref, choice, stop, marks)
        out = [_copy_word(w) for w in R.words]
        if not marks:
            sg = spine()
            for i, w in enumerate(out):
                _unmark(w, lambda i=i, w=w: write(R.before[i], sg.get(w.slot)), R.span)
        return out

    def switched(self, rawi: str, ref: str, choice: dict, stop: bool | None = None) -> list[Word]:
        """The words of `read(rawi, ref, choice, stop)` (marks off) that may differ from the default reading's, in
        order: every word it does not list is the default reading's, as `read` gives it. Computed from the default
        reading's walk (walk.py), re-running only the rules a changed value reaches; a `farsh:` choice the same way
        where it changes only the text of its words (the replay starts from them, and its Choices are taken from the
        walk), otherwise (other slots, another stop) it is read whole (every word listed). Raises as `read`."""
        choice = self._unhidden(rawi, ref, stop, choice)
        try:
            W = self.walk(rawi, ref, stop)
        except ValueError:   # (the default reading is refused: no walk; the choice may still be read)
            return self.read_whole(rawi, ref, choice, stop)
        farsh = {k: v for k, v in choice.items() if k.startswith("farsh:")}
        fs = None
        if farsh:   # (the words the farsh choice gives another text start the replay; its Choices from the walk too)
            got = W.farsh_span(farsh)
            if got is None:   # (other slots or another stop: read whole)
                return self.read_whole(rawi, ref, choice, stop)
            P, start = got
            fk = RM._of_key(rawi, ref, stop, farsh)
            if fk not in RM._OFS:
                with _no_gc():
                    C = W.farsh_choices(P, farsh, start)
                RM._memo(RM._OFS, fk, lambda: C)
            fs = P, start, RM._choices(rawi, ref, stop, farsh)
        P = W.P if fs is None else fs[0]
        out = []
        for i, (w, bt) in sorted(W.switched(choice, fs).items()):
            w = _copy_word(w)
            _unmark(w, lambda bt=bt: bt, P)
            out.append(w)
        return out

    def _farsh_walks(self, rawi: str, ref: str, stop, choice: dict) -> bool:
        """Whether `switched` reads this choice with `farsh:` keys over the walk (the default reading is not refused, and
        the span under the choice has the walk's slots and stop)."""
        try:
            W = self.walk(rawi, ref, stop)
        except ValueError:
            return False
        return W.farsh_span({k: v for k, v in choice.items() if k.startswith("farsh:")}) is not None

    def walk(self, rawi: str, ref: str, stop: bool | None = None) -> "WK.Walk":
        """The default reading's walk (walk.Walk), cached (the last WALKS)."""
        k = (rawi, ref, stop)
        if k in self._walks:
            self._walks.move_to_end(k)
            return self._walks[k]
        with _no_gc():
            W = WK.Walk(rawi, ref, stop, self.choices_of(rawi, ref, stop))
        return self._put_walk(k, W)

    def _put_walk(self, k, W):
        self._walks[k] = W
        self._walks.move_to_end(k)
        while len(self._walks) > self.WALKS:
            self._walks.popitem(last=False)
        return W

    def prepare(self, rawi: str, ref: str, stop: bool | None = None, choice: dict | None = None) -> Prepared:
        """`read`'s first half: the span's slots and words, the stop, the farsh texts and options, the sites of its choice
        keys and each key's values with their cites (Mushaf.prepare; `occs` as the module docstring says)."""
        C = self.choices_of(rawi, ref, stop, choice)
        P = C.span
        h = hidden(C)
        occs = Occs()
        occs.tied = {k: p for k, p in C.tied.items() if k not in h and p not in h}
        for s in C.sites:
            a = s.answer
            if a.key in h:
                continue
            occs.append(Occ(a.base, P.all[s.i], P.all[s.i + 1] if s.i + 1 < len(P.all) else None,
                            a.key if a.key != a.base else None, C.tied.get(a.key)))
        return Prepared(list(P.slots), list(P.texts), P.stop, dict(P.sub), dict(P.farsh), occs,
                        {k: {v: list(c) for v, c in vs.items()} for k, vs in C.avail.items() if k not in h})

    def choices(self, rawi: str, ref: str, stop: bool | None = None) -> dict[str, dict]:
        """key → {value: cites} for the span's untied keys (less HIDE's), `farsh:<slot>` → {text: options}, and `waqf` →
        {label: cites} where the stop word has more than one form (Mushaf.choices)."""
        C = self.choices_of(rawi, ref, stop)
        out = C.choices()
        for k in hidden(C):
            out.pop(k, None)
        return out

    def farsh_texts(self, rawi: str, slot: str) -> dict[str, list[str]]:
        """The rāwī's farsh readings at the slot: group key → the options it realises (Mushaf.farsh_texts)."""
        return SP.texts(rawi, slot)

    def stop_word(self, rawi: str, ref: str, stop: bool | None = None) -> str | None:
        """The span's stop word as the default reading reads it, before its stop form; None where there is no stop form
        to choose (Mushaf.stop_word)."""
        C = self.choices_of(rawi, ref, stop)
        w = C.span.stop_word
        if w is None or not C.stop_text:
            return None
        return write(C.stop_text, spine().get(w)) or None

    def switches(self, rawi: str, ref: str, stop: bool | None = None) -> "Switches":
        """`sw = m.switches(rawi, ref)`, then `sw(choice)` → {slot: text} for every slot whose text under the choice
        differs from the default reading's (Mushaf.switches)."""
        return Switches(self, rawi, ref, stop)

    @property
    def places(self) -> list[dict]:
        """data/statements/place_wujuh.yaml's place statements (Mushaf.places)."""
        return _places()


_PLACES: list = []


def _places() -> list[dict]:
    """One entry per place statement of data/statements/place_wujuh.yaml: {rawi, category, word, wujuh, elsewhere,
    cite}, `elsewhere` the values of the file's statement for the rest of the category (kind `elsewhere`), `cite` the
    statement's pages joined (None where it has none)."""
    if not _PLACES:
        sts = load_yaml(DIR / "place_wujuh.yaml") or []
        rest = {(s["rule"], r): v for s in sts if s.get("kind") == "elsewhere" for r, v in s["values"].items()}
        for s in sts:
            if s.get("kind") != "place":
                continue
            for r, v in s["values"].items():
                for w in s["where"]["place"]:
                    _PLACES.append({"rawi": r, "category": s["rule"], "word": w, "wujuh": list(v),
                                    "elsewhere": list(rest.get((s["rule"], r), v)), "cite": ", ".join(s.get("cite") or []) or None})
    return _PLACES


class Switches:
    """Mushaf.switches: the default reading's texts, and a choice's reading compared with them."""

    def __init__(self, m: Mushaf, rawi: str, ref: str, stop: bool | None):
        self.m, self.rawi, self.ref, self.stop = m, rawi, ref, stop
        self.default = {w.slot: w.text for w in m.read(rawi, ref, stop=stop)}

    def __call__(self, choice: dict) -> dict[str, str | None]:
        ws = self.m.switched(self.rawi, self.ref, dict(choice), stop=self.stop)
        return {w.slot: w.text for w in ws if w.text != self.default.get(w.slot)}
