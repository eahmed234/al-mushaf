"""Stage 1 of the engine swap (docs/usul-model.md §8): the old engine (`mushaf_data.api.Mushaf`) against the facade
(`mushaf_model.api.Mushaf`), call by call, on the calls render/ and the pack build make.

    python3 tools/facade_parity.py                 # every page of every rāwī, each sūrah whole, the choice sample
    python3 tools/facade_parity.py --quick         # sūrahs 1-2 and 18 (their pages)
    python3 tools/facade_parity.py --surah 93-94 --rawi warsh,hafs --kind page --jobs 2

Kinds (`--kind`, default all three):

  page     each of the 604 pages as render.page reads it for the rāwī (render.page.page_span: ref and stop), every call
           render.page.view and render.pack.PageReader make there: `read(rawi, ref, stop=stop, marks=True)` and with
           marks False; `read("hafs", ref, stop=stop)` where the rāwī's span is not Ḥafṣ's own page span (`hafs_read`;
           elsewhere it is Ḥafṣ's own page, compared under hafs); `prepare(rawi, ref, stop)` (slots, words, stop, sub,
           farsh, avail, and `tied(occs, avail)`); `choices(rawi, ref, stop)`; `farsh_texts` at each slot of the span;
           `stop_word(rawi, ref)` (no stop given, as render.pack calls it) and `stop_word(rawi, ref, stop)`.
  sura     each sūrah read whole (the default stop): the same calls.
  resolve  the choices part's sample of non-default choices and stop forms (tools/model_parity.py `_resolve_samples`:
           per key up to --per-key āyāt, values not offered, the waqf ruwāt's stop forms): `read(rawi, ref, choice,
           marks=True)` (accepted or refused, and how), `prepare(rawi, ref, choice=choice)` and
           `switches(rawi, ref)(choice)`.
  farsh    the choices stage 1's resolve sample missed (stage 2: a second farsh text, a non-default value on a farsh
           word): each āyah with a farsh word of the rāwī read with every text of each `farsh:` key there, and with
           every non-default value of each key with a site on a farsh word there (`farsh_samples`): `read(rawi, ref,
           choice, marks=True)` and `prepare`, as resolve.
  Also once: `places`.

A difference is counted under a reason, or it differs (exit 1). The reasons are tools/model_parity.py's, with their
conditions tested at the word on the model's run of the same span (the facade's own, `Mushaf.run`): a word or record
difference of `read` by `record_reason` (RECORD_REASONS, FAULTS, text:order and text:boundary, the choices part's
site reasons); a key difference of `prepare` and `choices` by `choice_reason` (CHOICE_REASONS, CHOICE_SITE_KEYS).
A key the facade hides (mushaf_model.api.HIDE: kept out of `choices`
and `prepare`) is counted as `hide:<case>` where the old engine lacks it and `choice_reason` names why (the key
difference it would be); otherwise it differs. The `waqf` key is compared by its labels in order (its cites are not: the old
engine gives each label its module's name, the model the pages of its derivations; render reads the labels only).
A difference of `stop_word` is named as its text is (`status`: text:order, text:boundary), else by the default part's
FAULTS (`_fault`) with the condition tested at the stop word before its stop form (`stop_word_reason`); a `switches`
difference by the text reason of that word in the two `read`s it compares.
"""
from __future__ import annotations

import argparse
import sys
import time
from collections import Counter, defaultdict
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
sys.path.insert(0, str(Path(__file__).resolve().parent))

import model_parity as MP  # noqa: E402

KINDS = ("page", "sura", "resolve", "farsh")


# --- read -------------------------------------------------------------------------------------------------------------

def refusal_reason(m, F, rawi: str, ref: str, stop, choice: dict, oerr, nerr) -> str | None:
    """The reason of a refusal one engine makes alone: `badal:waw_ya` where the model refuses by taḥrīr a choice the
    old engine takes, every row that refuses it reading `badal`, and the old engine has no badal key in the span while
    every badal site of the model's is one of its wāw and yāʾ (tools/model_parity.py `_waw_ya_slots`): those sites
    bring the model's rows over badal onto the span (warsh_badal_arid, warsh_badal_dhawat_ya, warsh_badal_lin), so a
    choice of badal, or of the other key with badal's default, can be refused there. None otherwise."""
    from mushaf_model.choices import Refused
    if oerr is not None or MP._err_kind(nerr) != "tahrir":
        return None
    if "badal" in m.choices(rawi, ref, stop):
        return None
    C = F.choices_of(rawi, ref, stop, choice)
    at = {C.span.all[s.i] for s in C.sites if s.answer.key == "badal"}
    if not at or not at <= MP._waw_ya_slots(C.span, rawi):
        return None
    try:
        C.resolve(dict(choice or {}))
    except Refused as e:
        return "badal:waw_ya" if e.rows and all("badal" in r.keys for r in e.rows) else None
    return None


