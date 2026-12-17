"""The choices of a passage and the choice read: what a
facade needs between the passage (span.py) and the text.

    C = of(rawi, ref, stop=None, choice=None)    # the passage's choices (its `farsh:` keys from `choice`)
    C.avail       key → {value: cites}: every uṣūl choice key the rules ask in the span, read with the default values,
                  in the listing order (keys.yaml `order`; Mushaf.prepare's `avail`); single-valued keys included
    C.tied        {key: the key it follows}: the relation's equalities that bind in the span (api.tied)
    C.farsh       `farsh:<slot>` → {group key: options} (span.Span.keys)
    C.forms       [(label, combination)]: the stop forms of the stop word as the default reading reads it
    C.choices()   Mushaf.choices' dict: the untied uṣūl keys, the `farsh:` keys, `waqf` where it has more than one form
    r = C.resolve(choice)                        # Resolved: the selection read and the stop form
    read(rawi, ref, choice=None, stop=None)      # [(slot, text)]: passage → choices → resolved choice → rules → writer

**The keys.** A key is the choice key (`Answer.key`) of a site the rules ask (statements.Params) in the default reading of
the passage (strata a-e; the waqf stratum asks only `waqf_hamz` and `waqf`, which are no choice keys): on its slots,
and on the context word where the passage does not stop (detected on the word read joined after the span,
never after a stop), less the keys of the stop there (group 1 of the order, and `waqf_form`): the rules read the run's
last word as stopped. A key that keys.yaml gives no `order` is a parameter of the engine, not a reader's choice (dabt,
the madd_lazim cases, waqf_hamz, count). A key of the stop's hamzah (keys.yaml `waqf_form`) is none for a rāwī whose
waqf stratum changes the stop's hamzahs (`waqf_hamz` not none): the stop form is his choice there. A munfaṣil the rules find on a letter an earlier rule wrote (a ṣilah letter, the
yāʾ of yāʾ al-iḍāfah or of a yāʾ zāʾidah: NO_MUNFASIL) counts only where Ḥafṣ's reading of the span has a munfaṣil on
that word: the munfaṣil is detected on Ḥafṣ's text, so there is a site where Ḥafṣ writes the madd letter
(the hāʾ's written ṣilah, 2:109:27) and none where only the rāwī reads one (Qālūn's ṣilah of the mīm al-jamʿ), reading the span's munfaṣil
choice there. The keys are listed in the order of keys.yaml `order`: by group (detected, added at the stop, listed), then word, then rank.

**Values and cites** are the statements' (statements.Answer, the default first). The cites of a value: the statement's
`cites` for the rāwī and value where it has one, else its `cite`; a value read from a case statement's `default` (the rāwī has no
value of his own the key takes), and a statement with no cite, are labelled by `CITE_LABEL`
(`as_hafs`; `CITE_LABEL`: `place_wujuh`, `usul/<table> listed`).

**The stop forms** (Ḥamzah's ruwāt and Hishām, span.Span.stop_word): the waqf stratum's combinations of the stopped
word as the strata before it left it (waqf.combos, every option on), those that have a label (each derivation with
a label, waqf.label; with the word before as the waqf rules read it, `word_before`: None at the passage's start, so
no stop form there of a first hamzah after the word before nor of a hamzah after hamzat al-waṣl), less those an enforced equality over the stop form refuses (none since 2026-12-12: budur 65's
hamzah_hishm_two_tashil is kept unenforced, the unequal lengths offered last, waqf.combos), each label once, in the
combinations' order. A label's cites: its derivations' pages.

**The choice read** (`Choices.resolve`): every key at the value asked for where the key offers it, else its first; a
tied key at its parent's; a key asked a value it does not offer refused (ValueError); a `farsh:`
value the rāwī lacks refused (ValueError, span.read). The stop form: the label asked for (ValueError where the stop
word as read has no such form, as Mushaf.read), else the first form the relation allows with the selection, else the
first. Then the relation judges the selection with the stop form (`scope="span"`: a row binds where its keys occur in
the span, today's behaviour; whole-reading validity is stage 3): a selection it refuses raises `Refused`, a ValueError
whose message starts "taḥrīr:" as Mushaf.read's, with the rows that refuse it.
"""
from __future__ import annotations

