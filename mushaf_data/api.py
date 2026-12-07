"""Retrieval over data/: the first cut of milestone 8 (resolve / enumerate / explain), to see whether
the way the data is stored serves the questions an app asks.

    m = Mushaf(edition="sughra", options=(), farsh="books")
    m.read("warsh", "2:1-5")          # one reading: per word its text, the choices behind it, cites
    m.choices("warsh", "2:1-20")      # the span's choices, one per category (the khulf convention)
    m.count("warsh", "2:1-20")        # how many readings those choices make (taḥrīr applied)
    m.explain("2:9:6")                # everything stored about one word, for every rāwī
    m.who("2:9:6")                    # the twenty grouped by reading at that word

    python3 -m mushaf_data.api warsh 2:1-5 [--explain 2:9:6] [--json]

A reading takes one wajh per category for the whole span (data/profiles.yaml's convention); `choice`
picks them, otherwise each category's first wajh (the book's preferred one) is taken. Farsh comes
from data/farsh_books (al-Wāfī and al-Īḍāḥ) or data/farsh (al-Budūr). A farsh option is stored as the
book's words for the reading; its text comes from data/farsh_text (books source), where every group has
letters and a reading the letters can't show carries a feature on one letter (ishmām, ikhtilās:
mushaf_data.farsh_features). The rāwī's uṣūl run on that text, and the feature comes back as a rule
(`cat` "farsh_feature", `at` its letter in the word as read), the shape a renderer reads uṣūl marks in.
Only a farsh word data/farsh_text doesn't cover (al-Budūr's source) has no text (`text: None`).
"""
from __future__ import annotations

import argparse
import itertools
import json
import math
import re
from bisect import bisect_left, bisect_right
from dataclasses import asdict, dataclass, field
from functools import lru_cache
from typing import NamedTuple

from . import yamlio

from . import usul_tables
from .cases import refine
from .constraints import PATH as CONSTRAINTS_PATH, allowed, at_stop
from .farsh_features import group_key
from .generate import CHOICE_FEATURES, TEXT_CATS, WAQF_HAMZ_CATS, WAQF_RAWI, book_gate
from .paths import DATA
from .profiles import PLACES as PLACES_PATH
from .ruwat import RUWAT
from .spine import _projection, projection, slot_data, wid, words
from .text import clusters
from .usul import FEATURE_ONLY, WUJUH, YA_IDAFA, Occ, apply, detect
from .cases import ELEVEN
from .waqf import forms as waqf_forms

# The count that places each rāwī's ruʾūs al-āy in the eleven sūrahs (wafi 146-149): Warsh the Madanī akhīr, Abū ʿAmr the
# Baṣrī, «والقول الأول أرجح وعليه العمل» (budur 203; ghayth-1 182); the other view, both by the Madanī awwal (al-Jaʿbarī after
# al-Dānī), is the second wajh where it changes a reading. Everyone else by the Kūfī: Ḥamzah and al-Kisāʾī «لا يخرجان عن
# أصولهما» (ghayth-1 182). The verse ends are data/counts.yaml's (mushaf_data.counts).
RAS_COUNT = {"warsh": ("madani2", "madani1"), "duri_abuamr": ("basri", "madani1"), "susi": ("basri", "madani1")}

FARSH_SOURCES = {"books": "farsh_books", "budur": "farsh"}
AYAH_END = re.compile("[۝]")


# --- references ---------------------------------------------------------------------------------

def parse_ref(ref: str) -> tuple[tuple[int, int], tuple[int, int | None]]:
    """"2" | "2:255" | "2:1-20" | "1:1-2:20" → ((sūrah, āyah), (sūrah, āyah or None for the end))."""
    a, _, b = ref.partition("-")
    s1, _, a1 = a.partition(":")
    start = (int(s1), int(a1) if a1 else 1)
    if not b:
        return start, (int(s1), int(a1) if a1 else None)
    if ":" in b:
        s2, a2 = b.split(":")
        return start, (int(s2), int(a2))
    return start, (int(s1), int(b))


def span(rawi: str, ref: str) -> list[str]:
    """The rāwī's slots in the reference, in order (his spine projection: added and empty slots)."""
    return list(_span(rawi, ref))


@lru_cache(maxsize=256)
def _span(rawi: str, ref: str) -> tuple[str, ...]:
    (s1, a1), (s2, a2) = parse_ref(ref)
    proj, keys, ordered = _keyed(rawi)
    if ordered:  # the slots whose (sūrah, āyah) is from (s1, a1) to (s2, a2), a2 None for the sūrah's end: one run of them
        return proj[bisect_left(keys, (s1, a1)):bisect_right(keys, (s2, a2 if a2 is not None else math.inf))]
    return tuple(s for s, (su, ay) in zip(proj, keys)
                 if not ((su, ay) < (s1, a1) or su > s2 or (su == s2 and a2 is not None and ay > a2)))


@lru_cache(maxsize=None)
def _keyed(rawi: str) -> tuple[tuple[str, ...], list[tuple[int, int]], bool]:
    """The rāwī's projection, each slot's (sūrah, āyah), and whether those are in order (once per rāwī: `_span` was
    reading the whole projection for every reference)."""
    proj = _projection(rawi)
    keys = [wid(s.rstrip("abcdefgh"))[:2] for s in proj]
    return proj, keys, all(a <= b for a, b in zip(keys, keys[1:]))


@lru_cache(maxsize=1)
def _added_text() -> dict[str, str]:
    return {a["id"]: a.get("text", {}).get("value", "") if isinstance(a.get("text"), dict) else a.get("text", "")
            for a in slot_data().get("added") or []}


