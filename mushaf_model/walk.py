"""A reading under a switched choice, computed from the default reading's walk (docs/usul-model.md §8, "The fast
path"). `Mushaf.switched` and `Mushaf.switches` read through it; `Mushaf.read` stays the full pass, the reference.

    w = Walk(rawi, ref, stop, C)        # the default reading's run of the rules, step by step (C: its choices.Choices)
    w.switched(choice)                  # {slot index: Word} for every word the choice may change (marks off)

**Why it is exact.** rules.run takes the strata in order and, in each, the words left to right (`rules.run_word`, one
step). The step of word i in a stratum reads only word i as it stands (with what the step of word i - 1 wrote into it),
word i - 1 as this stratum left it (`Ctx.prv`), word i + 1 as the stratum before left it (`Ctx.nxt`, `Ctx.next_word`),
the passage's stops, length and verse count, and the values it asks (`statements.Params.value`: the statements' answer
for the asked word, and the choice); it writes word i and word i + 1 only. A choice changes none of the passage but the
values, and a `farsh:` choice also the words it gives another text (`farsh_span`: where it adds or empties a slot, or
moves the stop, it is read whole, `Mushaf.switched`). So a step whose inputs are the walk's gives the walk's outputs, and
the switched reading differs from the default only from the steps that ask a value the choice changes and from the words
it changes. `replay` runs again those steps (`seeds`; `start`, the changed words), and from them every step whose inputs
differ from the walk's: a word whose state entering the stratum differs, the word before it (it reads it as the next
word), the word after a re-run step that left that step's own word or the word after it otherwise than the walk had
them. Where a re-run step leaves both as the walk had them the widening stops. Every other step is the walk's, reused
with its hits and sites. A `farsh:` choice's keys and values are choices.of's under its `farsh:` part, taken from the
walk the same way (`farsh_choices`: a replay of strata a-e under the statements' first values).

**Which words are rebuilt** (records.word_of, the full pass's own code): a word whose step was run again in some
stratum, the word after it (written into, or asked a value of: `Site.ask`), a word holding a site of a key whose selected
value changed (`Rule.chosen` reads the selection), and the stop word; under a `farsh:` choice also a word whose farsh
group is another (its source, its feature, even with the default's letters) and a word holding a site of a key whose
values or cites differ (`Rule.wujuh`). Every other word is the default reading's.

The walk runs the rules as records.run_records does, without the segment ids and the second act its marks need
(records._track): the marks are not read here. The default reading's run without marks keeps its steps (rules.run
`keep`), and that run is the walk (`Walk(..., steps)`, records.run_records `walk`): it is not run twice. tests/test_model_incremental.py proves every reading checks.candidates
asks for equal to the full pass, word for word, and fails when the widening is turned off.
"""
from __future__ import annotations

import dataclasses
import heapq

from . import records as RM
from . import span as SP
from .choices import _watch, keeps, sort_key
from .rules import STRATA, Passage, Stratum, run, run_word
from .signs import spine
from .statements import count_of, load as statements
from .write import write


class _Rules:
    """The rules a walk or a replay runs, wrapped as records.run_records wraps them but for the marks (choices._watch:
    each site with its segment's tags; records._owned: idgham_kabir's own case), by stratum, with the lists they fill."""

    def __init__(self):
        self.found: list = []
        self.own: dict = {}
        self.rules = rules = RM._owned(_watch(RM.RULES, self.found), self.found, self.own)
        self.strata = [(st, Stratum(r for r in rules if r.stratum == st)) for st in STRATA]
        self.strata = [(st, rs) for st, rs in self.strata if rs]


