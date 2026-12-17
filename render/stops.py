"""Stop data: how every word of a page is drawn when the reader stops on it, for a client with no engine (the word card's
"Stop here", docs/render.md "Stop here"; decisions.md, Rendering, "Stops" 2026-12-05 and "A page end on a verse end is
read joined" 2026-12-12). Beside the reading packs, not in them: its own files and index (docs/packs.md, "Stop data").

    .venv/bin/python -m render.stops build [--ruwat …] [--pages A-B] [--jobs N] [--force]
    .venv/bin/python -m render.stops check [--ruwat …] [--pages …] [--sample N]
    .venv/bin/python -m render.stops sizes

This module knows no qirāʾāt rule and writes no text of its own: every form, label, cite and key below is
`mushaf_model.api.Mushaf`'s, and every word item render.page.view's.

**The stop on a word.** The engine reads a passage of whole āyāt and stops on its last word (Mushaf.read, `stop`). A
stop in the middle of an āyah is read the same way on a passage cut after the word: `word_spans` lets a reference name
its first and last slot (`"S:A-S:A|first|last"`), the āyāt's slots cut to those two in the spine's order; everything
else (the rāwī's projection, the farsh, the context word, Ḥafṣ's run of the same span) is the engine's as for any
reference. tools/print_audit.py cuts its spans the same way (`cut`).

For the word X of the rāwī's reading, at index i of his slots (his projection):

- `stop read`: the passage from slot i-2 to X (from the sūrah's first word where it is nearer), stopped on X: X's stop
  form and the word before it, read joined as the page reads it. Where the stop word has more than one form
  (Mushaf.choices' `waqf`), each label read (`choice={"waqf": label}`), in the engine's order; the default is the one
  the read without a label gives (Mushaf.read: the first the constraints allow).
- `start read`: the passage from Y = X's next slot to slot i+3 (or the sūrah's last), stopped there: Y read as a fresh
  start and the word after it, joined as the page reads them.

The page view with those words put in place of the page's own (render.page.view, the same Ḥafṣ reads for the
comparison with Ḥafṣ: his own stop on X) gives the word items; those that differ from the page's default view (pack
form, render.pack.pack_form) are the stop's items. Nothing else of the page is changed by a stop: `check` reads whole
āyāt for a sample of words and compares.

**Output**, build/stop/ (published as `stop/v1/`, docs/packs.md):

    madinah15/{rawi}/{bundle}.json   {"schema", "rawi", "layout", "bundle", "pack": PACK_SCHEMA,
                                      "items": [word item in pack form, …]   (each distinct item once),
                                      "keys": [[key, [wajh, …]], …]          (each distinct row once),
                                      "pages": {"N": {"base": sha16, "stops": {slot: stop}}}}
    madinah15/index.json             per bundle: pages, bytes, sha256 of the file; the build's record
    state.json.gz                    the incremental build's (mushaf_core/reach.py)

`base`: the first 16 hex digits of the sha256 of the page's default view in pack form, canonical JSON (render.pack
`_cj`): the pack page these stops were made against. A client draws a stop only where its pack page's view has that
hash (src/stops.ts). A word with no entry in `stops` is drawn the same at a stop: no item differs, it has one form, and
no choice key sits on it or on its neighbours at the stop. A stop:

    {"f": [[label or null, [cite, …], {slot: item index} or null], …],   the forms, the engine's order; null: the
                                                                         engine refuses the form with the default
                                                                         choices
     "d": index of the default form,
     "k": [key row index, …]}   the choice keys whose site is on a word the stop redraws, in the stop's reading (their
                                default wajh first): the forms are those of the default wajh of each

The forms are read with every other key at its default. A client whose choice gives such a key (or a key of the page
pack that the redrawn words depend on, its `var`) another wajh does not draw the stop: it says so.
"""
from __future__ import annotations

import argparse
import dataclasses
import gc
import hashlib
import json
import sys
import time
from contextlib import contextmanager
from functools import lru_cache
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

SCHEMA = 1          # stop/v1/
OUT = ROOT / "build" / "stop"
LAYOUT = "madinah15"
BEFORE = 2          # words read before the stop word
AFTER = 2           # words read after the fresh start
STRIDE = 7          # stops drawn on one view at once: their words (i-2 .. i+3) never meet

# Rules the engine keeps on a stopped word as writing only: the muṣḥaf writes the waṣl form at a stop (the madd sign of
# the munfaṣil, the ṣilah of a hāʾ: mushaf_model/rules.py find_munfasil, find_silah_ha, find_silah_listed), but the
# reader at the stop reads neither, both resting on the word after it. Decided for the card (2026-12-17): the stopped
# word lists none of them and draws no bar or colour of theirs; its letters and signs stay as written (`writing_only`).
WRITING_AT_STOP = ("munfasil", "silah_ha_mutaharrik", "silah_ha_listed")


# The rules that speak of a hamzah as it is read in waṣl, by where that hamzah stands from the segment the engine asks
# the rule at (mushaf_model/hamz.py and rules.py, each key's `find_*`): "at" the hamzah itself; "after" the letter
# before it (a madd, a līn, a sakt or a naql onto it); "opening" the word's first letter (the naql of the word's opening
# hamzah into the word before, asked at that word's last letter); "later" any hamzah after the word's first letter (a
# listed word's own hamzah, asked at its first letter; an "at" rule asked at a first letter that is no hamzah is such a
# word's). Where the stop form changes that hamzah (`changed_hamzahs`), the
# rule says what the stop does not read: decided for the card (2026-12-17) that the stopped word carries no such rule,
# bar or colour (`hamzah_rules`); the form's own label names what the hamzah becomes and, after a madd letter, its length.
HAMZAH_SITE = {
    "badal": "at", "ibdal_sakin": "at", "ibdal_sakin_ayn": "at", "ibdal_sakin_lam": "at", "hadhf_damm": "at",
    "hamz_mufrad_fa_damm": "at", "hamzatayn": "at", "hamzatayn_kal_fath": "at", "hamzatayn_kal_kasr": "at",
    "hamzatayn_maksurah": "at", "hamzatayn_madmumah": "at",
    "muttasil": "after", "lin_hamz": "after", "sakt_al": "after", "sakt_mafsul": "after", "naql": "after",
    "naql_listed": "after",
    "naql_word": "opening",
    "hamz_mufrad_listed": "later", "hamzatayn_listed": "later",
}
# A category the engine reads only at a stop, listed under the key of its family (the card's labels are the pack
# catalogue's, which holds the family): the imālah of a listed word's alif at the stop is that word's listed imālah
# (render/pack.py LISTED_ONLY: both of the imala table). On one word the two are one line where they say the same.
STOP_FAMILY = {"imala_listed_stop": "imala_listed"}


def _seg_key(g) -> tuple:
    return ("hamzah",) if g.hamzah else (g.rasm, g.small, g.tatweel)