from dataclasses import dataclass, field

from . import span as SP
from . import waqf as Q
from .relations import load as relations
from .rules import RULES, Passage, Rule, run
from .statements import Params, count_of, load as statements

STRATA_BEFORE_STOP = tuple(r for r in RULES if r.stratum != "f")
# the label for a value whose statement has no cite ("as_hafs", a place entry without a `cite`, a listed entry without
# one)
CITE_LABEL = {"fixed": "as_hafs", "place": "place_wujuh", "elsewhere": "place_wujuh"}
# the letters a munfaṣil on which is no choice (no site there): written by an earlier rule
NO_MUNFASIL = frozenset({"silah", "ya_idafa", "ya_zaida_letter"})


class Refused(ValueError):
    """A selection the relation refuses (Mushaf.read's ValueError "taḥrīr: … is not an allowed combination for …");
    `rows`: the relation's Refusals."""

    def __init__(self, rawi: str, selection: dict, rows: list):
        super().__init__(f"taḥrīr: {selection} is not an allowed combination for {rawi}")
        self.rawi, self.selection, self.rows = rawi, selection, rows


@dataclass
class Site:
    """One site the rules asked: the word asked for (index in Span.all: the site's word + its `ask`), the key asked, the statements' answer, the site's segment
    and its tags, the word's tags, and whether the word is the stop."""
    i: int
    key: str
    answer: object
    seg: int
    seg_tags: frozenset
    tags: frozenset
    stop: bool
    alone: frozenset = frozenset()   # the listed tags it stands on alone (_alone)


@dataclass
class Resolved:
    selection: dict            # every key of `avail` at the value read (Mushaf._resolve's `ch`)
    waqf: str | None = None    # the stop form's label, None where there is no stop form to choose
    combo: tuple | None = None  # its combination (waqf.combos), for the relation
    forms: list = field(default_factory=list)   # [(label, combination)] of the stop word as read


def _cite(st: dict | None, rawi: str, value: str) -> list[str]:
    if not st:
        return []
    own = (st.get("values") or {}).get(rawi)
    if st.get("kind") in ("case", "fixed") and (own is None or value not in own):
        return ["as_hafs"]   # (the statement's `default`: the value for a rāwī with none of his own)
    per = (st.get("cites") or {}).get(rawi) or (st.get("cites") or {}).get("default")
    if per and value in per:
        return list(per[value])
    c = st.get("cite") or []
    c = c.get(rawi, []) if isinstance(c, dict) else c
    if c:
        return [str(x) for x in c]
    kind = st.get("kind")
    if kind == "listed":
        return [f"usul/{st['rule'].removeprefix('table:')} listed"]
    return [CITE_LABEL[kind]] if kind in CITE_LABEL else []


def order_of(site: Site, keys: dict) -> tuple:
    """(group, rank) of a site's key in the order of keys.yaml (`order`, `order_at`)."""
    k = keys.get(site.answer.base) or keys.get(site.key) or {}
    o = k.get("order")
    for cond, at in k.get("order_at") or []:
        if "seg" in cond and site.seg == cond["seg"]:
            o = at
        elif "listed_only" in cond and cond["listed_only"] in site.alone:
            o = at
        elif "stop_tag" in cond and site.stop and any(t.startswith(cond["stop_tag"]) for t in site.seg_tags):
            o = at
        else:
            continue
        break
    g, r = o
    if r == "class":   # an imālah class's finer case: placed as the class of the site's letter (cases.refine refines
        # the class's occurrence in place: a listed one, imala_listed, stays in the listed group)
        # (a letter with a detector's class and the listed one: the detector's, as imala.find_imala reads the listed
        # class only where no detector's class gives a case)
        cls = sorted((t.split(":")[1] for t in site.seg_tags if t.startswith("imala:")),   # (imala:<class>[:at])
                     key=lambda c: (c == "imala_listed", c))
        cls = cls[0] if cls else None
        g, r = (keys.get(cls) or {}).get("order", [g, 99]) if cls else (g, 99)
        r = r if isinstance(r, (int, float)) else 99
    return g, r