@lru_cache(maxsize=1)
def _word_order() -> tuple[list[str], dict[str, int]]:
    """Ḥafṣ's word ids in order, and each one's position."""
    order = list(words())
    return order, {w: i for i, w in enumerate(order)}


def hafs_text(slot: str) -> str:
    return words().get(slot) or _added_text().get(slot, "")


# --- stored data, indexed by slot ---------------------------------------------------------------

@lru_cache(maxsize=2)
def farsh_index(source: str = "books") -> dict[str, list[dict]]:
    """slot → farsh entries at it (their `place` and `also`, and al-Budūr's `recurs`: the slots the
    books give "حيث وقع", stored when the table is built)."""
    out: dict[str, list[dict]] = {}
    rec = []
    for f in sorted((DATA / FARSH_SOURCES[source]).glob("*.yaml")):
        for e in yamlio.safe_load(f.read_text(encoding="utf-8")) or []:
            e = {**e, "file": f.name}
            rec.append(e)
            for w in dict.fromkeys(e["place"] + e.get("also", [])):
                out.setdefault(w, []).append(e)
    for e in rec:  # a recurring entry's other places, where no entry of their own stands
        for w in (e.get("recurs") or {}).get("slots") or []:
            if w not in out:
                out.setdefault(w, []).append(e)
    return out


@lru_cache(maxsize=1)
def text_index() -> dict[str, dict]:
    """slot → {hafs, groups: [{text, readers, khulf, base, from}]} (data/farsh_text: option text)."""
    out = {}
    for f in sorted((DATA / "farsh_text").glob("*.yaml")):
        out.update(yamlio.safe_load(f.read_text(encoding="utf-8")) or {})
    return out


@lru_cache(maxsize=1)
def tahrir_index() -> tuple[dict[str, list[dict]], dict[str, list[dict]]]:
    """(slot → al-Budūr's taḥrīr statements there, category → al-Ḍabbāʿ's rows about it)."""
    by_slot, by_cat = {}, {}
    p = DATA / "tahrir" / "budur.yaml"
    for e in (yamlio.safe_load(p.read_text(encoding="utf-8")) if p.exists() else None) or []:
        for w in e["place"]:
            by_slot.setdefault(w, []).append(e)
    p = DATA / "tahrir" / "dabba.yaml"
    for e in (yamlio.safe_load(p.read_text(encoding="utf-8")) if p.exists() else None) or []:
        for c in e["cats"]:
            by_cat.setdefault(c, []).append(e)
    return by_slot, by_cat


def options_for(entry: dict, rawi: str) -> list[dict]:
    """The rāwī's options at a farsh entry (more than one: a khulf, or one per aspect)."""
    return [o for o in entry["options"] if rawi in o["readers"]]


def tied(occs, avail: dict) -> dict[str, str]:
    """Finer table cases (mushaf_data.cases) read with the category they refine: where the span has
    both and the rāwī's wujūh are the same, one choice serves both (the khulf convention)."""
    return {o.cat: o.base for o in occs if o.base and not o.key and o.cat in avail and o.base in avail
            and set(avail[o.cat]) == set(avail[o.base])}


def _changed(ws, occs, ch) -> dict[int, list[dict]]:
    """id(occurrence) → where it changed the text: the engine's own `apply` run on the words around it
    with and without it, the clusters that differ there and also differ from the word before the
    uṣūl (so a rule that only blocks another, the ṣilah before a naql, marks nothing). Indices are in
    the text as read; a deleted cluster gives the index where it stood. Not a rule of its own: only
    a diff of the engine's output."""
    from difflib import SequenceMatcher

    def diff(a, b):
        ks = set()
        for tag, a1, a2, b1, b2 in SequenceMatcher(None, a, b, autojunk=False).get_opcodes():
            if tag in ("replace", "insert"):
                ks.update(range(b1, b2))
            elif tag == "delete":
                ks.add(min(b1, len(b) - 1))
        return ks

    orig = dict(ws)
    idx = {s: i for i, (s, _) in enumerate(ws)}
    out: dict[int, list[dict]] = {}
    for o in occs:
        i = idx[o.word]
        win = ws[max(0, i - 2): i + 3]
        ids = {s for s, _ in win}
        near = [x for x in occs if x.word in ids and (x.nxt is None or x.nxt in ids)]
        full = apply(win, near, ch)
        without = apply(win, [x for x in near if x is not o], ch)
        res = []
        for s, _ in ws[max(0, i - 1): i + 2]:
            a, b = clusters(without[s]), clusters(full[s])
            ks = diff(a, b) & diff(clusters(orig[s]), b) if a != b else set()
            if ks:
                res.append({"slot": s, "clusters": sorted(ks)})
        out[id(o)] = res
    return out


# --- results ------------------------------------------------------------------------------------

FARSH_FEATURE = "farsh_feature"  # Rule.cat of a farsh reading's feature (data/farsh_text `feature`)


def _map_cluster(before: list[str], after: list[str], i: int) -> int:
    """Cluster i of a word before the uṣūl → its index in the word as read (the uṣūl may add a ṣilah
    letter or drop a hamzah elsewhere in it): aligned on the base letters."""
    from difflib import SequenceMatcher
    for tag, a1, a2, b1, b2 in SequenceMatcher(None, [c[0] for c in before], [c[0] for c in after],
                                               autojunk=False).get_opcodes():
        if a1 <= i < a2:
            return min(b1 + (i - a1), max(b1, b2 - 1)) if b2 > b1 else min(b1, len(after) - 1)
    return min(i, len(after) - 1)