def changed_hamzahs(before: list, after: list) -> set[int]:
    """The hamzahs of a word in waṣl (`before`: its segments before the waqf stratum) that its stop form (`after`)
    does not keep as written: gone, turned into a letter, or eased (the segments aligned on their letters)."""
    from difflib import SequenceMatcher
    kept = set()
    sm = SequenceMatcher(None, [_seg_key(g) for g in before], [_seg_key(g) for g in after], autojunk=False)
    for tag, a1, a2, b1, _b2 in sm.get_opcodes():
        if tag == "equal":
            kept |= {a1 + d for d in range(a2 - a1) if before[a1 + d].hamzah and not after[b1 + d].tashil}
    return {j for j, g in enumerate(before) if g.hamzah and j not in kept}


def hamzah_rules(run, x: str) -> set[int]:
    """The indices into x's rules (Word.rules of the run's stop on x: records.run_records, Mushaf.run) of those that
    speak of a hamzah the stop form changed (`HAMZAH_SITE`). A hamzah the form keeps keeps its rules."""
    i = run.span.all.index(x)
    b = run.before[i]
    ch = changed_hamzahs(b, run.after[i])
    if not ch:
        return set()
    gone, n = set(), 0
    for k in run.kept:
        s = run.sites[k]
        if s.i != i:
            continue
        where = HAMZAH_SITE.get(s.answer.base)
        j = s.seg
        if where == "opening":
            where = "opening" if run.hits[k].ask else "after"   # (أَوۡأَمِنَ: the naql inside the word)
        if where == "at" and j == 0 and b and b[0].hamzah is None:
            where = "later"   # (a listed word asked at its first letter, as hadhf_damm's `hadhf_listed`: its hamzah)
        if where == "at":
            hit = j in ch
        elif where == "after":
            hit = j + 1 in ch
        elif where == "opening":
            hit = bool(b) and b[0].hamzah is not None and 0 in ch
        elif where == "later":
            hit = any(h >= 1 for h in ch)
        else:
            hit = False
        if hit:
            gone.add(n)
        n += 1
    return gone


def writing_only(items: dict[str, dict], x: str, gone=frozenset()) -> dict[str, dict]:
    """The word items of a stop on x with x's rules the stop does not read taken out: those of `WRITING_AT_STOP`, and
    `gone` (indices into x's own rules, in order: `hamzah_rules`), each with its bars and marks; a category of
    `STOP_FAMILY` listed under its family, one line with a rule of the family that says the same; every reference to
    x's rules renumbered (a bar or mark names a rule `slot#index`). Items not touched are the same objects."""
    it = items.get(x)
    rules = (it or {}).get("rules") or []
    own = [j for j, r in enumerate(rules) if r.get("slot", x) == x]
    drop = {j for n, j in enumerate(own) if n in gone or rules[j].get("cat") in WRITING_AT_STOP}
    into: dict[int, int] = {}
    renamed: dict[int, dict] = {}
    for j in own:
        fam = STOP_FAMILY.get(rules[j].get("cat"))
        if j in drop or fam is None:
            continue
        same = next((q for q in own if q not in drop and q != j and rules[q].get("cat") == fam
                     and rules[q].get("wajh") == rules[j].get("wajh")), None)
        if same is not None:
            into[j] = same
            drop.add(j)
        else:
            renamed[j] = dict(rules[j], cat=fam)
    if not drop and not renamed:
        return items
    new = {}
    k = 0
    for j in range(len(rules)):
        if j not in drop:
            new[j] = k
            k += 1

    def ref(r: str) -> str | None:
        sl, _, j = r.rpartition("#")
        if sl != x:
            return r
        j = into.get(int(j), int(j))
        return f"{x}#{new[j]}" if j in new else None

    out = {}
    for sl, item in items.items():
        if sl == x:
            item = dict(item, rules=[renamed.get(j, r) for j, r in enumerate(rules) if j not in drop])
        touched = dict(item)
        if item.get("bars"):
            touched["bars"] = list(dict.fromkeys(b for b in (ref(b) for b in item["bars"]) if b))
        if item.get("marks"):
            touched["marks"] = [dict(m, rule=ref(m["rule"])) for m in item["marks"] if ref(m["rule"])]
        for f in ("rules", "bars", "marks"):
            if f in touched and not touched[f]:
                del touched[f]
        out[sl] = touched if touched != items[sl] else items[sl]
    return out


# How the end of a word with one stop form is read, the writing being the same (the card's words; decisions.md,
# Rendering, "Stops" 2026-12-05: the ordinary stops show on the tap). The kind is read off the engine's stopped word
# (`end_of`); each text rests on the pages it cites. A kind no page read settles says only that the writing stays.
ENDS = {
    "taa": {"en": "Written the same. At a stop the tāʾ marbūṭah is read as a hāʾ with sukūn.", "cites": ["wafi 177"]},
    "tanwin_fath": {"en": "Written the same. At a stop the tanwīn is read as an alif.", "cites": ["muradi 42-43"]},
    "tanwin": {"en": "Written the same. At a stop the tanwīn and the vowel are dropped: the last letter is read with sukūn.",
               "cites": ["muradi 42-43", "wafi 173-174"]},
    "vowel": {"en": "Written the same. At a stop the last vowel is dropped: the last letter is read with sukūn.",
              "cites": ["wafi 173-174", "wafi 176"]},
    "sakin": {"en": "Written the same. Its last letter is already sākin, and is read so at a stop.", "cites": ["wafi 176"]},
    "same": {"en": "Written the same at a stop.", "cites": []},
}


def end_of(text: str | None) -> str:
    """The kind of a word's end at a stop (`ENDS`), from the engine's stopped word decoded into its segments
    (mushaf_model.decode): the last letter that is read (a letter under the round zero is not; a written small letter,
    such as a ṣilah, leaves the kind `same`), its vowel, tanwīn or sukūn (written, or a letter other than a madd letter
    with no vowel); a tanwīn of fatḥ written on the letter before its alif or alif maqṣūrah."""
    from mushaf_model.decode import Undecodable, decode
    if not text:
        return "same"
    try:
        segs = list(decode(text))
    except Undecodable:
        return "same"
    while segs and segs[-1].silent == "always":
        segs.pop()
    if not segs or segs[-1].small:
        return "same"
    last = segs[-1]
    if last.rasm == "\u0629":
        return "taa"
    if last.tanwin and last.vowel == "a":
        return "tanwin_fath"
    if (last.rasm in ("\u0627", "\u0649") and not last.vowel and len(segs) > 1 and segs[-2].tanwin
            and segs[-2].vowel == "a"):
        return "tanwin_fath"
    if last.tanwin:
        return "tanwin"
    if last.vowel:
        return "vowel"
    if last.sukun or (last.rasm and last.rasm not in "\u0627\u0648\u064a\u0649"):
        return "sakin"   # (a sākin with no sign: before the next word's idghām or ikhfāʾ, as مَن هُم)
    return "same"        # (a madd letter, or a letter the engine does not mark)


# --- a stop in the middle of an āyah -------------------------------------------------------------------------------

def word_ref(first: str, last: str) -> str:
    """The reference of the passage from slot `first` to slot `last` (`word_spans`)."""
    from mushaf_model.span import SUFFIX, wid
    s1, a1, _ = wid(first.rstrip(SUFFIX))
    s2, a2, _ = wid(last.rstrip(SUFFIX))
    return f"{s1}:{a1}-{s2}:{a2}|{first}|{last}"