class _Recorder(Params):
    """statements.Params that records each answer, matched to the site the rule found (run asks once per site, in the
    order `find` gave them)."""

    def __init__(self, *a, found: list, **kw):
        super().__init__(*a, **kw)
        self.found, self.sites = found, []

    def __call__(self, key, i):
        v = super().__call__(key, i)
        fi, site, seg_tags, alone = self.found[len(self.sites)]
        if fi + site.ask != i or site.key != key:   # (a site asks for word i + ask: rules.run)
            raise RuntimeError(f"choices: the rules asked {key} at {i}, not their site's {site.key} at {fi}+{site.ask}")
        self.sites.append(Site(i, key, self.answer(key, i), site.seg, seg_tags, self._tags(i), False, alone))
        return v


def _listed_tags() -> frozenset:
    """The tags of keys.yaml's `order_at` conditions `listed_only` (a listed place's tag that also makes a site)."""
    return frozenset(c["listed_only"] for k in statements().keys.values() for c, _ in k.get("order_at") or []
                     if "listed_only" in c)


def _alone(ctx, f, sites, tags) -> list[frozenset]:
    """For each site: the listed tags without which the rule finds no site of its key on the word (the site is the
    listed place's alone, not also its detector's)."""
    w = ctx.passage.words[ctx.i]
    out = [set() for _ in sites]
    for t in tags:
        if not any(t in g.tags for g in w):
            continue
        ctx.passage.words[ctx.i] = w.but([g.but(tags=g.tags - {t}) for g in w])
        try:
            keys = {x.key for x in f(ctx)}
        finally:
            ctx.passage.words[ctx.i] = w
        for n, s in enumerate(sites):
            if s.key not in keys:
                out[n].add(t)
    return [frozenset(x) for x in out]


def _watch(rules, found: list):
    """The rules with `find` wrapped to record each site with its segment's tags (before the rule acts) and the listed
    tags it stands on alone (`_alone`)."""
    out = []
    tags = _listed_tags()
    for r in rules:
        def find(ctx, f=r.find):
            sites = f(ctx)
            alone = _alone(ctx, f, sites, tags) if sites else []
            for s, a in zip(sites, alone):
                w = ctx.passage.words[ctx.i]
                found.append((ctx.i, s, w[s.seg].tags if 0 <= s.seg < len(w) else frozenset(), a))
            return sites
        out.append(Rule(r.name, r.stratum, find, r.act, r.raw or r.find))
    return tuple(out)


def _run(P: SP.Span, rawi: str, choice: dict, waqf: dict | None = None, upto_stop: bool = True):
    """The rules over the passage's words: strata a-e, each site asked recorded (`upto_stop`), else every stratum (the
    stop form `waqf` given to the waqf stratum). (words, params, hits)."""
    ws = P.words()
    if not upto_stop:
        p = Params(rawi, P.all, choice, waqf=waqf, words=ws)
        return ws, p, run(Passage(ws, P.stops, count_of(rawi)), p, RULES)
    found: list = []
    p = _Recorder(rawi, P.all, choice, waqf=waqf, words=ws, found=found)
    hits = run(Passage(ws, P.stops, count_of(rawi)), p, _watch(STRATA_BEFORE_STOP, found))
    return ws, p, hits


