"""Fill al-Futūḥ's rows with their readers, by the engine (STATUS, Decisions: al-Futūḥ's labels).

    python3 -m checks.futuh.fill --surah 7 [--show N]

al-Futūḥ's jamʿ labels don't name everyone a row holds ("قالون واندرج من اندرج: بالتوسط",
"الجميع عدا من سيأتي", unlisted readers). Eisa's rulings (2026-11-29):
  1. a rāwī is in every row one of his wujūh (uṣūl + farsh) reproduces, text and stated features;
  2. a rāwī the box doesn't list goes into the row his wujūh reproduce (none: "fits no row");
  3. "الجميع عدا من سيأتي" leaves out the later rows' readers only for the wajh those rows give.

For each piece (segment) and each rāwī the engine (mushaf_data.api's tables, kubrā edition, so
every wajh al-Futūḥ may print; pinned to the old engine at stage 4, 2026-12-10: the model reads the sughrā only, and
this check reads `_occs`-level wujūh through the old engine's own calls; STATUS.md, stage 5) generates every combination of his wujūh over each row's words. He
fits a row when one combination prints the row's text and carries the features its label states
(readings.row_features: madd degree, sakt, imālah…). A reading that another row surely naming him
already gives (text and stated features) doesn't also put him in this row (ruling 3).

Farsh comes from al-Futūḥ alone (checks.futuh.footnotes): at a farsh place the rāwī's printed word
must be his farsh (compared with uṣūl folded, as checks.futuh.farsh_text compares), from the
footnote's group for him (its bracketed word, or what the rows that surely name its readers print,
or the muṣḥaf's word for the group Ḥafṣ is in) and from the rows that surely name him. A rāwī whose
farsh at a place is unknown, or only possibly known (صحاب / صحبة, the Durrah three), may be in a
row there but isn't surely in it (`maybe`).

Bounds: the readers a row surely names (ruwat, ruwat_min) are in it; a row that names its readers
exactly (no اندرج, no الجميع, no madd group) takes nobody else except the unlisted readers (no
row quoting any of its words surely names them). Consecutive segments quoting the same words are
one box (the extractor cuts a box at a page).
A named reader who doesn't fit is reported (`named_unfit`: an engine or farsh gap), and so are rows
nobody fills and rāwīs who fit no row of their box. Nothing is guessed: those stay reported.
"""
from __future__ import annotations

import argparse
import re
import itertools
import json
from collections import Counter, defaultdict
from dataclasses import dataclass, field
from functools import lru_cache

from mushaf_data.api import Mushaf, tied
from mushaf_data.generate import CHOICE_FEATURES, PAUSE_SIGNS, TEXT_CATS, WAQF_RAWI
from mushaf_data.constraints import allowed
from mushaf_data.ruwat import RUWAT
from mushaf_data.spine import words
from mushaf_data.usul import FEATURE_ONLY, WUJUH, apply
from mushaf_data.waqf import forms as waqf_forms

from .farsh_text import same as farsh_same
from .learn import same as text_same
from .readings import row_features, sakt_print

ALL = frozenset(RUWAT)


@lru_cache(maxsize=1)
def engine() -> Mushaf:
    return Mushaf(edition="kubra")


@lru_cache(maxsize=1)
def order() -> tuple[list[str], dict[str, int]]:
    w = list(words())
    return w, {s: k for k, s in enumerate(w)}


def contiguous(slots) -> list[str]:
    """The Ḥafṣ words from the first slot to the last (a row's words, gaps filled)."""
    ws, ix = order()
    ks = sorted(ix[s] for s in slots if s in ix)
    return ws[ks[0]: ks[-1] + 1] if ks else []


def contexts(span: list[str], text: dict[str, str]):
    """(words, stop) for each way the span may be read: it stops at an āyah's end; at a pause sign
    it may stop or go on; otherwise it goes on into the next word (context only)."""
    ws, ix = order()
    hafs = words()
    k = ix[span[-1]]
    nxt = ws[k + 1] if k + 1 < len(ws) else None
    own = [(s, text[s]) for s in span]
    if nxt is None or nxt.split(":")[:2] != span[-1].split(":")[:2]:
        return [(own, span[-1])]
    out = [(own + [(nxt, text.get(nxt, hafs[nxt]))], None)]
    if PAUSE_SIGNS & set(hafs[span[-1]]):
        out.append((own, span[-1]))
    return out


