"""Parity of the new model's rules with the old engine (docs/usul-model.md §8 step 1, second half): base words
(mushaf_model/base.py), the three families' rules (mushaf_model/rules.py) with each rāwī's values from the old tables
(mushaf_model/adapter.py), and the writer, against the spine and against `Mushaf.read()`.

    python3 tools/model_parity.py                  # all three parts, 114 sūrahs, twenty ruwāt (a few minutes on 10 cores)
    python3 tools/model_parity.py --quick          # sūrahs 1-2 and 18
    python3 tools/model_parity.py --surah 2-5 --rawi warsh,hafs --show 20
    python3 tools/model_parity.py --part hafs      # one part: hafs, default, wujuh

Parts:

  hafs     base words + Ḥafṣ's values + the writer regenerate the spine, read as one passage (a stop at each sūrah's end).
           Every word that does not come back is listed, with the families its rules touched.
  default  each rāwī, default choices, each sūrah read whole: a word is compared when every rule that changed it in the
           old engine is of the three families. It is skipped, by family, when another family changed it (the old
           engine's own `apply` with and without the other families' occurrences differs there), when its text is a farsh
           text, or when its stop form differs (waqf). A word the new rules could not take (a value they do not model) is
           skipped as `unsupported`.
  wujuh    the non-default values of the three families' keys: for each rāwī and each key with more than one value, a
           sample of āyāt holding it (up to --sample per key, in different sūrahs), every combination of the āyah's keys
           of these families, compared the same way; a combination taḥrīr refuses is read with the first allowed values
           of the other keys, or counted as refused.

A comparison is `equal`, `boundary` (the letters agree, a pause sign or overline does not: the old engine's silah_mim
drops the pause sign of its mīm and its ṣilah of the hāʾ is written after the sign; the writer places them at the
word's end) or `differ`. Exit status 1 if anything differs.
"""
from __future__ import annotations

import argparse
import itertools
import re
import sys
from collections import Counter, defaultdict
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from mushaf_data.usul import YA_IDAFA  # noqa: E402

# the old engine's categories of the three families (madd_arid and lin_hamz are madd too, drawn by no sign: not ported,
# and never a reason to skip, since they change no text)
FAMILY_CATS = {**{c: "yaa" for c in YA_IDAFA},
               **{c: "silah" for c in ("silah_ha", "silah_ha_mutaharrik", "silah_ha_listed", "silah_mim", "silah_mim_hamza")},
               **{c: "madd" for c in ("munfasil", "muttasil", "badal", "madd_lazim_haraka", "madd_arid", "lin_hamz")}}
BOUNDARY = re.compile("[ۖ-ۛۤ۩]")


def family_of(cat: str) -> str:
    """A label for an old category's family (for the skip counts)."""
    if cat in FAMILY_CATS:
        return FAMILY_CATS[cat]
    for pre, fam in (("imala", "imala"), ("naql", "naql"), ("idgham", "idgham"), ("hamzatayn", "hamzatayn"),
                     ("hamz_", "hamz"), ("ibdal", "ibdal_sakin"), ("sakt", "sakt"), ("ha_jam", "ha_mim_jam"),
                     ("mim_jam", "ha_mim_jam"), ("iltiqa", "iltiqa_sakinayn"), ("ya_zaida", "ya_zaida"),
                     ("hadhf", "hamz"), ("tarqiq", "ra_lam"), ("taghliz", "ra_lam")):
        if cat.startswith(pre):
            return fam
    return cat


# --- one reading ----------------------------------------------------------------------------------------------------

# the rules whose sites are compared with the old engine's occurrences (badal is never drawn, so its text cannot
# show a missed site; muttaṣil and munfaṣil are drawn, and their sites are compared as well)
SITE_RULES = {"badal": "badal", "muttasil": "muttasil", "munfasil": "munfasil"}