@dataclass
class Choices:
    rawi: str
    ref: str
    span: SP.Span
    sites: list                 # [Site] of the choice keys, in the listing order
    avail: dict                 # key → {value: cites}
    tied: dict
    farsh: dict
    forms: list                 # [(label, combination)] (default reading)
    stop_text: list | None = None   # the stop word's segments as the default reading leaves them before the waqf stratum
    hits: list = field(default_factory=list)   # the rules' hits of the default reading, strata a-e (rules.Hit)

    @property
    def stop_index(self) -> int | None:
        return self.span.slots.index(self.span.stop_word) if self.span.stop_word else None

    def tag_sites(self) -> dict:
        """key → the tag sets of its sites' words (the relation's `sites`)."""
        out: dict = {}
        for s in self.sites:
            out.setdefault(s.answer.key, []).append(s.tags)
        return out

    def choices(self) -> dict:
        """Mushaf.choices' dict: key → {value: cites} for the untied uṣūl keys, `farsh:<slot>` → {group key: options}
        where the rāwī has more than one, `waqf` → {label: cites} where the stop word has more than one form."""
        out = {k: dict(v) for k, v in self.avail.items() if k not in self.tied}
        out.update({k: dict(v) for k, v in self.farsh.items()})
        if len(self.forms) > 1:
            out["waqf"] = {lab: form_cites(c) for lab, c in self.forms}
        return out

    def resolve(self, choice: dict | None = None) -> Resolved:
        """The selection read under `choice` and its stop form; raises ValueError (a value a key does not offer, a stop
        form the stop word lacks) or Refused (the relation)."""
        choice = dict(choice or {})
        ch = {c: (choice[c] if choice.get(c) in v else next(iter(v))) for c, v in self.avail.items()}
        for c, p in self.tied.items():
            if c in ch and p in ch:
                ch[c] = ch[p]
        bad = [c for c in choice if c in self.avail and choice[c] not in self.avail[c]]
        if bad:
            raise ValueError(f"{self.rawi} has no {[(c, choice[c]) for c in bad]} here; has "
                             f"{[(c, list(self.avail[c])) for c in bad]}")
        P = self.span if not any(k.startswith("farsh:") for k in choice) else \
            SP.read(self.rawi, self.ref, self._stop, choice)
        res = Resolved(ch)
        R = relations()
        span_keys = list(self.avail)
        offered = {k: list(v) for k, v in self.avail.items()}
        sites = self.tag_sites()
        if P.stop_word:
            res.forms = self._stop_forms(P, {**choice, **ch})
            if res.forms:
                labs = [lab for lab, _ in res.forms]
                if "waqf" in choice and choice["waqf"] not in labs:
                    raise ValueError(f"{self.rawi} has no waqf {choice['waqf']!r} at {P.stop_word}; has {labs}")
                pick = next((f for f in res.forms if f[0] == choice.get("waqf")), None)
                if pick is None:
                    pick = next((f for f in res.forms if not R.check(self.rawi, ch, scope="span", span=span_keys,
                                                                     offered=offered, sites=sites, waqf=f[1])),
                                res.forms[0])
                res.waqf, res.combo = pick
        bad = R.check(self.rawi, ch, scope="span", span=span_keys, offered=offered, sites=sites, waqf=res.combo)
        if bad:
            raise Refused(self.rawi, ch, bad)
        return res

    _stop: bool | None = None
    stop_scope: str | None = None   # the stop word's `waqf_hamz` value in the run of `of`
    stop_prev: list | None = None   # the word before it in that run, as the waqf rules read it (`word_before`)
    stop_order: str = "takhfif_first"   # the stop word's `waqf_zaid_order` value in that run (waqf.ORDERS)
    asks: tuple = ()                # (answer, slot, value) of every site that run asked, where the span has a stop word

    def same_run(self, sel: dict) -> bool:
        """Whether `sel` gives every site the run of `of` asked the value it read (`asks`): the run under `sel` is then
        that run (rules.run_word reads no choice but through these values)."""
        p = Params(self.rawi, self.span.all, sel)
        return all(p.value(a, slot)[0] == v for a, slot, v in self.asks)

    def _stop_forms(self, P: SP.Span, sel: dict) -> list:
        """The stop forms of the stop word as the rules leave it under `sel` (strata a-e). Where `sel` gives every site
        of the run of `of` the value that run read (the usual case: the default, or a choice the run does not ask), the
        run under `sel` is that run, so its stop word (`stop_text`) is read; otherwise the rules are run again."""
        if P is self.span and self.stop_text is not None and self.asks and self.same_run(sel):
            return stop_forms(self.stop_text, self.stop_scope, self.rawi, self.stop_prev)
        ws, p, _ = _run(P, self.rawi, sel)
        k = P.slots.index(P.stop_word)
        return stop_forms(ws[k], p.answer("waqf_hamz", k).values[0], self.rawi, word_before(P, ws, k),
                          p.answer("waqf_zaid_order", k).values[0])


