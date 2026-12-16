"""The per-word rule records of a reading: what
`Mushaf.read(..., marks=True)` returns for each word, and what the render draws from (render.page's
bars and marks, render.madd_place, render.pack's catalogue facts).

    ws = read(rawi, ref, choice=None, stop=None)      # [Word], one per slot of the span; raises as choices.Choices.resolve

    Word.slot, .hafs (Ḥafṣ's word, or an added slot's own text), .text (the word as read, written with the spine's signs;
                at the stop the stop form; None for a farsh word with no written text), .farsh (the rāwī's options here
                from data/farsh_books: span.options), .rules ([Rule]), .stop, .waqf (the stop form's label: Ḥamzah's
                ruwāt and Hishām), .tahrir (al-Budūr's statements at the slot, data/tahrir/budur.yaml), .source (hafs |
                farsh_text | none), .wanted (the farsh group's `wanted`)
    Rule.cat    the key read at the site (statements.Answer.base), or "farsh_feature"
    Rule.table, .case   the statements table and the name of its case (keys.yaml `record`; cases.yaml; an occurrence's own case, al-Sūsī's mutaqāribayn, from `record.cases`)
    Rule.wujuh  value → cites: the choice key's values in the passage (choices.Choices.avail)
    Rule.chosen the value read (the selection's, a tied key its parent's)
    Rule.text_visible   False for a key the text cannot show (keys.yaml `record.drawn`)
    Rule.at     [{slot, clusters}]: the letters (text.clusters indices of the word as read) the rule changed, in its
                word or a neighbour
    Rule.feature        farsh_feature only: data/farsh_text's {name, at, of, into}

**Which rules.** A record is a site the rules asked with the selection read (strata a-e: choices.keeps, the sites of
the choice keys, on the span's slots only), in the order of choices.sort_key; then a farsh text's feature
(data/farsh_text `feature`) after them. The site is the word whose value it asks (rules.Site.ask: a naql into the word
before is the hamzah's word's).

**Where a rule marks** (`at`). A rule marks what it changes: the text with the occurrence against the
text without it. Here, at each site of a recorded key whose value read is not Ḥafṣ's there (Ḥafṣ's value from the
statements, on a site Ḥafṣ's own reading of the span has: `hafs_sites`), the rule's `act` is run twice: on the words
with the value read, and on a copy of the site's word and its neighbours (one before, two after) with Ḥafṣ's value (or,
where Ḥafṣ has no such site, not at all). The segments that differ between the two (difflib over the segments, the
ids left out) are the rule's marks; a site read with Ḥafṣ's value marks nothing. The marks are followed to the word as
read: the segments carry an id (a tag "#…", given before the rules run and to any segment a rule writes when it is
marked; never written, and left out of the tags the statements read), so a later insertion or deletion does not move
the mark. A marked segment's cluster in the written word (write.clusters, one per text.clusters cluster) is kept where
that cluster differs from the word as written before the uṣūl (only what changed in the text read is marked:
Ḥafṣ's text or the farsh text, so a sign Ḥafṣ already writes is no mark), compared cluster by cluster with the
marks of a cluster sorted (`diff`, `_sorted`); only the rule's word and its two neighbours are marked. At the stop the
marks are read on the word in waṣl and moved to the stop form by its letters (`map_cluster`), as
`Mushaf.read` moves them.
"""
from __future__ import annotations

import dataclasses
from collections import OrderedDict
from contextlib import contextmanager
from dataclasses import dataclass, field
from difflib import SequenceMatcher

from . import span as SP
from .choices import _Recorder, _cite, _run, _watch, keeps, of, sort_key
from .rules import RULES, STRATA, Passage, Rule as RuleFn, clear_memo as clear_next, run
from .signs import spine
from .sources import farsh_texts, tahrir_budur
from .statements import Answer, Params, count_of, load as statements, meta
from .text import clusters
from .variants import group_key
from .write import clusters as seg_clusters, write

