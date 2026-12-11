"""The statements layer (docs/usul-model.md §5.4), generated from today's tables (§8 step 3): what each rāwī reads at each
site, as data in data/statements/, read by mushaf_model/statements.py (the resolver) without the old engine.

    python3 -m mushaf_model.statements_build            # write data/statements/ and print the report
    python3 -m mushaf_model.statements_build --check    # exit 1 if the files are not what the tables give now
    python3 -m mushaf_model.statements_build --report build/statements/report.txt

Read, never written: data/usul/*.yaml (cases, listed entries, options, kubrā extras), data/place_wujuh.yaml,
data/categories.yaml and data/profiles.yaml (through mushaf_data.usul_tables.where), the old engine's value lists
(mushaf_data.usul.WUJUH), the constants below that no table holds (FIXED, TABLE_CASES, WAQF_SCOPE, the unanchored
lemmas' matching, the second count's wujūh `alt_wujuh`), the old engine's waqf chapter (mushaf_data.generate.WAQF_RAWI /
WAQF_HAMZ_CATS) and its counts (mushaf_data.api.RAS_COUNT). mushaf_model/adapter.py, the throwaway these replaced, imports
them from here.
Nothing is re-read from the books: values, their order and the cites are the tables' as they are. No description,
quote or note of a row is copied: a statement holds its id, rule, selector, values, cite (and `cites`, the old engine's
per-value cites where they differ: its profiles, `Build.old_cites`, and the second count's) and the row it came from.

Written (docs/data.md, "statements/"):

  keys.yaml        every parameter a rule asks (Site.key): its table and case, the table whose listed statements apply
                   to it, and the values the rule takes (a statement's value outside them is not a value of that key);
                   for a choice key, where the old engine lists it (`order`, `order_at`: KEY_ORDER_*) and whether the
                   stop form replaces it (`waqf_form`), read by mushaf_model/choices.py; what its rule record names
                   (`record`: table, case index, own cases, drawn), read by mushaf_model/records.py
  <table>.yaml     one file per data/usul table that some key reads: its cases, listed entries, extras
  place_wujuh.yaml the place entries and their `elsewhere`
  engine.yaml      the old engine's constants and the build's own (not table rows): the ḍabṭ, the waqf chapter's ruwāt,
                   the verse count (and in imala.yaml, kind `count`: the wajh a second count adds, alt_wujuh)
  lemmas.yaml      lemma → the spine slots whose word it is (the selector of a listed word with no place)
  tags.yaml        the base words' tags that come from a place list or a table (base.TAGS kind b): tag → slots
  lexicon.yaml     the word lists the old engine kept in code, which the tags' patterns read (mushaf_model/patterns.py)

The report: rows expressed, and every row not expressed with its reason; the splits made where two rows would be of
equal rank on one site (the old engine's precedence kept, each listed); values a key cannot take.
"""
from __future__ import annotations

import argparse
import re
import sys
from collections import defaultdict
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "data" / "statements"

_HAMZAH = "ءأإؤئٕٔ"


# --- constants no table holds (the build's own; mushaf_model/adapter.py imports them from here) ------------------------

# keys whose rule has one value for every rāwī (the ḍabṭ of the nūn sākinah and tanwīn: nun_sakina's iẓhār, ikhfāʾ and
# iqlāb as Ḥafṣ reads them; Abū Jaʿfar's ikhfāʾ before غ خ is not an engine category)
FIXED = {"dabt": "hafs"}
# keys a rule asks that are not engine categories: the madd_lazim table's cases (every rāwī has one value there)
TABLE_CASES = {"madd_lazim": ("madd_lazim", 0), "madd_lazim_harfi": ("madd_lazim", 1)}
# which hamzahs the stop changes (the waqf stratum's `waqf_hamz`, mushaf_model/waqf.py): the old engine's waqf chapter
# (mushaf_data.generate.WAQF_RAWI, mushaf_data.waqf.forms): Ḥamzah's ruwāt the medial and the final hamzah, Hishām the
# final only (wafi 116-117; muradi 72)
WAQF_SCOPE = {"khalaf_an_hamzah": "all", "khallad": "all", "hisham": "final"}
# the tables whose hamzah another rule may write where Ḥafṣ has none (the ṣilah of أرجه writes أرجئه's sākin hamzah)
UNANCHORED_TABLES = ("ibdal_sakin",)
_STRIP = re.compile("[ءؤئٕٔ]")
_CACHE: dict = {}

# The order the old engine lists a span's choice keys in (mushaf_data.api.Mushaf.prepare's `avail`, which Mushaf.choices,
# render.pack's `keys` and taḥrīr's verdicts follow; docs/history-usul-model.md, "Stage 0, part 3a"), written to keys.yaml as
# `order` ([group, rank]) so that mushaf_model/choices.py lists the keys the same way without the old engine. Group 0: the
# occurrences its detectors find, word by word, each word's in the detectors' order (mushaf_data.usul._DETECTORS: one
# entry per detector below, the categories it gives, then the finer cases mushaf_data.cases.refine makes of them in place,
# the `_waqf` cases of the stop word included); group 1: those `detect` adds at the stop word after every other (the madd
# ʿāriḍ, the tilted ى after a tanwīn, the stop's hamzah); group 2: the listed places' (Mushaf._listed_occs, in
# usul_tables.listed_cats' order), word by word. A key that is no category of the old engine (dabt, the madd_lazim cases,
# waqf_hamz, count) is no choice key: it has no `order`.
KEY_ORDER_DETECTED = (
    ("munfasil",), (), ("silah_mim_hamza", "silah_mim"),
    ("ha_jam_sakin_yaa", "ha_jam_sakin_kasra", "mim_jam_sakin", "ha_jam_yaa"), ("ha_jam_yaqub",),
    ("iltiqa_sakinayn", "iltiqa_sakinayn_tanwin", "iltiqa_sakinayn_aw", "iltiqa_sakinayn_qul"), ("iltiqa_sakinayn_kasr",),
    ("imala_adra",), ("madd_lazim_haraka",), ("imala_fawatih_ra",),
    ("imala_fawatih_ta", "imala_fawatih_ya_yasin", "imala_fawatih_ya_maryam", "imala_fawatih_ha_maryam",
     "imala_fawatih_ha_taha", "imala_fawatih_ha_mim"),
    ("hamzatayn_wasl",), ("silah_ha", "silah_ha_mutaharrik"),
    ("ibdal_sakin", "ibdal_sakin_ayn", "ibdal_sakin_lam", "ibdal_sakin_waqf"), ("naql", "sakt_al"),
    ("idgham_kabir", "idgham_kabir_mim"), ("idgham_kabir_word",), ("sakt_huruf",), ("badal",), ("naql_word",), (),
    ("hamzatayn", "hamzatayn_maksurah", "hamzatayn_madmumah", "hamzatayn_waqf"),
    ("hamzatayn_kal_fath", "hamzatayn_kal_kasr", *(f"hamzatayn_kal_d{k}" for k in range(1, 6))), ("idgham_ghunna",),
    ("imala_ra",), ("imala_nas",), ("imala_kafirin",), ("imala_ya", "imala_ya_ra"), ("hamz_mufrad_fa_damm",),
    ("hadhf_damm",), ("imala_jaa_shaa", "imala_zad", "imala_fiil", "imala_duri_kisai", "imala_tawrah"),
    ("imala_raa", "imala_raa_pronoun", "imala_raa_sakin"), ("lin_hamz",), ("sakt_mafsul",), ("muttasil",))
