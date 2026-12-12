"""The new engine behind the old engine's call signature (docs/usul-model.md §8, step 6, stage 1): `Mushaf` here takes
the calls render/ and the pack build make on `mushaf_data.api.Mushaf` and answers them from the model (span.py,
choices.py, records.py). It imports nothing of `mushaf_data`; a test checks that. It is the default engine since
2026-12-10, picked by `render/engine.py`.

    m = Mushaf()                                   # edition "sughra", no options, farsh "books": the only ones modelled
    m.read(rawi, ref, choice=None, stop=None, marks=False)   # [Word], as Mushaf.read (records.run_records)
    m.prepare(rawi, ref, stop=None, choice=None)   # Prepared(slots, words, stop, sub, farsh, occs, avail)
    m.choices(rawi, ref, stop=None)                # key → {value: cites}; `farsh:<slot>`; `waqf` where it has >1 form
    m.farsh_texts(rawi, slot)                      # group key → the options it realises
    m.stop_word(rawi, ref, stop=None)              # the stop word as the default reading reads it, before its stop form
    m.switches(rawi, ref, stop=None)(choice)       # {slot: text} where the choice's reading differs from the default
    m.places                                       # data/place_wujuh.yaml's entries
    tied(occs, avail)                              # {key: the key it follows}, as mushaf_data.api.tied

**What each answer is.**

- `read`: the reading's words with their rule records (records.py; Word and Rule have the old fields). `marks` False
  gives each rule `at == []` but a farsh feature's (which the old engine always gives: the letter it sits on, in the
  word before its stop form), as the old engine does; the records are the same.
- `prepare`: the passage (span.py: `slots`, `words` the texts before the uṣūl with the context word, `stop`, `sub`,
  `farsh`) and the choices of its default reading under the `farsh:` part of `choice` (choices.of: `avail`, every key
  asked, one value or more, in the old order). `occs` is not the old engine's occurrences (the model has none): an
  `Occs` list of one `Occ` per site of a choice key (choices.Choices.sites: cat, word, nxt, key, base) that carries the
  relation's ties (`Occs.tied`); `tied(occs, avail)` reads them. An `Occ`'s `base` is the key it is tied to, so the old
  `mushaf_data.api.tied` gives the same ties from it where the tied key is a category.
- `choices`: choices.Choices.choices(): the untied keys of `avail`, the `farsh:` keys, `waqf` (its labels in the old
  order; each label's cites are the pages of its derivations, where the old engine names its module) — less the keys
  HIDE hides (below; so are `prepare`'s).
- `stop_word`: the stop word's segments after strata a-e of the default reading (choices.Choices.stop_text), written with
  the spine's signs; None where the rāwī chooses no stop form there (span.Span.stop_word).
- `switches`: the reading read again under the choice (the old Switches promises the same result as reading again; the
  model has no recorded walk), compared with the default reading.

**Not here** (no caller in render/ or the pack build): `count`, `who`, `explain`; the old engine's private methods
(`_occs`, `_context`, `_key`, `_wujuh`, `_resolve`, `_live`), which checks/ and the parity's oracle call; the kubrā
edition, options and al-Budūr's farsh table (`Mushaf(edition=..., options=..., farsh=...)` other than the default
raise ValueError: the model's choices and records read the sughrā statements and the books' farsh only).

**HIDE.** A key the model asks where the old engine shows none would be a new visible choice (§8: not in the swap). The
facade hides such a key where the span gives it more than one value and every site of it is one the old engine lacks
for a reason the model's own reading shows (`hidden`; each case with its condition in HIDE, counted and checked against
the old engine by tools/facade_parity.py): it is not in `choices()`, nor in `prepare`'s `avail` and `occs` (render.pack
lists a page's keys from `avail`), and a choice of it is ignored, as the old engine ignores a key the span lacks. The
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
from .records import FARSH_FEATURE, Rule, Word, map_cluster
from .signs import spine
from .sources import DATA, load_yaml
from .text import clusters
from .write import write

__all__ = ["Mushaf", "Word", "Rule", "Prepared", "Occ", "Occs", "tied", "parse_ref", "span", "hafs_text",
           "FARSH_FEATURE", "HIDE", "hidden"]

parse_ref = SP.parse_ref
hafs_text = SP.hafs_text
FARSH_SOURCES = ("books",)
EDITIONS = ("sughra",)


def span(rawi: str, ref: str) -> list[str]:
    """The rāwī's slots in the reference, in order (mushaf_data.api.span)."""
    return list(SP.span(rawi, ref))


class Prepared(NamedTuple):
    """What `Mushaf.prepare` returns (unpacks as the old 7-tuple)."""
    slots: list
    words: list
    stop: str | None
    sub: dict
    farsh: dict
    occs: list
    avail: dict