FARSH_FEATURE = "farsh_feature"   # Rule.cat of a farsh reading's feature
ID = "#"                          # the prefix of a segment's id tag


@dataclass
class Rule:
    cat: str
    table: str
    case: object
    wujuh: dict
    chosen: str
    text_visible: bool
    at: list = field(default_factory=list)
    feature: dict | None = None


@dataclass
class Word:
    slot: str
    hafs: str
    text: str | None
    farsh: list = field(default_factory=list)
    rules: list = field(default_factory=list)
    stop: bool = False
    waqf: str | None = None
    tahrir: list = field(default_factory=list)
    source: str = "hafs"
    wanted: str | None = None


# --- cluster comparisons -----------------------------------------------------------------

def diff(a: list[str], b: list[str]) -> set[int]:
    """The clusters of `b` that differ from `a`: replaced and inserted ones, and for a
    deleted cluster the index where it stood (the next, or the last)."""
    ks = set()
    for tag, a1, a2, b1, b2 in SequenceMatcher(None, a, b, autojunk=False).get_opcodes():
        if tag in ("replace", "insert"):
            ks.update(range(b1, b2))
        elif tag == "delete":
            ks.add(min(b1, len(b) - 1))
    return ks


def map_cluster(before: list[str], after: list[str], i: int) -> int:
    """Cluster i of `before` → its index in `after`, aligned on the base letters."""
    for tag, a1, a2, b1, b2 in SequenceMatcher(None, [c[0] for c in before], [c[0] for c in after],
                                               autojunk=False).get_opcodes():
        if a1 <= i < a2:
            return min(b1 + (i - a1), max(b1, b2 - 1)) if b2 > b1 else min(b1, len(after) - 1)
    return min(i, len(after) - 1)


def _sorted(cls: list[str]) -> list[str]:
    """Clusters with their marks in one order (a farsh text typed in another order than the writer's is the same
    letter)."""
    return [c[0] + "".join(sorted(c[1:])) for c in cls]


# --- segment ids ----------------------------------------------------------------------------------------------------

def _id(seg) -> str | None:
    return next((t for t in seg.tags if t.startswith(ID)), None)


class _Ids:
    def __init__(self):
        self.n = 0

    def give(self, w, j) -> str:
        """The id of w[j], given one if it has none (a segment a rule wrote)."""
        k = _id(w[j])
        if k is None:
            self.n += 1
            k = f"{ID}n{self.n}"
            w[j] = w[j].but(tags=w[j].tags | {k})
        return k


def _tag_words(ws) -> None:
    for i, w in enumerate(ws):
        for j, s in enumerate(w):
            w[j] = t = s.but(tags=s.tags | {f"{ID}{i}.{j}"})
            t.__dict__["_bare"] = s   # (what `_bare` gives back, until a rule changes the segment: Seg.but drops it)


def _bare(seg):
    d = seg.__dict__
    s = d.get("_bare")
    if s is None:
        s = d["_bare"] = seg.but(tags=frozenset(t for t in seg.tags if not t.startswith(ID)))
    return s


def _untag(w):
    return w.but([_bare(s) for s in w])


class _Params(_Recorder):
    """choices._Recorder whose sites' tags leave the ids out (the statements read tags: an id would only fill their
    cache)."""

    def _tags(self, i: int):
        return frozenset(t for t in super()._tags(i) if not t.startswith(ID))

    def answer(self, key: str, i: int):
        if key == "waqf":   # (the stop form: no statement, the reader's choice; asked by the waqf stratum, no record)
            return Answer([], key, key, None)
        return super().answer(key, i)


def _real(w, j) -> str | None:
    """The id of segment j of a word copy, where a rule acting on the copy wrote a segment with none: the next segment
    that has one (where the written letter would stand), else the word's last; None past an empty word."""
    for x in list(w[j:]) + list(reversed(w[:j])) if 0 <= j < len(w) else list(reversed(w)):
        k = _id(x)
        if k is not None:
            return k
    return None


