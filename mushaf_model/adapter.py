"""Parameters per rāwī, for the spike only (docs/usul-model.md §8 step 1): asks the old engine's tables which value a
rāwī has at a site and hands it to the rule as a parameter. Throwaway: the statements layer (§5.4) replaces it.

    p = Params(m, rawi, slots, prepared, choice)
    p(key, word index)       the value: the old engine's own choice where it has an occurrence of that category at that
                             word, else the rāwī's wujūh there (place entry, listed entry, table case: Mushaf._wujuh) and
                             the first of them or the one `choice` names
"""
from __future__ import annotations

from mushaf_data import usul_tables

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


class Params:
    def __init__(self, m, rawi: str, slots: list[str], occs=(), ch: dict | None = None, choice: dict | None = None):
        self.m, self.rawi, self.slots = m, rawi, slots
        self.choice = dict(choice or {})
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
        if key in TABLE_CASES:
            t, k = TABLE_CASES[key]
            ws = (usul_tables.tables()[t]["cases"][k]["ruwat"].get(self.rawi) or {}).get("wujuh") or ["ishba"]
            return ws[0], f"table {t} case {k}"
        if (slot, key) in self.at and self.at[slot, key] is not None:
            return self.at[slot, key], "occurrence"
        ws = list(self.m._wujuh(self.rawi, key, slot))
        for k in (f"{key}@{slot}", key):
            if self.choice.get(k) in ws:
                return self.choice[k], "choice"
        return ws[0], "wujuh"