def compare(m, rawi: str, ref: str, choice: dict | None = None, tamper=None, sites: list | None = None):
    """The old engine's reading of `ref` and the new pipeline's, word by word: a list of (slot, status, detail, old text,
    new text) where status is equal / boundary / differ / skip:<family>. `tamper(params) -> params` replaces the
    adapter (the tests' broken parameters). `sites`, a list, receives (slot, rule, "old only" | "new only") for each
    compared word where a rule of SITE_RULES has a site in one engine and not the other."""
    from mushaf_data.spine import words as spine
    from mushaf_data.usul import apply
    from mushaf_model.adapter import Params
    from mushaf_model.base import base, make
    from mushaf_model.decode import decode
    from mushaf_model.rules import Passage, run
    from mushaf_model.write import write

    choice = dict(choice or {})
    old = m.read(rawi, ref, choice)
    sl, ws, st, sub, _, occs, avail = m.prepare(rawi, ref, choice=choice)
    ch = m._resolve(rawi, choice, occs, avail)
    live = m._live(occs, ch)
    full = apply(ws, live, ch)
    fam = apply(ws, [o for o in live if o.cat in FAMILY_CATS], ch)
    by_word = defaultdict(list)
    for o in live:
        by_word[o.word].append(o.cat)
    # the passage: the words as the old engine reads them, and after a stop the next spine word (its first segment is
    # what the muṣḥaf's waṣl writing reads)
    slots = [s for s, _ in ws]
    order = list(spine())
    stops = set()
    if st:
        stops.add(slots.index(st))
        k = order.index(st.rstrip("abcdefgh")) if st.rstrip("abcdefgh") in spine() else None
        if k is not None and k + 1 < len(order):
            slots.append(order[k + 1])
    pw = []
    for s in slots:
        if s in sub and sub[s][0]:
            try:
                pw.append(make(s, sub[s][0]))
            except Exception:  # noqa: BLE001  (a farsh text a base word cannot take: its edges only)
                pw.append(decode(sub[s][0]))
        else:
            pw.append(base(s) if s in spine() else decode(dict(ws).get(s, "")))
    passage = Passage(pw, stops)
    params = Params(m, rawi, slots, live, ch, choice)
    hits = run(passage, tamper(params) if tamper else params)
    errs = {slots[h.word]: f"{h.key}={h.value}" for h in hits if h.error}
    at = {x: i for i, x in enumerate(slots)}
    # (a munfaṣil on a ṣilah letter or a yāʾ al-iḍāfah the earlier stratum left is where the old engine read another
    # rule's choice instead of having an occurrence: not compared)
    new_sites = {(h.word, h.rule) for h in hits
                 if not (h.rule == "munfasil" and h.seg < len(pw[h.word]) and pw[h.word][h.seg].tags & {"silah", "ya_idafa"})}
    cross = {h.word for h in hits if h.rule == "munfasil" and h.seg < len(pw[h.word])
             and pw[h.word][h.seg].tags & {"silah", "ya_idafa"}}
    out = []
    for w in old:
        s = w.slot
        if w.source != "hafs" or w.text is None:
            out.append((s, "skip:farsh", None, w.text, None))
            continue
        if w.text != full[s]:
            out.append((s, "skip:waqf" if s == st else "skip:farsh_feature", None, w.text, None))
            continue
        if full[s] != fam[s]:
            i = at[s]
            near = [c for c in by_word.get(s, []) if c not in FAMILY_CATS] or \
                [c for x in slots[max(0, i - 1): i + 2] for c in by_word.get(x, []) if c not in FAMILY_CATS] or ["?"]
            out.append((s, "skip:" + family_of(near[0]), near, w.text, None))
            continue
        if s in errs:
            out.append((s, "skip:unsupported", errs[s], w.text, None))
            continue
        new = write(pw[at[s]])
        if new == w.text:
            st_ = "equal"
        elif BOUNDARY.sub("", new) == BOUNDARY.sub("", w.text):
            st_ = "boundary"
        else:
            st_ = "differ"
        out.append((s, st_, by_word.get(s, []), w.text, new))
        if sites is not None:
            for rule, cat in SITE_RULES.items():
                a = cat in by_word.get(s, [])
                if rule == "munfasil" and at[s] in cross:
                    continue
                b = (at[s], rule) in new_sites
                if a != b:
                    sites.append((s, rule, "old only" if a else "new only"))
    return out


# --- the parts ------------------------------------------------------------------------------------------------------