def _owned(rules, found: list, own: dict):
    """The rules with idgham_kabir's `find` wrapped to note each site's own case in `own` (site index in `found` → case:
    kabir_case)."""
    from .idgham import kabir_case
    out = []
    for r in rules:
        if r.name != "idgham_kabir":
            out.append(r)
            continue

        def find(ctx, f=r.find):
            k = len(found)
            sites = f(ctx)
            if sites:
                c = kabir_case(ctx)
                for n in range(len(sites)):
                    own[k + n] = c
            return sites
        out.append(RuleFn(r.name, r.stratum, find, r.act, r.raw or r.find))
    return tuple(out)


def _track(rules, log: list, ids: _Ids, slots: list, hafs: set):
    """The rules with `act` wrapped to log, for each site acted on, the touched segments as (word, id) (None: past the
    word's end).

    Where the value read is not Ḥafṣ's there (the statements' first value for him at the slot), the act is also run with
    Ḥafṣ's value on a copy of the words around the site as they stand before it acts, and the segments that would touch
    are logged too: the letters the value decides (a qaṣr leaves the base word's letter as it is, but Ḥafṣ's text draws
    the sign there; a ṣilah Ḥafṣ writes that the rāwī reads without: the letter that would stand there)."""
    from .rules import Ctx
    S = statements()
    out = []
    for r in rules:
        def act(ctx, site, v, a=r.act):
            if "record" not in (S.keys.get(site.key) or {}):
                log.append([])
                return a(ctx, site, v)
            i = ctx.i + site.ask
            tags = frozenset().union(*(x.tags for x in ctx.passage.words[i])) if ctx.passage.words[i] else frozenset()
            h = S.resolve("hafs", site.key, slots[i], tags=frozenset(t for t in tags if not t.startswith(ID))).values[0] \
                if (slots[i], site.key) in hafs else None   # (None: Ḥafṣ's reading has no such site there)
            if h == v:   # (Ḥafṣ's value: the rule leaves the letters as Ḥafṣ reads them)
                log.append([])
                return a(ctx, site, v)
            ws = ctx.passage.words
            lo, hi = max(0, ctx.i - 1), min(len(ws), ctx.i + 3)
            cp = Passage([ws[x].copy() for x in range(lo, hi)], {x - lo for x in ctx.passage.stops if lo <= x < hi},
                         ctx.passage.count)
            try:
                t2 = a(Ctx(cp, ctx.i - lo), site, h) if h is not None else []
            except Exception:   # (a value the rule does not model, as rules.run takes it)
                t2 = []
            try:
                touched = a(ctx, site, v)
            except Exception:
                log.append([])
                raise
            refs = []
            for wi in sorted({x for x, _ in touched} | {x + lo for x, _ in t2}):
                if not lo <= wi < hi:
                    continue
                w, c = ws[wi], cp.words[wi - lo]
                for tag, i1, i2, j1, j2 in SequenceMatcher(None, [_bare(x) for x in c], [_bare(x) for x in w],
                                                           autojunk=False).get_opcodes():
                    if tag == "equal":
                        continue
                    js = range(j1, j2) if tag != "delete" else [min(j1, len(w) - 1)]
                    for j in js:
                        ref = (wi, ids.give(w, j)) if 0 <= j < len(w) else (wi, None)
                        if ref not in refs:
                            refs.append(ref)
            log.append(refs)
            return touched
        out.append(RuleFn(r.name, r.stratum, r.find, act, r.raw or r.find))
    return tuple(out)


def _cluster_of(w) -> list[int]:
    """Each segment's cluster index in the written word."""
    out, k = [], -1
    for g in seg_clusters(list(w)):
        k += 1
        out += [k] * len(g)
    return out


# --- the records ----------------------------------------------------------------------------------------------------