@lru_cache(maxsize=200_000)
def readings(rawi: str, span: tuple[str, ...], base: tuple[tuple[str, str], ...] = ()) -> list[tuple[dict, dict, dict]]:
    """Every (choice, text, features) the rāwī's wujūh give for the span: `text` slot → word,
    `features` feature category → his wujūh there (not enumerated: the text doesn't show them).
    `base`: (slot, word) his farsh puts in place of Ḥafṣ's before the uṣūl."""
    m = engine()
    hafs = words()
    text = {**hafs, **dict(base)}
    out = []
    seen = set()
    for ws, stop in contexts(list(span), text):
        occs = m._occs(rawi, ws, stop)
        avail: dict[str, dict] = {}
        for o in occs:
            if o.cat in TEXT_CATS or o.cat in CHOICE_FEATURES or o.cat in FEATURE_ONLY:
                m._key(rawi, o)
                avail.setdefault(o.key or o.cat, m._wujuh(rawi, o.cat, o.word))
        tie = tied(occs, avail)
        if "silah_mim_hamza" in avail and "silah_mim" in avail and set(avail["silah_mim_hamza"]) == set(avail["silah_mim"]):
            tie["silah_mim_hamza"] = "silah_mim"
        cat_of = {(o.key or o.cat): o.cat for o in occs}
        free = [k for k in avail if k not in tie]
        textk = [k for k in free if cat_of.get(k, k) not in FEATURE_ONLY]
        feats = {k: list(avail[k]) for k in free if cat_of.get(k, k) in FEATURE_ONLY}
        for combo in itertools.product(*[list(avail[k]) for k in textk]):
            ch = dict(zip(textk, combo))
            for c, p in tie.items():
                if p in ch:
                    ch[c] = ch[p]
            if not allowed(rawi, ch, m.constraints):
                continue
            txt = apply(ws, occs, ch)
            txt = {s: txt[s] for s in span}
            alts = [txt]
            if stop and rawi in WAQF_RAWI:
                fs = waqf_forms(txt[stop], rawi)
                if fs:
                    alts = [{**txt, stop: f} for _, f in fs]
            for t in alts:
                key = (tuple(sorted(ch.items())), tuple(t.values()), stop)
                if key in seen:
                    continue
                seen.add(key)
                out.append(({**ch, "_stop": stop}, t, feats))
    return out


# --- farsh from al-Futūḥ ------------------------------------------------------------------------

@dataclass
class Farsh:
    """One sūrah's farsh places from al-Futūḥ (footnotes and rows): slot → rāwī → (texts, sure)."""
    texts: dict[str, dict[str, set[str]]] = field(default_factory=lambda: defaultdict(lambda: defaultdict(set)))
    maybe: dict[str, set[str]] = field(default_factory=lambda: defaultdict(set))  # slot → ruwāt only possibly known
    base: dict[str, dict[str, str]] = field(default_factory=lambda: defaultdict(dict))  # slot → rāwī → the bracketed word
    places: set[str] = field(default_factory=set)
    hafs_group: dict[str, set[str]] = field(default_factory=lambda: defaultdict(set))  # slot → ruwāt grouped with Ḥafṣ
    groups: dict[str, list] = field(default_factory=lambda: defaultdict(list))  # slot → [(readers, words)] per footnote group
    clean: dict[str, dict[str, set[str]]] = field(default_factory=lambda: defaultdict(lambda: defaultdict(set)))
    # slot → rāwī → his group's words without anyone's uṣūl: the bracketed word, Ḥafṣ's word
    conflicts: list[dict] = field(default_factory=list)

    def of(self, rawi: str, slot: str) -> tuple[set[str] | None, bool]:
        """(his farsh texts at the slot or None if unknown, whether surely his)."""
        t = self.texts.get(slot, {}).get(rawi)
        return (set(t) if t else None), rawi not in self.maybe.get(slot, set())


