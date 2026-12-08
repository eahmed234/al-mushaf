"""Parameters per rāwī, for the spike and the ported strata (docs/usul-model.md §8 steps 1-2): asks the old engine's
tables which value a rāwī has at a site and hands it to the rule as a parameter. Throwaway: the statements layer (§5.4) replaces it.

    p = Params(m, rawi, slots, prepared, choice)
    p(key, word index)       the value: the old engine's own choice where it has an occurrence of that category at that
                             word, else the rāwī's wujūh there (place entry, listed entry, table case: Mushaf._wujuh) and
                             the first of them or the one `choice` names
"""
from __future__ import annotations

from mushaf_data import usul_tables

# keys whose rule has one value for every rāwī (the ḍabṭ of the nūn sākinah and tanwīn: nun_sakina's iẓhār, ikhfāʾ and
# iqlāb as Ḥafṣ reads them; Abū Jaʿfar's ikhfāʾ before غ خ is not an engine category)
FIXED = {"dabt": "hafs"}
# keys a rule asks that are not engine categories: the madd_lazim table's cases (every rāwī has one value there)
TABLE_CASES = {"madd_lazim": ("madd_lazim", 0), "madd_lazim_harfi": ("madd_lazim", 1)}


def place_key(key: str, slot: str) -> str:
    """The table's own case for a yāʾ al-iḍāfah place, where the rule's case (read from the next word) is another: the
    table files four yāʾāt under «before hamzat al-qaṭʿ maksūrah» whose next word has no hamzah (ذريتي 2:124, 14:37,
    14:40; تدعونني 40:42). A place selector of the statements layer; here the adapter's."""
    if key.startswith("ya_idafa_"):
        cats = usul_tables._ya_places().get(slot) or []
        if cats and key not in cats:
            return cats[0]
    return key


_HAMZAH = "\u0621\u0623\u0625\u0624\u0626\u0654\u0655"


def _no_hamzah(word: str) -> str:
    from mushaf_data.usul import _plain
    import re
    return _plain(re.sub("[\u0621\u0624\u0626\u0654\u0655]", "", word))


# the tables whose hamzah another rule may write where Ḥafṣ has none (the ṣilah of أرجه writes أرجئه's sākin hamzah)
UNANCHORED_TABLES = ("ibdal_sakin",)


def unanchored(rawi: str, key: str, slot: str) -> list[str] | None:
    """A listed entry's wujūh for the rāwī at a word the entry names but could not be anchored at, because Ḥafṣ's word
    there has no hamzah (the rāwī's hamzah comes from another rule: أرجئه, whose hamzah the ṣilah of the listed hāʾ writes;
    ibdal_sakin's entry, wafi 100, names it but has no place for it). Matched by the entry's own `words`, the hamzah
    left out, against the spine word; only where the entry's word has a hamzah the spine word lacks. A place selector of the statements
    layer; here the adapter's."""
    import re
    from mushaf_data.spine import words
    from mushaf_data.usul import WUJUH
    t = usul_tables.where().get(key, (None,))[0]
    w = words().get(slot, "")
    if t not in UNANCHORED_TABLES or not w:
        return None
    plain, n = _no_hamzah(w), len(re.findall(f"[{_HAMZAH}]", w))
    for e in usul_tables.tables()[t].get("listed") or []:
        vals = [v for v in ((e.get("ruwat") or {}).get(rawi) or []) if v in WUJUH.get(key, [])]
        if vals and any(_no_hamzah(str(x)) == plain and len(re.findall(f"[{_HAMZAH}]", str(x))) > n
                        for x in e.get("words") or []):
            return vals
    return None


# which hamzahs the stop changes (the waqf stratum's `waqf_hamz`, mushaf_model/waqf.py): the old engine's waqf chapter
# (mushaf_data.generate.WAQF_RAWI, mushaf_data.waqf.forms): Ḥamzah's ruwāt the medial and the final hamzah, Hishām the
# final only (wafi 116-117; muradi 72)
WAQF_SCOPE = {"khalaf_an_hamzah": "all", "khallad": "all", "hisham": "final"}


_ALT: dict = {}


def alt_wujuh(m=None) -> dict[tuple[str, str, str], tuple[str, list[str]]]:
    """(rāwī, slot, category) → (the category on his second count, the occurrence's wujūh): where the rāwī's other count
    of the ruʾūs al-āy (api.RAS_COUNT) puts the word in another imālah category, the old engine's occurrence adds that
    category's wujūh (Mushaf._occ_wujuh; budur 203). Read from the old engine over the eleven sūrahs, each read whole
    (an āyah read alone gives the same, 2026-12-08). The adapter's Params took these from the occurrence."""
    if "v" not in _ALT:
        from mushaf_data.api import Mushaf, RAS_COUNT
        from mushaf_data.cases import ELEVEN
        m = m or Mushaf()
        out = {}
        for rawi, (_, second) in RAS_COUNT.items():
            if not second:
                continue
            for su in sorted(ELEVEN):
                occs = m.prepare(rawi, str(su))[5]
                for o in occs:
                    if o.alt:
                        out[rawi, o.word, o.cat] = (o.alt, list(m._occ_wujuh(rawi, o)))
        _ALT["v"] = out
    return _ALT["v"]