@dataclass
class Run:
    """One reading run with its records' raw material (for the conditions of a record)."""
    span: SP.Span
    choices: object
    resolved: object
    before: list        # the words after strata a-e (the waqf stratum not yet run), ids stripped
    after: list         # the words as read, ids stripped
    sites: list         # [choices.Site] asked, in the order asked
    hits: list          # [rules.Hit], one per site
    kept: list          # indices into sites/hits of the records
    marks: list         # per hit: {word index: set of cluster indices} on the word before the waqf stratum
    words: list         # [Word]
    asked: list = field(default_factory=list)   # statements.Params.asked: (slot, key, value, where from)
    walk: object = field(default=None, repr=False)   # the default reading's walk.Walk, where run_records was asked to
    # keep it (`walk`); Mushaf.run takes it off into its own cache of walks


# --- the memo: what run_records reads again for every reading of a span ---------------------------------------------
# A page build reads one span many times (render.pack: the default, each key's values, prepare), and each run_records
# ran choices.of and Ḥafṣ's run of the span again, though neither reads the choice beyond its farsh part (measured in
# stage 2: 137 calls of choices.of for 22 distinct keys, 137 of Ḥafṣ's run for 5, on 16 pages). Both are kept here,
# keyed on all they read (`_of_key`, `_hafs_key`); the rules, statements and data they also read do not change in a
# process. Bounded (MEMO and HAFS_MEMO entries, least recently used dropped first); per process, so a forked pool
# worker has its own copy. A test that patches what they read clears it (`clear_memo`). Ḥafṣ's runs are kept by the
# thousand: they are small (two sets of slots), every rāwī's reading of the span reads the same one, and a check of a
# sūrah reads each of its āyāt as a passage (tools/recorded.py's stops) besides the sūrah.
MEMO = 32
HAFS_MEMO = 4096
_OFS: OrderedDict = OrderedDict()
_HAFS: OrderedDict = OrderedDict()


def clear_memo() -> None:
    """Empty the memo (a test that patches the rules, the statements or the data they read)."""
    _OFS.clear()
    _HAFS.clear()
    clear_next()


@contextmanager
def fresh():
    """The memo emptied on entering and on leaving: `with mock.patch…(…), fresh():` reads under the patch, and nothing
    read under it is left for a later reading."""
    clear_memo()
    try:
        yield
    finally:
        clear_memo()


def _memo(cache: OrderedDict, key: tuple, make):
    if key in cache:
        cache.move_to_end(key)
        return cache[key]
    v = cache[key] = make()
    while len(cache) > (HAFS_MEMO if cache is _HAFS else MEMO):
        cache.popitem(last=False)
    return v


def _of_key(rawi: str, ref: str, stop, choice: dict) -> tuple:
    """What choices.of reads: the rāwī, the span, the stop and the `farsh:` part of the choice (no other key)."""
    return rawi, ref, stop, tuple(sorted((k, v) for k, v in choice.items() if k.startswith("farsh:")))


def _hafs_key(ref: str, stop) -> tuple:
    """What Ḥafṣ's run of the span reads: the span and the stop (his default reading, no choice)."""
    return ref, stop


def _choices(rawi: str, ref: str, stop, choice: dict):
    """choices.of for a run, memoised. Each run gets its own shallow copy (dataclasses.replace), so a caller that sets
    a field of its Run's `choices` (a test sets `hits` or `forms`) changes no other run's; its lists and dicts are
    shared and no caller changes them in place (api.Mushaf.prepare copies `avail`)."""
    return dataclasses.replace(_memo(_OFS, _of_key(rawi, ref, stop, choice), lambda: of(rawi, ref, stop, choice)))


def same_values(p, sel: dict, hits: list) -> bool:
    """Whether the selection `sel` gives every site `p` asked the value its run read (`hits`, one per site): then a run
    under `sel` is that run, step for step (rules.run_word reads no choice but through these values)."""
    q = Params(p.rawi, p.slots, sel)
    return all(q.value(s.answer, p.slots[s.i])[0] == h.value for s, h in zip(p.sites, hits))