def part_hafs(suras: list[int], tamper=None) -> dict:
    """Base words + Ḥafṣ's values → the spine, one passage over the chosen sūrahs (a stop after each sūrah). `tamper`
    as in `compare`."""
    from mushaf_data.api import Mushaf
    from mushaf_data.spine import words
    from mushaf_model.adapter import Params
    from mushaf_model.base import base
    from mushaf_model.rules import FAMILY, Passage, run
    from mushaf_model.write import write
    W = words()
    keep = set(suras)
    slots = [s for s in W if int(s.split(":")[0]) in keep]
    ws = [base(s) for s in slots]
    stops = {i for i in range(len(slots)) if i + 1 == len(slots) or slots[i].split(":")[0] != slots[i + 1].split(":")[0]}
    # the word after the last sūrah, as context (the spine is written joined)
    order = list(W)
    k = order.index(slots[-1])
    ctx = [base(order[k + 1])] if k + 1 < len(order) else []
    p = Params(Mushaf(), "hafs", slots + order[k + 1:k + 2])
    hits = run(Passage(ws + ctx, stops), tamper(p) if tamper else p)
    fams = defaultdict(set)
    for h in hits:
        if h.touched or h.error:
            fams[h.word].add(FAMILY[h.rule])
    bad = [(s, W[s], write(w), sorted(fams.get(i, ()))) for i, (s, w) in enumerate(zip(slots, ws)) if write(w) != W[s]]
    errs = [h for h in hits if h.error]
    return {"words": len(slots), "bad": bad, "errors": errs, "sites": Counter(h.rule for h in hits),
            "touched": Counter(h.rule for h in hits if h.touched)}


def _rawi_default(args) -> tuple[str, dict]:
    rawi, suras, show = args
    from mushaf_data.api import Mushaf
    m = Mushaf()
    cnt, ex, keys = Counter(), defaultdict(list), defaultdict(set)
    sites: list = []
    for s in suras:
        for slot, status, detail, old, new in compare(m, rawi, str(s), sites=sites):
            cnt[status] += 1
            if status in ("differ", "boundary") or (status == "skip:unsupported"):
                ex[status].append((slot, old, new, detail))
        # the keys of these families with more than one value, and where (for the wujūh part)
        _, _, _, _, _, occs, avail = m.prepare(rawi, str(s))
        for o in occs:
            k = o.key or o.cat
            if o.cat in FAMILY_CATS and k in avail and len(avail[k]) > 1:
                keys[k].add(o.word)
    return rawi, {"count": cnt, "ex": dict(ex), "keys": {k: sorted(v) for k, v in keys.items()}, "sites": sites}


def _ayah(slot: str) -> str:
    s, a = slot.split(":")[:2]
    return f"{s}:{a}"


def _rawi_wujuh(args) -> tuple[str, dict]:
    """The non-default values: every combination of the sampled āyah's keys of these families."""
    rawi, keys, sample = args
    from mushaf_data.api import Mushaf
    m = Mushaf()
    cnt, ex, hit, refused = Counter(), defaultdict(list), defaultdict(set), Counter()
    done = set()
    for key, slots in sorted(keys.items()):
        by_sura = {}
        for s in slots:
            by_sura.setdefault(s.split(":")[0], s)
        for s in list(by_sura.values())[:sample]:
            ref = _ayah(s)
            if ref in done:
                continue
            done.add(ref)
            ch = m.choices(rawi, ref)
            fam = [k for k in ch if (k.split("@")[0] in FAMILY_CATS) and len(ch[k]) > 1]
            other = [k for k in ch if k not in fam and not k.startswith("farsh:") and k != "waqf" and len(ch[k]) > 1]
            for combo in itertools.product(*[list(ch[k]) for k in fam]):
                c = dict(zip(fam, combo))
                res = None
                for oc in itertools.islice(itertools.product(*[list(ch[k]) for k in other]), 64):
                    try:
                        res = compare(m, rawi, ref, {**c, **dict(zip(other, oc))})
                        break
                    except ValueError as e:
                        if "taḥrīr" not in str(e):
                            raise
                if res is None:
                    refused[str(c)] += 1
                    continue
                for k, v in c.items():
                    hit[k].add(v)
                for slot, status, detail, old, new in res:
                    cnt[status] += 1
                    if status in ("differ", "boundary", "skip:unsupported"):
                        ex[status].append((slot, old, new, (detail, c)))
    return rawi, {"count": cnt, "ex": dict(ex), "hit": {k: sorted(v) for k, v in hit.items()},
                  "want": {k: None for k in keys}, "refused": dict(refused)}


def _range(s: str) -> list[int]:
    out = []
    for part in s.split(","):
        a, _, b = part.partition("-")
        out += range(int(a), int(b or a) + 1)
    return out