def read_diff(m, F, rawi: str, ref: str, stop=None, choice=None, marks: bool = True, cnt=None, tamper=None,
              call: str = "read") -> list[tuple]:
    """`read` of both engines for one span, word by word (tools/model_parity.py records_diff's comparison, on the
    facade's output): [(reason or None, call, kind, slot, cat, old, new)]. `tamper(words)` changes the facade's words
    before the comparison (the tests' broken inputs)."""
    choice = dict(choice or {})
    cnt = cnt if cnt is not None else Counter()
    cnt[f"{call} spans"] += 1
    try:
        old, oerr = m.read(rawi, ref, choice or None, stop, marks=marks), None
    except ValueError as e:
        old, oerr = None, str(e)
    try:
        new, nerr = F.read(rawi, ref, choice or None, stop, marks=marks), None
    except ValueError as e:
        new, nerr = None, str(e)
    if MP._err_kind(oerr) != MP._err_kind(nerr):
        return [(refusal_reason(m, F, rawi, ref, stop, choice, oerr, nerr), call, "refusal", None, None, oerr, nerr)]
    if new is None:
        cnt[f"{call} refused"] += 1
        return []
    if tamper:
        tamper(new)
    if [w.slot for w in old] != [w.slot for w in new]:
        return [(None, call, "slots", None, None, [w.slot for w in old], [w.slot for w in new])]
    R = F.run(rawi, ref, choice, stop)
    X = MP._RecordCtx(m, rawi, ref, stop, choice, R, old)
    out = []

    def add(kind, slot, cat, a, b):
        out.append((X.reason(kind, slot, cat, a, b), call, kind, slot, cat, a, b))
    for a, b in zip(old, new):
        cnt[f"{call} words"] += 1
        for f in MP.WORD_FIELDS:
            u, v = getattr(a, f), getattr(b, f)
            if u != v:
                add("word." + f, a.slot, None, u, v)
        ca, cb = [r.cat for r in a.rules], [r.cat for r in b.rules]
        cnt[f"{call} rules"] += len(ca)
        pairs, used_o, used_n = [], set(), set()
        for same in (True, False):   # (by category in order: first the records that mark the same letters)
            for i, x in enumerate(a.rules):
                j = next((j for j, y in enumerate(b.rules) if j not in used_n and y.cat == x.cat
                          and (not same or y.at == x.at)), None) if i not in used_o else None
                if j is not None:
                    pairs.append((i, j))
                    used_o.add(i)
                    used_n.add(j)
        pairs.sort()
        po, pn = {i for i, _ in pairs}, {j for _, j in pairs}
        for i, r in enumerate(a.rules):
            if i not in po:
                add("rule old only", a.slot, r.cat, MP._rule_view(r), None)
        for j, r in enumerate(b.rules):
            if j not in pn:
                add("rule new only", a.slot, r.cat, None, MP._rule_view(r))
        if [j for _, j in pairs] != sorted(j for _, j in pairs):
            add("rule order", a.slot, None, ca, cb)
        for i, j in pairs:
            ra, rb = MP._rule_view(a.rules[i]), MP._rule_view(b.rules[j])
            cnt[f"{call} rules compared"] += 1
            for f in MP.RULE_FIELDS:
                if ra[f] != rb[f]:
                    add(f"rule.{f}", a.slot, ra["cat"], ra[f], rb[f])
            cnt[f"{call} marks"] += bool(ra["at"])
    return out


def _text_reasons(diffs) -> dict:
    """slot → the reason of its word.text difference in a read_diff result (None: unnamed)."""
    return {d[3]: d[0] for d in diffs if d[2] == "word.text"}


# --- prepare and choices ----------------------------------------------------------------------------------------------

def key_reason(d: tuple, C) -> str | None:
    """The reason of a key difference (tools/model_parity.py choice_reason)."""
    return MP.choice_reason(d, C)