def sure_of(r) -> set[str]:
    """The readers a row surely names (ruwat, else ruwat_min; a reader in it only by a wajh after
    عدا is not sure)."""
    return set(r.ruwat or r.ruwat_min) - set(r.parse.get("excluded_maybe", []))


def printed_at(rows, slot: str, who: set[str]) -> set[str]:
    out = set()
    for r in rows:
        if sure_of(r) & who:
            for w in r.full or r.quoted:
                if w.id == slot:
                    out.update(w.alts or [w.t])
    return out


def _dist(a: str, b: str) -> int:
    """Edit distance over code points."""
    prev = list(range(len(b) + 1))
    for i, ca in enumerate(a, 1):
        cur = [i]
        for j, cb in enumerate(b, 1):
            cur.append(min(prev[j] + 1, cur[j - 1] + 1, prev[j - 1] + (ca != cb)))
        prev = cur
    return prev[-1]


def word_for(hafs_word: str, g: dict, n_places: int) -> str | None:
    """The group's bracketed word for this place: the one bracket of a one-place entry, else the
    bracket whose letters are this place's (one letter off at most)."""
    from .footnotes import _near, _near_key
    ws = [w for w in (g.get("words") or ([g["word"]] if g.get("word") else [])) if len(w.split()) == 1]
    if n_places == 1 and len(ws) == 1:
        return ws[0]
    hit = [w for w in ws if _near(_near_key(w), _near_key(hafs_word))]
    return hit[0] if len(hit) == 1 else None


def build_farsh(surah: int, rows, entries=None) -> Farsh:
    from . import footnotes as F
    hafs = words()
    if entries is None:
        entries, _ = F.entries(surah, rows)
    by_slot = defaultdict(list)
    for r in rows:
        for w in r.full or r.quoted:
            if w.id:
                by_slot[w.id].append(r)
    fa = Farsh()
    # footnote items per place: two items on one word are two aspects of it (تحسبن: the tāʾ, the sīn)
    n_items = defaultdict(int)
    for e in entries:
        if e["source"] == "footnote":
            for s in e["place"]:
                n_items[s] += 1
    per_item = defaultdict(lambda: defaultdict(list))  # slot → rāwī → [his group's words, per item]
    for e in entries:
        for s in e["place"]:
            fa.places.add(s)
            rs = by_slot.get(s, [])
            one = n_items[s] <= 1
            for g in e["groups"]:
                readers = set(g["readers"]) | set(g.get("maybe", []))
                if e["source"] == "row":
                    for x in readers:
                        fa.texts[s][x] |= set(g["printed"].get(s, []))
                    continue
                # the group's word: its bracket, what rows surely naming its readers print, and the
                # muṣḥaf's word for Ḥafṣ's group (one item only: an aspect's group shares one aspect)
                t = set()
                v = word_for(hafs[s], g, len(e["place"])) if one else None
                pr = printed_at(rs, s, set(g["readers"]) or readers)
                if v and pr and not any(farsh_same(v, p, True) for p in pr):
                    # the bracket against the rows that surely name its readers (5:41 v1 p570: the
                    # rest's bracket repeats Nāfiʿ's word, its own words and the rows say otherwise)
                    fa.conflicts.append({"slot": s, "cite": e["cite"], "bracket": v, "rows": sorted(pr)})
                    v = None
                if v:
                    t.add(v)
                    for x in readers:
                        fa.base[s][x] = v
                        fa.clean[s][x].add(v)
                t |= pr  # (a carried entry's groups hold only `maybe` readers)
                if one and "hafs" in readers and not v:  # (a group with its own bracketed word reads that)
                    t.add(hafs[s])
                    fa.hafs_group[s] |= readers
                    for x in readers:
                        fa.clean[s][x].add(hafs[s])
                elif one and not v and pr:
                    # no word of its own: the print of a member closest to Ḥafṣ's word (fewest uṣūl
                    # of his on it), which the engine reads with each rāwī's own uṣūl
                    b0 = min(sorted(pr), key=lambda p: _dist(p, hafs[s]))
                    for x in readers:
                        fa.base[s].setdefault(x, b0)
                        fa.clean[s][x].add(b0)
                for x in readers:
                    per_item[s][x].append(t)
                fa.groups[s].append((readers, t))
                for x in g.get("maybe", []):
                    fa.maybe[s].add(x)
    for s, per in per_item.items():
        for x, sets in per.items():
            # his words are those every item's group of his prints (uṣūl folded)
            keep = {t for t in sets[0] if all(any(farsh_same(t, u, True) for u in o) for o in sets[1:])}
            if not keep and len(sets) > 1:
                fa.conflicts.append({"slot": s, "rawi": x})
                keep = set().union(*sets)
            fa.texts[s][x] |= keep
    # rows that surely name a rāwī at a place: his printed word there
    for s in list(fa.places):
        for r in by_slot.get(s, []):
            for x in sure_of(r):
                for w in r.full or r.quoted:
                    if w.id == s:
                        fa.texts[s][x].update(w.alts or [w.t])
    return fa