@lru_cache(maxsize=1)
def _order() -> dict[str, int]:
    from mushaf_model import span as SP
    return {s: i for i, s in enumerate(SP.all_slots())}


@contextmanager
def word_spans():
    """While open, mushaf_model.span.span takes `word_ref`'s references: the āyāt's slots from `first` to `last`; a
    reference ending `|alone` is read with no word after it (span.read's `context` None, as at the Qurʾān's end)."""
    from mushaf_model import span as SP
    whole = SP.span

    whole_read = SP.read

    def span(rawi: str, ref: str):
        if "|" not in ref:
            return whole(rawi, ref)
        ayat, first, last = ref.split("|")[:3]
        pos = _order()
        lo, hi = pos[first], pos[last]
        return tuple(s for s in whole(rawi, ayat) if lo <= pos[s] <= hi)

    def read(rawi: str, ref: str, stop=None, choice=None):
        p = whole_read(rawi, ref, stop, choice)
        if ref.endswith("|alone"):   # (`alone`: the passage as if nothing came after it, as at the Qurʾān's end)
            p = dataclasses.replace(p, context=None)
        return p
    SP.span, SP.read = span, read
    try:
        yield
    finally:
        SP.span, SP.read = whole, whole_read


def _surah(slot: str) -> int:
    from mushaf_model.span import SUFFIX, wid
    return wid(slot.rstrip(SUFFIX))[0]


def waqf_cites(label: str | None) -> list[str]:
    """The pages of a stop form the engine names with no choice between forms (render/pack.py WAQF_CITES, as the
    catalogue cites the waqf forms: each part's)."""
    from .pack import WAQF_CITES
    return list(dict.fromkeys(c for part in (label or "").split("+") if part for c in WAQF_CITES.get(part, [])))


class Reads:
    """One rāwī's stop and start reads, by slot, cached (Ḥafṣ's are kept for every rāwī of a page)."""

    def __init__(self, m, rawi: str):
        from mushaf_model import span as SP
        self.m, self.rawi = m, rawi
        self.order = SP.projection(rawi)
        self.pos = {s: i for i, s in enumerate(self.order)}
        self._stop: dict[str, dict] = {}
        self._start: dict[str, dict] = {}

    def has(self, slot: str) -> bool:
        return slot in self.pos

    def next(self, slot: str) -> str | None:
        i = self.pos[slot] + 1
        return self.order[i] if i < len(self.order) and _surah(self.order[i]) == _surah(slot) else None

    def stop(self, x: str) -> dict:
        """{"ref", "forms": [(label, cites, {slot: Word} or None)], "default": index, "keys": {key: [wajh…]},
        "sites": {key: {slot}}}: the stop on x (module docstring)."""
        if x in self._stop:
            return self._stop[x]
        i = self.pos[x]
        j = i
        while j > max(0, i - BEFORE) and _surah(self.order[j - 1]) == _surah(x):
            j -= 1
        ref = word_ref(self.order[j], x)
        m, rawi = self.m, self.rawi
        words = m.read(rawi, ref, stop=True, marks=True)
        if words[-1].slot != x:
            raise ValueError(f"{rawi} {ref}: the passage ends on {words[-1].slot}, not {x}")
        labels = m.choices(rawi, ref, stop=True).get("waqf") or {}
        forms, default, gone = [], 0, []
        if labels:
            for k, (lab, cites) in enumerate(labels.items()):
                try:
                    ws = m.read(rawi, ref, {"waqf": lab}, stop=True, marks=True)
                except ValueError:
                    ws = None   # refused with the other keys at their default (a taḥrīr row over the stop)
                forms.append((lab, list(cites or []), ws and {w.slot: w for w in ws}))
                gone.append(hamzah_rules(m.run(rawi, ref, {"waqf": lab}, stop=True), x) if ws else set())
                if lab == words[-1].waqf:
                    default = k
        else:
            # one form: where it changes a hamzah, named as the engine names it (Word.waqf), with its pages (the engine
            # names the stop on a word it leaves as it is too, `tahqiq`: not a form the card has to name)
            run = m.run(rawi, ref, None, stop=True)
            i = run.span.all.index(x)
            lab = words[-1].waqf if changed_hamzahs(run.before[i], run.after[i]) else None
            forms.append((lab, waqf_cites(lab), {w.slot: w for w in words}))
            gone.append(hamzah_rules(run, x))
        pr = m.prepare(rawi, ref, stop=True)
        sites: dict[str, set] = {}
        for o in pr.occs:
            sites.setdefault(o.key or o.cat, set()).add(o.word)
        keys = {k: list(v) for k, v in pr.avail.items() if len(v) > 1}
        got = self._stop[x] = {"ref": ref, "first": self.order[j], "forms": forms, "default": default, "keys": keys,
                               "sites": sites, "gone": gone}
        return got

    def start(self, y: str) -> dict:
        """{"ref", "words": {slot: Word}}: y read as a fresh start and the word after it (module docstring)."""
        if y in self._start:
            return self._start[y]
        i = self.pos[y]
        j = i
        while j < min(len(self.order) - 1, i + AFTER) and _surah(self.order[j + 1]) == _surah(y):
            j += 1
        ref = word_ref(y, self.order[j])
        ws = self.m.read(self.rawi, ref, stop=True, marks=True)
        if ws[0].slot != y:
            raise ValueError(f"{self.rawi} {ref}: the passage begins on {ws[0].slot}, not {y}")
        # y and the word after it; the passage's last word only where it ends the sūrah (stopped there as the page reads it)
        keep = {w.slot: w for w in (ws[:2] if len(ws) > 2 else ws)}
        pr = self.m.prepare(self.rawi, ref, stop=True)
        sites: dict[str, set] = {}
        for o in pr.occs:
            sites.setdefault(o.key or o.cat, set()).add(o.word)
        got = self._start[y] = {"ref": ref, "words": keep, "keys": {k: list(v) for k, v in pr.avail.items() if len(v) > 1},
                                "sites": sites}
        return got


# --- one page --------------------------------------------------------------------------------------------------------

def _cj(x) -> str:
    return json.dumps(x, ensure_ascii=False, sort_keys=True, separators=(",", ":"))


def base_hash(pv: dict) -> str:
    """The first 16 hex digits of the sha256 of a pack-form view's canonical JSON (src/stops.ts `baseHash`)."""
    return hashlib.sha256(_cj(pv).encode("utf-8")).hexdigest()[:16]


