"""The passage a rāwī reads: for a rāwī, a reference and a
choice, the slots he reads, the word after them that the rules read, where the passage stops, and the farsh text he
reads at each farsh word, with the words the rules run on. It reads through the model's loaders (sources.py).

    p = read(rawi, ref, stop=None, choice=None)

    p.slots       the rāwī's slots in the span, in order: his projection of the spine (data/spine/slots.yaml: a slot a farsh
                  place adds for him is in it, a spine word it empties for him is not)
    p.context     the spine word after the span's last slot (Ḥafṣ's next word, whatever the rāwī reads there), None at the
                  Qurʾān's end: read joined to the span where it does not stop, and after a stop for its first letter
    p.stop        the slot the passage stops on (its last), or None
    p.texts       [(slot, text)] each word before the uṣūl (his farsh text, else Ḥafṣ's word; a farsh word with no text
                  keeps Ḥafṣ's), and the context word when the passage does not stop (Mushaf.prepare's `ws`)
    p.farsh       slot → (options, base): his options at each slot from data/farsh_books, and whether he reads the
                  muṣḥaf's own word there (Mushaf._farsh)
    p.sub         slot → (text, source, group) for each farsh word (source `farsh_text`, or `none` where data/farsh_text
                  writes none of his groups): Mushaf.prepare's `sub`
    p.chosen      slot → the group key read at each farsh word with a written text (the `farsh:<slot>` value)
    p.keys        `farsh:<slot>` → {group key: options} where the rāwī has more than one group (a khulf), in slot order
                  and the file's group order, the first the default (Mushaf.choices, render.pack's farsh keys)
    p.all         the slots the rules read: p.slots and the context word
    p.stops       {index in p.all of the stop}
    p.words()     the segments of p.all, fresh: the base word, or the variant of his group (variants.lookup); a text on
                  variants.problems is decoded bare and named in p.nodata (its edges only; not compared)
    p.stop_word   the stop slot where the rāwī chooses a stop form (a rāwī of the waqf chapter, `waqf_hamz` not `none`;
                  not a farsh word with no text), else None: which word Mushaf.stop_word reads (its text is the rules')

The stop (`stop`): None stops where the span ends an āyah (the word after it is in another āyah, or there is none),
True on the last slot, False not at all; a page as render.page reads it is a reference `S:A-S:A` with `stop` None or
False (render.page.page_span). Farsh from al-Wāfī and al-Īḍāḥ only (`Mushaf(farsh="books")`, the default; al-Budūr's
legacy table is not read here).
"""
from __future__ import annotations

import math
from bisect import bisect_left, bisect_right
from dataclasses import dataclass, field
from functools import lru_cache

from mushaf_core.spine import wid

from . import sources
from .variants import group_key

SUFFIX = "abcdefgh"   # an added slot's letter after its spine word's id (9:100:17a)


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


@lru_cache(maxsize=1)
def all_slots() -> tuple[str, ...]:
    """Every slot in order: Ḥafṣ's word ids with each added slot after its `after`."""
    after: dict[str, list[str]] = {}
    for a in sources.slot_data().get("added") or []:
        after.setdefault(a["after"], []).append(a["id"])
    out = []
    for w in sources.words():
        out.append(w)
        out += after.get(w, [])
    return tuple(out)


@lru_cache(maxsize=None)
def projection(rawi: str) -> tuple[str, ...]:
    """The slots the rāwī reads, in order: Ḥafṣ's words but those empty for him, and the added slots he reads."""
    if rawi not in sources.RUWAT:
        raise ValueError(f"unknown rāwī {rawi}")
    d = sources.slot_data()
    empty = {e["slot"] for e in d.get("empty") or [] if rawi in e["readers"]}
    added = {a["id"] for a in d.get("added") or []}
    mine = {a["id"] for a in d.get("added") or [] if rawi in a["readers"]}
    return tuple(s for s in all_slots() if s not in empty and (s not in added or s in mine))


@lru_cache(maxsize=None)
def _keyed(rawi: str) -> tuple[tuple[str, ...], list[tuple[int, int]], bool]:
    """The rāwī's projection, each slot's (sūrah, āyah), and whether those are in order."""
    proj = projection(rawi)
    keys = [wid(s.rstrip(SUFFIX))[:2] for s in proj]
    return proj, keys, all(a <= b for a, b in zip(keys, keys[1:]))