def _remap(ws, slot: str, before: list[str], after: list[str]) -> None:
    """Every rule's `at` entry for `slot` (the stop word: its own rules', and a neighbour's that changed it) moved from the
    word as read in waṣl (`before`) to its waqf form (`after`) by `_map_cluster`: a letter the waqf form removed gives the
    index where it stood (the next letter, or the last; as `_changed` marks a deleted cluster), so a rule keeps its mark."""
    for w in ws:
        for r in w.rules:
            for e in r.at:
                if e["slot"] == slot:
                    e["clusters"] = sorted({_map_cluster(before, after, i) for i in e["clusters"]})


@dataclass
class Rule:
    cat: str            # the engine's category (usul.WUJUH), or FARSH_FEATURE
    table: str          # data/usul table and case that give it
    case: str
    wujuh: dict         # wajh → cites, for this rāwī
    chosen: str
    text_visible: bool  # False: a feature the text can't show (madd length, sakt…)
    at: list = field(default_factory=list)  # read(marks=True): [{slot, clusters}], the letters (text.clusters
    #                     indices of the word as read) this rule changed, in its word or a neighbour; [] where none.
    #                     A farsh feature's letter is always given (it costs nothing): the letter it sits on.
    feature: dict | None = None  # FARSH_FEATURE only: data/farsh_text's {name, at, of, into} (`at` there indexes
    #                     the farsh text before the uṣūl; `Rule.at` is the same letter in the word as read)


@dataclass
class Word:
    slot: str
    hafs: str
    text: str | None                    # None: a farsh reading with no written text
    farsh: list[dict] = field(default_factory=list)   # the rāwī's options here: reading, cite, base
    rules: list[Rule] = field(default_factory=list)
    stop: bool = False
    waqf: str | None = None             # the waqf form taken (Ḥamzah's ruwāt, Hishām)
    tahrir: list[dict] = field(default_factory=list)  # al-Budūr's statements at this word
    source: str = "hafs"                # the word's text before the uṣūl: hafs | farsh_text | none
    wanted: str | None = None           # data/farsh_text's `wanted`: what the stored text still lacks (flagged)


BOTH_STATES = {"hadhf_damm", "ya_zaida_listed", "ha_jam_dropped", "naql_listed"}  # listed categories read at a stop on the word too (the transform decides; Ruways' hāʾ «وصلا ووقفا», idah 56; Ibn Wardān's ملء «في الحالين», idah 120)



class Prepared(NamedTuple):
    """What `Mushaf.prepare` returns (unpacks as the 7-tuple `_prepare` gives)."""
    slots: list
    words: list
    stop: str | None
    sub: dict
    farsh: dict
    occs: list
    avail: dict