def page_stops(m, rawi: str, page: int, hafs: Reads | None = None) -> dict:
    """{"base", "stops": {slot: {"f": [[label, cites, {slot: item} or None]], "d", "k": [[key, wujuh]], "e"?}}} for one
    rāwī and page (the module docstring), items as dicts (the bundle numbers them); every word of the page has a stop."""
    from . import page as P
    from .pack import pack_form, word_items
    lines = P.page_lines(page)
    ref, stop = P.page_span(rawi, lines)
    W = m.read(rawi, ref, stop=stop, marks=True)
    H = m.read("hafs", ref, stop=stop)
    base_pf = pack_form(P.view(m, rawi, lines, page=page, words=W, hafs=H))
    base_items = word_items(base_pf)
    on_page = [w.slot for w in W if P.base(w.slot) in {b for ln in P.text_words(lines) for b in ln}]
    R = Reads(m, rawi)
    Hr = hafs if hafs is not None else (R if rawi == "hafs" else Reads(m, "hafs"))
    flag = {w.slot: w.stop for w in W}
    hflag = {w.slot: w.stop for w in H}

    def put(w, flags):
        return dataclasses.replace(w, stop=flags.get(w.slot, False))

    plans = {}
    for x in on_page:
        s = R.stop(x)
        y = R.next(x)
        st = R.start(y) if y is not None else None
        hs = Hr.stop(x) if Hr.has(x) else None
        hy = Hr.next(x) if Hr.has(x) else None
        hst = Hr.start(hy) if hy is not None else None
        plans[x] = (s, st, hs, hst)

    def spliced(x: str, k: int):
        s, st, hs, hst = plans[x]
        ws = s["forms"][k][2]
        if ws is None:
            return None
        mine: dict = {}
        for slot, w in ws.items():
            if slot == s["first"] and slot != x and _surah_first(R, slot) is False:
                continue   # (read as a start: not the page's word)
            mine[slot] = w
        if st:
            mine.update(st["words"])
        theirs: dict = {}
        if hs:
            hw = hs["forms"][hs["default"]][2] or {}
            theirs.update({sl: w for sl, w in hw.items() if sl in mine or sl == x})
            theirs = {sl: w for sl, w in theirs.items() if not (sl == hs["first"] and sl != x and _surah_first(Hr, sl) is False)}
        if hst:
            theirs.update({sl: w for sl, w in hst["words"].items() if sl in mine})
        return mine, theirs

    out: dict[str, dict] = {}
    idx = {s: i for i, s in enumerate(on_page)}
    nforms = {x: len(plans[x][0]["forms"]) for x in on_page}
    results: dict[str, list] = {x: [None] * nforms[x] for x in on_page}
    for phase in range(STRIDE):
        group = [x for x in on_page if idx[x] % STRIDE == phase]
        for k in range(max((nforms[x] for x in group), default=0)):
            mine, theirs, who = {}, {}, []
            for x in group:
                if k >= nforms[x]:
                    continue
                got = spliced(x, k)
                if got is None:
                    continue
                mine.update(got[0])
                theirs.update(got[1])
                who.append(x)
            if not who:
                continue
            words = [put(mine.get(w.slot, w), flag) for w in W]
            hw = [put(theirs.get(w.slot, w), hflag) for w in H]
            items = word_items(pack_form(P.view(m, rawi, lines, page=page, words=words, hafs=hw)))
            for x in who:
                i = idx[x]
                near = on_page[max(0, i - BEFORE):i + AFTER + 2]
                its = writing_only({sl: items[sl] for sl in near}, x, plans[x][0]["gone"][k])
                results[x][k] = {sl: it for sl, it in its.items() if it != base_items[sl]}
    for x in on_page:
        s, st, hs, hst = plans[x]
        forms = [[lab, cites, results[x][k]] for k, (lab, cites, _) in enumerate(s["forms"])]
        drawn = {sl for f in forms if f[2] for sl in f[2]} | {x}
        keys = {}
        for part in (s, st):
            if part is None:
                continue
            for key, wujuh in part["keys"].items():
                if part["sites"].get(key, set()) & drawn and key != "waqf":
                    keys.setdefault(key, wujuh)
        one = s["forms"][0]
        end = end_of(one[2][x].text) if len(forms) == 1 and one[2] and x in one[2] else None
        for f in forms:
            if f[2] is not None:
                f[2] = {sl: delta(base_items[sl], it) for sl, it in f[2].items()}
        out[x] = {"f": forms, "d": s["default"], "k": [[k_, w_] for k_, w_ in keys.items()]}
        if end is not None:
            out[x]["e"] = end
    return {"base": base_hash(base_pf), "stops": out}


def delta(base: dict, item: dict) -> dict:
    """A word item as the fields where it differs from the page's own item of the slot: a field it lacks is null
    (src/stops.ts `merged` puts them together again)."""
    out = {k: v for k, v in item.items() if base.get(k) != v}
    out.update({k: None for k in base if k not in item})
    return out


def merged(base: dict, d: dict) -> dict:
    """The word item of a `delta` (src/stops.ts `merged`)."""
    out = {k: v for k, v in base.items() if k not in d}
    out.update({k: v for k, v in d.items() if v is not None})
    return out


def _surah_first(R: Reads, slot: str) -> bool:
    i = R.pos[slot]
    return i == 0 or _surah(R.order[i - 1]) != _surah(slot)


def prefill(H: Reads, page: int) -> None:
    """Every stop and start read of Ḥafṣ a page's stops compare with (each rāwī's page reads the same)."""
    from . import page as P
    for x in (b for ln in P.text_words(P.page_lines(page)) for b in ln):
        if H.has(x):
            H.stop(x)
            y = H.next(x)
            if y is not None:
                H.start(y)


# --- the bundle: a rāwī's pages, 8 a file (render.pack.bundle_of) ----------------------------------------------------

def labels_of(labs) -> dict:
    """{label: {ar, en}} of the stop forms named, from data/labels.yaml (render.pack.label_of, the waqf table's), where
    labelled."""
    from .pack import WAQF_TABLE, label_of
    tables = _tables()
    out = {}
    for lab in sorted(labs):
        lb, _ = label_of(lab, WAQF_TABLE, tables)
        if lb:
            out[lab] = lb
    return out


@lru_cache(maxsize=1)
def _tables() -> dict:
    from mushaf_core import yamlio
    from mushaf_core.paths import DATA
    return yamlio.safe_load((DATA / "labels.yaml").read_text(encoding="utf-8"))


def bundle(rawi: str, name: str, pages: dict[int, dict]) -> dict:
    """The published shape of a bundle (module docstring) from its pages' `page_stops`: each distinct item and key row
    once, in the order first met (pages in order), `d` left out where 0, `k` where empty."""
    items, iix, keys, kix, labs, ends = [], {}, [], {}, set(), set()
    out = {}
    for p in sorted(pages):
        st = {}
        for x, e in pages[p]["stops"].items():
            fs = []
            for lab, cites, its in e["f"]:
                if lab is not None:
                    labs.add(lab)
                if its is None:
                    fs.append([lab, cites, None])
                    continue
                o = {}
                for sl, it in its.items():
                    j = _cj(it)
                    if j not in iix:
                        iix[j] = len(items)
                        items.append(it)
                    o[sl] = iix[j]
                fs.append([lab, cites, o])
            row = {"f": fs}
            if e["d"]:
                row["d"] = e["d"]
            ks = []
            for k in e["k"]:
                j = _cj(k)
                if j not in kix:
                    kix[j] = len(keys)
                    keys.append(k)
                ks.append(kix[j])
            if ks:
                row["k"] = ks
            if e.get("e"):
                row["e"] = e["e"]
                ends.add(e["e"])
            st[x] = row
        out[str(p)] = {"base": pages[p]["base"], "stops": st}
    from .pack import PACK_SCHEMA
    return {"schema": SCHEMA, "rawi": rawi, "layout": LAYOUT, "bundle": name, "pack": PACK_SCHEMA,
            "labels": labels_of(labs), "ends": {k: ENDS[k] for k in sorted(ends)}, "items": items, "keys": keys,
            "pages": out}