KEY_ORDER_STOP = ("madd_arid", "hamz_waqf_zaid", "hamz_waqf_final", "hamz_waqf_mid")
KEY_ORDER_LISTED = ("ya_idafa_fath", "ya_idafa_kasr", "ya_idafa_damm", "ya_idafa_lam", "ya_idafa_wasl", "ya_idafa_other",
                    "idgham_saghir_word", "silah_ha_listed", "hamz_mufrad_listed", "ya_zaida_listed", "imala_listed",
                    "naql_listed", "hamzatayn_listed", "hadhf_damm", "ha_jam_dropped", "badal")
# the finer cases refine makes of any imālah class: ranked as the class of the site's letter (rank "class": the rank of
# the key its `imala:<class>` tag names)
KEY_ORDER_CLASS = ("imala_alif_tanith", "imala_ras_ay", "imala_ras_ay_ha", "imala_wasl_sakin", "imala_wasl_sakin_ra")
# keys ranked by their site, keys.yaml `order_at`: [[condition, [group, rank]], …], the first that holds, else `order`
# (choices.py `order_of`). sakt_al on the yāʾ of shayʾ (the site's segment 1) is the detector of the līn's (before lin_hamz),
# not the article's; a badal or ḥadhf of the ḍammah the rule finds only for the table's tag (`listed_only`: without
# `badal_listed`, `hadhf_listed` the rule finds none on the word) is the listed places' (two keys both a detector and
# listed_cats give; where the detector finds it too, the old engine's first occurrence is the detector's); an ى after a tanwīn tilted at the stop only (`imala_stop:` on the site's letter) is one `detect`
# adds at the stop word.
KEY_ORDER_AT = {"sakt_al": [[{"seg": 1}, [0, 31.99]]],
                "badal": [[{"listed_only": "badal_listed"}, [2, KEY_ORDER_LISTED.index("badal")]]],
                "hadhf_damm": [[{"listed_only": "hadhf_listed"}, [2, KEY_ORDER_LISTED.index("hadhf_damm")]]],
                "imala_ya": [[{"stop_tag": "imala_stop:"}, [1, 0.5]]],
                "imala_ya_ra": [[{"stop_tag": "imala_stop:"}, [1, 0.5]]]}
# the stop's hamzah keys, which a rāwī whose waqf stratum changes the stop's hamzahs (WAQF_SCOPE) reads in the stop form
# instead (mushaf_data.generate.WAQF_HAMZ_CATS, dropped by Mushaf._occs): keys.yaml `waqf_form: true`
KEY_WAQF_FORM = ("ibdal_sakin_waqf", "hamzatayn_waqf", "hamz_waqf_final", "hamz_waqf_mid", "hamz_waqf_zaid")
# categories no detector gives (the rāʾ and the lām: docs/history-usul-model.md, "Rāʾ and lām"): never a key of a span
KEY_ORDER_NONE = ("tarqiq_ra", "taghliz_lam")


def key_order(k: str):
    """keys.yaml's `order` of a key: [group, rank] (rank "class": its site's imālah class's), None for no choice key."""
    if k in KEY_ORDER_CLASS:
        return [0, "class"]
    for i, ks in enumerate(KEY_ORDER_DETECTED):
        if k in ks:   # (the openings' detector yields its letters' keys letter by letter: one rank, choices.py sorts by
            # the site's letter)
            return [0, float(i) if ks[0].startswith("imala_fawatih_") else round(i + ks.index(k) / 100, 2)]
    if k in KEY_ORDER_STOP:
        return [1, KEY_ORDER_STOP.index(k)]
    if k in KEY_ORDER_LISTED:
        return [2, KEY_ORDER_LISTED.index(k)]
    return None


def _no_hamzah(word: str) -> str:
    """The word's letters with its hamzahs left out."""
    from mushaf_data.usul import _plain
    return _plain(_STRIP.sub("", word))


def unanchored_slots(t: str, word: str) -> list[str]:
    """The spine slots a listed word of table `t` (UNANCHORED_TABLES) names but cannot be anchored at, because Ḥafṣ's
    word there has no hamzah and the rāwī's comes from another rule: the spine word is the listed word with its
    hamzah left out, and the slot is a place of a listed entry of another table (the rule that writes the hamzah: the
    ṣilah of أرجه, silah_ha's entry). The letters alone also match هي for هيء (47 slots) and Ḥafṣ's نبي for نبيء
    (7), where nothing writes a hamzah (docs/history-usul-model.md, "Before the swap, part 1")."""
    from mushaf_data.spine import words
    W = words()
    if "plain" not in _CACHE:
        idx = defaultdict(list)
        for s, w in W.items():
            idx[_no_hamzah(w)].append(s)
        _CACHE["plain"] = idx
    if ("listed", t) not in _CACHE:
        from mushaf_data import usul_tables as T
        _CACHE["listed", t] = {p for u, tab in T.tables().items() if u != t
                               for e in tab.get("listed") or [] for p in e.get("places") or []}
    n = len(re.findall(f"[{_HAMZAH}]", word))
    return [s for s in _CACHE["plain"].get(_no_hamzah(word), [])
            if len(re.findall(f"[{_HAMZAH}]", W[s])) < n and s in _CACHE["listed", t]]