# --- filling ------------------------------------------------------------------------------------

def _features_ok(rawi: str, ch: dict, avail: dict, want: dict) -> bool:
    """The label's features hold on this reading: chosen text categories as stated, and a choice of
    the feature-only ones within what's stated that taḥrīr allows."""
    pick = {}
    for cat, wj in want.items():
        keys = [k for k in ch if k == cat or k.startswith(cat + "@")]
        if keys:
            if not all(ch[k] in wj for k in keys):
                return False
            continue
        keys = [k for k in avail if k == cat or k.startswith(cat + "@")]
        for k in keys:
            ok = [w for w in avail[k] if w in wj]
            if not ok:
                return False
            pick[k] = ok
    if not pick:
        return True
    keys = list(pick)
    return any(allowed(rawi, {**ch, **dict(zip(keys, c))}, engine().constraints) for c in itertools.product(*[pick[k] for k in keys]))


def _check(ws, txt: dict, here: dict, override: dict, sakt_row: bool, strict: bool = False) -> tuple[list[str], bool]:
    """(the row words a reading gets wrong, whether it leaned on a farsh text not surely his).
    `strict`: where the engine's word is his, only the engine's word (for ruling 3's test that
    another row gives this very reading).

    At a farsh place (`here`: slot → Place) the printed word must be one the rows surely print for
    him there, or the engine's word from his farsh base (the footnote's bracketed word, or Ḥafṣ's
    word for the group Ḥafṣ is in); only where neither is known, his group's words with uṣūl
    folded. Elsewhere: the engine's word, or `override` where the engine can't make his."""
    bad, unsure = [], False
    for k, w in enumerate(ws):
        last, first = k == len(ws) - 1, k == 0
        forms = w.alts or [w.t]
        g = txt.get(w.id)

        def eng():
            return g is not None and any(text_same(g, f, last, first) or (sakt_row and text_same(sakt_print(g), f, last, first)) for f in forms)

        pl = here.get(w.id)
        if pl is not None:
            ok = pl.base_ok and w.id not in override and eng()  # (an engine gap: his rows' forms only)
            if not ok and not (strict and pl.base_ok):
                ok = any(text_same(x, f, last, first) for x in pl.exact for f in forms)
            if not ok and not pl.exact and pl.group and not pl.base_ok:  # (a group on one aspect of the word only: يحسبن)
                ok = any(farsh_same(x, f, last) for x in pl.group for f in forms)
            if not ok and pl.unknown:
                # nothing gives his word here: any printed word may be his (not surely), except a
                # word of a footnote group he isn't in (2:261: his group's row is missing from the box)
                ok = not any(farsh_same(x, f, last) for x in pl.not_mine for f in forms)
            if not ok:
                bad.append(w.id)
            elif pl.unknown or not pl.sure:
                unsure = True
            continue
        if w.id in override:
            if not any(text_same(x, f, last, first) for x in override[w.id] for f in forms):
                bad.append(w.id)
            continue
        if not eng() and (strict or not any(text_same(x, f, last, first) for x in override.get("+" + w.id, ()) for f in forms)):
            bad.append(w.id)
    return bad, unsure