class Mushaf:
    def __init__(self, edition: str = "sughra", options=(), farsh: str = "books"):
        if farsh not in FARSH_SOURCES:
            raise ValueError(f"farsh source {farsh!r} is not one of {sorted(FARSH_SOURCES)}")
        self.edition, self.options, self.source = edition, tuple(options), farsh
        self.profiles = usul_tables.profiles(edition, self.options)
        # parsed once per process and shared (never changed here)
        self.constraints = yamlio.load_cached(CONSTRAINTS_PATH) or []
        self.places = yamlio.load_cached(PLACES_PATH) or []
        self._own: dict[tuple[str, str], list[dict]] = {}

    # -- what a rāwī reads where ----------------------------------------------------------------

    def _farsh(self, rawi: str, slot: str) -> tuple[list[dict], bool]:
        """(options, base): the rāwī's farsh options at the slot, and whether he reads the muṣḥaf's own."""
        opts = []
        for e in farsh_index(self.source).get(slot, []):
            for o in options_for(e, rawi):
                opts.append({"reading": o["reading"], "cite": o.get("cite"), "base": bool(o.get("base")),
                             "khulf": rawi in (o.get("khulf") or []), "aspect": o.get("aspect"),
                             "entry": e["file"] + ":" + " ".join(e["place"][:3])})
        return opts, (not opts or all(o["base"] for o in opts))

    def _groups(self, rawi: str, slot: str) -> dict[str, dict]:
        """The rāwī's farsh groups at the slot (data/farsh_text, books source only), by key (the text, and
        its feature where it has one: farsh_features.group_key); two for a khulf. {} where nothing is written."""
        if self.source != "books":
            return {}
        e = text_index().get(slot)
        if not e:
            return {}
        return {group_key(g): g for g in e["groups"] if rawi in g["readers"] and g.get("text")}

    def _texts(self, rawi: str, slot: str) -> dict[str, list[str]]:
        """The rāwī's farsh readings at the slot: group key → its options (the `farsh:<slot>` choice)."""
        return {k: g.get("from") or [] for k, g in self._groups(rawi, slot).items()}

    def _base_texts(self, rawi: str, sl: list[str], choice: dict) -> dict[str, tuple]:
        """slot → (the word before the uṣūl, where it came from, its data/farsh_text group or None) for the
        rāwī's farsh words."""
        out = {}
        for s in sl:
            opts, base = self._farsh(rawi, s)
            if base:
                continue
            gs = self._groups(rawi, s)
            if gs:
                pick = choice.get(f"farsh:{s}")
                g = gs[pick] if pick in gs else next(iter(gs.values()))
                out[s] = (g["text"], "farsh_text", g)
            else:
                out[s] = (None, "none", None)
        return out

    def _key(self, rawi: str, o) -> None:
        """An occurrence a listed entry of data/usul gives its own wujūh (pipeline.anchor: stored
        slots) is its own choice, `cat@slot`, where they differ from the category's; so is one a place entry of
        data/place_wujuh gives other wujūh than the category's elsewhere (so the place's wujūh never reach the span's
        other occurrences, nor theirs the place, whatever the span's order), and a ruʾūs al-āy whose second count adds
        a wajh (_occ_wujuh)."""
        p = self._place(rawi, o.cat, o.word)
        if p is not None and set(p["wujuh"]) != set(self._cat_wujuh(rawi, o.cat)):
            o.key = f"{o.cat}@{o.word}"
        lw = usul_tables.listed_wujuh(rawi, o.cat, o.word)
        if lw and set(lw) != set(self._wujuh(rawi, o.cat, o.word, listed=False)):
            o.key = f"{o.cat}@{o.word}"
        if o.alt and set(self._occ_wujuh(rawi, o)) != set(self._wujuh(rawi, o.cat, o.word)):
            o.key = f"{o.cat}@{o.word}"
        # the lām of آلآن: its badal is not the span's other badal's (budur 146-147: ṭūl in ءَامَنتُم with qaṣr in the lām); the
        # combinations are data/constraints.yaml warsh_alan_* (thaw of 2026-12-05, third, usul_problems alan_badal_one_choice)
        if o.cat == "badal" and not o.key and o.word in usul_tables.alan_places() and len(self._wujuh(rawi, o.cat, o.word)) > 1:
            o.key = f"{o.cat}@{o.word}"

    def _occ_wujuh(self, rawi: str, o) -> dict:
        """The occurrence's wujūh: its category's, then (the second wajh) what its category on the rāwī's other count of
        the ruʾūs al-āy adds (RAS_COUNT: the Madanī awwal view, budur 203, ghayth-1 182)."""
        w = self._wujuh(rawi, o.cat, o.word)
        if not o.alt:
            return w
        out = dict(w)
        for k, v in self._wujuh(rawi, o.alt, o.word).items():
            out.setdefault(k, list(v) + ["budur 203", "data/counts.yaml"])
        return out

    def _wujuh(self, rawi: str, cat: str, slot: str, listed: bool = True) -> dict:
        """The rāwī's wujūh for the category at the slot: a reviewed place entry (data/place_wujuh)
        for this very word, then a listed entry of data/usul anchored here, then the place entry's
        `elsewhere`, then the table case."""
        p = self._place(rawi, cat, slot)
        if p is not None:
            return {w: [p.get("cite", "place_wujuh")] for w in p["wujuh"]}
        if listed:
            lw = usul_tables.listed_wujuh(rawi, cat, slot)
            if lw:
                return lw
        return self._cat_wujuh(rawi, cat)

    def _places(self, rawi: str, cat: str) -> list[dict]:
        """The rāwī's data/place_wujuh entries for the category."""
        own = self._own.get((rawi, cat))
        if own is None:
            own = self._own[rawi, cat] = [p for p in self.places if p["rawi"] == rawi and p["category"] == cat]
        return own

    def _place(self, rawi: str, cat: str, slot: str) -> dict | None:
        """The rāwī's data/place_wujuh entry for the category at this very word, if any."""
        return next((p for p in self._places(rawi, cat) if p["word"] == slot), None)

    def _cat_wujuh(self, rawi: str, cat: str) -> dict:
        """The rāwī's wujūh for the category away from its place entries and listed entries: a place entry's
        `elsewhere`, then the table case."""
        for p in self._places(rawi, cat):
            return {w: [p.get("cite", "place_wujuh")] for w in p.get("elsewhere") or []}
        w = (self.profiles[rawi].get(cat) or {}).get("wujuh")
        if not w and cat == "silah_mim_hamza":
            w = (self.profiles[rawi].get("silah_mim") or {}).get("wujuh")
        return dict(w) if w else {WUJUH[cat][0]: ["as_hafs"]}

    def _context(self, rawi: str, ref: str, stop: bool | None, choice: dict | None = None):
        sl = span(rawi, ref)
        allw = _word_order()
        nxt = None
        if sl:
            last = sl[-1].rstrip("abcdefgh")
            i = allw[1][last]
            nxt = allw[0][i + 1] if i + 1 < len(allw[0]) else None
        # stop on the last word: asked, or by default when the span ends an āyah's end
        if stop is None:
            stop = nxt is None or wid(nxt)[1] != wid(sl[-1].rstrip("abcdefgh"))[1] if sl else False
        sub = self._base_texts(rawi, sl, choice or {})
        # a farsh word with no text keeps the Ḥafṣ text for detection (its own rules are dropped later)
        ws = [(s, (sub[s][0] if s in sub and sub[s][0] else hafs_text(s))) for s in sl]
        ws += [] if stop or nxt is None else [(nxt, words()[nxt])]
        return sl, ws, (sl[-1] if stop and sl else None), sub

    def _occs(self, rawi: str, ws, stop):
        first, second = RAS_COUNT.get(rawi, ("kufi", None))
        eleven = any(int(s.split(":")[0]) in ELEVEN for s, _ in ws if s.count(":") == 2 and s[0].isdigit())
        occs = [o for o in detect(ws, stop=stop, count=first if eleven else "kufi") if book_gate(o.base or o.cat, o.word, o.nxt)]
        if second and eleven:  # the other view of the rāwī's count: its category where it differs, a second wajh (_occ_wujuh)
            other = {(o.word, o.at, o.base or o.cat): o.cat for o in detect(ws, stop=stop, count=second) if o.cat.startswith("imala")}
            for o in occs:
                c2 = other.get((o.word, o.at, o.base or o.cat))
                if o.cat.startswith("imala") and c2 and c2 != o.cat:
                    o.alt = c2
        found = {(o.word, o.cat) for o in occs}
        occs += [o for o in self._listed_occs(ws, stop) if (o.word, o.cat) not in found]  # (a detector already found it: 56:72)
        mumal = {o.word for o in occs if o.cat.startswith("imala") and o.cat != "imala_listed"}
        occs = [o for o in occs if not (o.cat == "imala_listed" and o.word in mumal)]  # a detector already found the alif
        adra = {o.word for o in occs if o.cat == "imala_adra"}  # أدرى's own case (wafi 285) over ذوات الراء
        occs = [o for o in occs if not (o.cat in ("imala_ya_ra", "imala_ya", "imala_listed") and o.word in adra)]
        # a listed imālah word's final alif before a sākin in waṣl (أَحۡيَا ٱلنَّاسَ 5:32) is the waṣl case, as the detectors' are
        # (cases.refine): the alif is dropped, no imālah (wafi 155). Not تَرَٰٓءَا 26:61: Ḥamzah's rāʾ in waṣl (wafi 146).
        refine([o for o in occs if o.cat == "imala_listed" and o.base is None
                and not re.fullmatch("[وف]?ترا?ءا", re.sub("[^ء-ي]", "", dict(ws).get(o.word, "")))],
               ws, stop)
        listed_ha = {o.word for o in occs if o.cat == "silah_ha_listed"}
        occs = [o for o in occs if not (o.cat in ("silah_ha", "silah_ha_mutaharrik") and o.word in listed_ha)]  # the listed hāʾ (يتقه …) has its own wujūh
        if rawi in WAQF_RAWI:
            occs = [o for o in occs if o.cat not in WAQF_HAMZ_CATS]
        # a yāʾ al-iḍāfah the rāwī only opens before the hamzah (رَبِّيَ أَعۡلَمُ) is no madd letter, so no munfaṣil there (wafi 74:
        # a madd letter at a word's end before a hamzah; wafi 185); the detector saw Ḥafṣ's sākin yāʾ with its maddah. Where he
        # also has the sukūn (a khulf) the occurrence stays and `read` drops it when the yāʾ is opened (_live). Thaw of
        # 2026-12-05, third: usul_problems munfasil_on_opened_ya_idafa
        opened = {o.word for o in occs if o.cat in YA_IDAFA and set(self._wujuh(rawi, o.cat, o.word)) == {"opened"}}
        occs = [o for o in occs if not (o.cat == "munfasil" and o.word in opened)]
        return [o for o in occs if o.cat in WUJUH]

    @staticmethod
    def _live(occs, ch: dict) -> list:
        """The occurrences the choice leaves standing: no munfaṣil on a yāʾ al-iḍāfah the choice opens (a rāwī with a khulf in the
        yāʾ: _occs); no badal on the alif after a second hamzah the choice turns into an alif (جَآءَ ءَالَ 15:61, 54:41): the two
        alifs meet, and dropping one makes it qaṣr, keeping both with a third ishbāʿ, «فعلى الوجه الأول … يتعين القصر : وعلى الوجه
        الثانى يتعين الإشباع» (wafi 94); the badal's three lengths are the tas-hīl's only. Thaw of 2026-12-05, third:
        usul_problems munfasil_on_opened_ya_idafa, jaa_al_badal_free_of_ibdal. No idghām kabīr from a word whose yāʾ zāʾidah the
        choice keeps in waṣl (يَهۡدِيَنِۦ رَبِّي 18:24, al-Sūsī: the yāʾ stands between the two letters; budur 192's list of his
        merges in that rubʿ leaves it out; thaw of 2026-12-07, usul_problems idgham_kabir_ya_zaida_between)."""
        opened = {o.word for o in occs if o.cat in YA_IDAFA and ch.get(o.key or o.cat) == "opened"}
        ibdal = {o.nxt for o in occs if o.cat.startswith("hamzatayn_kal_") and o.nxt
                 and str(ch.get(o.key or o.cat, "")).startswith("ibdal_thaniya")}
        zaida = {o.word for o in occs if o.cat == "ya_zaida_listed" and o.nxt and ch.get(o.key or o.cat) in ("kept_wasl", "kept_both")}
        if not opened and not ibdal and not zaida:
            return occs
        return [o for o in occs if not (o.cat == "munfasil" and o.word in opened) and not (o.cat == "badal" and o.word in ibdal)
                and not (o.cat == "idgham_kabir" and o.word in zaida)]

    @staticmethod
    def _listed_occs(ws, stop) -> list[Occ]:
        """The yāʾāt al-iḍāfah the table lists at a slot of the span (not at the stop: the table says
        nothing of the pausal form)."""
        out = []
        for i, (s, _) in enumerate(ws):
            # (Abū Jaʿfar's ḥadhf holds in both states, idah 108-109; a yāʾ zāʾidah kept «في الحالين»: also at the stop)
            out += [Occ(c, s, ws[i + 1][0] if i + 1 < len(ws) else None) for c in usul_tables.listed_cats(s)
                    if (s != stop or c in BOTH_STATES)
                    # (before a hamzat waṣl a dropped yāʾ's hāʾ is ha_jam_sakin_kasra's, with the mīm: idah 58-60)
                    and not (c == "ha_jam_dropped" and i + 1 < len(ws) and ws[i + 1][1].startswith("\u0671"))]
        return out

    def choices(self, rawi: str, ref: str, stop: bool | None = None) -> dict[str, dict]:
        """category → {wajh: cites} for every category the span holds (one choice each per reading); `farsh:<slot>` → {text:
        options} where a farsh word has more than one text; and `waqf` → {label: cites} (Ḥamzah's ruwāt and Hishām, at a
        stop): the forms mushaf_data.waqf gives the stop word of the default reading, where it has more than one. The waqf
        form is taken from the word as read, so another choice that changes the stop word (a farsh text, an uṣūl wajh on
        it) can give it other forms: `read` then raises ValueError for a label that word doesn't have."""
        sl, ws, st, sub = self._context(rawi, ref, stop)
        out = {}
        for o in self._occs(rawi, ws, st):
            if sub.get(o.word, ("", ""))[1] == "none" or (o.cat == "silah_ha_mutaharrik" and o.word in sub):
                continue
            if o.cat in TEXT_CATS or o.cat in CHOICE_FEATURES or o.cat in FEATURE_ONLY:
                self._key(rawi, o)
                if (o.key or o.cat) not in out:
                    out[o.key or o.cat] = self._occ_wujuh(rawi, o)
        for c in tied(self._occs(rawi, ws, st), out):  # a finer case read with the category it refines
            out.pop(c, None)
        for s in sl:  # a khulf in a farsh word: its texts, each with the options it realises
            ts = self._texts(rawi, s)
            if len(ts) > 1:
                out[f"farsh:{s}"] = ts
        fs = self._waqf_forms(rawi, ref, stop)
        if len(fs) > 1:
            out["waqf"] = {lab: ["mushaf_data.waqf"] for lab, _ in fs}
        return out

    def _stop_word(self, rawi: str, ref: str, stop: bool | None) -> str | None:
        """The span's stop word as the default reading reads it, before its waqf form; None where there is no waqf form
        to choose (not a rāwī of the waqf chapter, no stop, a farsh word with no text)."""
        if rawi not in WAQF_RAWI:
            return None
        sl, ws, st, sub, _, occs, avail = self._prepare(rawi, ref, stop, {})
        if st is None or sub.get(st, ("", ""))[1] == "none":
            return None
        return apply(ws, occs, self._resolve(rawi, {}, occs, avail)).get(st) or None

    def _waqf_forms(self, rawi: str, ref: str, stop: bool | None) -> list[tuple[str, str]]:
        """The waqf forms (mushaf_data.waqf.forms) of the span's stop word in the default reading; [] where there is none
        to choose (not a rāwī of the waqf chapter, no stop, a farsh word with no text)."""
        t = self._stop_word(rawi, ref, stop)
        return waqf_forms(t, rawi) if t else []

    def count(self, rawi: str, ref: str, stop: bool | None = None, limit: int = 200_000) -> dict:
        """How many readings the span's choices make: the product, and after taḥrīr when small enough
        to enumerate (`exact`)."""
        ch = self.choices(rawi, ref, stop)
        n = math.prod(len(v) for v in ch.values()) if ch else 1
        res = {"categories": len(ch), "product": n, "exact": None}
        if n <= limit:
            keys = list(ch)
            sw = self._stop_word(rawi, ref, stop)

            def one(combo):
                c = {k: v for k, v in zip(keys, combo) if not k.startswith("farsh:")}
                return at_stop(c, sw, c.get("waqf"))
            res["exact"] = sum(1 for combo in itertools.product(*[list(ch[k]) for k in keys])
                               if allowed(rawi, one(combo), self.constraints))
        return res

    def _prepare(self, rawi: str, ref: str, stop: bool | None, choice: dict):
        """`read`'s first half, which a choice reaches only through its `farsh:` keys: the span, its words, the stop, the farsh
        texts and options, the occurrences (their `key` set) and each choice's wujūh."""
        if rawi not in RUWAT:
            raise ValueError(f"unknown rāwī {rawi}")
        sl, ws, st, sub = self._context(rawi, ref, stop, choice)
        for k, v in choice.items():
            if k.startswith("farsh:") and v not in self._texts(rawi, k[6:]):
                raise ValueError(f"{rawi} has no text {v!r} at {k[6:]}; has {list(self._texts(rawi, k[6:]))}")
        farsh = {s: self._farsh(rawi, s) for s in sl}
        # the rules run on the word as the rāwī reads it (Ḥafṣ's, or his farsh text); a farsh word
        # with no written text keeps no rule
        occs = [o for o in self._occs(rawi, ws, st) if sub.get(o.word, ("", ""))[1] != "none"
                and not (o.cat == "silah_ha_mutaharrik" and o.word in sub)]  # a farsh word's own hāʾ is the farsh's (اقتده 6:90)
        avail = {}
        for o in occs:
            self._key(rawi, o)
            avail.setdefault(o.key or o.cat, self._occ_wujuh(rawi, o))
        return sl, ws, st, sub, farsh, occs, avail

    @staticmethod
    def _resolve(rawi: str, choice: dict, occs, avail: dict) -> dict:
        """The wajh of every choice the span has: the one asked for, else the first; a tied case its category's."""
        ch = {c: (choice[c] if choice.get(c) in v else next(iter(v))) for c, v in avail.items()}
        for c, p in tied(occs, avail).items():
            ch[c] = ch[p]
        bad = [c for c in choice if c in avail and choice[c] not in avail[c]]
        if bad:
            raise ValueError(f"{rawi} has no {[(c, choice[c]) for c in bad]} here; has {[(c, list(avail[c])) for c in bad]}")
        return ch

    def switches(self, rawi: str, ref: str, stop: bool | None = None) -> "Switches":
        """The span's readings under other choices, as their difference from the default: `sw = m.switches(rawi, ref)`, then
        `sw(choice)` → {slot: text} for every slot whose `Word.text` in `read(rawi, ref, choice, stop)` differs from the
        default reading's (the ValueError `read` raises, raised). Same result as reading the span again (mushaf_data.switches)."""
        return Switches(self, rawi, ref, stop)

    # --- for renderers that tabulate every choice (render.pack, render.page): the first half of `read`, public -------

    def prepare(self, rawi: str, ref: str, stop: bool | None = None, choice: dict | None = None) -> Prepared:
        """`read`'s first half: the span's slots and words, the stop, the farsh texts and options, the rule occurrences
        and each choice key's wujūh with their cites (`avail`, in the order taḥrīr sees them)."""
        return Prepared(*self._prepare(rawi, ref, stop, dict(choice or {})))

    def farsh_texts(self, rawi: str, slot: str) -> dict[str, list[str]]:
        """The rāwī's farsh readings at the slot: group key (the `farsh:<slot>` choice's value) → the options it realises."""
        return self._texts(rawi, slot)

    def stop_word(self, rawi: str, ref: str, stop: bool | None = None) -> str | None:
        """The span's stop word as the default reading reads it, before its waqf form; None where there is no waqf form
        to choose."""
        return self._stop_word(rawi, ref, stop)

    def read(self, rawi: str, ref: str, choice: dict | None = None, stop: bool | None = None,
             marks: bool = False) -> list[Word]:
        """One reading of the span: per word its text and the facts that made it. `marks`: fill each
        rule's `at` (the letters it changed; costs about 75% more time)."""
        choice = dict(choice or {})
        sl, ws, st, sub, farsh, occs, avail = self._prepare(rawi, ref, stop, choice)
        ch = self._resolve(rawi, choice, occs, avail)
        live = self._live(occs, ch)
        txt = apply(ws, live, ch)
        at = _changed(ws, live, ch) if marks else {}
        where = usul_tables.where()
        by_slot, _ = tahrir_index()
        out = []
        stop_word = stop_label = None  # the stop word as read and its waqf form's label (constraints.at_stop)
        by_word: dict[str, list] = {}
        for o in live:
            by_word.setdefault(o.word, []).append(o)
        for s in sl:
            opts, _ = farsh[s]
            rules = []
            for o in by_word.get(s, ()):
                t, k = where.get(o.cat, ("", 0))
                if t and o.case:  # the word's own case of the table (usul.Occ.case: al-Sūsī's mutaqāribayn)
                    k = next((i for i, c in enumerate(usul_tables.tables()[t]["cases"]) if str(c["case"]).startswith(o.case)), k)
                case = usul_tables.tables()[t]["cases"][k]["case"] if t else ""
                rules.append(Rule(o.cat, t, case, avail[o.key or o.cat], ch[o.key or o.cat], o.cat not in FEATURE_ONLY,
                                  at.get(id(o), [])))
            src = sub[s][1] if s in sub else "hafs"
            g = sub[s][2] if s in sub else None
            if g and g.get("feature") and txt.get(s):
                f = g["feature"]
                k = _map_cluster(clusters(g["text"]), clusters(txt[s]), f["at"])
                rules.append(Rule(FARSH_FEATURE, "farsh_text", text_index()[s]["case"],
                                  {group_key(x): x.get("from") or [] for x in self._groups(rawi, s).values()},
                                  f["name"], False, [{"slot": s, "clusters": [k]}], dict(f)))
            w = Word(s, hafs_text(s), None if src == "none" else txt.get(s), opts, rules, stop=(s == st),
                     tahrir=by_slot.get(s, []), source=src, wanted=(g or {}).get("wanted"))
            if w.stop and rawi in WAQF_RAWI and w.text:
                fs = waqf_forms(w.text, rawi)
                if fs:
                    if "waqf" in choice and choice["waqf"] not in dict(fs):
                        raise ValueError(f"{rawi} has no waqf {choice['waqf']!r} at {s}; has {[f[0] for f in fs]}")
                    pick = next((f for f in fs if f[0] == choice.get("waqf")), None)
                    if pick is None:  # no stop form chosen: the first the constraints allow with the choice, else the first
                        # (Eisa 2026-12-05: Khallād with no sakt on al- stops on ٱلۡأَرۡضِ with naql by itself; wafi 106, budur 25)
                        pick = next((f for f in fs if allowed(rawi, at_stop(ch, w.text, f[0]), self.constraints)), fs[0])
                    stop_word, stop_label = w.text, pick[0]
                    if marks and pick[1] != w.text:
                        _remap(out + [w], s, clusters(w.text), clusters(pick[1]))
                    w.waqf, w.text = pick
            out.append(w)
        ch = at_stop(ch, stop_word, stop_label)
        if not allowed(rawi, ch, self.constraints):
            raise ValueError(f"taḥrīr: {ch} is not an allowed combination for {rawi}")
        return out

    # -- one word ------------------------------------------------------------------------------

    def who(self, slot: str) -> list[dict]:
        """The twenty grouped by reading at the slot: by written text where data/farsh_text has it,
        else by the farsh options' words, and the muṣḥaf's own for the rest."""
        e = text_index().get(slot) if self.source == "books" else None
        if e:
            return [{"text": g["text"], "feature": g.get("feature"), "readers": g["readers"], "khulf": g.get("khulf", []),
                     "base": bool(g.get("base")), "from": g.get("from", []), "note": g.get("note"),
                     **({"wanted": g["wanted"]} if g.get("wanted") else {})} for g in e["groups"]]
        groups: dict[tuple, dict] = {}
        for r in RUWAT:
            if slot not in projection(r):
                key = ("(not read)", None, None)
                g = groups.setdefault(key, {"reading": "the word isn't in his reading", "readers": []})
                g["readers"].append(r)
                continue
            opts, base = self._farsh(r, slot)
            for o in opts or [{"reading": "as the muṣḥaf (no farsh here)", "cite": None, "base": True, "aspect": None}]:
                key = (o["reading"], o.get("cite"), o.get("aspect"))
                g = groups.setdefault(key, {"reading": o["reading"], "cite": o.get("cite"), "base": o["base"],
                                            "aspect": o.get("aspect"), "readers": [], "khulf": []})
                g["readers"].append(r)
                if o.get("khulf"):
                    g["khulf"].append(r)
        return list(groups.values())

    def explain(self, slot: str) -> dict:
        """Everything stored about one word: the spine, both farsh tables, the uṣūl rules that
        reach it for each rāwī, and taḥrīr."""
        su, ay, _ = wid(slot.rstrip("abcdefgh"))
        ref = f"{su}:{ay}"
        res = {"slot": slot, "hafs": hafs_text(slot),
               "spine": [e for e in (slot_data().get("empty") or []) + (slot_data().get("added") or [])
                         if slot in (e.get("slot"), e.get("id"))],
               "farsh": {src: [{k: v for k, v in e.items() if k in ("place", "words", "where", "class", "options", "file")}
                               for e in farsh_index(src).get(slot, [])] for src in FARSH_SOURCES},
               "rules": {}, "tahrir": tahrir_index()[0].get(slot, [])}
        cats = set()
        for r in RUWAT:
            if slot not in projection(r):
                continue
            w = next((w for w in self.read(r, ref) if w.slot == slot), None)
            if w is None:
                continue
            for rule in w.rules:
                cats.add(rule.cat)
                res["rules"].setdefault(rule.cat, {"table": rule.table, "case": rule.case, "ruwat": {}})
                res["rules"][rule.cat]["ruwat"][r] = rule.wujuh
        res["tahrir_rules"] = {c: [{"cite": e["cite"], "note": e.get("note")} for e in tahrir_index()[1].get(c, [])]
                               for c in cats if c in tahrir_index()[1]}
        return res