def unbundle(b: dict, page: int) -> dict:
    """A page of a bundle as `page_stops` gives it (items as deltas; `d` and `k` filled in)."""
    pg = b["pages"][str(page)]
    stops = {}
    for x, row in pg["stops"].items():
        fs = [[lab, cites, None if o is None else {sl: b["items"][i] for sl, i in o.items()}] for lab, cites, o in row["f"]]
        stops[x] = {"f": fs, "d": row.get("d", 0), "k": [b["keys"][i] for i in row.get("k", [])]}
        if row.get("e"):
            stops[x]["e"] = row["e"]
    return {"base": pg["base"], "stops": stops}


# --- the build: incremental, as render.pack's (mushaf_core/reach.py) ---------------------------------------------------

_M = None
_T = None


def _own_code() -> str:
    """The code that makes the stop data, by hash (with the spine, the font and the window): a change to it makes every
    kept page stale. What it reads of the engine and render.pack is traced unit by unit (mushaf_core/reach.py)."""
    from mushaf_core import reach
    from mushaf_core.paths import SPINE
    from . import page as P
    from .pack import PACK_SCHEMA
    h = [hashlib.sha256(f.read_bytes()).hexdigest() for f in (SPINE, P.FONT) if f.exists()]
    # the code that makes the data, by its source (the checks and the command line below it change nothing built)
    from .pack import pack_form, word_items, WAQF_CITES
    return reach.source_of(h, SCHEMA, PACK_SCHEMA, BEFORE, AFTER, STRIDE, word_ref, _order, word_spans, _surah, Reads, _cj,
                           base_hash, page_stops, delta, merged, _surah_first, prefill, end_of, writing_only, _worker,
                           _dump, WRITING_AT_STOP, HAMZAH_SITE, STOP_FAMILY, _seg_key, changed_hamzahs, hamzah_rules,
                           waqf_cites, WAQF_CITES,
                           pack_form, word_items)


def _holds():
    """Whether a unit reads any of some slots: its page's span (render.page.page_span) and the words its last stops
    read after it."""
    from mushaf_model import span as SP
    from . import page as P
    order, pos = P._order()

    @lru_cache(maxsize=None)
    def around(rawi: str, page: int) -> frozenset:
        ref, _ = P.page_span(rawi, P.page_lines(page))
        ws = SP.span(rawi, ref)
        i, j = pos[P.base(ws[0])], pos[P.base(ws[-1])]
        return frozenset(order[max(0, i - 1):j + AFTER + 3])

    def holds(unit: str, slots, ruwat) -> bool:
        rawi, _, page = unit.partition(":")
        rawi = rawi.lstrip("~")
        if ruwat is not None and rawi not in ruwat:
            return False
        return slots is None or not around(rawi, int(page)).isdisjoint({P.base(s) for s in slots})
    return holds


def _beside(unit: str) -> tuple:
    """Every rāwī's unit of a page reads Ḥafṣ's stops of it, made once in the unit `~hafs:page` (`prefill`)."""
    return () if unit.startswith("~") else (f"~hafs:{unit.partition(':')[2]}",)


def _warm() -> None:
    global _M, _T
    from mushaf_core import reach
    from mushaf_model import sources, statements
    from mushaf_model.api import Mushaf
    _T = _T or reach.Tracer()
    if _M is None:
        _M = Mushaf()
        sources.words(), sources.farsh_texts(), statements.load()
        with word_spans():
            page_stops(_M, "hafs", 604)
        gc.collect()
        gc.freeze()


def _worker(job):
    """One page: Ḥafṣ's reads (`~hafs:page`), then each rāwī's stops: [(unit, result, error, lines)], files, seconds."""
    from mushaf_core import reach
    from mushaf_model import records
    page, ruwat = job
    t0 = time.time()
    out = []
    gc.disable()
    with word_spans():
        H = Reads(_M, "hafs")
        reach.fresh_unit(_M)
        records._HAFS.clear()
        err = None
        with _T as ran:
            try:
                prefill(H, page)
            except Exception as e:   # noqa: BLE001 - reported
                err = f"{type(e).__name__}: {e}"
        out.append((f"~hafs:{page}", None, err, ran))
        for rawi in ruwat:
            reach.fresh_unit(_M)
            records._HAFS.clear()
            got = err = None
            with _T as ran:
                try:
                    got = page_stops(_M, rawi, page, H)
                except Exception as e:   # noqa: BLE001 - reported
                    err = f"{type(e).__name__}: {e}"
            out.append((f"{rawi}:{page}", got and _dump(got), err, ran))
    gc.collect()
    return page, out, _T.opened | reach.loaded(), time.time() - t0


def _words_hash() -> str:
    """What a bundle is made of beside its kept pages: the labels table, `ENDS` and the code that bundles them."""
    from mushaf_core import reach
    return hashlib.sha256(_cj([_tables(), ENDS, reach.source_of(bundle, labels_of)]).encode()).hexdigest()[:16]


def _dump(x) -> str:
    return json.dumps(x, ensure_ascii=False, separators=(",", ":"))


def _files(rawi: str, b: str) -> tuple[Path, Path]:
    """(the bundle, its pages as `page_stops` made them)."""
    return OUT / LAYOUT / rawi / f"{b}.json", OUT / "pages" / rawi / f"{b}.json"


def _sha(f: Path) -> str | None:
    return hashlib.sha256(f.read_bytes()).hexdigest() if f.exists() else None