def _of_from(rawi: str, ref: str, stop, farsh: dict, P, before: list, p, hits: list):
    """choices.of from run_records' own run of strata a-e under the `farsh:` part of the choice alone (`before` the words
    it left, `p` its Params, `hits`): choices.of_run on that run with the segment ids taken off (the words, each site's
    segment tags), memoised as choices.of's, a copy returned (as `_choices`)."""
    from .choices import _Recorder, of_run
    bare = [_untag(w) for w in before]
    q = _Recorder(rawi, P.all, farsh, words=bare, found=[])
    q.sites = [dataclasses.replace(s, seg_tags=frozenset(t for t in s.seg_tags if not t.startswith(ID)), stop=False)
               for s in p.sites]
    C = of_run(rawi, ref, stop, farsh, P, bare, q, list(hits))
    return dataclasses.replace(_memo(_OFS, _of_key(rawi, ref, stop, farsh), lambda: C))


def _hafs_of(H, hp) -> tuple[frozenset, frozenset]:
    return (frozenset(H.all[x.i] for x in hp.sites if x.key == "munfasil"),
            frozenset((H.all[x.i], x.key) for x in hp.sites))


def _hafs_run(ref: str, stop) -> tuple[frozenset, frozenset]:
    """(Ḥafṣ's munfaṣil words, his sites as (slot, key)) for the span's default reading, memoised, frozen."""
    def make():
        H = SP.read("hafs", ref, stop)
        _, hp, _ = _run(H, "hafs", {})
        return _hafs_of(H, hp)
    return _memo(_HAFS, _hafs_key(ref, stop), make)


def _put_hafs_run(ref: str, stop, H, hp) -> None:
    """Keep Ḥafṣ's run of the span made elsewhere (choices.of for Ḥafṣ with no farsh choice: the same run `_hafs_run`
    makes) in the memo, where it is not there yet."""
    k = _hafs_key(ref, stop)
    if k not in _HAFS:
        _memo(_HAFS, k, lambda: _hafs_of(H, hp))


def hafs_sites(ref: str, stop, p=None) -> set:
    """{(slot, key)}: the sites Ḥafṣ's default reading of the span asks (strata a-e); `p`, the Params of the rāwī's run,
    is given his munfaṣil words (choices.keeps reads them from the same run). Fresh sets from the memo (`_hafs_run`)."""
    munfasil, sites = _hafs_run(ref, stop)
    if p is not None:
        p._hafs_munfasil = set(munfasil)
    return set(sites)


def _record_info(cat: str) -> dict:
    return (statements().keys.get(cat) or {}).get("record") or {}


def _case_name(cat: str, own: str | None = None):
    r = _record_info(cat)
    t = r.get("table") or ""
    if not t:
        return "", ""
    k = (r.get("cases") or {}).get(own, r.get("case")) if own else r.get("case")
    return t, meta("cases")[t][k]


def rule_of(rawi: str, C, r, s, h, own_case, at: list) -> Rule:
    """The record of a kept site `s` (choices.Site) and its hit `h` (rules.Hit): `own_case` its idgham_kabir case,
    `at` its marks."""
    a = s.answer
    key, cat = a.key, a.base
    t, case = _case_name(cat, own_case if h.key == "idgham_kabir" else None)
    wujuh = {v: list(c) for v, c in C.avail[key].items()} if key in C.avail else \
        {v: _cite(a.statement, rawi, v) for v in a.values}
    return Rule(cat, t, case, wujuh, r.selection.get(key, h.value), _record_info(cat).get("drawn", True), at)


def word_of(rawi: str, P, r, i: int, rules: list, bt: str, text: str | None) -> Word:
    """Slot i's Word: `rules` its kept sites' records in order (the farsh feature is added after them), `bt` the word
    written after strata a-e, `text` (the stop word's only) written after the waqf stratum."""
    s = P.slots[i]
    src = P.sub[s][1] if s in P.sub else "hafs"
    g = P.sub[s][2] if s in P.sub else None
    if g and g.get("feature") and bt:
        f = g["feature"]
        k = map_cluster(clusters(g["text"]), clusters(bt), f["at"])
        rules.append(Rule(FARSH_FEATURE, "farsh_text", farsh_texts()[s]["case"],
                          {group_key(x): x.get("from") or [] for x in SP.groups(rawi, s).values()},
                          f["name"], False, [{"slot": s, "clusters": [k]}], dict(f)))
    stop_form = P.stop_word is not None and s == P.stop_word and r.waqf is not None
    w = Word(s, SP.hafs_text(s), None if src == "none" else (text if stop_form else bt), P.farsh[s][0], rules,
             stop=(s == P.stop), tahrir=tahrir_budur().get(s, []), source=src, wanted=(g or {}).get("wanted"))
    if stop_form:
        w.waqf = r.waqf
    return w


