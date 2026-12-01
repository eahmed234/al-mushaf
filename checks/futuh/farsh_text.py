"""The written farsh text (pipeline.farsh_text) against al-Futūḥ's rows: an independent check for all
twenty, and the only one for the twelve ruwāt KFGQPC has no text for.

    python3 -m checks.futuh.farsh_text [--surah 1 2 3] [--show N] [--rawi ID]

al-Futūḥ is not by al-Qāḍī, so it can catch what al-Budūr and al-Wāfī / al-Īḍāḥ agreeing can't: an
error in the books themselves, or one the extraction made twice. For each farsh word with written
text and each rāwī, the forms al-Futūḥ prints for him there (every row that names him and quotes the
word) are compared with his written text(s), after folding what mushaf_data.diff explains as uṣūl
(the written text is the farsh only; al-Futūḥ prints it with his uṣūl applied):

  agree         every written text is printed, and nothing else is
  differ        al-Futūḥ prints him at the word, never with his text
  extra         his text is printed, and also a farsh form we don't have (a khulf missed?)
  khulf_unseen  a khulf: one text printed, the other not (al-Futūḥ's boxes aren't exhaustive)
  agree_inferred   no row surely names him, but every row that may name him prints his text
  differ_inferred  no row surely names him, and no row that may name him prints his text
  no_row        no row names him and quotes the word, or the rows that may name him split
  no_text       the writer left his group's text empty

The inferred kinds come from al-Futūḥ's jamʿ labels ("قالون واندرج من اندرج: بالتوسط", "أصحاب التوسط"),
which don't name everyone they cover: the extractor gives each such row who surely reads it
(ruwat_min) and who may (ruwat_max). Every rāwī reads some row of the box, so when all the rows that
may name him print the same farsh form, that is his form even if his row isn't known. Not where a
row whose names the extractor couldn't all read also quotes the word: that row may be his, so the
pair stays no_row. (At 2:184 "قالون واندرج أبو عمر وأبو جعفر" misspells Abū ʿAmr; the extractor used to stop
at the unknown word and call the row Qālūn's alone. It now reads the typo, and a head with a word it can't
read is never "resolved": readers_parse.unparsed.)
"""
from __future__ import annotations

import argparse
import re
from collections import Counter, defaultdict

from mushaf_data.ruwat import RUWAT
from mushaf_data.spine import words

from ..farsh import differs, prep

# KFGQPC publishes these eight; al-Futūḥ is the only independent check for the other twelve
KFGQPC = {"hafs", "shuba", "qalun", "warsh", "bazzi", "qunbul", "duri_abuamr", "susi"}
TWELVE = [r for r in RUWAT if r not in KFGQPC]
KINDS = ("agree", "differ", "extra", "khulf_unseen", "agree_inferred", "differ_inferred", "no_row", "no_text")


def _unread():
    """A test for rows whose label head (before ":") has words ../mushaf's reader lexicon can't read: names the
    extractor dropped. Without ":" the unread words are the description, which is normal."""
    import sys
    from .rows import MUSHAF
    if str(MUSHAF) not in sys.path:
        sys.path.insert(0, str(MUSHAF))
    from futuh.readers import Lexicon, head_of, parse_head
    lex = Lexicon()
    return lambda label: ":" in label and bool(parse_head(lex, head_of(label))["unread"])