def values(m, rawi: str, key: str, slot: str) -> tuple[list[str], str]:
    """(the rāwī's values for `key` at `slot` as the old tables give them, the key read there): `Params._value`'s
    path without the reader's choice, the old engine's occurrence or the waqf stop form. What the statements layer's
    resolver (mushaf_model/statements.py) is checked against (`tools/model_parity.py --part statements`)."""
    key = place_key(key, slot)
    if key == "waqf_hamz":
        return [WAQF_SCOPE.get(rawi, "none")], key
    if key == "count":   # (the verse count, Passage.count: the parity's, from the old engine's RAS_COUNT)
        from mushaf_data.api import RAS_COUNT
        return [c for c in RAS_COUNT.get(rawi, ("kufi", None)) if c], key
    if key in FIXED:
        return [FIXED[key]], key
    if key in TABLE_CASES:
        t, k = TABLE_CASES[key]
        return list((usul_tables.tables()[t]["cases"][k]["ruwat"].get(rawi) or {}).get("wujuh") or ["ishba"]), key
    from mushaf_data.generate import WAQF_HAMZ_CATS, WAQF_RAWI
    from mushaf_data.usul import WUJUH
    if key in WAQF_HAMZ_CATS and rawi in WAQF_RAWI:
        return [WUJUH[key][0]], key
    if (rawi, slot, key) in alt_wujuh(m) and m.edition == "sughra":
        return alt_wujuh(m)[rawi, slot, key][1], key
    return unanchored(rawi, key, slot) or list(m._wujuh(rawi, key, slot)), key


class Params:
    def __init__(self, m, rawi: str, slots: list[str], occs=(), ch: dict | None = None, choice: dict | None = None,
                 waqf: dict | None = None):
        self.m, self.rawi, self.slots = m, rawi, slots
        self.choice = dict(choice or {})
        # slot → the old engine's waqf label of that stopped word (Word.waqf of `Mushaf.read`); a stop elsewhere takes
        # `choice["waqf"]`, else the first result of mushaf_model.waqf.forms
        self.waqf = dict(waqf or {})
        ch = ch or {}
        self.at = {(o.word, o.cat): ch.get(o.key or o.cat) for o in occs}
        self.asked: list[tuple[str, str, str, str]] = []   # (slot, key, value, where from)
        self.place_key = place_key

    def __call__(self, key: str, i: int) -> str:
        slot = self.slots[i]
        v, src = self._value(key, slot)
        self.asked.append((slot, key, v, src))
        return v

    def _value(self, key: str, slot: str) -> tuple[str, str]:
        key = self.place_key(key, slot)
        if key == "waqf_hamz":
            return WAQF_SCOPE.get(self.rawi, "none"), "the waqf chapter's ruwāt"
        if key == "waqf":
            if slot in self.waqf:
                return self.waqf[slot], "the old engine's stop form"
            return self.choice.get("waqf", ""), "choice" if "waqf" in self.choice else "the first result"
        if key in FIXED:
            return FIXED[key], "the same for every rāwī"
        if key in TABLE_CASES:
            t, k = TABLE_CASES[key]
            ws = (usul_tables.tables()[t]["cases"][k]["ruwat"].get(self.rawi) or {}).get("wujuh") or ["ishba"]
            return ws[0], f"table {t} case {k}"
        if (slot, key) in self.at and self.at[slot, key] is not None:
            return self.at[slot, key], "occurrence"
        from mushaf_data.generate import WAQF_HAMZ_CATS, WAQF_RAWI
        from mushaf_data.usul import WUJUH
        if key in WAQF_HAMZ_CATS and self.rawi in WAQF_RAWI:
            # the waqf chapter's ruwāt read the stop word's hamzah by mushaf_data.waqf (docs/usul-model.md §6), not by
            # the waṣl rule: the old engine drops these occurrences (Mushaf._occs), so the rule leaves the word, and the
            # waqf stratum (mushaf_model/waqf.py: keys waqf_hamz and waqf, above) writes its stop form
            return WUJUH[key][0], "waqf chapter"
        ws = unanchored(self.rawi, key, slot) or list(self.m._wujuh(self.rawi, key, slot))
        for k in (f"{key}@{slot}", key):
            if self.choice.get(k) in ws:
                return self.choice[k], "choice"
        return ws[0], "wujuh"