def to_stop_form(words: list, slot: str, bt: str, text: str | None) -> None:
    """The marks on the stop word (`slot`), its own rules' and a neighbour's (in `words`), moved from the word in waṣl
    (`bt`) to its stop form (`text`), by its letters."""
    if text == bt:
        return
    a_, b_ = clusters(bt), clusters(text)
    for x in words:
        for ru in x.rules:
            for e in ru.at:
                if e["slot"] == slot:
                    e["clusters"] = sorted({map_cluster(a_, b_, c) for c in e["clusters"]})


def _keeps_walk(walk: bool, marks: bool, choice: dict) -> bool:
    """Whether run_records keeps its steps as the walk: asked to, and the default reading (no choice) without marks
    (a walk is the default reading's; the marks tag the words with segment ids)."""
    return walk and not marks and not choice


def run_records(rawi: str, ref: str, choice: dict | None = None, stop: bool | None = None, marks: bool = True,
                walk: bool = False) -> Run:
    """The reading and its records (module docstring). `marks` False leaves out what only the marks read (the segment
    ids, the second act of records._track, the comparison of each word with its text before the uṣūl): every rule's
    `at` is then empty but a farsh feature's, and the rest of the Run is the same (Mushaf.read without marks).
    `walk` True, for the default reading (no choice) without marks: the run keeps its steps and hands them on as the
    reading's walk.Walk (`Run.walk`), so the walk is not run again (Mushaf.walk)."""
    choice = dict(choice or {})
    S = statements()
    # Where choices.of has not read the span yet, its run of the rules (strata a-e, the values of the choice's `farsh:`
    # part alone) is made here and its Choices taken from it (`_of_from`): it is this reading's own run wherever the
    # selection read gives every site the value of choices.of's (the default reading; a choice no site of strata a-e
    # asks, as the stop form), so one run of the rules serves both. Otherwise the reading is run again under its selection.
    farsh = {k: v for k, v in choice.items() if k.startswith("farsh:")}
    fused = _of_key(rawi, ref, stop, choice) not in _OFS
    if fused:
        P = SP.read(rawi, ref, stop, farsh)
        sel, waqf = farsh, {}
    else:
        C = _choices(rawi, ref, stop, choice)
        r = C.resolve(choice)
        P = C.span
        sel = {**choice, **r.selection}
        waqf = {P.stop_word: r.waqf} if r.waqf is not None else {}
    ws = P.words()
    if marks:
        _tag_words(ws)
    found: list = []
    log: list = []
    ids = _Ids()
    own: dict = {}   # site index → its own case (idgham_kabir)
    p = _Params(rawi, P.all, sel, waqf=waqf, words=ws, found=found)
    rules = _owned(_watch(RULES, found), found, own)
    hafs = hafs_sites(ref, stop, p)
    if marks:
        rules = _track(rules, log, ids, P.all, hafs)
    passage = Passage(ws, P.stops, count_of(rawi))
    keep = [] if _keeps_walk(walk, marks, choice) else None   # (each stratum's steps, for the walk: rules.run)
    first = [w.copy() for w in ws] if keep is not None else None
    hits = run(passage, p, tuple(x for x in rules if x.stratum != "f"), keep=keep)
    before = [w.copy() for w in ws]
    if fused:
        C = _of_from(rawi, ref, stop, farsh, P, before, p, hits)
        r = C.resolve(choice)
        sel = {**choice, **r.selection}
        if not same_values(p, sel, hits):
            return run_records(rawi, ref, choice, stop, walk=walk)   # (its Choices are memoised now: the run under its
            # selection; with marks, as before: Mushaf.run keeps it for a read with marks or without)
        waqf = {P.stop_word: r.waqf} if r.waqf is not None else {}
        p.choice, p.waqf = dict(sel), dict(waqf)
        p.asked = [(P.all[s.i], s.key, *p.value(s.answer, P.all[s.i])) for s in p.sites]   # (where each came from)
    if keep is None:
        hits += run(passage, p, tuple(x for x in rules if x.stratum == "f"))
    else:
        run(passage, p, tuple(x for x in rules if x.stratum == "f"), keep=keep, hits=hits)
    if not (len(hits) == len(p.sites) == (len(log) if marks else len(hits))):
        raise RuntimeError(f"records: {len(hits)} hits, {len(p.sites)} sites asked, {len(log)} acts logged")
    n = len(P.slots)
    kept = [k for k, s in enumerate(p.sites) if s.i < n and keeps(s, P, p, ref, stop)]
    kept.sort(key=lambda k: sort_key(p.sites[k], S.keys))

    sg = spine()
    bare = [_untag(w) for w in before] if marks else before
    bt = [write(w, sg.get(s)) for s, w in zip(P.all, bare)]
    if not marks:
        out = _assemble(rawi, P, C, r, p, hits, kept, own, [{} for _ in p.sites], bare, ws, bt)
        if keep is not None:
            from .walk import Walk
            names = [st for st in STRATA if any(x.stratum == st for x in rules)]
            out.walk = Walk(rawi, ref, stop, C, (first, keep, hits, p.sites, own, names))
        return out
    orig = dict(P.texts)
    changed = [diff(_sorted(clusters(orig.get(s, ""))), _sorted(clusters(t))) for s, t in zip(P.all, bt)]
    pos = [{_id(x): j for j, x in reversed(list(enumerate(w)))} for w in before]
    cl = [_cluster_of(w) for w in before]
    marks = []
    kept_set = set(kept)
    for k, s in enumerate(p.sites):
        m: dict[int, set] = {}
        if k in kept_set:
            for wi, ref_ in log[k]:
                if abs(wi - s.i) > 1 or wi >= len(before) or not before[wi]:
                    continue
                j = pos[wi].get(ref_) if ref_ is not None else len(before[wi]) - 1
                if j is None:
                    continue
                c = cl[wi][j]
                if c in changed[wi]:
                    m.setdefault(wi, set()).add(c)
        marks.append(m)

    return _assemble(rawi, P, C, r, p, hits, kept, own, marks, bare, [_untag(w) for w in ws], bt)