def alt_wujuh(m=None) -> dict[tuple[str, str, str], tuple[str, list[str]]]:
    """(rāwī, slot, category) → (the category on his second count, the occurrence's wujūh): where the rāwī's other count
    of the ruʾūs al-āy (api.RAS_COUNT) puts the word in another imālah category, the old engine's occurrence adds that
    category's wujūh (Mushaf._occ_wujuh; budur 203). Read from the old engine over the eleven sūrahs, each read whole
    (an āyah read alone gives the same, 2026-12-08), as the build reads RAS_COUNT."""
    if "alt" not in _CACHE:
        from mushaf_data.api import Mushaf, RAS_COUNT
        from mushaf_data.cases import ELEVEN
        m = m or Mushaf()
        out, cites = {}, {}
        for rawi, (_, second) in RAS_COUNT.items():
            if not second:
                continue
            for su in sorted(ELEVEN):
                for o in m.prepare(rawi, str(su))[5]:
                    if o.alt:
                        w = m._occ_wujuh(rawi, o)
                        out[rawi, o.word, o.cat] = (o.alt, list(w))
                        cites[rawi, o.word, o.cat] = {str(v): [str(c) for c in x] for v, x in w.items()}
        _CACHE["alt"], _CACHE["alt_cites"] = out, cites
    return _CACHE["alt"]


def _cite(v: dict) -> list[str]:
    return [str(c) for c in (v.get("cite") or [v.get("via", "")]) if c]


def _compact_cite(per: dict[str, list]) -> list | dict:
    """One list where every rāwī's cite is the same, else rāwī → list."""
    vals = list(per.values())
    if vals and all(v == vals[0] for v in vals):
        return vals[0]
    return per


