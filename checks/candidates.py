"""Every text a rāwī's reading gives a slot, default and one switch at a time (`candidates`).

It reads through the engine object it is given (`read`, `choices`, `switches`) and imports no engine, so tools/recorded.py
runs it with `mushaf_data` refused. `checks.api` re-exports it."""
from __future__ import annotations

from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from mushaf_model.api import Mushaf   # either engine's (render.engine): one call signature


def candidates(m: Mushaf, rawi: str, ref: str) -> dict[str, set]:
    """slot → every text the rāwī's reading gives it, default and one switch at a time. A switch taḥrīr rules out alone is
    tried with one switch of another category too (Warsh's taqlīl of dhawāt al-yāʾ goes only with a badal other than his
    default qaṣr: KFGQPC reads one allowed combination throughout, which needs both switched)."""
    base = m.read(rawi, ref, stop=False)
    out = {w.slot: ({w.text} if w.text is not None else set()) for w in base}
    choices = m.choices(rawi, ref, stop=False)
    sw = m.switches(rawi, ref, stop=False)  # each reading below as its difference from the default (Mushaf.switches)

    def add(choice):
        try:
            alt = sw(choice)
        except ValueError:  # taḥrīr rules the combination out
            return False
        for s, t in alt.items():
            if t is not None:
                out[s].add(t)
        return True
    for cat, ws in choices.items():
        for wj in list(ws)[1:]:
            if not add({cat: wj}):
                for c2, ws2 in choices.items():
                    if c2 != cat:
                        for wj2 in list(ws2)[1:]:
                            add({cat: wj, c2: wj2})
    # two switches on one word (Warsh's وَمَحۡيَايَ 6:162: taqlīl and the sākin yāʾ, KFGQPC's one wajh of the word)
    pairs = set()
    for w in base:
        cats = {r.cat for r in w.rules}  # (a listed place's choice is keyed cat@slot)
        cs = sorted(k for k in choices if len(choices[k]) > 1 and
                    (k in cats or (k.split("@")[0] in cats and k.endswith("@" + w.slot))))
        pairs |= {(a, b) for i, a in enumerate(cs) for b in cs[i + 1:]}
    for a, b in pairs:
        for wa in list(choices[a])[1:]:
            for wb in list(choices[b])[1:]:
                add({a: wa, b: wb})
    return out