class Switches:
    """`Mushaf.switches`: the default reading recorded once (mushaf_data.switches.trace); a choice reruns only the steps it
    reaches. A choice with a `farsh:` or `waqf` key (they change the words before the uṣūl, or the stop form) is read whole."""

    def __init__(self, m: Mushaf, rawi: str, ref: str, stop: bool | None):
        from . import switches
        self.m, self.rawi, self.ref, self.stop = m, rawi, ref, stop
        self.sl, ws, self.st, self.sub, _, self.occs, self.avail = m._prepare(rawi, ref, stop, {})
        self.tr = switches.trace(ws, self.occs, m._resolve(rawi, {}, self.occs, self.avail))
        self.default = self._texts(self.tr.text())
        self._mod = switches

    def _text(self, s: str, t: str | None) -> str | None:
        """`read`'s Word.text for the slot from the uṣūl's text: none for a farsh word with no text, the stop form at the stop."""
        src = self.sub[s][1] if s in self.sub else "hafs"
        t = None if src == "none" else t
        if s == self.st and self.rawi in WAQF_RAWI and t:
            fs = waqf_forms(t, self.rawi)
            if fs:
                t = fs[0][1]
        return t

    def _texts(self, txt: dict) -> dict[str, str | None]:
        return {s: self._text(s, txt.get(s)) for s in self.sl}

    def __call__(self, choice: dict) -> dict[str, str | None]:
        choice = dict(choice)
        if not self.tr.ok or any(k.startswith("farsh:") or k == "waqf" for k in choice):
            ws = self.m.read(self.rawi, self.ref, choice=choice, stop=self.stop)
            return {w.slot: w.text for w in ws if w.text != self.default.get(w.slot)}
        ch = self.m._resolve(self.rawi, choice, self.occs, self.avail)
        st = self.tr.text().get(self.st) if self.st and self.rawi in WAQF_RAWI else None
        fs = waqf_forms(st, self.rawi) if st and self.sub.get(self.st, ("", ""))[1] != "none" else []
        if fs and not allowed(self.rawi, at_stop(ch, st, fs[0][0]), self.m.constraints) and any(
                allowed(self.rawi, at_stop(ch, st, f[0]), self.m.constraints) for f in fs[1:]):
            # no waqf key and the first form refused: `read` takes the first allowed form (another stop text), read whole
            ws = self.m.read(self.rawi, self.ref, choice=choice, stop=self.stop)
            return {w.slot: w.text for w in ws if w.text != self.default.get(w.slot)}
        ch = at_stop(ch, st, fs[0][0] if fs else None)  # no waqf key: the first form, as `read`
        if not allowed(self.rawi, ch, self.m.constraints):
            raise ValueError(f"taḥrīr: {ch} is not an allowed combination for {self.rawi}")
        out = {}
        for s, t in self._mod.switched(self.tr, ch).items():
            if s in self.default:
                t = self._text(s, t)
                if t != self.default[s]:
                    out[s] = t
        return out