def _assemble(rawi, P, C, r, p, hits, kept, own, marks, bare, after, bt) -> Run:
    """The Run of run_records from its run of the rules: each slot's Word, its kept sites' records in order."""
    sg = spine()
    stop_i = P.slots.index(P.stop_word) if P.stop_word else None
    by_word: dict[int, list] = {}
    for k in kept:
        s = p.sites[k]
        at = [{"slot": P.all[wi], "clusters": sorted(m)} for wi, m in sorted(marks[k].items())]
        by_word.setdefault(s.i, []).append(rule_of(rawi, C, r, s, hits[k], own.get(k), at))
    out = []
    for i, s in enumerate(P.slots):
        text = write(after[i], sg.get(s)) if i == stop_i else None
        w = word_of(rawi, P, r, i, by_word.get(i, []), bt[i], text)
        if i == stop_i and w.waqf is not None:
            to_stop_form(out + [w], s, bt[i], w.text)
        out.append(w)
    return Run(P, C, r, bare, after, p.sites, hits, kept, marks, out, p.asked)


def read(rawi: str, ref: str, choice: dict | None = None, stop: bool | None = None) -> list[Word]:
    """The reading's words with their rule records (module docstring); raises as choices.Choices.resolve."""
    return run_records(rawi, ref, choice, stop).words
