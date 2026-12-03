"""One choice switched without reading the span again: `usul.apply` rerun only where the switch reaches.

`usul.apply` walks the words in order; `usul._step` on a word reads and writes only that word, the word before it and the
word after it, and reads the choice only through `get`. So, with the default reading's walk recorded (`trace`: the two texts
each step starts from, and the choice keys each step asked for), a reading with another choice (`switched`) differs from the
default only from a step that asked for a key whose wajh changed. It reruns the walk from each such step, with the
default's own texts there, until the texts the next step starts from are the default's again (and that step asks for no
changed key): from there on every step is the default's. `usul._madd_lazim_across` is a function of each pair of adjacent
words, so it is rerun on the pairs whose texts changed.

The result is the same as `usul.apply` with the other choice, word for word (tests/test_switches.py against `apply` itself,
and tools/golden.py over every switch the checks make). Where a recorded condition fails (an occurrence whose `nxt` is not the
next word, a word twice), `trace` says so and the caller reads the whole span instead.
"""
from __future__ import annotations

from dataclasses import dataclass, field

from .usul import Occ, _madd_lazim_across, _madd_pair, _step


class _Reads(dict):
    """A choice that records the keys a step asks for."""

    def __init__(self, *a):
        super().__init__(*a)
        self.seen: set = set()

    def get(self, k, d=None):
        self.seen.add(k)
        return dict.get(self, k, d)


@dataclass
class Trace:
    ids: list[str]
    init: list[str]
    by_word: dict[str, list[Occ]]
    choice: dict
    ok: bool = True
    before: list[tuple] = field(default_factory=list)   # per step: (the word before's text, the word's text) as it starts
    reads: list[frozenset] = field(default_factory=list)  # per step: the choice keys it asked for
    pre: list[str] = field(default_factory=list)      # each word's text before _madd_lazim_across
    final: list[str] = field(default_factory=list)    # each word's text as `apply` returns it

    def text(self) -> dict[str, str]:
        return dict(zip(self.ids, self.final))


def trace(words: list[tuple[str, str]], occs: list[Occ], choice: dict) -> Trace:
    """`usul.apply(words, occs, choice)`, recorded."""
    ids = [w for w, _ in words]
    by_word: dict[str, list[Occ]] = {}
    for o in occs:
        by_word.setdefault(o.word, []).append(o)
    pos = {w: i for i, w in enumerate(ids)}
    ok = len(pos) == len(ids) and all(o.nxt is None or (pos[o.word] + 1 < len(ids) and ids[pos[o.word] + 1] == o.nxt)
                                      for o in occs if o.word in pos)
    tr = Trace(ids, [t for _, t in words], by_word, dict(choice), ok)
    text = {wid: w for wid, w in words}
    rec = _Reads(choice)
    for i, wid in enumerate(ids):
        tr.before.append((text[ids[i - 1]] if i else None, text[wid]))
        rec.seen = set()
        _step(text, wid, ids[i - 1] if i else None, by_word.get(wid, []), rec)
        tr.reads.append(frozenset(rec.seen))
    tr.pre = [text[w] for w in ids]
    _madd_lazim_across(words, text)
    tr.final = [text[w] for w in ids]
    return tr


def switched(tr: Trace, choice: dict) -> dict[str, str]:
    """word → its text where `usul.apply(words, occs, choice)` differs from the traced reading (the words not named are the same)."""
    assert tr.ok
    delta = {k for k in set(tr.choice) | set(choice) if tr.choice.get(k) != choice.get(k)}
    if not delta:
        return {}
    D = [i for i, r in enumerate(tr.reads) if r & delta]
    Dset = set(D)
    ids, n = tr.ids, len(tr.ids)
    pre: dict[int, str] = {}
    k = 0
    while k < len(D):
        d = D[k]
        text = {}
        if d:
            text[ids[d - 1]] = tr.before[d][0]
        text[ids[d]] = tr.before[d][1]
        lo, j = max(d - 1, 0), d
        while True:
            if j + 1 < n:
                text.setdefault(ids[j + 1], tr.init[j + 1])
            _step(text, ids[j], ids[j - 1] if j else None, tr.by_word.get(ids[j], []), choice)
            if j + 1 >= n:
                hi = n
                break
            if j + 1 not in Dset and (text[ids[j]], text[ids[j + 1]]) == tr.before[j + 1]:
                hi = j  # from step j + 1 on, the default's walk
                break
            j += 1
        for p in range(lo, hi):
            if text[ids[p]] != tr.pre[p]:
                pre[p] = text[ids[p]]
        while k < len(D) and D[k] <= j:
            k += 1
    out = {}
    for q in sorted(set(pre) | {p - 1 for p in pre if p}):
        t = pre.get(q, tr.pre[q])
        m = _madd_pair(t, pre.get(q + 1, tr.pre[q + 1])) if q + 1 < n else None
        f = t if m is None else m
        if f != tr.final[q]:
            out[ids[q]] = f
    return out