def printed(surah: int, filled: tuple[dict, dict] | None = None, rows=None) -> tuple[dict, dict]:
    """Two maps from (slot, rāwī). The first: {(form, last)}, every form al-Futūḥ surely gives him at the word
    (elided rows rebuilt); `last` when it is the row's last quoted word (where the row may stop, so its last
    vowel isn't compared). The second: {row id: {(form, last)}} for the rows that only may name him, left out
    where a row that may hold anyone quotes the word.

    `filled`: (row id → ruwāt surely in it, row id → ruwāt who may be) from checks.futuh.fill; the
    rows' own labels are then not read for who (rows it doesn't cover keep them)."""
    from .rows import load_rows, rebuild

    out = defaultdict(set)
    maybe = defaultdict(lambda: defaultdict(set))
    blind = set()  # words quoted by a row that may hold anyone: resolved to nobody, or with names unread
    unread = _unread()
    if rows is None:
        rows = load_rows(lambda s, a: s == surah)
        rebuild(rows, words())  # a "…" row repeats the row above and changes only what it quotes
    # who each row may name, per box: a "الجميع عدا من سيأتي" row surely holds only the ruwāt no other
    # row of its box may name ("ابن كثير واندرج من اندرج" may hold anyone: 4:77, 6:57, 6:95)
    may_by_row = {r.id: set(r.ruwat or r.ruwat_max or RUWAT) for r in rows}
    box: dict[str, list] = defaultdict(list)
    for r in rows:
        box[r.segment].append(r)
    for r in rows:
        # "الجميع عدا من سيأتي": everyone no other row of the box names (ruwat_max) and no other row
        # may name; otherwise only the ruwāt the label surely names
        # ("الجميع عدا وجهاً لورش": Warsh only may read it, readers_parse.excluded_maybe)
        jamii = r.label.startswith("الجميع") and not r.ruwat
        others = set().union(*(may_by_row[x.id] for x in box[r.segment] if x is not r)) if jamii else set()
        readers = r.ruwat or (sorted(set(r.ruwat_max) - set(r.parse.get("excluded_maybe", [])) - others) if jamii else r.ruwat_min)
        q = [w for w in (r.full or r.quoted) if w.id]
        if filled and r.id in filled[0]:
            for i, w in enumerate(q):
                for t in w.alts or [w.t]:
                    for x in filled[0][r.id]:
                        out[(w.id, x)].add((t, i == len(q) - 1))
                    for x in filled[1].get(r.id, ()):
                        maybe[(w.id, x)][r.id].add((t, i == len(q) - 1))
            continue
        anyone = not (r.ruwat or r.ruwat_min or r.ruwat_max) or unread(r.label) or "unparsed" in r.parse
        for i, w in enumerate(q):
            for t in w.alts or [w.t]:
                for x in readers:
                    out[(w.id, x)].add((t, i == len(q) - 1))
                if anyone:
                    blind.add(w.id)
                elif not r.ruwat:
                    may = ((set(r.parse.get("excluded_maybe", [])) | (set(r.ruwat_max) & others)) if jamii
                           else set(r.ruwat_max) - set(r.ruwat_min)) & set(r.ruwat_max)
                    for x in may:
                        maybe[(w.id, x)][r.id].add((t, i == len(q) - 1))
    return out, {k: v for k, v in maybe.items() if k[0] not in blind}


def same(text: str, form: str, last: bool) -> bool:
    """No farsh difference between the written text and the printed form. KFGQPC's ṣād with a small
    sīn above (وَيَبۡصُۜطُ 2:245) is read with the sīn, as al-Futūḥ writes it (وَيَبۡسُطُ). On a row's last word
    the tāʾ marbūṭah and the hāʾ of a stop on it are one."""
    text, form = (re.sub("\u0635([\u064b-\u0652]*)\u06dc", "\u0633\\1", x) for x in (text, form))
    if last:  # a stop on the tāʾ marbūṭah is on a hāʾ (مَيۡسَرَهۡ)
        text, form = (re.sub("[\u0629\u0647][\u064b-\u065f\u06e1\u08f0-\u08f2]*([\u06d6-\u06dc]*)$", "\u0647\\1", x) for x in (text, form))
    return not differs(prep(text), prep(form), final=not last)