def prepare_diff(m, F, rawi: str, ref: str, stop=None, choice=None, cnt=None, tamper=None) -> list[tuple]:
    """`prepare` of both engines for one span: the passage (slots, words, stop, sub, farsh: equal), the keys of `avail`
    (which, their order, values in order, cites: in tools/model_parity.py choices_diff's shapes, named by
    `choice_reason`) and the ties (`tied(occs, avail)` of each engine's module, over the keys both have).
    [(reason or None, "prepare", kind, detail...)]. `tamper(prepared) -> prepared`: the tests' broken inputs."""
    from mushaf_data.api import tied as old_tied
    from mushaf_model.api import hidden, tied as new_tied
    choice = dict(choice or {})
    cnt = cnt if cnt is not None else Counter()
    cnt["prepare spans"] += 1
    try:
        q, oerr = m.prepare(rawi, ref, stop, choice), None
    except ValueError as e:
        q, oerr = None, str(e)
    try:
        p, nerr = F.prepare(rawi, ref, stop, choice), None
    except ValueError as e:
        p, nerr = None, str(e)
    if MP._err_kind(oerr) != MP._err_kind(nerr):
        return [(refusal_reason(m, F, rawi, ref, stop, choice, oerr, nerr), "prepare", "refusal", oerr, nerr)]
    if p is None:
        cnt["prepare refused"] += 1
        return []
    if tamper:
        p = tamper(p)
    C = F.choices_of(rawi, ref, stop, choice)
    out = []

    def add(d, reason=None):
        out.append((reason, "prepare") + tuple(d))
    for f in ("slots", "words", "stop", "sub", "farsh"):
        a, b = getattr(q, f), getattr(p, f)
        if (list(a.items()) if isinstance(a, dict) else a) != (list(b.items()) if isinstance(b, dict) else b):
            add((f, a, b))
    avail, navail = q.avail, p.avail
    ok, nk = list(avail), list(navail)
    cnt["prepare keys"] += len(ok)
    nodata = set(C.span.nodata)
    S = MP_statements()
    for k in ok:
        if k not in navail:
            at = [o.word for o in q.occs if (o.key or o.cat) == k]
            d = ("key old only" + (" (variant_data)" if set(at) <= nodata else ""), k, list(avail[k]), at)
            add(d, key_reason(d, C))
    for k in nk:
        if k not in avail:
            at = [o.word for o in p.occs if (o.key or o.cat) == k]
            stop_only = p.stop is not None and set(at) == {p.stop} and \
                (S.keys.get(k.split("@")[0]) or {}).get("order", [0])[0] == 2
            d = ("key new only" + (" at the stop" if stop_only else " (variant_data)" if set(at) <= nodata else ""),
                 k, list(navail[k]), at)
            add(d, key_reason(d, C))
    a, b = [k for k in ok if k in navail], [k for k in nk if k in avail]
    if a != b:
        po = {((o.key or o.cat), o.word) for o in q.occs}
        pn = {((o.key or o.cat), o.word) for o in p.occs}
        a2 = list(dict.fromkeys(o.key or o.cat for o in q.occs if ((o.key or o.cat), o.word) in pn
                                and (o.key or o.cat) in avail))
        b2 = list(dict.fromkeys(o.key or o.cat for o in p.occs if ((o.key or o.cat), o.word) in po
                                and (o.key or o.cat) in navail))
        if a2 == b2:
            d = ("order after sites", a, b)
        else:
            fo = {k: next(o.word for o in q.occs if (o.key or o.cat) == k and (k, o.word) in pn) for k in a2}
            fn = {k: next(o.word for o in p.occs if (o.key or o.cat) == k and (k, o.word) in po) for k in b2}
            d = ("order within a word" if fo == fn else "order", a, b)
        add(d, key_reason(d, C))
    for k in a:
        if list(avail[k]) != list(navail[k]):
            add(("values", k, list(avail[k]), list(navail[k])))
        elif {v: list(c) for v, c in avail[k].items()} != navail[k]:
            add(("cites", k, dict(avail[k]), navail[k]))
    for k, case in hidden(C).items():   # (a key the facade hides: the old engine must lack it, for a named reason)
        at = [C.span.all[s.i] for s in C.sites if s.answer.key == k]
        d = ("key new only", k, list(C.avail[k]), at)
        why = key_reason(d, C) if k not in avail else None
        cnt[f"hide:{case}"] += 1
        if why is None:
            add(("hidden key", k, case, "the old engine has it" if k in avail else "no reason holds", at))
        else:
            cnt[f"hide:{case} as {why}"] += 1
    to, tn = old_tied(q.occs, avail), new_tied(p.occs, navail)
    cnt["prepare tied"] += len(to)
    if {k: v for k, v in to.items() if k in navail} != {k: v for k, v in tn.items() if k in avail}:
        d = ("tied", to, tn)
        add(d, key_reason(d, C))   # (tie:model_only: a row of data/ties.yaml)
    return out