class Walk:
    """The default reading's run of the rules, step by step: each word's state before its step (`mid`) and after it
    (`out`) in each stratum, and the hits and sites of each step (`ev`: a range of `hits`/`sites`).

    `steps` is that run where it was already made: records.run_records keeps it for the default reading (no choice, no
    marks; its `walk`), as (the words before the first stratum, rules.run's `keep`, the hits, the sites, the own cases,
    the strata run). It is the run made here: the same rules wrapped the same way (`_Rules`), the same words, and the
    values of the default selection at every site (run_records reads strata a-e under the `farsh:` part of the choice
    alone only where `records.same_values` shows each site read the selection's value; the waqf stratum under the
    selection)."""

    def __init__(self, rawi: str, ref: str, stop, C, steps: tuple | None = None):
        P = C.span
        self.rawi, self.ref, self.stop, self.C, self.P = rawi, ref, stop, C, P
        self.r = C.resolve({})
        self.sel = dict(self.r.selection)    # (records.run_records' {**choice, **r.selection} for the empty choice)
        self.waqf = {P.stop_word: self.r.waqf} if self.r.waqf is not None else {}
        self.count = count_of(rawi)
        if steps is None:
            R = _Rules()
            ws = P.words()
            p = RM._Params(rawi, P.all, self.sel, waqf=self.waqf, words=ws, found=R.found)
            first = [w.copy() for w in ws]
            keep: list = []
            hits = run(Passage(ws, P.stops, self.count), p, R.rules, keep=keep)
            steps = first, keep, hits, p.sites, R.own, [st for st, _ in R.strata]
        first, keep, hits, sites, own, names = steps
        self.first = first
        self.mid: list[list] = [k[0] for k in keep]
        self.out: list[list] = [k[1] for k in keep]
        self.ev: list[list] = [k[2] for k in keep]
        if len(hits) != len(sites) or len(keep) != len(names):
            raise RuntimeError(f"walk: {len(hits)} hits, {len(sites)} sites asked; {len(keep)} strata of {names}")
        self.hits, self.sites, self.own = hits, sites, own
        self.names = names
        self.spans: dict = {}   # `farsh:` choice → farsh_span's (span, start), or None
        self.before_t = max(t for t, st in enumerate(self.names) if st != "f")   # (the words after strata a-e)
        # the steps that ask each choice key a value can come from: `<key>@<slot>` and `<key>` (Params.value), `waqf`
        self.asks: dict[str, list] = {}
        self.holds: dict[str, set] = {}   # choice key → the words holding a site of it (Rule.chosen)
        for t, ev in enumerate(self.ev):
            for i, (a, b) in enumerate(ev):
                for k in range(a, b):
                    s = self.sites[k]
                    if s.key == "waqf":
                        self.asks.setdefault("waqf", []).append((t, i, k))
                        continue
                    self.asks.setdefault(f"{s.answer.base}@{P.all[s.i]}", []).append((t, i, k))
                    self.asks.setdefault(s.answer.base, []).append((t, i, k))
                    self.holds.setdefault(s.answer.key, set()).add(s.i)

    def _seeds(self, p, sel: dict, waqf: dict) -> dict[int, set]:
        """stratum → the words whose step asks a value that differs under `sel`, `waqf` (the walk's answers: a step
        whose inputs are the walk's asks the same keys of the same words)."""
        keys = {k for k in set(self.sel) | set(sel) if self.sel.get(k) != sel.get(k)}
        if waqf != self.waqf:
            keys.add("waqf")
        out: dict[int, set] = {}
        for key in keys:
            for t, i, k in self.asks.get(key, ()):
                s = self.sites[k]
                slot = self.P.all[s.i]
                v = p.waqf_value(slot)[0] if s.key == "waqf" else p.value(s.answer, slot)[0]
                if v != self.hits[k].value:
                    out.setdefault(t, set()).add(i)
        return out

    def replay(self, sel: dict, waqf: dict, seeds: dict | None = None, widen: bool = True, start: dict | None = None,
               upto: int | None = None):
        """The steps run again under `sel`, `waqf` (module docstring): (steps, before, after, p) with `steps`
        (stratum, word) → (hits, sites, own cases) of each step run again, `before` and `after` word → its state after
        strata a-e and after the waqf stratum where it is not the walk's, `p` the replay's Params. `start`: word → its
        state entering the first stratum where it is not the walk's (a `farsh:` choice's word); `upto`: the last
        stratum run (its index; `after` is then the words after it). `widen` False runs the seeds alone
        (tests/test_model_incremental.py's broken twin)."""
        P = self.P
        R = _Rules()
        p = RM._Params(self.rawi, P.all, sel, waqf=waqf, found=R.found)
        if seeds is None:
            seeds = self._seeds(p, sel, waqf)
        n = len(self.first)
        cur: dict = dict(start or {})   # word → its state entering the stratum, where it is not the walk's
        steps: dict = {}
        before: dict = {}
        for t, (_, rs) in enumerate(R.strata):
            if upto is not None and t > upto:
                break
            base_in = self.out[t - 1] if t else self.first
            mid, out = self.mid[t], self.out[t]
            todo = set(seeds.get(t, ())) | set(cur) | {i - 1 for i in cur if i > 0}
            nxt: dict = {}
            if todo:
                words = list(base_in)
                p.words = words
                passage = Passage(words, P.stops, self.count)
                heap = sorted(todo)
                done: set = set()
                while heap:
                    i = heapq.heappop(heap)
                    if i in done:
                        continue
                    if i - 1 not in done:
                        if i > 0:
                            words[i - 1] = out[i - 1]   # (its step was the walk's: read only, as Ctx.prv)
                        words[i] = (cur[i] if i in cur else mid[i]).copy()
                    if i + 1 < n:
                        words[i + 1] = (cur[i + 1] if i + 1 in cur else base_in[i + 1]).copy()
                    a = len(p.sites)
                    hits: list = []
                    run_word(passage, i, rs, p, hits)
                    steps[t, i] = (hits, p.sites[a:], [R.own.get(k) for k in range(a, len(p.sites))])
                    done.add(i)
                    if words[i] != out[i]:
                        nxt[i] = words[i]
                        if widen and i + 1 < n:
                            heapq.heappush(heap, i + 1)
                    elif widen and i + 1 < n and words[i + 1] != mid[i + 1]:
                        heapq.heappush(heap, i + 1)
            cur = nxt
            if t == self.before_t:
                before = dict(cur)
        return steps, before, cur, p

    def farsh_span(self, farsh: dict):
        """(span, start) of a `farsh:` choice (its keys alone): the span read under it (span.read, which raises as
        Mushaf.read does on a text the rāwī lacks) and word → its state entering the first stratum where it is not the
        walk's (the words the choice gives another text). None where the span is not the walk's word for word but those
        words (other slots, another stop): such a choice is read whole."""
        k = tuple(sorted(farsh.items()))
        if k not in self.spans:
            P = SP.read(self.rawi, self.ref, self.stop, farsh)
            if P.all != self.P.all or P.stops != self.P.stops or P.stop_word != self.P.stop_word:
                self.spans[k] = None
            else:
                self.spans[k] = P, {i: w for i, w in enumerate(P.words()) if w != self.first[i]}
        got = self.spans[k]
        return None if got is None else (got[0], {i: w.copy() for i, w in got[1].items()})

    def farsh_choices(self, P, farsh: dict, start: dict):
        """choices.of(rawi, ref, stop, farsh) from the walk: its run of strata a-e under the `farsh:` part alone (the
        statements' first values, `start` the words the choice changes), taken as records.run_records' shared run is
        (records._of_from): the run's sites and hits in the order rules.run makes them, the words it leaves."""
        from .choices import _Recorder, of_run
        steps, before, _, _ = self.replay(farsh, {}, start=start, upto=self.before_t)
        hits: list = []
        sites: list = []
        for t in range(self.before_t + 1):
            for i in range(len(self.first)):
                if (t, i) in steps:
                    hs, ss, _ = steps[t, i]
                else:
                    a, b = self.ev[t][i]
                    hs, ss = self.hits[a:b], self.sites[a:b]
                hits += hs
                sites += ss
        words = [w.copy() for w in self.out[self.before_t]]
        for i, w in before.items():
            words[i] = w.copy()
        q = _Recorder(self.rawi, P.all, farsh, words=words, found=[])
        q.sites = [dataclasses.replace(s, stop=False) for s in sites]   # (choices.keeps sets `stop` on its own copies)
        return of_run(self.rawi, self.ref, self.stop, farsh, P, words, q, hits)

    def switched(self, choice: dict, farsh: tuple | None = None) -> dict:
        """{word index: Word} of the reading under `choice` for every word it may change, as records.run_records builds
        them, before Mushaf.read's marks are taken off; raises as choices.Choices.resolve. A choice with `farsh:` keys
        comes with `farsh` (span, start, Choices) of its `farsh:` part (Mushaf.switched: `farsh_span`, `farsh_choices`):
        its words are the walk's but `start`, its keys and values those Choices'."""
        P, start, C = (self.P, None, self.C) if farsh is None else farsh
        r = C.resolve(choice)
        sel = {**choice, **r.selection}
        waqf = {P.stop_word: r.waqf} if r.waqf is not None else {}
        steps, before, after, p = self.replay(sel, waqf, start=start)
        n = len(P.slots)
        todo = {j for _, i in steps for j in (i, i + 1)} | set(start or ())
        for k in set(r.selection) | set(self.r.selection):
            if self.r.selection.get(k) != r.selection.get(k):
                todo |= self.holds.get(k, set())
        if C is not self.C:   # (a key whose values or cites differ: every word with a site of it shows them, rule_of)
            for k in set(C.avail) | set(self.C.avail):
                if C.avail.get(k) != self.C.avail.get(k):
                    todo |= self.holds.get(k, set())
        if P is not self.P:   # (a word whose farsh group is another: its source and feature, records.word_of, even
            # where the group's letters are the default's, as a khulf told apart by its feature)
            todo |= {i for i, s in enumerate(P.slots) if P.sub.get(s) != self.P.sub.get(s)}
        stop_i = P.slots.index(P.stop_word) if P.stop_word else None
        if stop_i is not None:
            todo.add(stop_i)
        todo = sorted(i for i in todo if i < n)
        if not todo:
            return {}
        final = list(self.out[-1])
        for i, w in after.items():
            final[i] = w
        pk = RM._Params(self.rawi, P.all, sel, waqf=waqf, words=final, found=[])   # (keeps reads the final tags)
        keys = statements().keys
        sg = spine()
        out = {}
        for i in todo:
            cand = []
            for t in range(len(self.ev)):
                for j in (i - 1, i):
                    if j < 0 or j >= len(self.first):
                        continue
                    if (t, j) in steps:
                        hs, ss, os_ = steps[t, j]
                    else:
                        a, b = self.ev[t][j]
                        hs, ss, os_ = self.hits[a:b], self.sites[a:b], [self.own.get(k) for k in range(a, b)]
                    cand += [(s, h, o) for s, h, o in zip(ss, hs, os_) if s.i == i]
            kept = [x for x in cand if keeps(x[0], P, pk, self.ref, self.stop)]
            kept.sort(key=lambda x: sort_key(x[0], keys))
            rules = [RM.rule_of(self.rawi, C, r, s, h, o, []) for s, h, o in kept]
            slot = P.slots[i]
            bt = write(before.get(i, self.out[self.before_t][i]), sg.get(slot))
            text = write(final[i], sg.get(slot)) if i == stop_i else None
            w = RM.word_of(self.rawi, P, r, i, rules, bt, text)
            if i == stop_i and w.waqf is not None:
                RM.to_stop_form([w], slot, bt, w.text)
            out[i] = (w, bt)
        return out