@dataclass
class Place:
    """What is known of one rāwī's farsh at one place of a box."""
    exact: set        # forms the box's rows surely naming him print there
    base_ok: bool     # the engine's word (from his farsh base) is his
    group: set        # his footnote group's words (other members' prints: uṣūl not his)
    sure: bool        # his group is known, not only possible (صحاب / صحبة)
    unknown: bool     # nothing states his farsh here
    not_mine: set = field(default_factory=set)  # words of the footnote groups he isn't in


def place_info(x: str, s: str, box_rows, fa: Farsh, gaps: dict | None = None) -> Place:
    exact = printed_at(box_rows, s, {x})
    if s in fa.places:
        group, sure = fa.of(x, s)
        base_ok = x in fa.base.get(s, {}) or x in fa.hafs_group.get(s, set())
        # compared with uṣūl folded: his group's own words where it has them, not other members' prints
        clean = set(fa.clean.get(s, {}).get(x, ()))
        others = set().union(*[t for rd, t in fa.groups.get(s, []) if x not in rd]) if fa.groups.get(s) else set()
        return Place(exact, base_ok, clean or group or set(), sure, not (group or exact or base_ok), others)
    # a farsh difference no entry states: his rows' forms (and the engine's other wujūh where it
    # makes those forms), else unknown
    return Place(exact, bool(exact) and s not in (gaps or {}), set(), True, not exact)


def fits(rawi: str, row, fa: Farsh, want: dict, override: dict | None = None, others=(),
         places: dict | None = None) -> tuple[bool, bool, list[str]]:
    """(fits, surely, the words where his best reading differs).

    - `surely` is False when a farsh place's text for him is unknown or only possibly his.
    - `override`: slot → the forms the box's rows surely give him there, used in place of the
      engine's word where the engine can't make them (an engine gap: the hāʾ of عليهم, the yāʾāt…).
    - `others`: [(row, features)] of the other rows that surely name him. A reading one of them
      already gives (its text and stated features) doesn't put him in this row too (ruling 3:
      "الجميع عدا من سيأتي" leaves out the later rows' readers for the wajh those rows give).
    - `places`: slot → (texts, sure) for this rāwī at the box's farsh places (default: fa's).
    """
    override = override or {}
    ws = [w for w in (row.full or row.quoted) if w.id in words()]
    if not ws:
        return False, False, ["no words"]
    span = tuple(contiguous([w.id for w in ws]))
    base = tuple(sorted((s, fa.base[s][rawi]) for s in span if rawi in fa.base.get(s, {})))
    if places is None:
        places = {w.id: place_info(rawi, w.id, [row], fa) for w in ws if w.id in fa.places}
    here = {w.id: places[w.id] for w in ws if w.id in places}
    oth = []
    for r2, want2 in others:
        ws2 = [w for w in (r2.full or r2.quoted) if w.id in words()]
        if ws2 and {w.id for w in ws2} <= set(span):
            oth.append((ws2, {w.id: places[w.id] for w in ws2 if w.id in places}, want2))
    sakt_row = want.get("sakt_al") == ["sakt"]
    unknown_used = False
    best = None
    for ch, txt, avail in readings(rawi, span, base):
        bad, unsure = _check(ws, txt, here, override, sakt_row)
        if bad:
            if best is None or len(bad) < len(best):
                best = bad
            continue
        if not _features_ok(rawi, ch, avail, want):
            best = best or ["features"]
            continue
        if any(not _check(ws2, txt, h2, override, w2.get("sakt_al") == ["sakt"], strict=True)[0] and _features_ok(rawi, ch, avail, w2)
               for ws2, h2, w2 in oth):
            best = best or ["given by another row"]
            continue
        if not unsure:
            return True, True, []
        unknown_used = True
    if unknown_used:
        return True, False, []
    return False, False, best or ["no reading"]