def MP_statements():
    from mushaf_model.statements import load
    return load()


def choices_call_diff(m, F, rawi: str, ref: str, stop, prep: list, cnt=None, tamper=None) -> list[tuple]:
    """`choices` of both engines for one span: each key's membership, values in order and cites (the `waqf` key: its
    labels in order), and the order of the keys both have. A key one engine has alone takes the reason its `prepare`
    key difference has (`prep`: prepare_diff's result for the same span), or `hide:<case>` where the facade hides it
    (HIDE: prepare_diff checks that the old engine lacks it, for a named reason). [(reason or None, "choices", kind,
    detail...)]."""
    from mushaf_model.api import hidden
    cnt = cnt if cnt is not None else Counter()
    cnt["choices spans"] += 1
    oc = m.choices(rawi, ref, stop)
    nc = F.choices(rawi, ref, stop)
    if tamper:
        nc = tamper(nc)
    Cm = F.choices_of(rawi, ref, stop)
    hid = hidden(Cm)
    keyed = {d[3]: d[0] for d in prep if d[2].startswith("key ")}   # key → its prepare difference's reason
    for k in MP._own_ties(rawi, Cm):   # a key the model ties by data/ties.yaml: not offered; the old engine offers it
        keyed.setdefault(k, "tie:model_only")
    out = []

    def add(d, reason=None):
        out.append((reason, "choices") + tuple(d))
    cnt["choices keys"] += len(oc)
    for k in oc:
        if k not in nc:
            add(("key old only", k, list(oc[k])), keyed.get(k))
    for k in nc:
        if k not in oc:
            add(("key new only", k, list(nc[k])), keyed.get(k))
    for k in oc:
        if k not in nc:
            continue
        if k == "waqf":
            cnt["choices waqf keys"] += 1
            if list(oc[k]) != list(nc[k]):
                add(("waqf labels", list(oc[k]), list(nc[k])))
            continue
        if list(oc[k]) != list(nc[k]):
            add(("values", k, list(oc[k]), list(nc[k])))
        elif not k.startswith("farsh:") and {v: list(c) for v, c in oc[k].items()} != \
                {v: list(c) for v, c in nc[k].items()}:
            add(("cites", k, dict(oc[k]), dict(nc[k])))
        elif k.startswith("farsh:") and {v: list(c) for v, c in oc[k].items()} != {v: list(c) for v, c in nc[k].items()}:
            add(("farsh options", k, dict(oc[k]), dict(nc[k])))
    a, b = [k for k in oc if k in nc], [k for k in nc if k in oc]
    if a != b:
        why = next((d[0] for d in prep if d[2] in ("order after sites", "order within a word")), None)
        add(("order", a, b), why)
    for k, case in hid.items():
        if k in oc:   # (a hidden key the old engine shows: the hiding is wrong there)
            add(("hidden key the old shows", k, case))
    return out


def stop_word_reason(m, F, rawi: str, ref: str, stop, old_text: str, new_text: str) -> str | None:
    """The reason of a `stop_word` difference: the text's own status (text:order, text:boundary), else the default
    part's FAULTS heading (`_fault`, the same function the read's text reasons come from) with its condition tested at
    the stop word on the facade's run of the span. `stop_word` is the word before its stop form, so `_fault` reads the
    model's words before the waqf stratum (`Run.before`), where the read's own text reasons read the words as read; the
    old engine's words, its categories per word, its choice and the values the model asked are the read's."""
    st = MP.status(old_text, new_text)
    if st in ("order", "boundary"):
        return f"text:{st}"
    R = F.run(rawi, ref, {}, stop)
    slot = R.span.stop_word
    if slot is None:
        return None
    old = m.read(rawi, ref, None, stop)
    prep = m.prepare(rawi, ref, stop, {})
    ch = m._resolve(rawi, {}, prep.occs, prep.avail)
    by_word = {w.slot: [r.cat for r in w.rules if r.cat != "farsh_feature"] for w in old}
    asked = {(x[0], x[1]): x[2] for x in R.asked}
    return MP._fault(slot, R.span.all.index(slot), old_text, R.before, R.hits, by_word, R.span.nodata, old, ch,
                     lambda: MP._read_on(m, rawi, slot, {}), new_text, asked, stopped=True)