def strict_same(a: str, b: str, last: bool) -> bool:
    """No farsh difference, by mushaf_data.diff without folding a shadda away (`same` excuses any
    shadda as idghām, so تُفۡتَحُ / تُفَتَّحُ would be one). Only a first letter's shadda, the idghām of
    the word before, is set aside. (Moved here from farsh_futuh, unchanged, 2026-12-01.) It still
    folds any vowel next to a hamzah as "hamz" (شَنۡـَٔانُ / شَنَـَٔانُ are one): checks.futuh.footnote_pilot
    adds the vowel-aware key (checks.kfgqpc.key) on top."""
    from mushaf_data.diff import classify
    from mushaf_data.text import drop_shadda_first
    for x, y in ((a, b), (drop_shadda_first(a), drop_shadda_first(b))):
        kinds, residue = classify(prep(x), prep(y))
        if not residue and (last or "final_vowel" not in kinds or {"silah", "idgham"} & kinds):
            return True
    return False


def judge(texts: list[str], forms: set[tuple[str, bool]], maybe: dict | None = None) -> str:
    """`maybe`: {row id: forms} of the rows that may name him, used only when no row surely does."""
    if not texts:
        return "no_text"
    if not forms:
        ok = [any(same(t, f, l) for t in texts for f, l in fs) for fs in (maybe or {}).values()]
        if ok and all(ok):
            return "agree_inferred"
        if ok and not any(ok):
            return "differ_inferred"
        return "no_row"
    seen = [t for t in texts if any(same(t, f, l) for f, l in forms)]
    other = [f for f, l in forms if not any(same(t, f, l) for t in texts)]
    if not seen:
        return "differ"
    if other:
        return "extra"
    return "agree" if len(seen) == len(texts) else "khulf_unseen"


def check(surahs=(1, 2, 3), entries: dict | None = None, filled: dict | None = None, rows: dict | None = None) -> list[dict]:
    """One result per (slot, rāwī) with written text: slot, rawi, kind, texts, forms. `filled`:
    sūrah → (members, maybe) from checks.futuh.fill; `rows`: sūrah → its rebuilt rows."""
    if entries is None:
        from pipeline.farsh_text import entries as load
        entries = load()
    out = []
    for su in surahs:
        e = entries.get(su) or {}
        if not e:
            continue
        pr, mb = printed(su, (filled or {}).get(su), (rows or {}).get(su))
        for slot, ent in e.items():
            for rawi in RUWAT:
                texts = [g["text"] for g in ent["groups"] if rawi in g["readers"] and g.get("text")]
                if not any(rawi in g["readers"] for g in ent["groups"]):
                    continue
                forms = pr.get((slot, rawi), set())
                cand = mb.get((slot, rawi), {})
                shown = forms or {x for fs in cand.values() for x in fs}
                out.append({"slot": slot, "rawi": rawi, "kind": judge(texts, forms, cand), "texts": texts,
                            "forms": sorted(f for f, _ in shown), "hafs": ent["hafs"]})
    return out


def summary(res: list[dict]) -> dict[str, Counter]:
    s = {"all": Counter(), "twelve": Counter()}
    for r in res:
        s["all"][r["kind"]] += 1
        if r["rawi"] in TWELVE:
            s["twelve"][r["kind"]] += 1
    return s


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--surah", type=int, nargs="*", default=[1, 2, 3])
    ap.add_argument("--show", type=int, default=0, help="list N results of each disagreeing kind")
    ap.add_argument("--rawi", default=None)
    a = ap.parse_args()
    res = check(a.surah)
    if a.rawi:
        res = [r for r in res if r["rawi"] == a.rawi]
    s = summary(res)
    words_n = len({r["slot"] for r in res})
    print(f"farsh words with written text: {words_n}, (word, rāwī) pairs: {len(res)}")
    for k in ("all", "twelve"):
        print(f"  {k:7}", "  ".join(f"{x} {s[k][x]}" for x in KINDS))
    for kind in ("differ", "extra", "khulf_unseen", "differ_inferred"):
        rows = [r for r in res if r["kind"] == kind]
        for r in rows[: a.show]:
            print(f"  {kind:12} {r['slot']:9} {r['rawi']:16} {r['hafs']}  written {' / '.join(r['texts'])}"
                  f"  printed {' / '.join(r['forms'])}")


if __name__ == "__main__":
    main()