def form_cites(combo) -> list[str]:
    out: list[str] = []
    for _, d in combo:
        for c in str(d.cite).split("; ") if d.cite else ():
            if c and c not in out:
                out.append(c)
    return out


def word_before(P: SP.Span, ws: list, k: int):
    """The word before word k as the waqf rules read it (rules.Ctx.prv: the passage's word k - 1, None at its start or
    after a stop)."""
    return ws[k - 1] if k > 0 and (k - 1) not in P.stops else None


def stop_forms(segs, scope: str, rawi: str, prev=None, order: str = "takhfif_first") -> list[tuple[str, tuple]]:
    """The stop forms offered on the stopped word (module docstring): [(label, combination)], each label
    once, in the combinations' order. `prev`: the word before as the waqf rules read it (`word_before`; the `initial`
    class and the hamzah after hamzat al-waṣl read it), so that the forms offered are those the stratum derives; `order`:
    the rāwī's `waqf_zaid_order` (waqf.ORDERS). [] for a
    rāwī the stop changes no hamzah of (`waqf_hamz` none) and a word with no text; [("tahqiq", ())] for a word with no
    hamzah the stop changes (its one form, waqf.forms)."""
    if not segs or scope == "none":
        return []
    if not Q.spots(segs, scope, prev):
        return [("tahqiq", ())]
    R = relations()
    out, seen = [], set()
    for c in Q.combos(segs, scope, prev=prev, order=order, **Q.ALL_OPTIONS):
        lab = Q.label(tuple(d for _, d in c))
        if lab is None or lab in seen:
            continue
        if any(x.kind == "equality" for x in R.check(rawi, {}, scope="span", span=[], waqf=c)):
            continue
        seen.add(lab)
        out.append((lab, c))
    return out


def _hafs_munfasil(ref: str, stop) -> set:
    """The words of the span where Ḥafṣ's reading has a munfaṣil (detected on Ḥafṣ's text): from
    Ḥafṣ's run of the span that records.py keeps (`records._hafs_run`, keyed on the span and the stop)."""
    from .records import _hafs_run
    return set(_hafs_run(ref, stop)[0])


def keeps(s: Site, P: SP.Span, p: Params, ref: str, stop) -> bool:
    """Whether a site the rules asked is a choice key's (the module docstring, "The keys"): a key keys.yaml gives an
    `order`, on a slot of the span or on the context word where the passage reads on (not its stop keys there), not a
    key of the stop's hamzah for a rāwī of the waqf chapter, not a munfaṣil on a letter an earlier rule wrote unless
    Ḥafṣ's reading has one on the word. Sets `s.stop`. (`p` must be the Params that asked: its `hafs` memo is kept on
    it.)"""
    S = statements()
    n = len(P.slots)
    s.stop = P.stop is not None and s.i == P.stop_index
    k = S.keys.get(s.answer.base) or S.keys.get(s.key) or {}
    if "order" not in k or (s.i >= n and P.stop is not None):
        return False
    if k.get("waqf_form") and p.answer("waqf_hamz", s.i).values[0] != "none":
        return False
    if s.i >= n and (k.get("waqf_form") or order_of(s, S.keys)[0] == 1):
        return False   # (the context word is the run's last word, so the rules read it as stopped: not its stop keys)
    if s.key == "munfasil" and s.seg_tags & NO_MUNFASIL:
        hafs = getattr(p, "_hafs_munfasil", None)
        if hafs is None:
            hafs = p._hafs_munfasil = _hafs_munfasil(ref, stop)
        if P.all[s.i] not in hafs:
            return False
    return True