def stop_word_diff(m, F, rawi: str, ref: str, stop, cnt=None, given: bool = True, tamper=None) -> list[tuple]:
    """`stop_word` of both engines (`given`: with the span's stop; else with none, as render.pack calls it): equal, or
    named by `stop_word_reason`. `tamper(text) -> text`: the tests' broken input."""
    cnt = cnt if cnt is not None else Counter()
    cnt["stop_word calls"] += 1
    a = m.stop_word(rawi, ref, stop) if given else m.stop_word(rawi, ref)
    b = F.stop_word(rawi, ref, stop) if given else F.stop_word(rawi, ref)
    if tamper:
        b = tamper(b)
    cnt["stop_word words"] += a is not None
    if a == b:
        return []
    why = stop_word_reason(m, F, rawi, ref, stop if given else None, a, b) if a is not None and b is not None else None
    return [(why, "stop_word", "text", ref, stop if given else "(none)", a, b)]


def farsh_texts_diff(m, F, rawi: str, slots: list, cnt=None) -> list[tuple]:
    cnt = cnt if cnt is not None else Counter()
    out = []
    for s in slots:
        a, b = m.farsh_texts(rawi, s), F.farsh_texts(rawi, s)
        cnt["farsh_texts calls"] += 1
        if list(a.items()) != list(b.items()):
            out.append((None, "farsh_texts", "texts", s, a, b))
    return out


def switches_diff(m, F, rawi: str, ref: str, choice: dict, texts: dict, cnt=None) -> list[tuple]:
    """`switches(rawi, ref)(choice)` of both engines: the same slots and texts, a refusal of the same kind; a slot whose
    text differs takes the reason of that word's text difference in the read of the choice or of the default
    (`texts`: slot → reason, from both read_diffs)."""
    cnt = cnt if cnt is not None else Counter()
    cnt["switches calls"] += 1

    def one(eng):
        try:
            return eng.switches(rawi, ref)(choice), None
        except ValueError as e:
            return None, str(e)
    (a, oerr), (b, nerr) = one(m), one(F)
    if MP._err_kind(oerr) != MP._err_kind(nerr):
        return [(refusal_reason(m, F, rawi, ref, None, choice, oerr, nerr), "switches", "refusal", ref, choice, oerr,
                 nerr)]
    if a is None:
        return []
    out = []
    for s in sorted(set(a) | set(b)):
        if a.get(s, "∅") != b.get(s, "∅"):
            out.append((texts.get(s), "switches", "slot", s, choice, a.get(s), b.get(s)))
    return out


# --- the spans --------------------------------------------------------------------------------------------------------

def span_calls(m, F, rawi: str, ref: str, stop, cnt: Counter, hafs_span=None) -> list[tuple]:
    """Every call render.page.view and render.pack.PageReader make on one span (the page kind; the sūrah kind)."""
    out = read_diff(m, F, rawi, ref, stop, marks=True, cnt=cnt)
    out += read_diff(m, F, rawi, ref, stop, marks=False, cnt=cnt, call="read nomarks")
    if hafs_span is not None and rawi != "hafs" and (ref, stop) != hafs_span:
        out += read_diff(m, F, "hafs", ref, stop, marks=False, cnt=cnt, call="read hafs")
    prep = prepare_diff(m, F, rawi, ref, stop, cnt=cnt)
    out += prep
    out += choices_call_diff(m, F, rawi, ref, stop, prep, cnt=cnt)
    sl = F.prepare(rawi, ref, stop).slots
    out += farsh_texts_diff(m, F, rawi, [s for s in sl if F.farsh_texts(rawi, s) or m.farsh_texts(rawi, s)], cnt=cnt)
    out += stop_word_diff(m, F, rawi, ref, stop, cnt=cnt, given=True)
    out += stop_word_diff(m, F, rawi, ref, stop, cnt=cnt, given=False)
    return out


def _hafs_page_spans(suras: list[int]) -> dict:
    return {p: (ref, stop) for p, ref, stop in MP._page_refs("hafs", suras)}


PAGE_CHUNKS = ((1, 150), (151, 300), (301, 450), (451, 604))   # (a rāwī's pages in four jobs: the pool's balance)