def build(ruwat: list[str], pages: list[int], jobs: int, force: bool = False) -> dict:
    """Builds the pages the edits since the last build reach (mushaf_core/reach.py), and those never built; `force`:
    all. A bundle whose files are not as the build left them is built again."""
    from concurrent.futures import ProcessPoolExecutor
    from multiprocessing import get_context

    from mushaf_core import reach
    from .pack import bundle_of, BUNDLE
    t0 = time.time()
    root = OUT / LAYOUT
    idx_f = root / "index.json"
    index = json.loads(idx_f.read_text()) if idx_f.exists() else {"schema": SCHEMA, "bundles": {}}
    if index.get("schema") != SCHEMA:
        index = {"schema": SCHEMA, "bundles": {}}
    st_f = OUT / "state.json.gz"
    extra = _own_code()
    st, why = None if force else reach.State.load(st_f), ["everything" if force else "nothing kept from an earlier build"]
    if st is None:
        st = reach.State(extra=extra)
    else:
        _, why, st = st.reached(_holds(), _beside, extra=extra)
    wanted = [(r, p) for r in ruwat for p in pages]
    for k in {(r, bundle_of(p)) for r, p in wanted}:
        cur = index["bundles"].get("/".join(k))
        if not cur or cur.get("files") != [_sha(f) for f in _files(*k)]:
            a = int(k[1][1:4])
            for p in range(a, a + BUNDLE):
                st.units.pop(f"{k[0]}:{p}", None)
    by: dict[int, list[str]] = {}
    for r, p in wanted:
        if f"{r}:{p}" not in st.units or f"~hafs:{p}" not in st.units:
            by.setdefault(p, []).append(r)
    todo = sorted(by.items())
    n = sum(len(rs) for rs in by.values())
    if n:
        print(f"stops: building {n} of {len(wanted)} pages ({'; '.join(why)[:300]})", file=sys.stderr, flush=True)
    errors, secs, used = [], 0.0, set()
    fresh: dict[tuple, dict[int, str]] = {}
    if todo:
        _warm()
        with ProcessPoolExecutor(min(jobs, len(todo)), mp_context=get_context("fork")) as ex:
            for i, (page, rows, files, dt) in enumerate(ex.map(_worker, todo), 1):
                secs += dt
                used |= files
                for unit, got, err, ran in rows:
                    if err:
                        errors.append({"unit": unit, "error": err})
                        continue
                    st.add(unit, ran, {"read": round(t0)})
                    if got is not None:
                        rawi = unit.partition(":")[0]
                        fresh.setdefault((rawi, bundle_of(page)), {})[page] = got
                print(f"\r{i}/{len(todo)} pages", end="", file=sys.stderr, flush=True)
        print(file=sys.stderr)
        reach.add_inputs(st, used)
    words = _words_hash()
    if index.get("words") != words:   # (labels or end texts changed: every bundle again from its kept pages)
        for key in index["bundles"]:
            rawi, _, b = key.partition("/")
            fresh.setdefault((rawi, b), {})
        index["words"] = words
    changed = []
    for (rawi, b), got in sorted(fresh.items()):
        f, pf = _files(rawi, b)
        old = json.loads(pf.read_text()) if pf.exists() else {}
        if not got and not old:
            continue
        text = {int(p): _dump(v) for p, v in old.items()}
        changed += [[rawi, p] for p, t in sorted(got.items()) if text.get(p) != t]
        text.update(got)
        pf.parent.mkdir(parents=True, exist_ok=True)
        pf.write_text("{" + ",".join(f'"{p}":{text[p]}' for p in sorted(text)) + "}\n", encoding="utf-8")
        body = bundle(rawi, b, {p: json.loads(t) for p, t in text.items()})
        f.parent.mkdir(parents=True, exist_ok=True)
        f.write_text(_dump(body) + "\n", encoding="utf-8")
        index["bundles"][f"{rawi}/{b}"] = {"pages": sorted(text), "bytes": f.stat().st_size,
                                           "files": [_sha(f), _sha(pf)]}
    if fresh or not idx_f.exists():
        root.mkdir(parents=True, exist_ok=True)
        index["bundles"] = dict(sorted(index["bundles"].items()))
        idx_f.write_text(json.dumps(index, indent=1) + "\n")
    st.save(st_f)
    out = {"pages_built": n, "why": why[:20], "changed": len(changed), "errors": errors,
           "worker_seconds": round(secs, 1), "wall_seconds": round(time.time() - t0, 1)}
    (OUT / "build.json").write_text(json.dumps(out, indent=1) + "\n")
    return out


def load(rawi: str, page: int) -> dict | None:
    """A built page as `page_stops` gives it (None: not built)."""
    from .pack import bundle_of
    f = _files(rawi, bundle_of(page))[0]
    if not f.exists():
        return None
    b = json.loads(f.read_text())
    return unbundle(b, page) if str(page) in b["pages"] else None


def sizes() -> dict:
    """The built bundles: count, bytes raw and gzip-compressed, per rāwī and in all."""
    import gzip
    per: dict[str, list[int]] = {}
    for f in sorted((OUT / LAYOUT).glob("*/*.json")):
        b = f.read_bytes()
        x = per.setdefault(f.parent.name, [0, 0, 0, 0])
        x[0] += 1
        x[1] += len(json.loads(b)["pages"])
        x[2] += len(b)
        x[3] += len(gzip.compress(b, 9))
    tot = [sum(v[i] for v in per.values()) for i in range(4)]
    return {"ruwat": {r: {"bundles": v[0], "pages": v[1], "bytes": v[2], "gzip": v[3]} for r, v in per.items()},
            "all": {"bundles": tot[0], "pages": tot[1], "bytes": tot[2], "gzip": tot[3]}}


# --- the check: the stops against whole āyāt read by the engine ---------------------------------------------------------

def truth(m, rawi: str, page: int, x: str, label: str | None = None) -> dict[str, dict] | None:
    """{slot: item} of the stop on x read from whole passages: the page's span from its start to x, stopped there
    (under `label`), and from the word after x to the span's end, read as the page reads its end; the page view with
    all of their words put in, the items that differ from the page's own. None: the engine refuses the label."""
    from . import page as P
    from .pack import pack_form, word_items
    lines = P.page_lines(page)
    ref, stop = P.page_span(rawi, lines)
    W = m.read(rawi, ref, stop=stop, marks=True)
    H = m.read("hafs", ref, stop=stop)
    base = word_items(pack_form(P.view(m, rawi, lines, page=page, words=W, hafs=H)))
    first, last = W[0].slot, W[-1].slot
    R = Reads(m, rawi)
    mine, theirs = {}, {}
    try:
        a = m.read(rawi, word_ref(first, x), {"waqf": label} if label else None, stop=True, marks=True)
    except ValueError:
        return None
    gone = hamzah_rules(m.run(rawi, word_ref(first, x), {"waqf": label} if label else None, stop=True), x)
    mine.update({w.slot: w for w in a})
    y = R.next(x)
    if y is not None and R.pos[y] <= R.pos[last]:
        mine.update({w.slot: w for w in m.read(rawi, word_ref(y, last), stop=stop, marks=True)})
    Hr = Reads(m, "hafs")
    hs = [w.slot for w in H]
    if x in Hr.pos:
        theirs.update({w.slot: w for w in m.read("hafs", word_ref(hs[0], x), stop=True)})
        hy = Hr.next(x)
        if hy is not None and hy in hs:
            theirs.update({w.slot: w for w in m.read("hafs", word_ref(hy, hs[-1]), stop=stop)})
    flag = {w.slot: w.stop for w in W}
    hflag = {w.slot: w.stop for w in H}
    words = [dataclasses.replace(mine.get(w.slot, w), stop=flag[w.slot]) for w in W]
    hw = [dataclasses.replace(theirs.get(w.slot, w), stop=hflag[w.slot]) for w in H]
    items = writing_only(word_items(pack_form(P.view(m, rawi, lines, page=page, words=words, hafs=hw))), x, gone)
    return {sl: it for sl, it in items.items() if it != base[sl]}