@dataclass
class Box:
    segment: str
    rows: list
    members: dict = field(default_factory=dict)   # row id → set (surely in)
    maybe: dict = field(default_factory=dict)     # row id → set (fits, farsh not surely his)
    named_unfit: dict = field(default_factory=dict)  # row id → {rāwī: words}
    unplaced: set = field(default_factory=set)
    empty: list = field(default_factory=list)
    gaps: dict = field(default_factory=dict)      # rāwī → slot → forms (engine_gaps)
    discovered: list = field(default_factory=list)  # farsh differences no entry states
    junction: bool = False
    why: dict = field(default_factory=dict)       # row id → {candidate: the words he doesn't fit}


def open_row(r) -> bool:
    """A label that doesn't name its readers exactly: اندرج من اندرج, الجميع …, a madd group."""
    return (not r.ruwat) or r.label.startswith("الجميع") or bool(r.parse.get("include_previous"))


def _row_span(r):
    ws = [w for w in (r.full or r.quoted) if w.id in words()]
    return ws, tuple(contiguous([w.id for w in ws]))


def engine_gaps(box_rows, fa: Farsh) -> dict[str, dict[str, set[str]]]:
    """rāwī → slot → forms: words where a row surely naming him prints a form none of his readings
    gives there (farsh places aside). There the box's sure forms stand in for the engine."""
    out: dict[str, dict[str, set[str]]] = defaultdict(lambda: defaultdict(set))
    made: dict[str, set[str]] = defaultdict(set)  # rāwī → slots where some sure form is made
    for r in box_rows:
        ws, span = _row_span(r)
        if not span:
            continue
        for x in sure_of(r):
            base = tuple(sorted((s, fa.base[s][x]) for s in span if x in fa.base.get(s, {})))
            gens = readings(x, span, base)
            for k, w in enumerate(ws):
                last, first = k == len(ws) - 1, k == 0
                forms = w.alts or [w.t]
                if not any(text_same(t.get(w.id, ""), f, last, first) for _, t, _ in gens for f in forms):
                    out[x][w.id].update(forms)
                else:
                    made[x].add(w.id)
    # where the engine makes one of his sure forms there, it knows the category: the others are
    # added to its words (a rendering it lacks: Qālūn's ṣilah with qaṣr before a hamzah), marked "+"
    for x, v in out.items():
        for sl in list(v):
            if sl in made[x]:
                v["+" + sl] = v.pop(sl)
    return out


_END = re.compile("[\u06d6-\u06dc\u06e2]*$")


def _sukun_only(a: str, b: str) -> bool:
    """Only the last vowel differs, against a sukūn or none: naql from the next word's hamzah
    (ٱسۡكُنَ), a stop, two sākins meeting. Not farsh; a case ending (وَصِيَّةٞ / وَصِيَّةٗ) is."""
    if not farsh_same(a, b, True):
        return False
    ends = [_END.sub("", x) for x in (a, b)]
    return any(not e or e[-1] in "\u0652\u06e1" or "\u0621" <= e[-1] <= "\u064a" for e in ends)


def discovered(box_rows, fa: Farsh) -> set[str]:
    """Slots where the box's rows print a farsh difference (uṣūl folded) that no entry states (a
    recurring farsh, وهو / وهۡو, has its footnote at one place only)."""
    forms = defaultdict(set)
    for r in box_rows:
        ws = [w for w in (r.full or r.quoted) if w.id]
        for k, w in enumerate(ws):
            if w.id not in fa.places:
                for f in w.alts or [w.t]:
                    forms[w.id].add((f, k == len(ws) - 1))
    out = set()
    for s, fs in forms.items():
        fs = list(fs)
        if any(not farsh_same(a, b, la or lb) and not _sukun_only(a, b)
               for i, (a, la) in enumerate(fs) for b, lb in fs[i + 1:]):
            out.add(s)
    return out