@lru_cache(maxsize=256)
def span(rawi: str, ref: str) -> tuple[str, ...]:
    """The rāwī's slots in the reference, in order."""
    (s1, a1), (s2, a2) = parse_ref(ref)
    proj, keys, ordered = _keyed(rawi)
    if ordered:
        return proj[bisect_left(keys, (s1, a1)):bisect_right(keys, (s2, a2 if a2 is not None else math.inf))]
    return tuple(s for s, (su, ay) in zip(proj, keys)
                 if not ((su, ay) < (s1, a1) or su > s2 or (su == s2 and a2 is not None and ay > a2)))


@lru_cache(maxsize=1)
def _order() -> tuple[list[str], dict[str, int]]:
    order = list(sources.words())
    return order, {w: i for i, w in enumerate(order)}


@lru_cache(maxsize=1)
def _added_text() -> dict[str, str]:
    return {a["id"]: a.get("text", {}).get("value", "") if isinstance(a.get("text"), dict) else a.get("text", "")
            for a in sources.slot_data().get("added") or []}


def hafs_text(slot: str) -> str:
    """Ḥafṣ's word at a spine slot, or an added slot's own text."""
    return sources.words().get(slot) or _added_text().get(slot, "")


# --- the farsh at a slot --------------------------------------------------------------------------------------------

def options(rawi: str, slot: str) -> tuple[list[dict], bool]:
    """(options, base): the rāwī's farsh options at the slot (data/farsh_books), and whether he reads the muṣḥaf's own
    word there (no option, or only the base one). (Mushaf._farsh)"""
    opts = []
    for e in sources.farsh_books().get(slot, []):
        for o in e["options"]:
            if rawi in o["readers"]:
                opts.append({"reading": o["reading"], "cite": o.get("cite"), "base": bool(o.get("base")),
                             "khulf": rawi in (o.get("khulf") or []), "aspect": o.get("aspect"),
                             "entry": e["file"] + ":" + " ".join(e["place"][:3])})
    return opts, (not opts or all(o["base"] for o in opts))


def groups(rawi: str, slot: str) -> dict[str, dict]:
    """The rāwī's data/farsh_text groups at the slot with a written text, by group key, in the file's order; two or
    more for a khulf. {} where nothing is written. (Mushaf._groups)"""
    e = sources.farsh_texts().get(slot)
    if not e:
        return {}
    return {group_key(g): g for g in e["groups"] if rawi in g["readers"] and g.get("text")}


def texts(rawi: str, slot: str) -> dict[str, list[str]]:
    """The rāwī's readings at the slot: group key (the `farsh:<slot>` value) → the options it realises.
    (Mushaf._texts, Mushaf.farsh_texts)"""
    return {k: g.get("from") or [] for k, g in groups(rawi, slot).items()}


def pick(rawi: str, slot: str, value: str) -> str | None:
    """The group key a `farsh:<slot>` value names for the rāwī: the key itself, or a bare text where his groups key it
    with a feature (a choice saved before two groups of the same letters were told apart, imālah and taqlīl of
    12:19:8): the first group with that text. None: he has no such reading."""
    gs = groups(rawi, slot)
    if value in gs:
        return value
    return next((k for k, g in gs.items() if g["text"] == value), None)


@lru_cache(maxsize=1)
def _waqf_rawi() -> frozenset:
    """The ruwāt of the waqf chapter: those whose `waqf_hamz` statement is not `none`."""
    from .statements import load
    S = load()
    return frozenset(r for r in sources.RUWAT if S.values(r, "waqf_hamz", "")[0] != "none")


# --- the passage ----------------------------------------------------------------------------------------------------