def check_page(m, rawi: str, page: int, slots: list[str] | None = None, got: dict | None = None,
               pv: dict | None = None) -> list[str]:
    """What is wrong with the built stops of a page (`got`, else the built file): its `base` not the pack page's view
    (`pv`, else the built pack's), a stop whose forms differ from `truth` (each form of each slot asked; all the page's words by default), a word
    left out though its stop changes something. Empty: right."""
    from . import page as P
    from .pack import load_pack, word_items
    got = got if got is not None else load(rawi, page)
    if got is None:
        return [f"{rawi} p{page}: not built"]
    out = []
    pv = pv if pv is not None else load_pack(rawi, page)["view"]
    if got["base"] != base_hash(pv):
        out.append(f"{rawi} p{page}: base {got['base']} is not the pack page's view ({base_hash(pv)})")
    base = word_items(pv)
    on = {b for ln in P.text_words(P.page_lines(page)) for b in ln}
    for x in slots or [s for s in base if P.base(s) in on]:
        e = got["stops"].get(x)
        forms = e["f"] if e else [[None, [], {}]]
        for lab, _c, its in forms:
            want = truth(m, rawi, page, x, lab)
            have = None if its is None else {sl: merged(base[sl], d) for sl, d in its.items()}
            if want != have:
                diff = sorted(set(want or {}) ^ set(have or {}) | {sl for sl in set(want or {}) & set(have or {})
                                                                  if want[sl] != have[sl]})
                out.append(f"{rawi} p{page} {x} {lab or 'stop'}: differs from the whole passages at {diff}")
    return out


def next_word_rules(m, rawi: str, page: int, got: dict | None = None,
                    pv: dict | None = None) -> list[tuple[str, str | None, str]]:
    """[(slot, form label, rule category)]: a rule the stop data lists on a stopped word that the engine gives the word
    only because a word follows it: the word's rules in the stop read, against the same passage read with nothing after
    it (`|alone`). Empty: no rule on a stopped word rests on the next word. Inside `word_spans`."""
    from .pack import load_pack, word_items
    got = got if got is not None else load(rawi, page)
    if got is None:
        return []
    base = word_items(pv if pv is not None else load_pack(rawi, page)["view"])
    R = Reads(m, rawi)
    out = []
    for x, e in got["stops"].items():
        if x not in base or not R.has(x):
            continue
        ref = R.stop(x)["ref"]
        for lab, _c, its in e["f"]:
            if its is None:
                continue
            it = merged(base[x], its[x]) if x in its else base[x]
            # (a rule of another word shown on this one, as the page's first word carries the previous page's: `slot`)
            listed = {r["cat"] for r in it.get("rules") or [] if r.get("slot", x) == x}
            try:
                ws = m.read(rawi, ref + "|alone", {"waqf": lab} if lab else None, stop=True)
            except ValueError:
                continue
            alone = {r.cat for r in ws[-1].rules}
            out += [(x, lab, c) for c in sorted(listed - alone)]
    return out


def unlabelled(bundles) -> list[tuple[str, str]]:
    """[(rāwī, label)]: a stop form offered (more than one form, or a named one) whose label data/labels.yaml does not
    name, over built bundles (dicts)."""
    from .pack import WAQF_TABLE, label_of
    tables = _tables()
    out = set()
    for b in bundles:
        for pg in b["pages"].values():
            for row in pg["stops"].values():
                for lab, _c, _its in row["f"]:
                    if lab is not None and label_of(lab, WAQF_TABLE, tables)[0] is None:
                        out.add((b["rawi"], lab))
    return sorted(out)


HAMZAH_SIGNS = frozenset("\u0621\u0623\u0625\u0624\u0626\u0654\u0655")   # a hamzah as written (on the line, on a seat, above or below)
FARSH_FEATURE = "farsh_feature"   # mushaf_model/records.py FARSH_FEATURE: named by the card itself


def _form_rows(b: dict, items_of):
    """(page, slot, label, the stopped word's item in the form, its item in waṣl) over a built bundle; `items_of(rawi,
    page)`: the pack page's word items."""
    for p, pg in b["pages"].items():
        base = None
        for x, row in pg["stops"].items():
            for lab, _c, its in row["f"]:
                if its is None:
                    continue
                if base is None:
                    base = items_of(b["rawi"], int(p))
                if x not in base:
                    continue
                it = merged(base[x], b["items"][its[x]]) if x in its else base[x]
                yield int(p), x, lab, it, base[x]


def contradictions(bundles, items_of) -> list[tuple]:
    """[(rāwī, page, slot, label, kind, category)]: a rule the stop data lists on a stopped word that its stop form
    contradicts. `pronounced`: the form writes fewer hamzahs than waṣl, and more hamzah rules (`HAMZAH_SITE`) say a
    hamzah is pronounced (taḥqīq) than it still writes; `length`: the form's label names a length (…_madd, …_qasr) and
    the word lists the muttaṣil; `tahqiq`: the form keeps the hamzah (its label's part `tahqiq`) and a hamzah rule changes
    it (ibdāl). Empty: none. Read from the data alone (no site of a rule there): a hamzah rule beside a hamzah the form
    keeps is let through, so `pronounced` catches a word whose every changed hamzah is still said to be pronounced."""
    out = []
    for b in bundles:
        for p, x, lab, it, w in _form_rows(b, items_of):
            parts = (lab or "").split("+")
            left = sum(c in HAMZAH_SIGNS for c in it.get("text") or "")
            fewer = left < sum(c in HAMZAH_SIGNS for c in w.get("text") or "")
            own = [r for r in it.get("rules") or [] if r.get("slot", x) == x]
            said = [r for r in own if r.get("cat") in HAMZAH_SITE and str(r.get("wajh")) == "tahqiq"]
            if fewer and len(said) > left:
                out += [(b["rawi"], p, x, lab, "pronounced", r["cat"]) for r in said]
            for r in own:
                cat, wajh = r.get("cat"), str(r.get("wajh"))
                if cat == "muttasil" and any(q.endswith(("_madd", "_qasr")) for q in parts):
                    out.append((b["rawi"], p, x, lab, "length", cat))
                if "tahqiq" in parts and cat in HAMZAH_SITE and wajh.startswith("ibdal"):
                    out.append((b["rawi"], p, x, lab, "tahqiq", cat))
    return out


def unlabelled_rules(bundles, catalogue) -> list[tuple]:
    """[(rāwī, category, wajh)]: a rule the stop data gives a stopped word whose name the word card cannot find: no key
    of the rāwī's options catalogue (`catalogue(rawi)`: render.pack's, by key) for `cat@slot` or `cat`, or no label
    there for its wajh. Empty: every rule the card lists at a stop is named."""
    out = set()
    for b in bundles:
        cat_ = catalogue(b["rawi"])
        for pg in b["pages"].values():
            for x, row in pg["stops"].items():
                for _lab, _c, its in row["f"]:
                    it = b["items"][its[x]] if its and x in its else {}
                    for r in it.get("rules") or []:
                        if r.get("slot", x) != x or r["cat"] == FARSH_FEATURE:
                            continue   # (a farsh feature is named by the card's FEATURE_LABELS: web/test/labels.test.ts)
                        k = cat_.get(f"{r['cat']}@{x}") or cat_.get(r["cat"])
                        if not k or str(r["wajh"]) not in (k.get("labels") or {}):
                            out.add((b["rawi"], r["cat"], str(r["wajh"])))
    return sorted(out)