class Build:
    def __init__(self):
        from mushaf_data import usul_tables as T
        from mushaf_data.ruwat import RUWAT
        from mushaf_data.usul import WUJUH
        self.T, self.RUWAT, self.WUJUH = T, list(RUWAT), WUJUH
        self.tables = T.tables()
        self.files: dict[str, list] = defaultdict(list)
        self.expressed: dict[str, int] = defaultdict(int)      # row kind → rows expressed
        self.not_expressed: list[tuple[str, str, str]] = []    # (row, kind, reason)
        self.splits: list[str] = []
        self.notes: list[str] = []
        self.keys: dict[str, dict] = {}
        self.gone: dict[str, str] = {}   # row → why its last statement went (a split, the waqf chapter)

    # --- the keys ------------------------------------------------------------------------------------------------
    def build_keys(self):
        T, W = self.T, self.WUJUH
        where = T.where()
        for k in W:
            t, case = where.get(k, (T.LISTED_ONLY.get(k), None))
            listed = None if k in T.WASL_SAKIN_CATS else where.get(k, (T.LISTED_ONLY.get(k),))[0]
            self.keys[k] = {"table": t, "case": case, "listed": listed, "values": list(W[k])}
        for k, (t, case) in TABLE_CASES.items():
            # (read as the case only: no listed entry, no vocabulary, default ishbāʿ)
            self.keys[k] = {"table": t, "case": case, "listed": None, "values": None}
        for k in FIXED:
            self.keys[k] = {"table": None, "case": None, "listed": None, "values": None}
        self.keys["waqf_hamz"] = {"table": None, "case": None, "listed": None, "values": ["none", "final", "all"]}
        self.keys["count"] = {"table": None, "case": None, "listed": None, "values": None}
        from mushaf_data.generate import WAQF_HAMZ_CATS, WAQF_RAWI
        if set(KEY_WAQF_FORM) != WAQF_HAMZ_CATS or set(WAQF_SCOPE) != WAQF_RAWI:
            raise ValueError("KEY_WAQF_FORM or WAQF_SCOPE differ from mushaf_data.generate's WAQF_HAMZ_CATS, WAQF_RAWI")
        for k, v in self.keys.items():   # (the old engine's order of choice keys: KEY_ORDER_*)
            o = key_order(k)
            if o is not None:
                v["order"] = o
                if k in KEY_ORDER_AT:
                    v["order_at"] = KEY_ORDER_AT[k]
                if k in KEY_WAQF_FORM:
                    v["waqf_form"] = True
                v["record"] = self.record(k, where)
            elif k in W and k not in KEY_ORDER_NONE:
                raise ValueError(f"category {k} has no place in KEY_ORDER_*")
        for k in where:
            if k not in self.keys:
                self.notes.append(f"categories.yaml row {k} (usul/{where[k][0]} case {where[k][1]}): not an engine category "
                                  "and asked by no rule; its case is expressed through the other keys that read it, if any")

    def record(self, k: str, where: dict) -> dict:
        """keys.yaml's `record` of a choice key: what the old engine's rule record (mushaf_data.api.Rule) says of the
        category, for mushaf_model/records.py: `table` and `case` (Mushaf.read: usul_tables.where's table and the index
        of its case in data/usul/<table>.yaml, whose name the record carries; "" and none where it has no table), `cases`
        (an occurrence's own case, usul.Occ.case → its index: al-Sūsī's mutaqāribayn) and `drawn: false` for a category
        the text cannot show (usul.FEATURE_ONLY: Rule.text_visible). The names stay in data/usul (no text copied here)."""
        from mushaf_data.usul import FEATURE_ONLY
        t, c = where.get(k, ("", 0))
        cases = self.tables[t]["cases"] if t else []
        out = {"table": t, "case": c if t else None}
        if k == "idgham_kabir":   # (usul.Occ.case: the only category whose occurrence names its case)
            out["cases"] = {"mutaqāribayn": next(i for i, x in enumerate(cases)
                                                 if str(x["case"]).startswith("mutaqāribayn"))}
        if k in FEATURE_ONLY:
            out["drawn"] = False
        return out

    def table_keys(self, t: str) -> list[str]:
        return [k for k, v in self.keys.items() if v["listed"] == t]

    # --- cases ---------------------------------------------------------------------------------------------------
    def build_cases(self):
        used = defaultdict(list)
        for k, v in self.keys.items():
            t, case = v["table"], v["case"]
            if t is None or case is None:
                continue
            used[t, case].append(k)
        for t, tab in self.tables.items():
            for i, c in enumerate(tab.get("cases") or []):
                row = f"usul/{t} cases[{i}]"
                if (t, i) not in used:
                    self.not_expressed.append((row, "case", "no rule asks this case (no engine category reads it)"))
                    continue
                self.expressed["case"] += 1
                for k in used[t, i]:
                    vals, cites = {}, {}
                    for r in self.RUWAT:
                        x = (c.get("ruwat") or {}).get(r) or {}
                        ws = [str(w) for w in x.get("wujuh") or []]
                        if ws:
                            vals[r] = ws
                            cites[r] = _cite(x)
                    default = ["ishba"] if k in TABLE_CASES else [self.WUJUH[k][0]]
                    st = {"id": k, "rule": k, "kind": "case", "where": {}, "values": {**vals, "default": default},
                          "cite": _compact_cite(cites), "row": row}
                    per = self.old_cites(k, vals, cites)
                    if per:
                        st["cites"] = per
                    self.files[t].append(st)
        # keys with no case of their own: the default only (the old engine reads such a key as Ḥafṣ, `_cat_wujuh`)
        for k, v in self.keys.items():
            if v["case"] is None and k in self.WUJUH:
                self.files["engine"].append({"id": k, "rule": k, "kind": "engine", "where": {},
                                             "values": {"default": [self.WUJUH[k][0]]}, "cite": [],
                                             "row": "mushaf_data.usul.WUJUH (no table case: the first value, as Ḥafṣ)"})

    def old_cites(self, k: str, vals: dict, cites: dict) -> dict:
        """rāwī → {value: cites} where the old engine cites a case's values otherwise than the row's `cite` (its profile's
        per-value cites, usul_tables.profiles; "as_hafs" where the rāwī has no profile of the key: Mushaf._cat_wujuh), for
        Mushaf.choices' cites (mushaf_model/choices.py)."""
        if k not in self.WUJUH:
            return {}
        prof = self.T.profiles()
        out = {}
        for r, ws in vals.items():
            w = (prof[r].get(k) or {}).get("wujuh")
            if not w and k == "silah_mim_hamza":
                w = (prof[r].get("silah_mim") or {}).get("wujuh")
            old = {str(v): [str(c) for c in x if c] for v, x in w.items()} if w else {self.WUJUH[k][0]: ["as_hafs"]}
            if any(old.get(v, cites.get(r)) != cites.get(r) for v in ws):
                out[r] = {v: old[v] for v in ws if v in old}
        return out

    def _case_statement(self, k: str) -> dict | None:
        for f in self.files.values():
            for s in f:
                if s["rule"] == k and s["kind"] in ("case", "engine") and not s["where"] and "when" not in s:
                    return s
        return None

    def build_silah_mim_hamza(self):
        """A rāwī with no value of his own for the mīm before a hamzah reads the mīm's (Mushaf._cat_wujuh)."""
        own = self._case_statement("silah_mim_hamza")
        mim = self._case_statement("silah_mim")
        voc = self.keys["silah_mim_hamza"]["values"]
        fill, cites = {}, {}
        for r in self.RUWAT:
            mine = [w for w in (own["values"].get(r) or []) if w in voc] if own else []
            theirs = [w for w in (mim["values"].get(r) or []) if w in self.keys["silah_mim"]["values"]]
            if not mine and theirs:
                fill[r] = theirs
                c = mim["cite"]
                cites[r] = c.get(r, []) if isinstance(c, dict) else c
        if fill:
            self.files["silah_mim"].append({"id": "silah_mim_hamza", "rule": "silah_mim_hamza", "kind": "case",
                                            "where": {}, "values": fill, "cite": _compact_cite(cites),
                                            "row": mim["row"] + " (the mīm before a hamzah, where its own case names no value)"})
            if own:
                for r in fill:
                    own["values"].pop(r, None)
            self.notes.append(f"silah_mim_hamza: {len(fill)} ruwāt read silah_mim's case (Mushaf._cat_wujuh's fallback)")

    # --- place_wujuh ---------------------------------------------------------------------------------------------
    def build_places(self):
        from mushaf_data.paths import DATA
        from mushaf_data import yamlio
        rows = yamlio.safe_load((DATA / "place_wujuh.yaml").read_text(encoding="utf-8")) or []
        seen = set()
        for i, p in enumerate(rows):
            row = f"place_wujuh[{i}]"
            r, k = p["rawi"], p["category"]
            cite = [str(p["cite"])] if p.get("cite") else []
            if not cite:
                self.notes.append(f"{row} ({r}, {k}, {p['word']}): no `cite` field (its `source` is free text, not "
                                  "copied); the statement's cite is empty")
            st = {"id": "{key}@{place}", "rule": k, "kind": "place", "where": {"place": [p["word"]]},
                  "values": {r: [str(w) for w in p["wujuh"]]}, "cite": cite, "row": row}
            # its choice is its own where a listed entry also names the rāwī here with other values (Mushaf._key's
            # second test; the entry itself is shadowed by this statement)
            lw = self.T.listed_wujuh(r, k, p["word"])
            if lw and set(lw) != {str(w) for w in p["wujuh"]}:
                st["own_key"] = True
                self.notes.append(f"{row}: its choice is its own (`own_key`): a listed entry names {r} here with "
                                  f"{list(lw)} (Mushaf._key)")
            self.files["place_wujuh"].append(st)
            if (r, k) not in seen:   # (the first entry's `elsewhere`, as Mushaf._cat_wujuh reads it)
                seen.add((r, k))
                self.files["place_wujuh"].append({"id": "{key}", "rule": k, "kind": "elsewhere", "where": {},
                                                  "values": {r: [str(w) for w in p.get("elsewhere") or []]},
                                                  "cite": cite, "row": row + " elsewhere"})
                case = self._case_statement(k)
                if case is not None and r in case["values"]:
                    case["values"].pop(r)
                    if isinstance(case["cite"], dict):
                        case["cite"].pop(r, None)
                    self.splits.append(f"{case['row']} ({k}): {r} left out, {row}'s `elsewhere` is his value away "
                                       "from the place (Mushaf._cat_wujuh)")
            self.expressed["place_wujuh"] += 1

    # --- listed entries --------------------------------------------------------------------------------------------
    def build_listed(self):
        from mushaf_data.spine import words
        W = words()
        order = list(W)
        nxt = dict(zip(order, order[1:]))
        prv = dict(zip(order[1:], order))
        read = {v["listed"] for v in self.keys.values() if v["listed"]}
        self.lemmas: dict[str, list[str]] = {}
        alan = self.T.alan_places()
        for t, tab in self.tables.items():
            for i, e in enumerate(tab.get("listed") or []):
                row = f"usul/{t} listed[{i}]"
                if t not in read:
                    self.not_expressed.append((row, "listed", f"no rule reads the {t} table's listed entries"))
                    continue
                ruwat = {r: [str(w) for w in v] for r, v in (e.get("ruwat") or {}).items() if v}
                if not ruwat:
                    self.not_expressed.append((row, "listed", "names no rāwī (no `ruwat`)"))
                    continue
                ps = list(e.get("places") or [])
                if t == "idgham_kabir":   # (usul_tables.listed_at: a run's last word merges by its own rule)
                    pset = set(ps)
                    ps = [p for p in ps if not (nxt.get(p) not in pset and prv.get(p) in pset)]
                base = {"rule": f"table:{t}", "kind": "listed", "values": ruwat, "cite": [str(c) for c in e.get("cite") or []],
                        "row": row}
                made = False
                if ps:
                    own = [p for p in ps if p in alan and t == "badal"]
                    rest = [p for p in ps if p not in own]
                    if rest:
                        self.files[t].append({"id": "{key}@{place}", **base, "where": {"place": rest}})
                    if own:   # (the lām of آلآن: its badal is its own choice, api._key; budur 146-147)
                        self.files[t].append({"id": "{key}@{place}", **base, "where": {"place": own}, "own_key": True})
                        self.splits.append(f"{row}: the places of آلآن's lām ({', '.join(own)}) in a statement of their "
                                           "own whose choice is its own (`own_key`: Mushaf._key, usul_tables.alan_places)")
                    made = True
                if t in UNANCHORED_TABLES:
                    # a listed word that names a hamzah Ḥafṣ's word lacks (al-Sūsī's أرجئه, wafi 100): matched by its
                    # letters without the hamzah where another rule writes the hamzah (unanchored_slots), as a lemma
                    # selector
                    lem = []
                    for x in e.get("words") or []:
                        x = str(x)
                        slots = unanchored_slots(t, x)
                        if slots:
                            self.lemmas.setdefault(x, [])
                            self.lemmas[x] = sorted(set(self.lemmas[x]) | set(slots), key=order.index)
                            lem.append(x)
                    if lem:
                        # (its choice is the key's: the old engine has no occurrence there, Mushaf._key)
                        self.files[t].append({"id": "{key}", **base, "where": {"lemma": lem}})
                        made = True
                if not made:
                    self.not_expressed.append((row, "listed", "no place (flagged or unanchored) and no word to match"))

    # --- the yāʾ al-iḍāfah's own case at a place ----------------------------------------------------------------------
    def build_refile(self):
        from mushaf_data.spine import words
        pos = {x: i for i, x in enumerate(words())}
        by = defaultdict(list)
        for slot, cats in sorted(self.T._ya_places().items(), key=lambda x: pos.get(x[0], len(pos))):
            by[tuple(cats)].append(slot)
        for cats, slots in sorted(by.items()):
            self.files["ya_idafa"].append({"id": cats[0], "rule": "table:ya_idafa", "kind": "refile",
                                           "where": {"place": slots}, "as": list(cats), "values": {}, "cite": [],
                                           "row": "usul/ya_idafa listed (the case each place is listed under)"})

    # --- extras --------------------------------------------------------------------------------------------------
    def build_extras(self):
        for key, e in self.T.extras().items():
            row = f"usul/{e['table']} {e['kind']}[{e['id']}]"
            add = e.get("adds")
            if not add:
                self.not_expressed.append((row, e["kind"], "no `adds`: the engine does not model it "
                                                         "(usul_tables.extras: modelled False)"))
                continue
            k = add["category"]
            case = self._case_statement(k)
            vals = {}
            for r in e["ruwat"]:
                have = [w for w in ((case or {}).get("values", {}).get(r) or []) if w in self.WUJUH[k]] \
                    or [self.WUJUH[k][0]]
                vals[r] = have + [w for w in add["wujuh"] if w not in have]
            when = {"edition": "kubra"} if e["kind"] == "kubra" else {"option": key}
            self.files[e["table"]].append({"id": k, "rule": k, "kind": "extra", "where": {}, "when": when,
                                           "values": vals, "cite": [str(c) for c in e.get("cite") or []], "row": row})
            self.expressed[e["kind"]] += 1

    # --- the engine's constants ----------------------------------------------------------------------------------
    def build_engine(self):
        from mushaf_data.api import RAS_COUNT
        from mushaf_data.generate import WAQF_HAMZ_CATS, WAQF_RAWI
        E = self.files["engine"]
        for k, v in FIXED.items():
            E.append({"id": k, "rule": k, "kind": "engine", "where": {}, "values": {"default": [v]}, "cite": [],
                      "row": "mushaf_model.statements_build.FIXED (one value for every rāwī)"})
        E.append({"id": "waqf_hamz", "rule": "waqf_hamz", "kind": "engine", "where": {},
                  "values": {**{r: [v] for r, v in sorted(WAQF_SCOPE.items())}, "default": ["none"]},
                  "cite": ["wafi 116-117", "muradi 72"], "row": "mushaf_model.statements_build.WAQF_SCOPE"})
        E.append({"id": "count", "rule": "count", "kind": "engine", "where": {},
                  "values": {**{r: [c for c in v if c] for r, v in sorted(RAS_COUNT.items())}, "default": ["kufi"]},
                  "cite": [], "row": "mushaf_data.api.RAS_COUNT (the rāwī's verse count; the second, where there is "
                                     "one, adds a wajh at the ruʾūs al-āy)"})
        for k in sorted(WAQF_HAMZ_CATS):
            # the waqf chapter's ruwāt read the stopped hamzah by the waqf stratum, not by the waṣl rule
            E.append({"id": k, "rule": k, "kind": "engine", "where": {},
                      "values": {r: [self.WUJUH[k][0]] for r in sorted(WAQF_RAWI)}, "cite": [],
                      "row": "mushaf_data.generate.WAQF_RAWI (the waqf chapter's ruwāt: the rule leaves the word, the "
                             "waqf stratum writes its stop form)"})
            case = self._case_statement(k)
            if case is not None:
                gone = [r for r in sorted(WAQF_RAWI) if r in case["values"]]
                for r in gone:
                    case["values"].pop(r)
                    if isinstance(case["cite"], dict):
                        case["cite"].pop(r, None)
                if gone:
                    self.splits.append(f"{case['row']} ({k}): {', '.join(gone)} left out, the waqf chapter's ruwāt "
                                       "(engine.yaml)")

    def drop_chapter_from_listed(self):
        """The waqf chapter's ruwāt read their stopped hamzah by the waqf stratum, whatever a listed entry of the
        table says (the adapter answers the chapter's keys before any listed entry). Where every key of a table is a
        chapter key, its listed statements leave those ruwāt out; elsewhere a listed statement naming them is reported."""
        from mushaf_data.generate import WAQF_HAMZ_CATS, WAQF_RAWI
        for t in sorted({v["listed"] for v in self.keys.values() if v["listed"]}):
            ks = self.table_keys(t)
            chapter = [k for k in ks if k in WAQF_HAMZ_CATS]
            if not chapter:
                continue
            for st in list(self.files.get(t, [])):
                if st["kind"] != "listed":
                    continue
                named = sorted(set(st["values"]) & WAQF_RAWI)
                if not named:
                    continue
                if len(chapter) < len(ks):
                    self.splits.append(f"UNRESOLVED {st['row']}: names {named}, and the table has keys outside the "
                                       "waqf chapter")
                    continue
                for r in named:
                    st["values"].pop(r)
                    if isinstance(st["cite"], dict):
                        st["cite"].pop(r, None)
                self.splits.append(f"{st['row']}: {', '.join(named)} left out (the waqf chapter's ruwāt: the old "
                                   "engine reads their stop by mushaf_data.waqf.forms, not by this entry)")
                if not st["values"]:
                    self.files[t].remove(st)
                    self.gone.setdefault(st["row"], "names only the waqf chapter's ruwāt, who read their stop by the waqf "
                                                    "stratum (mushaf_data.waqf.forms), not by this entry")

    def count_rows(self):
        """Rows expressed: a listed row with at least one statement left."""
        rows = {s["row"] for f in self.files.values() for s in f if s["kind"] == "listed"}
        made = 0
        for t, tab in self.tables.items():
            for i, _ in enumerate(tab.get("listed") or []):
                row = f"usul/{t} listed[{i}]"
                if row in rows:
                    made += 1
                elif not any(r == row for r, _, _ in self.not_expressed):
                    self.not_expressed.append((row, "listed", self.gone.get(row, "no statement left (unexplained)")))
        self.expressed["listed"] = made

    def build_second_count(self):
        """Where a rāwī's second count of the ruʾūs al-āy puts the word in another imālah category, the old engine's
        occurrence adds that category's wujūh (Mushaf._occ_wujuh, budur 203): a place statement for the key, with the
        occurrence's values (alt_wujuh). Not a table row: it follows from data/counts.yaml and api.RAS_COUNT."""
        by, per = defaultdict(dict), defaultdict(dict)
        for (r, slot, cat), (alt, ws) in sorted(alt_wujuh().items()):
            by[cat, slot][r] = ws
            per[cat, slot][r] = _CACHE["alt_cites"][r, slot, cat]   # (the old engine's cites per value: `cites`)
        for (cat, slot), vals in sorted(by.items()):
            case = self._case_statement(cat)
            own = {r: [w for w in (case["values"].get(r) or case["values"].get("default") or []) if w in self.WUJUH[cat]]
                   for r in vals} if case else {}
            if all(set(vals[r]) == set(own.get(r, [])) for r in vals):
                continue   # (the second count adds nothing here)
            self.files["imala"].append({"id": "{key}@{place}", "rule": cat, "kind": "count", "where": {"place": [slot]},
                                        "values": vals, "cite": ["budur 203"], "cites": dict(per[cat, slot]),
                                        "row": "api.RAS_COUNT, data/counts.yaml (the second count's wajh, "
                                               "Mushaf._occ_wujuh)"})
            self.notes.append(f"{cat} at {slot}: {', '.join(sorted(vals))} read their second count's wajh as well "
                              "(a statement of kind `count`)")

    # --- equal rank on one site: the old engine's precedence, by a split -----------------------------------------------
    def split_listed_overlaps(self):
        """Two listed entries of one table at one place naming one rāwī: usul_tables.listed_wujuh takes the first whose
        values the key takes. Where the same entry wins for every key of the table, the others leave the rāwī out at
        that place (each loses the place and a copy at the place alone names its other ruwāt). Where different entries
        win for different keys, every entry leaves him out there and a statement for each key (rule: the key, which
        is more specific than its table) gives him the winner's values."""
        for t in sorted({v["listed"] for v in self.keys.values() if v["listed"]}):
            sts = [s for s in self.files.get(t, []) if s["kind"] == "listed" and "place" in s["where"]]
            keys = self.table_keys(t)
            at = defaultdict(list)
            for s in sts:
                for p in s["where"]["place"]:
                    at[p].append(s)
            drops = defaultdict(set)   # (statement, place) → ruwāt it leaves out there
            told = defaultdict(list)   # (loser row, winner row, rāwī) → places
            for p, group in at.items():
                if len(group) < 2:
                    continue
                for r in self.RUWAT:
                    named = [s for s in group if r in s["values"]]
                    if len(named) < 2:
                        continue
                    win = {}
                    for k in keys:
                        voc = self.keys[k]["values"]
                        w = next((s for s in named if [v for v in s["values"][r] if voc is None or v in voc]), None)
                        if w is not None:
                            win[k] = w
                    ws = {id(w) for w in win.values()}
                    if len(ws) <= 1:
                        first = next(iter(win.values()), named[0])
                        for s in named:
                            if s is not first:
                                drops[id(s), p].add(r)
                                told[s["row"], first["row"], r].append(p)
                        continue
                    for s in named:
                        drops[id(s), p].add(r)
                    for k, w in win.items():
                        self.files[t].append({"id": "{key}@{place}", "rule": k, "kind": "listed", "where": {"place": [p]},
                                              "values": {r: w["values"][r]}, "cite": w["cite"], "row": w["row"]})
                    self.splits.append(f"{t} at {p} for {r}: the entries {sorted({s['row'] for s in named})} win for "
                                       f"different keys; one statement per key ({', '.join(f'{k} ← {w['row']}' for k, w in sorted(win.items()))})")
            byid = {id(s): s for s in sts}
            for (sid, p), rs in drops.items():
                self._drop(byid[sid], p, rs, t)
            for (lose, winr, r), ps in sorted(told.items()):
                self.splits.append(f"{lose}: {r} left out at {len(ps)} place(s) ({', '.join(ps[:4])}{' …' if len(ps) > 4 else ''}), "
                                   f"where {winr} comes first (usul_tables.listed_wujuh)")

    def _drop(self, s: dict, p: str, rs: set, t: str):
        """Leave ruwāt rs out of statement s at place p: s loses the place, and a copy at p alone names the others."""
        f = self.files[t]
        s["where"] = {"place": [x for x in s["where"]["place"] if x != p]}
        rest = {k: v for k, v in s["values"].items() if k not in rs}
        if rest:
            f.insert(f.index(s) + 1, {**s, "where": {"place": [p]}, "values": rest})
        if not s["where"]["place"]:
            f.remove(s)
            self.gone.setdefault(s["row"], "every place and rāwī it names is shadowed by an earlier entry of its table "
                                           "(usul_tables.listed_wujuh takes the first)")

    def split_lemma_overlaps(self):
        """The first lemma entry that names the rāwī wins (as adapter.unanchored takes it); a later lemma statement
        leaves him out where an earlier one's lemma covers the same slot."""
        for t, f in list(self.files.items()):
            lem = [s for s in f if s["kind"] == "listed" and "lemma" in s["where"]]
            seen = defaultdict(set)   # slot → ruwāt already named
            for s in lem:
                slots = {x for w in s["where"]["lemma"] for x in self.lemmas[w]}
                for slot in sorted(slots):
                    clash = set(s["values"]) & seen[slot]
                    if clash:
                        self.splits.append(f"UNRESOLVED {s['row']}: lemma slot {slot} already named for {sorted(clash)}")
                for slot in slots:
                    seen[slot] |= set(s["values"])

    def run(self):
        self.build_keys()
        self.build_cases()
        self.build_silah_mim_hamza()
        self.build_places()
        self.build_listed()
        self.build_refile()
        self.build_extras()
        self.build_engine()
        self.build_second_count()
        self.drop_chapter_from_listed()
        self.split_listed_overlaps()
        self.split_lemma_overlaps()
        self.count_rows()
        return self

    # --- output --------------------------------------------------------------------------------------------------
    def documents(self) -> dict[str, object]:
        out = {"keys.yaml": self.keys, "lemmas.yaml": self.lemmas, "tags.yaml": tag_places(), "lexicon.yaml": lexicon()}
        for name, sts in sorted(self.files.items()):
            out[f"{name}.yaml"] = sts
        return out

    def report(self) -> str:
        from collections import Counter
        kinds = Counter(s["kind"] for f in self.files.values() for s in f)
        rows = sum(self.expressed.values()) + len(self.not_expressed)
        lines = [f"Statements: {sum(kinds.values())} ({', '.join(f'{k} {v}' for k, v in sorted(kinds.items()))}) "
                 f"in {len(self.files)} files; keys {len(self.keys)}; lemmas {len(self.lemmas)}",
                 f"Rows: {rows}; expressed {sum(self.expressed.values())} "
                 f"({', '.join(f'{k} {v}' for k, v in sorted(self.expressed.items()))}); "
                 f"not expressed {len(self.not_expressed)}"]
        why = defaultdict(list)
        for row, kind, reason in self.not_expressed:
            why[kind, reason].append(row)
        lines.append("\nNot expressed, by reason:")
        for (kind, reason), rs in sorted(why.items(), key=lambda x: (-len(x[1]), x[0])):
            lines.append(f"  {len(rs):4} {kind}: {reason}")
            lines += [f"         {r}" for r in rs]
        lines.append("\nSplits (equal rank on one site: the old engine's precedence kept):")
        lines += [f"  {s}" for s in self.splits] or ["  none"]
        lines.append("\nNotes:")
        lines += [f"  {s}" for s in self.notes]
        bad = self.outside()
        lines.append(f"\nValues a key does not take ({len(bad)}; left in the statements as the table has them, "
                     "the resolver leaves them out):")
        lines += [f"  {x}" for x in bad]
        return "\n".join(lines) + "\n"

    def outside(self) -> list[str]:
        """(row, rāwī, value) where no key the statement applies to takes the value."""
        out = []
        for f in self.files.values():
            for s in f:
                keys = [s["rule"]] if s["rule"] in self.keys else self.table_keys(s["rule"].removeprefix("table:"))
                vocs = [self.keys[k]["values"] for k in keys]
                if any(v is None for v in vocs):
                    continue
                take = set().union(*map(set, vocs)) if vocs else set()
                for r, vs in s["values"].items():
                    for v in vs:
                        if v not in take:
                            out.append(f"{s['row']} {r}: {v}")
        return sorted(set(out))