def fill_box(seg: str, box_rows, fa: Farsh, feats: dict) -> Box:
    b = Box(seg, box_rows)
    ids = [w.id for r in box_rows for w in r.full or r.quoted if w.id]
    if any(i.startswith("B:") for i in ids) or len({i.split(":")[0] for i in ids}) > 1:
        # the basmalah between two sūrahs: not in the engine; the rows keep the readers they name
        b.members = {r.id: sure_of(r) for r in box_rows}
        b.maybe = {r.id: set() for r in box_rows}
        b.junction = True
        return b
    gaps = engine_gaps(box_rows, fa)
    b.gaps = {x: dict(v) for x, v in gaps.items()}
    want = {r.id: feats.get(r.id, {}) for r in box_rows}
    found = discovered(box_rows, fa)
    b.discovered = sorted(found)
    box_slots = {w.id for r in box_rows for w in r.full or r.quoted if w.id}
    # a segment may hold several pieces: the rows quoting the same words are one box for ruling 2
    piece = {r.id: frozenset(w.id for w in (r.full or r.quoted) if w.id) for r in box_rows}
    near = {r.id: set().union(*(sure_of(o) for o in box_rows if piece[o.id] & piece[r.id])) for r in box_rows}
    for r in box_rows:
        sure = sure_of(r)
        excluded = set(r.parse.get("excluded", [])) if r.label.startswith("الجميع") and not r.parse.get("except_following") else set()
        unlisted = ALL - near[r.id]  # no row quoting any of the same words surely names him
        may = (ALL - excluded) if open_row(r) else (sure | unlisted)
        ins, mb, unfit = set(sure), set(), {}
        for x in sorted(may):
            others = [(o, want[o.id]) for o in box_rows if o is not r and x in sure_of(o)] if x not in sure else []
            pl = {s: place_info(x, s, box_rows, fa, gaps.get(x)) for s in box_slots if s in fa.places or s in found}
            ok, surely, why = fits(x, r, fa, want[r.id], gaps.get(x), others, pl)
            if ok and surely:
                ins.add(x)
            elif ok:
                (mb if x not in sure else ins).add(x)
            elif x in sure:
                unfit[x] = why
            else:
                b.why.setdefault(r.id, {})[x] = why
        b.members[r.id], b.maybe[r.id] = ins, mb - ins
        if unfit:
            b.named_unfit[r.id] = unfit
        if not ins and not mb:
            b.empty.append(r.id)
    # in no row: some word of the box that no row printing it holds him at
    held = defaultdict(set)
    for r in box_rows:
        for sl in piece[r.id]:
            held[sl] |= b.members[r.id] | b.maybe[r.id]
    for sl, who in held.items():
        b.unplaced |= set(ALL) - who
    return b


def carried(entries: list[dict], rows, prior: list[dict] = ()) -> list[dict]:
    """A footnote's groups at a one-word place, carried (as `maybe`) to the other places of the same
    Ḥafṣ word in these rows that no entry of their own covers: farsh the book states once and
    repeats without a footnote (وهو, بيوت…). Earlier places (`prior`, earlier sūrahs) carry too;
    the nearest earlier statement wins."""
    hafs = words()
    _, ix = order()
    stated = {s for e in entries for s in e["place"]}
    src = [e for e in list(prior) + list(entries) if e["source"] == "footnote" and len(e["place"]) == 1]
    by_word: dict[str, list[dict]] = defaultdict(list)
    for e in src:
        by_word[hafs[e["place"][0]]].append(e)
    out = []
    seen = set()
    for r in rows:
        for w in r.full or r.quoted:
            s = w.id
            if not s or s in stated or s in seen or s not in hafs or hafs[s] not in by_word:
                continue
            seen.add(s)
            before = [e for e in by_word[hafs[s]] if ix[e["place"][0]] < ix[s]]
            if not before:
                continue
            e = max(before, key=lambda e: ix[e["place"][0]])
            out.append({**e, "place": [s], "source": "footnote", "carried_from": e["place"][0],
                        "groups": [{**g, "readers": [], "maybe": sorted(set(g["readers"]) | set(g.get("maybe", [])))}
                                   for g in e["groups"]]})
    return out