def _pack_items(rawi: str, page: int) -> dict:
    from .pack import load_pack, word_items
    return word_items(load_pack(rawi, page)["view"])


@lru_cache(maxsize=None)
def _catalogue(rawi: str) -> dict:
    from .pack import OUT as PACK
    f = PACK / "options" / f"{rawi}.json"
    return {k["key"]: k for k in json.loads(f.read_text())["keys"]} if f.exists() else {}


def built_bundles():
    for f in sorted((OUT / LAYOUT).glob("*/*.json")):
        yield json.loads(f.read_text())


def sample(ruwat: list[str], pages: list[int], n: int, seed: int = 3) -> list[tuple[str, int, list[str]]]:
    """(rāwī, page, slots) to check: per rāwī `n` built pages drawn from `pages`, on each every word with more than
    one stop form and as many others drawn."""
    import random
    from . import page as P
    rng = random.Random(seed)
    out = []
    for r in ruwat:
        built = [p for p in pages if load(r, p) is not None]
        for p in sorted(rng.sample(built, min(n, len(built)))):
            got = load(r, p)
            on = {b for ln in P.text_words(P.page_lines(p)) for b in ln}
            many = [x for x, e in got["stops"].items() if len(e["f"]) > 1]
            words = [w for w in Reads_on(r, p) if P.base(w) in on]
            rest = [w for w in words if w not in many]
            out.append((r, p, sorted(set(many + rng.sample(rest, min(len(rest), max(4, len(many))))), key=words.index)))
    return out


def Reads_on(rawi: str, page: int) -> list[str]:
    """The rāwī's slots of a page, in order (his projection)."""
    from mushaf_model import span as SP
    from . import page as P
    on = {b for ln in P.text_words(P.page_lines(page)) for b in ln}
    ref, _ = P.page_span(rawi, P.page_lines(page))
    return [s for s in SP.span(rawi, ref) if P.base(s) in on]


def _pages(spec: str | None) -> list[int]:
    from .pack import pages_in_scope
    if not spec:
        return pages_in_scope()
    out = []
    for part in spec.split(","):
        a, _, b = part.partition("-")
        out += range(int(a), int(b or a) + 1)
    return out


STOP_RUWAT = ("khalaf_an_hamzah", "khallad", "hisham")   # built by default (docs/packs.md, "Stop data")


def main(argv=None):
    from mushaf_core.ruwat import RUWAT
    ap = argparse.ArgumentParser(prog="python -m render.stops", description=__doc__.split("\n\n")[0])
    sub = ap.add_subparsers(dest="cmd", required=True)
    b = sub.add_parser("build")
    b.add_argument("--ruwat", nargs="+", default=list(STOP_RUWAT), help="ruwāt (default: the three of the waqf chapter's "
                   "stops; `all`: the twenty)")
    b.add_argument("--pages")
    b.add_argument("--jobs", type=int, default=7)
    b.add_argument("--force", action="store_true")
    c = sub.add_parser("check")
    c.add_argument("--ruwat", nargs="+", default=list(STOP_RUWAT))
    c.add_argument("--pages")
    c.add_argument("--sample", type=int, default=3, help="pages per rāwī (0: every word of every page asked)")
    sub.add_parser("sizes")
    nw = sub.add_parser("nextword", help="rules on a stopped word that rest on the word after it (sampled pages)")
    nw.add_argument("--ruwat", nargs="+", default=list(STOP_RUWAT))
    nw.add_argument("--pages")
    nw.add_argument("--sample", type=int, default=3, help="pages per rāwī (0: every page)")
    sub.add_parser("labels", help="offered stop forms with no label in data/labels.yaml, and rules on a stopped word "
                   "the card cannot name, over the built data")
    sub.add_parser("forms", help="rules on a stopped word that its stop form contradicts, over the built data")
    a = ap.parse_args(argv)
    ruwat = list(RUWAT) if getattr(a, "ruwat", None) == ["all"] else getattr(a, "ruwat", None)
    if a.cmd == "build":
        got = build(ruwat, _pages(a.pages), a.jobs, a.force)
        print(json.dumps({k: v for k, v in got.items() if k != "errors"}, ensure_ascii=False))
        for e in got["errors"][:20]:
            print("error:", e["unit"], e["error"], file=sys.stderr)
        return 1 if got["errors"] else 0
    if a.cmd == "sizes":
        print(json.dumps(sizes(), indent=1))
        return 0
    if a.cmd == "labels":
        bad = unlabelled(built_bundles())
        for r, lab in bad:
            print(f"{r}: {lab}")
        rules = unlabelled_rules(built_bundles(), _catalogue)
        for r, c, w in rules:
            print(f"{r}: rule {c} {w}")
        print(f"stops labels: {len(bad)} offered forms with no label, {len(rules)} rules the card cannot name")
        return 1 if bad or rules else 0
    if a.cmd == "forms":
        import collections
        bad = contradictions(built_bundles(), _pack_items)
        per = collections.Counter((k, c) for *_, k, c in bad)
        first = {}
        for r, p, x, lab, k, c in bad:
            first.setdefault((k, c), f"{r} p{p} {x} {lab}")
        for (k, c), n in per.most_common():
            print(f"{k} {c}: {n} (e.g. {first[(k, c)]})")
        print(f"stops forms: {len(bad)} rules a stop form contradicts")
        return 1 if bad else 0
    if a.cmd == "nextword":
        import collections
        import random
        from mushaf_model.api import Mushaf
        m = Mushaf()
        rng = random.Random(3)
        pages = _pages(a.pages)
        per = collections.Counter()
        first = {}
        n = 0
        with word_spans():
            for r in ruwat:
                built = [p for p in pages if load(r, p) is not None]
                for p in sorted(rng.sample(built, min(a.sample, len(built))) if a.sample else built):
                    got = next_word_rules(m, r, p)
                    n += 1
                    for x, lab, c in got:
                        per[c] += 1
                        first.setdefault(c, f"{r} {x}")
        for c, k in per.most_common():
            print(f"{c}: {k} (e.g. {first[c]})")
        print(f"stops nextword: {n} pages, {sum(per.values())} rules resting on the next word, {len(per)} kinds")
        return 1 if per else 0
    from mushaf_model.api import Mushaf
    m = Mushaf()
    pages = _pages(a.pages)
    todo = sample(ruwat, pages, a.sample) if a.sample else [(r, p, None) for r in ruwat for p in pages]
    bad, n = [], 0
    with word_spans():
        for r, p, slots in todo:
            got = check_page(m, r, p, slots)
            n += len(slots) if slots else 1
            bad += got
            print(f"{r} p{p}: {len(slots) if slots else 'all'} words, {len(got)} problems", file=sys.stderr)
    for x in bad[:40]:
        print(x)
    print(f"stops check: {len(todo)} pages, {n} words asked, {len(bad)} problems")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