def _table(results: dict, title: str) -> int:
    print(f"\n{title}")
    skips = sorted({k for r in results.values() for k in r["count"] if k.startswith("skip:")})
    print(f"{'rāwī':18} {'compared':>9} {'equal':>8} {'boundary':>9} {'differ':>7} {'skipped':>8}  by family")
    tot = Counter()
    for rawi, r in results.items():
        c = r["count"]
        comp = c["equal"] + c["boundary"] + c["differ"]
        sk = sum(c[k] for k in skips)
        tot.update(c)
        detail = ", ".join(f"{k[5:]} {c[k]}" for k in skips if c[k])
        print(f"{rawi:18} {comp:9} {c['equal']:8} {c['boundary']:9} {c['differ']:7} {sk:8}  {detail}")
    comp = tot["equal"] + tot["boundary"] + tot["differ"]
    print(f"{'total':18} {comp:9} {tot['equal']:8} {tot['boundary']:9} {tot['differ']:7} {sum(tot[k] for k in skips):8}  "
          + ", ".join(f"{k[5:]} {tot[k]}" for k in skips if tot[k]))
    return tot["differ"]


def main(argv=None) -> int:
    from mushaf_data.ruwat import RUWAT
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--surah", default="1-114")
    ap.add_argument("--quick", action="store_true", help="sūrahs 1-2 and 18")
    ap.add_argument("--rawi", default=",".join(RUWAT))
    ap.add_argument("--part", default="hafs,default,wujuh")
    ap.add_argument("--sample", type=int, default=6, help="āyāt per key in the wujūh part (in different sūrahs)")
    ap.add_argument("--jobs", type=int, default=None)
    ap.add_argument("--show", type=int, default=30, help="list up to this many differences and boundary cases per rāwī")
    a = ap.parse_args(argv)
    suras = _range("1-2,18") if a.quick else _range(a.surah)
    ruwat = a.rawi.split(",")
    parts = a.part.split(",")
    bad = 0
    if "hafs" in parts:
        r = part_hafs(suras)
        print(f"Ḥafṣ: base words + his values + the writer → the spine: {r['words'] - len(r['bad'])} of {r['words']} words "
              f"equal, {len(r['bad'])} not; sites {dict(r['sites'])}; values not modelled {len(r['errors'])}")
        for s, sp, new, fams in r["bad"]:
            print(f"  NOT {s} spine {sp} new {new}  families {fams}")
        for h in r["errors"][:a.show]:
            print(f"  UNSUPPORTED {h}")
        bad += len(r["bad"])
    keys = {}
    with ProcessPoolExecutor(a.jobs) as ex:
        if "default" in parts or "wujuh" in parts:
            res = dict(ex.map(_rawi_default, [(x, suras, a.show) for x in ruwat]))
            keys = {x: r["keys"] for x, r in res.items()}
            if "default" in parts:
                bad += _table(res, "Default choices, sūrahs " + (a.surah if not a.quick else "1-2,18") + " (each read whole):")
                for rawi, r in res.items():
                    for st in ("differ", "boundary", "skip:unsupported"):
                        for slot, old, new, d in r["ex"].get(st, [])[:a.show]:
                            print(f"  {st.upper()} {rawi} {slot} old {old} new {new}  {d}")
                print("\nSites (badal, muttasil, munfasil) where one engine has the rule on a compared word and the other "
                      "does not (not counted as differences: badal is never drawn; the others' text is compared above):")
                for rawi, r in res.items():
                    c = Counter((x[1], x[2]) for x in r["sites"])
                    print(f"  {rawi:18} {dict(c) or 0}  " + " ".join(x[0] for x in r["sites"][:a.show]))
        if "wujuh" in parts:
            res = dict(ex.map(_rawi_wujuh, [(x, keys.get(x, {}), a.sample) for x in ruwat]))
            bad += _table(res, "Non-default wujūh of these families (every combination of the sampled āyah's keys):")
            print("\nValues reached per key (the non-default ones are the point):")
            for rawi, r in res.items():
                if r["hit"]:
                    print(f"  {rawi:18} " + "; ".join(f"{k} {'/'.join(v)}" for k, v in sorted(r["hit"].items())))
                if r["refused"]:
                    print(f"  {rawi:18} refused by taḥrīr whatever the other keys: {r['refused']}")
            for rawi, r in res.items():
                for st in ("differ", "boundary", "skip:unsupported"):
                    for slot, old, new, d in r["ex"].get(st, [])[:a.show]:
                        print(f"  {st.upper()} {rawi} {slot} old {old} new {new}  {d}")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