def tag_places() -> dict[str, list[str]]:
    """tags.yaml: tag → slots in the spine's order, from the old engine's place functions over today's tables
    (mushaf_model/base_tags.py lists them)."""
    from mushaf_data import usul_tables as T
    from mushaf_data.cases import VERB_YAHYA, ras_ay
    from mushaf_data.counts import COUNTS
    from mushaf_data.spine import words
    from mushaf_data.usul import _mutaq_places
    from mushaf_model.base_tags import PLACE_TAGS
    fns = {"silah_listed": T._silah_listed_places, "ya_idafa": lambda: T._ya_places().keys(),
           "badal_listed": T._badal_listed_places, "hamz_mufrad_listed": T._hamz_mufrad_places,
           "hamzatayn_listed": T._hamzatayn_listed_places, "naql_listed": T._naql_listed_places,
           "hadhf_listed": T._hadhf_damm_places, "kabir_listed": _mutaq_places,
           "saghir_listed": T._saghir_word_places, "ha_dropped": T._ha_dropped_places,
           "ya_zaida": T._ya_zaida_places, "imala_listed": T._imala_listed_places, "verb_yahya": lambda: VERB_YAHYA}
    order = list(words())
    out = {}
    for tag in PLACE_TAGS:
        got = set(fns[tag]())
        out[tag] = [s for s in order if s in got] + sorted(got - set(order))
    for c in COUNTS:
        out[f"ras_ay:{c}"] = [s for s in order if ras_ay(s, c)]
    return out