def _jobs(ruwat: list[str], kinds, suras: list[int], per_key: int) -> list[tuple]:
    out = []
    for k in kinds:
        for r in ruwat:
            if k == "page":
                out += [(r, k, suras, per_key, c) for c in PAGE_CHUNKS]
            elif k == "sura":
                out += [(r, k, [s for s in suras if s % 2 == j], per_key, None) for j in (0, 1)]
            elif k == "farsh":   # (a rāwī's farsh āyāt in four jobs)
                out += [(r, k, [s for s in suras if s % 4 == j], per_key, None) for j in range(4)]
            else:
                out.append((r, k, suras, per_key, None))
    return [j for j in out if j[2]]


def _job(args) -> tuple:
    rawi, kind, suras, per_key, pages = args
    from mushaf_data.api import Mushaf as Old
    from mushaf_model.api import Mushaf as New
    m, F = Old(), New()
    cnt, bad = Counter(), []
    if kind == "page":
        hp = _hafs_page_spans(suras)
        for p, ref, stop in MP._page_refs(rawi, suras):
            if pages and not pages[0] <= p <= pages[1]:
                continue
            bad += [(f"page {p}", ref, stop, None, d) for d in span_calls(m, F, rawi, ref, stop, cnt, hp.get(p))]
    elif kind == "sura":
        for s in suras:
            bad += [(f"sura {s}", str(s), None, None, d) for d in span_calls(m, F, rawi, str(s), None, cnt)]
    elif kind == "resolve":
        for ref, ch in MP._resolve_samples(m, rawi, suras, per_key):
            d1 = read_diff(m, F, rawi, ref, None, ch, marks=True, cnt=cnt)
            d0 = read_diff(m, F, rawi, ref, None, None, marks=True, cnt=Counter())
            texts = {**_text_reasons(d0), **{k: v for k, v in _text_reasons(d1).items() if v}}
            bad += [("resolve", ref, None, ch, d) for d in d1]
            bad += [("resolve", ref, None, ch, d) for d in prepare_diff(m, F, rawi, ref, None, ch, cnt=cnt)]
            bad += [("resolve", ref, None, ch, d) for d in switches_diff(m, F, rawi, ref, ch, texts, cnt=cnt)]
    elif kind == "farsh":
        for ref, ch in farsh_samples(rawi, suras):
            cnt["farsh choices"] += 1
            bad += [("farsh", ref, None, ch, d) for d in read_diff(m, F, rawi, ref, None, ch, marks=True, cnt=cnt)]
            bad += [("farsh", ref, None, ch, d) for d in prepare_diff(m, F, rawi, ref, None, ch, cnt=cnt)]
    return rawi, kind, cnt, bad


def farsh_samples(rawi: str, suras: list[int]) -> list[tuple[str, dict]]:
    """(āyah, choice) for the farsh kind: per āyah of `suras` with a farsh word the rāwī reads from data/farsh_text, each
    other text of each `farsh:` key there, and each non-default value of each multi-valued key with a site on such a
    word (Choices.sites), alone."""
    from mushaf_model.choices import of
    from mushaf_model.sources import words
    keep, seen, out = set(suras), set(), []
    for x in words():
        a, b, _ = x.split(":")
        if int(a) not in keep or (a, b) in seen:
            continue
        seen.add((a, b))
        ref = f"{a}:{b}"
        C = of(rawi, ref)
        fw = {i for i, s in enumerate(C.span.all) if C.span.sub.get(s, ("", ""))[1] == "farsh_text"}
        if not fw:
            continue
        ch = C.choices()
        for k, vs in ch.items():
            if k.startswith("farsh:"):
                out += [(ref, {k: v}) for v in list(vs)[1:]]
        for k in dict.fromkeys(st.answer.key for st in C.sites if st.i in fw):
            if k in ch and len(ch[k]) > 1:
                out += [(ref, {k: v}) for v in list(ch[k])[1:]]
    return out


def places_diff() -> list[tuple]:
    from mushaf_data.api import Mushaf as Old
    from mushaf_model.api import Mushaf as New
    a, b = Old().places, New().places
    return [] if a == b else [(None, "places", "entries", len(a), len(b))]