@dataclass
class Occ:
    """One site of a choice key in the span (choices.Site), in the shape render/ reads of an old occurrence: `cat` the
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
    """{key: the key it follows} over `avail` (mushaf_data.api.tied's answer): the ties `prepare` read from the relation."""
    t = getattr(occs, "tied", None)
    if t is None:   # (a plain list of occurrences: the old engine's formula)
        return {o.cat: o.base for o in occs if o.base and not o.key and o.cat in avail and o.base in avail
                and set(avail[o.cat]) == set(avail[o.base])}
    return {k: p for k, p in t.items() if k in avail and p in avail}


# --- HIDE: keys new in the model kept out of choices() ----------------------------------------------------------------

def _hits_on(C, i: int, rules, near=(0,), touched: bool = False) -> bool:
    want = {i + d for d in near}
    return any(h.rule in rules and (h.word in want or h.word + h.ask in want
                                    or (touched and any(w in want for w, _ in h.touched)))
               and (not touched or h.touched) for h in C.hits)


def _munfasil_stop(C, s) -> bool:
    """A munfaṣil on the stop word: the madd before the next āyah's hamzah read as a stop (the old engine has no munfaṣil
    occurrence at a stop)."""
    return s.stop


def _munfasil_seam(C, s) -> bool:
    """A munfaṣil left by the second hamzah across words (hamzatayn_kal), where the old engine has a muttaṣil: the site
    is the segment the rule touched (the madd letter its dropped hamzah leaves at the word's end: 7:34:5). Not another
    munfaṣil of the word or the word before, which the old engine has as well: the inner munfaṣil of the hāʾ al-tanbīh
    (25:17:12) or of the vocative (27:29:2), a ṣilah before the seam's word (46:32:13)."""
    return any(h.rule == "hamzatayn_kal" and (s.i, s.seg) in h.touched for h in C.hits)


# key (statements.Answer.base) → [(case, condition on a site)]: a multi-valued key whose every site meets one of its
# conditions is hidden from choices() (module docstring)
HIDE = {
    "munfasil": [("munfasil:stop", _munfasil_stop), ("munfasil:hamzatayn_kal", _munfasil_seam)],
}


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


def _key(rawi, ref, stop, choice) -> tuple:
    return rawi, ref, stop, tuple(sorted((k, str(v)) for k, v in (choice or {}).items()))


class Mushaf:
    """The old engine's call signature over the model (module docstring)."""

    CACHE = 16

    def __init__(self, edition: str = "sughra", options=(), farsh: str = "books"):
        if edition not in EDITIONS or tuple(options) or farsh not in FARSH_SOURCES:
            raise ValueError(f"the model reads edition {EDITIONS[0]!r}, no options, farsh {FARSH_SOURCES[0]!r} only; "
                             f"asked edition={edition!r}, options={tuple(options)!r}, farsh={farsh!r}")
        self.edition, self.options, self.source = edition, tuple(options), farsh
        self._runs: OrderedDict = OrderedDict()
        self._ofs: OrderedDict = OrderedDict()

    # -- caches --------------------------------------------------------------------------------------------------------
    def _put(self, cache: OrderedDict, k, v):
        cache[k] = v
        cache.move_to_end(k)
        while len(cache) > self.CACHE:
            cache.popitem(last=False)
        return v

    def run(self, rawi: str, ref: str, choice: dict | None = None, stop: bool | None = None) -> RM.Run:
        """The model's run of the reading (records.run_records), cached; raises as Mushaf.read. Callers must not change
        it (`read` hands out copies)."""
        choice = self._unhidden(rawi, ref, stop, choice)
        k = _key(rawi, ref, stop, choice)
        if k in self._runs:
            self._runs.move_to_end(k)
            return self._runs[k]
        with _no_gc():
            R = self._put(self._runs, k, RM.run_records(rawi, ref, choice, stop))
        fk = _key(rawi, ref, stop, {c: v for c, v in choice.items() if c.startswith("farsh:")})
        if fk not in self._ofs:
            self._put(self._ofs, fk, R.choices)
        return R

    def _unhidden(self, rawi: str, ref: str, stop, choice: dict | None) -> dict:
        """`choice` without the keys HIDE hides in the span (the old engine ignores a key the span does not have)."""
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
        """One reading of the span: per word its text and the records that made it (Mushaf.read)."""
        R = self.run(rawi, ref, choice, stop)
        out = [_copy_word(w) for w in R.words]
        if not marks:
            sg = spine()
            for i, w in enumerate(out):
                for r in w.rules:
                    if r.cat != FARSH_FEATURE:
                        r.at = []
                    elif w.waqf is not None and w.text is not None:   # (the feature's letter in the word before its
                        # stop form: the old engine moves the marks to the stop form only with `marks`)
                        before = write(R.before[i], sg.get(w.slot))
                        g = R.span.sub[w.slot][2]
                        r.at = [{"slot": w.slot, "clusters": [map_cluster(clusters(g["text"]), clusters(before),
                                                                          g["feature"]["at"])]}]
        return out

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
        """data/place_wujuh.yaml's entries (Mushaf.places)."""
        return _places()


_PLACES: list = []


def _places() -> list[dict]:
    if not _PLACES:
        _PLACES.extend(load_yaml(DATA / "place_wujuh.yaml") or [])
    return _PLACES


class Switches:
    """Mushaf.switches: the default reading's texts, and a choice's reading compared with them."""

    def __init__(self, m: Mushaf, rawi: str, ref: str, stop: bool | None):
        self.m, self.rawi, self.ref, self.stop = m, rawi, ref, stop
        self.default = {w.slot: w.text for w in m.read(rawi, ref, stop=stop)}

    def __call__(self, choice: dict) -> dict[str, str | None]:
        ws = self.m.read(self.rawi, self.ref, choice=dict(choice), stop=self.stop)
        return {w.slot: w.text for w in ws if w.text != self.default.get(w.slot)}