def lexicon() -> dict[str, dict]:
    """lexicon.yaml: the word lists the old engine keeps in its code, copied as they are (mushaf_model/base_tags.py lists
    them; mushaf_model/patterns.py reads them). A pattern is the old regular expression's text; nothing is added."""
    from mushaf_data import cases as C
    from mushaf_data import occurrences as O
    from mushaf_data import usul as U
    from mushaf_data.spine import words
    # imala_excluded's one place in code (زكى, never tilted only at one āyah): the āyāt where it says so, over the spine
    only = {}
    for s, w in words().items():
        if O.skel(w) == "زكي" and O.imala_excluded(w, s):
            only.setdefault("زكي", []).append(":".join(s.split(":")[:2]))
    return {
        "root_ha": {"from": "mushaf_data.usul.ROOT_HA", "cite": ["wafi 68"], "pattern": U.ROOT_HA.pattern},
        "ha_yaa": {"from": "mushaf_data.usul.HA_YAA", "cite": ["wafi 51"], "pattern": U.HA_YAA.pattern},
        "faala": {"from": "mushaf_data.cases.FAALA", "cite": ["wafi 150"], "words": list(C.FAALA)},
        "never_mumal": {"from": "mushaf_data.occurrences.NEVER_MUMAL_PLAIN", "cite": ["wafi 142-143"],
                        "words": sorted(O.NEVER_MUMAL_PLAIN),
                        "only_at": {k: sorted(set(v)) for k, v in only.items()}},
        "fawatih_letters": {"from": "mushaf_data.usul.FAWATIH_LETTERS", "cite": ["wafi 284-285", "idah 141", "idah 144"],
                            "openings": {k: [[c, n] for c, n in v] for k, v in U.FAWATIH_LETTERS.items()}},
        "word_imala": {"from": "mushaf_data.usul.WORD_IMALA", "cite": ["wafi 150-151", "wafi 153-154", "wafi 230"],
                       "entries": [{"category": c, "pattern": rx.pattern} for c, rx in U.WORD_IMALA]},
    }