@dataclass
class Span:
    rawi: str
    ref: str
    slots: list[str]
    context: str | None
    stop: str | None
    texts: list[tuple[str, str]]
    farsh: dict[str, tuple[list[dict], bool]]
    sub: dict[str, tuple]
    chosen: dict[str, str] = field(default_factory=dict)
    keys: dict[str, dict[str, list[str]]] = field(default_factory=dict)

    @property
    def all(self) -> list[str]:
        """The slots the rules read: the span's, then the context word. Kept on the span for its slots and context as
        they are (the rules' callers index it once per site); shared: callers must not change it."""
        c = self.__dict__.get("_all")   # (the slots list itself is held, so its identity cannot be reused)
        if c is None or c[0] is not self.slots or c[1] != len(self.slots) or c[2] != self.context:
            c = self.__dict__["_all"] = (self.slots, len(self.slots), self.context,
                                         self.slots + ([self.context] if self.context is not None else []))
        return c[3]

    @property
    def stop_index(self) -> int | None:
        """The index of `stop` in `slots` (None without a stop), kept on the span for its slots and stop as they are."""
        if self.stop is None:
            return None
        k = (self.stop, id(self.slots), len(self.slots))
        c = self.__dict__.get("_stop_index")
        if c is None or c[0] != k:
            c = self.__dict__["_stop_index"] = (k, self.slots.index(self.stop))
        return c[1]

    @property
    def stops(self) -> set[int]:
        return {self.stop_index} if self.stop is not None else set()

    @property
    def stop_word(self) -> str | None:
        """The stop slot where the rāwī chooses a stop form there (Mushaf.stop_word is not None), else None."""
        if self.stop is None or self.rawi not in _waqf_rawi() or self.sub.get(self.stop, ("", ""))[1] == "none":
            return None
        return self.stop

    def variant(self, slot: str):
        """The Variant of the group read at a farsh word with a text (None: a text on variants.problems, or no farsh
        text there)."""
        from .variants import lookup
        t = self.sub.get(slot)
        return lookup(slot, t[2]) if t and t[0] and t[2] else None

    @property
    def nodata(self) -> dict[str, str]:
        """slot → why the text read at that farsh word has no variant (a `variants.problems` kind, or `no group`)."""
        from .variants import problems
        out = {}
        for s in self.all:
            t = self.sub.get(s)
            if t and t[0] and self.variant(s) is None:
                out[s] = next((p.kind for p in problems() if p.slot == s and p.text == t[0]), "no group")
        return out

    def words(self) -> list:
        """The segments of `all`, fresh copies (the rules change the words they run on)."""
        from .base import base
        from .decode import decode
        from .signs import bare
        text = dict(self.texts)
        out = []
        for s in self.all:
            t = self.sub.get(s)
            if t and t[0]:
                v = self.variant(s)
                out.append(v.segments() if v is not None else bare(decode(t[0])))
            else:
                out.append(base(s) if s in sources.words() else bare(decode(text.get(s, ""))))
        return out


def read(rawi: str, ref: str, stop: bool | None = None, choice: dict | None = None) -> Span:
    """The rāwī's passage for `ref` (anything parse_ref takes), `stop` as Mushaf.prepare's, and `choice`, whose
    `farsh:<slot>` keys pick a group (its other keys are the rules'). A `farsh:` value the rāwī does not have at that
    slot raises ValueError, as Mushaf.prepare does."""
    if rawi not in sources.RUWAT:
        raise ValueError(f"unknown rāwī {rawi}")
    choice = dict(choice or {})
    for k, v in choice.items():
        if k.startswith("farsh:") and pick(rawi, k[6:], v) is None:
            raise ValueError(f"{rawi} has no text {v!r} at {k[6:]}; has {list(texts(rawi, k[6:]))}")
    sl = list(span(rawi, ref))
    order, pos = _order()
    nxt = None
    if sl:
        i = pos[sl[-1].rstrip(SUFFIX)]
        nxt = order[i + 1] if i + 1 < len(order) else None
    if stop is None:   # by default on the last slot when the span ends an āyah
        stop = nxt is None or wid(nxt)[1] != wid(sl[-1].rstrip(SUFFIX))[1] if sl else False
    farsh = {s: options(rawi, s) for s in sl}
    sub, chosen, keys = {}, {}, {}
    for s in sl:
        if not farsh[s][1]:
            gs = groups(rawi, s)
            if gs:
                k = pick(rawi, s, choice[f"farsh:{s}"]) if f"farsh:{s}" in choice else None
                k = k if k in gs else next(iter(gs))
                sub[s] = (gs[k]["text"], "farsh_text", gs[k])
                chosen[s] = k
            else:
                sub[s] = (None, "none", None)
        ts = texts(rawi, s)
        if len(ts) > 1:
            keys[f"farsh:{s}"] = ts
    ws = [(s, sub[s][0] if s in sub and sub[s][0] else hafs_text(s)) for s in sl]
    ws += [] if stop or nxt is None else [(nxt, sources.words()[nxt])]
    return Span(rawi, ref, sl, nxt, sl[-1] if stop and sl else None, ws, farsh, sub, chosen, keys)