def sort_key(s: Site, keys: dict) -> tuple:
    """The order of the kept sites: by group, then word, then rank (one rank, one word: by letter, as a
    detector that finds several, the openings', yields them)."""
    g, r = order_of(s, keys)
    return g, s.i, r, s.seg


def of(rawi: str, ref: str, stop: bool | None = None, choice: dict | None = None) -> Choices:
    """The passage's choices (module docstring); `choice`'s `farsh:` keys pick the groups read (its other keys are not
    read here: the keys and the stop forms are the default reading's, as Mushaf.choices and Mushaf.prepare give them)."""
    choice = {k: v for k, v in (choice or {}).items() if k.startswith("farsh:")}
    P = SP.read(rawi, ref, stop, choice)
    ws, p, hits = _run(P, rawi, choice)
    return of_run(rawi, ref, stop, choice, P, ws, p, hits)


def of_run(rawi: str, ref: str, stop, choice: dict, P: SP.Span, ws: list, p: Params, hits: list) -> Choices:
    """`of` from its run of the rules (strata a-e, the `farsh:` part of the choice): `ws` the words it left, `p` the
    _Recorder that asked (its `sites`, every site asked; its `words` must be `ws`), `hits` the rules' hits.
    records.run_records gives it its own run where that run is this one (the same values asked)."""
    S = statements()
    if rawi == "hafs" and not choice:   # (this is Ḥafṣ's run of the span that records.hafs_sites reads: kept for it)
        from .records import _put_hafs_run
        _put_hafs_run(ref, stop, P, p)
    keep = [s for s in p.sites if keeps(s, P, p, ref, stop)]
    keep.sort(key=lambda s: sort_key(s, S.keys))
    avail: dict = {}
    for s in keep:
        a = s.answer
        if a.key not in avail:
            avail[a.key] = {v: _cite(a.statement, rawi, v) for v in a.values}
    C = Choices(rawi, ref, P, keep, avail, {}, dict(P.keys), [], hits=hits)
    C._stop = stop
    C.tied = relations().tied(rawi, list(avail), {k: list(v) for k, v in avail.items()}, C.tag_sites())
    if P.stop_word:
        k = P.slots.index(P.stop_word)
        C.stop_text = ws[k]
        C.stop_scope = p.answer("waqf_hamz", k).values[0]
        C.stop_prev = word_before(P, ws, k)
        C.stop_order = p.answer("waqf_zaid_order", k).values[0]
        C.forms = stop_forms(ws[k], C.stop_scope, rawi, C.stop_prev, C.stop_order)
        # every value the run asked: `resolve` reads the stop word as this run left it where a selection asks the same
        C.asks = tuple((s.answer, P.all[s.i], h.value) for s, h in zip(p.sites, hits))
    return C


def read(rawi: str, ref: str, choice: dict | None = None, stop: bool | None = None) -> list[tuple[str, str | None]]:
    """The passage read end to end from (rāwī, reference, choice, stop) alone: [(slot, text)] for the span's slots, the
    text written with the spine's signs (signs.spine), None for a farsh word with no written text; at the stop, the stop
    form chosen. Raises as Choices.resolve."""
    from .signs import spine
    from .write import write
    choice = dict(choice or {})
    C = of(rawi, ref, stop, choice)
    r = C.resolve(choice)
    P = SP.read(rawi, ref, stop, choice)
    waqf = {P.stop_word: r.waqf} if r.waqf is not None else {}
    ws, _, _ = _run(P, rawi, {**choice, **r.selection}, waqf=waqf, upto_stop=False)
    sg = spine()
    return [(s, None if P.sub.get(s, ("", ""))[1] == "none" else write(w, sg.get(s))) for s, w in zip(P.slots, ws)]