HEADER = ("# Generated by `python3 -m mushaf_model.statements_build` from today's tables (docs/usul-model.md §5.4, "
          "§8 step 3).\n# Do not edit: change the table and regenerate. Schema: docs/data.md, \"statements/\".\n")


def dump(doc) -> str:
    return HEADER + yaml.safe_dump(doc, allow_unicode=True, sort_keys=False, default_flow_style=None, width=120)


def generate() -> tuple[dict[str, str], str]:
    """{file name: text} and the report."""
    b = Build().run()
    return {n: dump(d) for n, d in b.documents().items()}, b.report()


def stale(out: Path = OUT) -> list[str]:
    """The files of `out` that differ from what the tables give now (or are missing, or extra)."""
    files, _ = generate()
    have = {p.name for p in out.glob("*.yaml")} if out.exists() else set()
    bad = [n for n, t in files.items() if not (out / n).exists() or (out / n).read_text(encoding="utf-8") != t]
    return sorted(bad + [n for n in have - set(files)])


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--check", action="store_true", help="exit 1 if data/statements is stale")
    ap.add_argument("--report", help="also write the report to this file")
    a = ap.parse_args(argv)
    files, report = generate()
    if a.check:
        bad = stale()
        print("data/statements: " + (f"stale: {', '.join(bad)}" if bad else "as generated"))
        return 1 if bad else 0
    OUT.mkdir(parents=True, exist_ok=True)
    for p in OUT.glob("*.yaml"):
        if p.name not in files:
            p.unlink()
    for n, t in files.items():
        (OUT / n).write_text(t, encoding="utf-8")
    print(report)
    if a.report:
        Path(a.report).parent.mkdir(parents=True, exist_ok=True)
        Path(a.report).write_text(report, encoding="utf-8")
    return 0


if __name__ == "__main__":
    sys.exit(main())