def run(ruwat: list[str], suras: list[int], kinds=KINDS, jobs=None, show: int = 30, per_key: int = 3,
        out=sys.stdout) -> int:
    t0 = time.time()
    res: dict = defaultdict(dict)
    todo = _jobs(ruwat, kinds, suras, per_key)
    if jobs == 1:
        results = map(_job, todo)
    else:
        ex = ProcessPoolExecutor(jobs)
        results = ex.map(_job, todo)
    for rawi, kind, cnt, bad in results:
        c0, b0 = res[rawi].setdefault(kind, (Counter(), []))
        c0.update(cnt)
        b0 += bad
    pl = places_diff()

    def p(*a):
        print(*a, file=out)
    p("The facade (mushaf_model.api.Mushaf) against the old engine (mushaf_data.api.Mushaf), call by call: "
      f"kinds {', '.join(kinds)}; sūrahs {_ranges(suras)}; ruwāt {len(ruwat)}")
    tot = {k: Counter() for k in kinds}
    named, per, calls, nbad = Counter(), defaultdict(Counter), Counter(), 0
    unnamed_kinds = Counter()
    for rawi in ruwat:
        line, b = [], []
        for k in kinds:
            cnt, xs = res[rawi][k]
            tot[k].update(cnt)
            line.append(f"{k} {cnt['read spans']}")
            for x in xs:
                d = x[4]
                calls[d[1]] += 1
                if d[0]:
                    named[d[0]] += 1
                    per[d[0]][rawi] += 1
                else:
                    b.append(x)
                    unnamed_kinds[(d[1], d[2])] += 1
        nbad += len(b)
        p(f"  {rawi:18} {', '.join(line)}; {sum(per[w][rawi] for w in per)} under a reason; {len(b)} differ")
        for x in b[:show]:
            p(f"      DIFFER {str(x)[:600]}")
    nbad += len(pl)
    for x in pl:
        p(f"  DIFFER {x}")
    p(f"  places: {'equal' if not pl else 'differ'}")
    for k, c in tot.items():
        p(f"  total {k:8}: " + ", ".join(f"{n} {v}" for n, v in sorted(c.items()) if not n.startswith("hide:")))
    hides = Counter()
    for c in tot.values():
        hides.update({n: v for n, v in c.items() if n.startswith("hide:")})
    p("  hidden by the facade (mushaf_model.api.HIDE: out of choices() and prepare; «as R»: the old engine lacks the "
      "key and choice_reason names R): "
      + (", ".join(f"{n} {v}" for n, v in sorted(hides.items())) or "none"))
    p("  differences by call (named or not): " + ", ".join(f"{k} {v}" for k, v in calls.most_common()))
    p(f"  under a reason ({sum(named.values())}):")
    for why, n in named.most_common():
        p(f"    {n:7}  {why}: {MP.record_reason_text(why)[:160]}")
        p("             " + ", ".join(f"{r} {per[why][r]}" for r in ruwat if per[why][r]))
    if unnamed_kinds:
        p("  differ by (call, kind): " + ", ".join(f"{k} {n}" for k, n in unnamed_kinds.most_common()))
    p(f"  {nbad} differ ({time.time() - t0:.0f} s)")
    return nbad


def _ranges(xs: list[int]) -> str:
    out, i = [], 0
    while i < len(xs):
        j = i
        while j + 1 < len(xs) and xs[j + 1] == xs[j] + 1:
            j += 1
        out.append(str(xs[i]) if i == j else f"{xs[i]}-{xs[j]}")
        i = j + 1
    return ",".join(out)


def main(argv=None) -> int:
    from mushaf_model.sources import RUWAT
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--surah", default="1-114")
    ap.add_argument("--quick", action="store_true", help="sūrahs 1-2 and 18")
    ap.add_argument("--rawi", default=",".join(RUWAT))
    ap.add_argument("--kind", default=",".join(KINDS))
    ap.add_argument("--jobs", type=int, default=None)
    ap.add_argument("--per-key", type=int, default=3, help="āyāt per key in the resolve kind")
    ap.add_argument("--show", type=int, default=30)
    a = ap.parse_args(argv)
    suras = MP._range("1-2,18") if a.quick else MP._range(a.surah)
    kinds = tuple(k for k in a.kind.split(",") if k)
    bad = [k for k in kinds if k not in KINDS]
    if bad:
        ap.error(f"unknown kind {bad}; one of {KINDS}")
    return 1 if run(a.rawi.split(","), suras, kinds, a.jobs, a.show, a.per_key) else 0


if __name__ == "__main__":
    sys.exit(main())