def show(ws: list[Word]) -> str:
    lines = []
    for w in ws:
        t = w.text if w.text is not None else "?"
        fr = "; ".join(f"{o['reading']} ({o['cite']})" + (" [khulf]" if o["khulf"] else "") for o in w.farsh if not o["base"])
        ru = ", ".join(f"{r.cat}={r.chosen}" + ("" if r.text_visible else "*")
                       + (f"@{r.at[0]['clusters'][0]}" if r.feature and r.at else "") for r in w.rules)
        lines.append(f"{w.slot:10} {t:22} {('farsh: ' + fr) if fr else ''}{' | ' if fr and ru else ''}{ru}"
                     + (f" | waqf {w.waqf}" if w.waqf else "") + (" ■" if w.stop else ""))
    return "\n".join(lines)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("rawi")
    ap.add_argument("ref")
    ap.add_argument("--farsh", default="books", choices=sorted(FARSH_SOURCES))
    ap.add_argument("--edition", default="sughra")
    ap.add_argument("--explain")
    ap.add_argument("--json", action="store_true")
    a = ap.parse_args()
    m = Mushaf(edition=a.edition, farsh=a.farsh)
    if a.explain:
        print(json.dumps(m.explain(a.explain), ensure_ascii=False, indent=1, default=str))
        return
    ws = m.read(a.rawi, a.ref)
    print(json.dumps([asdict(w) for w in ws], ensure_ascii=False, indent=1) if a.json else show(ws))
    c = m.count(a.rawi, a.ref)
    print(f"\n{len(ws)} words; {c['categories']} categories; {c['product']} combinations"
          + (f", {c['exact']} after taḥrīr" if c["exact"] is not None else ""))


if __name__ == "__main__":
    main()