MUTTASIL = {"إشباع المتصل": ["ishba"], "بإشباع  المتصل": ["ishba"], "توسط المتصل": ["tawassut"], "بتوسط  المتصل": ["tawassut"]}


def fill(surah: int, rows=None, entries=None, prior: list[dict] = ()) -> tuple[list[Box], Farsh]:
    """Fill one sūrah's boxes. `entries`: its farsh entries (checks.futuh.footnotes); `prior`: the
    footnote entries of earlier sūrahs (carried to later places of the same word)."""
    from .footnotes import entries as fn_entries, surah_rows
    rows = rows if rows is not None else surah_rows(surah)
    if entries is None:
        entries, _ = fn_entries(surah, rows)
    entries = list(entries) + carried(entries, rows, prior)
    fa = build_farsh(surah, rows, entries)
    dict_rows = [{"id": r.id, "label": r.label, "segment": r.segment,
                  "words": [{"id": w.id} for w in (r.full or r.quoted) if w.id]} for r in rows]
    feats = row_features(dict_rows, words())
    for r in rows:  # the muttaṣil's degree named as such (readings.LABEL reads only the bare words)
        for phrase, wj in MUTTASIL.items():
            if phrase in r.label:
                feats.setdefault(r.id, {})["muttasil"] = wj
                break
    segs = defaultdict(list)
    for r in rows:
        if "not-quran" in r.flags:
            continue
        segs[r.segment].append(r)
    # one box may be cut into two segments at a page (2:140, v1 pp146-147): consecutive segments
    # quoting the same words are one box
    boxes: list[tuple[str, list, set]] = []
    for sg, rs in segs.items():
        slots = {w.id for r in rs for w in r.full or r.quoted if w.id}
        if boxes and boxes[-1][2] & slots:
            boxes[-1][1].extend(rs)
            boxes[-1][2].update(slots)
        else:
            boxes.append((sg, list(rs), slots))
    return [fill_box(s, rs, fa, feats) for s, rs, _ in boxes], fa


def membership(boxes: list[Box]) -> dict[str, set[str]]:
    """row id → the ruwāt surely in it (for checks.futuh.farsh_text)."""
    return {rid: set(v) for b in boxes for rid, v in b.members.items()}


def summary(boxes: list[Box]) -> dict:
    c = Counter()
    for b in boxes:
        c["boxes"] += 1
        c["rows"] += len(b.rows)
        for r in b.rows:
            n0 = len(sure_of(r))
            c["named (sure) pairs"] += n0
            c["filled pairs"] += len(b.members[r.id]) - len(sure_of(r) & b.members[r.id])
            c["maybe pairs"] += len(b.maybe[r.id])
        for v in b.named_unfit.values():
            for why in v.values():
                c["named but unfit: " + ("features" if why == ["features"] else "text")] += 1
        c["discovered farsh slots"] += len(b.discovered)
        c["junction boxes (not filled)"] += b.junction
        c["engine-gap words (rāwī, slot)"] += sum(1 for v in b.gaps.values() for k in v if not k.startswith("+"))
        c["engine renderings added (rāwī, slot)"] += sum(1 for v in b.gaps.values() for k in v if k.startswith("+"))
        if len(b.rows) == 1:
            c["one-row boxes"] += 1
            c["rāwīs in no row, one-row boxes"] += len(b.unplaced)
            continue
        c["rows nobody fills"] += len(b.empty)
        c["rāwīs in no row (box)"] += len(b.unplaced)
    return dict(c)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--surah", type=int, nargs="*", default=[7])
    ap.add_argument("--show", type=int, default=0)
    a = ap.parse_args()
    for su in a.surah:
        boxes, _ = fill(su)
        print(f"sūrah {su}:", json.dumps(summary(boxes), ensure_ascii=False))
        n = 0
        for b in boxes:
            if n >= a.show:
                break
            if b.named_unfit or b.unplaced or b.empty:
                n += 1
                print(f"  {b.segment}: unfit {dict((k, sorted(v)) for k, v in b.named_unfit.items())} "
                      f"unplaced {sorted(b.unplaced)} empty {b.empty}")


if __name__ == "__main__":
    main()
