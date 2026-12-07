"""The pilot of 2026-12-01 (STATUS, Decisions): al-Futūḥ's footnotes against the books' farsh, per
(place, rāwī), with no rows filled and no engine.

    python3 -m checks.futuh.footnote_pilot --surah 1 2 3 4 5 6 [--out build/footnote_pilot_1-6.md]

Footnote side: checks.futuh.footnotes only, as it parses them: the "(W) قرأها X …، والباقون …" items
and the row labels that state a reading ("بقراءة (W)"). The rows are used there only to find the head
word's place in its piece; nobody is filled (checks.futuh.fill and farsh_futuh are not used). A rāwī
in "والباقون", or left out where only the readers who differ are named (the muṣḥaf's word, `implied`),
is stated by the footnote. A rāwī the footnote leaves `maybe` (صحاب / صحبة: the Durrah three) is
reported as `maybe`, never as agreement.

Book side: data/farsh_text (each rāwī's farsh text at the place, from al-Wāfī / al-Īḍāḥ, what the
engine reads); for a pair that differs, the pages it cites, and whether al-Budūr's table
(data/farsh) puts him with the footnote's group or apart from it.

Comparison (`same`): the vowel-aware key of checks.kfgqpc (letters, shaddas, ḥarakāt; madd, imālah
and tas-hīl marks set aside), else checks.futuh.farsh_text.strict_same (uṣūl folded, a shadda kept),
except that strict_same's folding of a vowel next to a hamzah is not taken where the letters and
shaddas are the same: شَنۡـَٔانُ and شَنَـَٔانُ differ.

A footnote group states a word when it prints one in brackets (or is `implied`: the muṣḥaf's word);
a group that only describes ("بضم الراء") is given the text most of its members have in the books
(`agree_inferred` for them), and a member whose text is another is `differ`; so is a group whose
inferred text is another group's (the footnote separates readers the books join). A group that
names readers only for an uṣūl remark ("وورش في ثلاثة البدل", "بالتسهيل") is not a farsh statement:
its readers are taken with "والباقون" (or the implied group) when there is one.

Per (place, rāwī), over every footnote item and label at the place:
  agree            the footnote's word(s) and the books' text(s) are the same
  agree_inferred   the footnote describes, the books' text is that of most of the group
  aspect           the group's bracket isn't his text, but neither is any other group's: the bracket
                   differs on a point the footnote doesn't speak to (يحسب's sīn under a ياء / تاء item)
  partial          a khulf on one side only (one text shared)
  differ           the books give him another group's text (or, for a single row, the muṣḥaf's word)
  text_same        as differ, but one book's options (data/farsh_books) do put him apart: the text can't
                   show the difference or was written wrong (since 2026-12-01 ishmām and ikhtilās are features
                   of the text: farsh_features, and set a group apart)
  maybe            the footnote leaves him maybe (صحاب / صحبة)
  unstated         the footnote names him only for uṣūl and has no "والباقون" to put him in
"""
from __future__ import annotations

import argparse
import re
from collections import Counter, defaultdict
from pathlib import Path

from mushaf_data import yamlio
from mushaf_data.farsh_features import group_key
from mushaf_data.paths import DATA
from mushaf_data.ruwat import RUWAT
from mushaf_data.spine import words

from ..kfgqpc import key
from .farsh_text import strict_same
from .footnotes import anchor as fn_anchor, entries as fn_entries

ROOT = Path(__file__).resolve().parents[2]
KINDS = ("agree", "agree_inferred", "aspect", "partial", "differ", "text_same", "maybe", "unstated")
# a group that names readers for an uṣūl matter, not the word's farsh
USUL = re.compile(r"البدل|بدل|تسهيل|بالتسهيل|أمال|إمالة|امالة|تقليل|بالصلة|صلة|المد|بالمد|إشباع|اشباع|توسط|التوسط|"
                  r"بالقصر|سكت|بالسكت|ترقيق|تغليظ|الوقف|وقفا|وقفاً|بالإدغام|إدغام|ادغام|إظهار|اظهار")
# … unless it also describes the word ("بالجمع مع ثلاثة البدل فيها لورش" is farsh)
FARSH = re.compile(r"فتح|ضم|كسر|إسكان|اسكان|سكون|تسكين|حذف|إثبات|اثبات|الجمع|الإفراد|الافراد|بالياء|بالتاء|بالنون|"
                   r"تشديد|تخفيف|نقل|زيادة|بألف|بالألف|بغير|همز|إبدال|ابدال|بدون|مكان")


# --- comparing two written forms --------------------------------------------------------------

SILAH = str.maketrans("", "", "\u06e5\u06e6")


def _core(w: str) -> tuple:
    k = key(w)
    return (k[0].translate(SILAH), k[2], k[5])  # letters (ṣilah's small wāw / yāʾ aside), shaddas, ḥarakāt


def _bare_end(w: str) -> tuple[str, bool]:
    """(the word without its last letter's ḥarakah, whether it had one). A bracket in a footnote is
    sometimes printed (or extracted) without its last vowel (تُرجَع, يُوصِ)."""
    w = re.sub("[\u06d6-\u06dc ]+$", "", w)
    m = re.search("([\u064b-\u0650\u08f0-\u08f2\u0656\u0657\u065e]+)([\u0651\u0652\u06e1\u06e2\u06ed]*)$", w)
    return (w[:m.start()] + m.group(2), True) if m else (w, False)


def _feature(w: str) -> tuple[str, str]:
    """(the word, its farsh feature tag): a book text with a feature is keyed `text +name@letter`
    (farsh_features.group_key), so Khalaf's ٱلصِّرَٰطَ with ishmām is not the plain ٱلصِّرَٰطَ."""
    t, _, f = w.partition(" +")
    return t, f


def same(a: str, b: str, printed: bool = False) -> bool:
    """One farsh reading (see the module's doc). `printed`: a row's word, printed with the readers'
    uṣūl (naql, ibdāl, ṣilah): what strict_same folds is folded, except a vowel against a sukūn or
    another vowel on the same letters. A footnote's bracket and the books' text are both the farsh
    alone, so between them only madd, imālah and tas-hīl marks and the ṣilah are set aside, and a
    last letter with no ḥarakah on one side (a pausal or clipped print) is not a difference. A farsh
    feature (ishmām, ikhtilās) is part of the reading: texts that differ by one differ."""
    (a, fa), (b, fb) = _feature(a.strip()), _feature(b.strip())
    if fa != fb:
        return False
    if printed:  # a row prints the ṣilah of a mīm al-jamʿ or a hāʾ (ءَاتَيۡتُكُمُۥ): uṣūl
        a, b = (re.sub("[\u064f\u0650]?[\u06e5\u06e6]$", "", x) for x in (a, b))
    ca, cb = _core(a), _core(b)
    if ca == cb:
        return True
    (a2, va), (b2, vb) = _bare_end(a), _bare_end(b)
    if va != vb and _core(a2) == _core(b2):
        return True
    if not printed or not strict_same(a, b, False):
        return False
    return not (ca[0] == cb[0] and ca[1] == cb[1])


def _classes(texts: list[str]) -> list[str]:
    """One representative per reading."""
    out: list[str] = []
    for t in texts:
        if not any(same(t, o) for o in out):
            out.append(t)
    return out


# --- the books ---------------------------------------------------------------------------------

def book_texts(surahs) -> dict[str, dict]:
    """slot → {hafs, texts: {rāwī: [text]}, cites: {rāwī: [book page]}} from data/farsh_text."""
    out = {}
    for su in surahs:
        f = DATA / "farsh_text" / f"{su:03d}.yaml"
        if not f.exists():
            continue
        for slot, e in (yamlio.safe_load(f.read_text(encoding="utf-8")) or {}).items():
            texts, cites = defaultdict(list), defaultdict(list)
            for g in e["groups"]:
                for r in g["readers"]:
                    if g.get("text"):
                        texts[r].append(group_key(g))
                    for ref in g.get("from") or []:
                        m = re.match(r"\S+ (\w+ \d+)", ref)
                        if m and m.group(1) not in cites[r]:
                            cites[r].append(m.group(1))
            out[slot] = {"hafs": e["hafs"], "texts": dict(texts), "cites": dict(cites)}
    return out


def budur(surahs) -> dict[str, list[dict]]:
    """slot → al-Budūr's options (data/farsh): [{readers, cite}] (aspects kept apart)."""
    out = defaultdict(list)
    for su in surahs:
        f = DATA / "farsh" / f"{su:03d}.yaml"
        if not f.exists():
            continue
        for e in yamlio.safe_load(f.read_text(encoding="utf-8")) or []:
            for s in e["place"]:
                out[s].append({"options": [{"readers": set(o["readers"]), "cite": o.get("cite")} for o in e["options"]],
                               "aspect": e.get("aspect")})
    return out


def other_book_slots(surahs) -> set[str]:
    """Slots data/farsh or data/farsh_books state, with or without text."""
    s = set()
    for d in ("farsh", "farsh_books"):
        for su in surahs:
            f = DATA / d / f"{su:03d}.yaml"
            if f.exists():
                for e in yamlio.safe_load(f.read_text(encoding="utf-8")) or []:
                    s |= set(e["place"])
    return s


# --- the footnotes, per slot --------------------------------------------------------------------

def _ref(cite: str) -> str:
    m = re.match(r"v(\d)-p(\d+)-(fn|r)(\d+)", cite)
    return f"v{m.group(1)} p{int(m.group(2))} {'fn' if m.group(3) == 'fn' else 'row'} {m.group(4)}" if m else cite


def _token_at(toks: list[str], place: list[str], slot: str, hafs: dict) -> str | None:
    """Which of a bracket's words is the one at `slot`: each word is anchored among the item's places
    (checks.futuh.footnotes.anchor: letters, then a letter off); a bracket of as many words as places
    that anchors nowhere goes by position; a single word with a single place is that place's."""
    pairs = [(x, hafs[x]) for x in place if x in hafs]
    found = {}
    for t in toks:
        at = fn_anchor([t], pairs) or fn_anchor([t], pairs, near=True)
        for x in at:
            found.setdefault(x, t)
    if found:
        return found.get(slot)
    if len(toks) == len(place):
        return toks[place.index(slot)]
    if len(toks) == 1 and len(place) == 1:
        return toks[0]
    return None


def _word_at(g: dict, place: list[str], slot: str, hafs: dict) -> str | None:
    """The group's word at one slot of its item, or None (described only, or about another place)."""
    if g.get("printed") is not None:
        forms = g["printed"].get(slot) or []
        return forms[0] if forms else None
    w = g.get("word")
    return _token_at(w.split(), place, slot, hafs) if w else None


def claims(surahs) -> tuple[dict[str, list[dict]], list[dict], list[dict]]:
    """(slot → [claim], problems, skipped). A claim is one footnote item (or row label) at one slot: its groups
    with their word at the slot (None: described only), after the uṣūl remarks are put with the rest."""
    hafs = words()
    out: dict[str, list[dict]] = defaultdict(list)
    problems: list[dict] = []
    skipped: list[dict] = []
    for su in surahs:
        es, ps = fn_entries(su)
        problems += [dict(p, surah=su) for p in ps]
        for e in es:
            gs = [dict(g) for g in e["groups"]]
            # uṣūl remarks: readers named for an uṣūl matter only
            home = next((g for g in gs if g.get("rest")), None) or next((g for g in gs if g.get("implied")), None)
            kept, unstated = [], set()
            for g in gs:
                if e["source"] == "footnote" and not g.get("word") and not g.get("rest") and not g.get("implied") \
                        and g.get("desc") and USUL.search(g["desc"]) and not FARSH.search(g["desc"]) and len(gs) > 1:
                    # a reader another statement names keeps that statement ("المدنيان …، ولورش ترقيق الراء")
                    named = set().union(*(set(h["readers"]) for h in gs if h is not g and h is not home))
                    loose = set(g["readers"]) - named
                    if home is not None:
                        home["readers"] = sorted(set(home["readers"]) | loose)
                        home.setdefault("via_usul", []).extend(sorted(loose))
                    else:
                        unstated |= loose
                    continue
                kept.append(g)
            for slot in e["place"]:
                groups = []
                for g in kept:
                    w = hafs.get(slot) if g.get("implied") else _word_at(g, e["place"], slot, hafs)
                    if w and e["source"] == "footnote" and "hafs" in g["readers"] and not g.get("implied") \
                            and slot in hafs and not same(w, hafs[slot]):
                        # a bracket that isn't Ḥafṣ's word in a group that holds him is another group's
                        # word printed after this one ("والباقون بفتح الراء (وَٱلۡكُفَّارِ)"): read as described
                        problems.append({"fn": e["cite"], "head": e["words"], "surah": su,
                                         "problem": f"bracket not the word of its group (Ḥafṣ in it): {slot}"})
                        w = None
                    groups.append({"readers": set(g["readers"]), "maybe": set(g.get("maybe") or []),
                                   "khulf": set(g.get("khulf") or []), "word": w, "implied": bool(g.get("implied")),
                                   "via_usul": set(g.get("via_usul") or []), "desc": g.get("desc") or "",
                                   "rest": bool(g.get("rest"))})
                if len(groups) == 1 and len(groups[0]["readers"]) == len(RUWAT):
                    # one group of all twenty states no contrast: a "الجميع" statement, or a row "الجميع عدا من
                    # سيأتي" whose readers footnotes.row_entries can't narrow (Eisa's ruling 3 needs the filler)
                    problems.append({"fn": e["cite"], "head": e["words"], "surah": su,
                                     "problem": f"one group of all twenty: {slot}"})
                    continue
                if len(e["place"]) > 1 and e["source"] == "footnote":
                    # an item over a run of words states the farsh of the words where it shows one: its head or
                    # a group's word there differs from the muṣḥaf's or from another group's
                    head = _token_at(e["words"].split(), e["place"], slot, hafs)
                    ws = {g["word"] for g in groups if g["word"] and not g["implied"]}
                    if not ((head and not same(head, hafs[slot])) or any(not same(w, hafs[slot]) for w in ws)
                            or len(_classes(list(ws))) > 1):
                        skipped.append({"slot": slot, "cite": e["cite"], "head": e["words"]})
                        continue
                out[slot].append({"cite": e["cite"], "source": e["source"], "head": e["words"], "groups": groups, "hafs": hafs.get(slot),
                                  "unstated": unstated, "problem": bool(e.get("problems"))})
    return dict(out), problems, skipped


# --- judging -----------------------------------------------------------------------------------

def _majority(texts: list[list[str]], pr: bool) -> str | None:
    cnt: Counter = Counter()
    firsts: list[str] = []
    for ts in texts:
        for t in _classes(ts):
            k = next((n for n, f in enumerate(firsts) if same(f, t, pr)), None)
            if k is None:
                firsts.append(t)
                k = len(firsts) - 1
            cnt[k] += 1
    return firsts[cnt.most_common(1)[0][0]] if cnt else None


def judge_claim(c: dict, texts: dict[str, list[str]]) -> dict[str, tuple[str, list[str], set]]:
    """rāwī → (kind, the footnote's word(s) for him, the readers of the group the books join him to)
    for one claim against the books' texts at the slot.

    Each group stands for a text: its word, or (described) the text most of its members have in the
    books. A footnote's group is one reading on the point it states; its members may differ on another
    point (one bracket is printed for a group whose members differ on, say, the sīn of يحسب). So a rāwī
    differs only when the books give him another group's text; a stated word he doesn't have, while he
    has no other group's text either, is `aspect` (agreeing on the point, the bracket differing elsewhere)."""
    groups = c["groups"]
    pr = c["source"] == "row"
    hafs = c.get("hafs")
    # a described group's text: the one most of its members have among those no stated word is (the
    # footnote says they read otherwise), else the one most of them have
    rep = [g["word"] for g in groups]
    for i, g in enumerate(groups):
        if not g["word"]:
            ts = [texts.get(r) or [] for r in g["readers"] - g["khulf"]]
            stated = [w for w in rep if w]
            rep[i] = (_majority([[t for t in x if not any(same(t, w, pr) for w in stated)] for x in ts], pr)
                      or _majority(ts, pr))
    out = {}
    for r in RUWAT:
        mine = [i for i, g in enumerate(groups) if r in g["readers"]]
        if not mine:
            if any(r in g["maybe"] for g in groups):
                out[r] = ("maybe", [w for g in groups if r in g["maybe"] and (w := g["word"])], set())
            elif r in c["unstated"]:
                out[r] = ("unstated", [], set())
            continue
        bt = _classes(texts.get(r) or [])
        if not bt:
            continue
        kinds, join = [], set()
        for i in mine:
            if rep[i] is None:
                continue
            own = [t for t in bt if same(t, rep[i], pr)]
            others = [j for j, g in enumerate(groups) if j not in mine and rep[j] is not None
                      and any(same(t, rep[j], pr) for t in bt)]
            # two groups with one text: the books join them; the smaller (or the described) one is the
            # one joined to the other
            def weaker(i, j):
                return (not groups[i]["word"], -len(groups[i]["readers"])) > (not groups[j]["word"], -len(groups[j]["readers"]))
            twins = [j for j in others if same(rep[i], rep[j], pr)]
            if own and twins and any(weaker(i, j) for j in twins):
                others = twins
            elif own:
                others = []
            if own and not others:
                kinds.append("agree" if groups[i]["word"] else "agree_inferred")
            elif others:
                kinds.append("differ")
                for j in others:
                    join |= groups[j]["readers"]
            elif len(groups) == 1 and hafs and not same(rep[i], hafs, pr) and any(same(t, hafs, pr) for t in bt):
                kinds.append("differ")  # a variant stated for him, the muṣḥaf's word in the books (a row alone)
            else:
                kinds.append("aspect" if groups[i]["word"] else "agree_inferred")
        if not kinds:
            continue
        # a text of his the footnote gives nobody of his groups (a khulf on the books' side only)
        extra = [t for t in bt if not any(same(t, rep[i], pr) for i in mine if rep[i] is not None)]
        if "differ" in kinds:
            kind = "partial" if any(k.startswith("agree") for k in kinds) else "differ"
        elif extra and len(bt) > 1 and any(k.startswith("agree") for k in kinds):
            kind = "partial"
        elif "aspect" in kinds:
            kind = "aspect"
        elif "agree" in kinds:
            kind = "agree"
        else:
            kind = "agree_inferred"
        out[r] = (kind, [groups[i]["word"] or "(described)" for i in mine], join - {r})
    return out


RANK = {"differ": 0, "partial": 1, "text_same": 2, "aspect": 3, "agree": 4, "agree_inferred": 5, "unstated": 6, "maybe": 7}


def book_options(surahs) -> dict[str, list[list[set]]]:
    """slot → per data/farsh_books entry and book, its options' readers (what the text was written from).
    The books are kept apart: al-Wāfī's and al-Īḍāḥ's options for one reading are two options."""
    out = defaultdict(list)
    for su in surahs:
        f = DATA / "farsh_books" / f"{su:03d}.yaml"
        if f.exists():
            for e in yamlio.safe_load(f.read_text(encoding="utf-8")) or []:
                per = defaultdict(list)
                for o in e["options"]:
                    per[(o.get("cite") or "").split(" ")[0]].append(set(o["readers"]))
                for s in e["place"]:
                    out[s] += list(per.values())
    return out


def options_apart(entries: list[list[set]], r: str, others: set) -> bool:
    """One book's options (data/farsh_books) put the rāwī in no option with most of `others`, where
    that book names both him and most of them."""
    for opts in entries:
        mine = [o for o in opts if r in o]
        present = [x for x in others if any(x in o for o in opts)]
        if mine and len(present) * 2 > len(others) and sum(1 for x in present if any(x in o for o in mine)) * 2 < len(present):
            return True
    return False


def run(surahs, books: dict | None = None) -> dict:
    """The pilot over the sūrahs; `books` (slot → book_texts entry) stands in for data/farsh_text."""
    books = book_texts(surahs) if books is None else books
    bud = budur(surahs)
    bopts = book_options(surahs)
    other = other_book_slots(surahs)
    cl, problems, skipped = claims(surahs)
    hafs = words()
    pairs = []
    for slot in sorted(set(cl) & set(books), key=lambda s: list(map(int, s.split(":")))):
        b = books[slot]
        per: dict[str, list] = defaultdict(list)
        for c in cl[slot]:
            for r, (kind, fw, join) in judge_claim(c, b["texts"]).items():
                # the books' text joins him to another group, their options don't: the text can't show it
                # (ishmām, tas-hīl) or was written wrong; not a disagreement of the books with the footnote
                if kind == "differ" and join and options_apart(bopts.get(slot, []), r, join):
                    theirs = _majority([b["texts"].get(x) or [] for x in join], False)
                    if theirs and any(same(t, theirs) for t in b["texts"].get(r, [])):
                        kind = "text_same"
                per[r].append((kind, fw, c))
        for r, js in per.items():
            kind, fw, c = min(js, key=lambda x: RANK[x[0]])
            pairs.append({"slot": slot, "rawi": r, "kind": kind, "footnote": fw, "books": b["texts"].get(r, []),
                          "ref": _ref(c["cite"]), "source": c["source"], "cites": b["cites"].get(r, []),
                          "budur": budur_side(bud.get(slot, []), r, c), "problem_item": c["problem"],
                          "hafs": b["hafs"]})
    fn_only = sorted(set(cl) - set(books), key=lambda s: list(map(int, s.split(":"))))
    bk_only = sorted(set(books) - set(cl), key=lambda s: list(map(int, s.split(":"))))
    return {"pairs": pairs, "both": sorted(set(cl) & set(books)), "footnote_only": fn_only, "books_only": bk_only,
            "footnote_only_elsewhere": [s for s in fn_only if s in other], "problems": problems,
            "skipped": skipped, "claims": cl, "hafs": {s: hafs.get(s) for s in fn_only + bk_only}}


def budur_side(entries: list[dict], r: str, c: dict) -> str:
    """Whether al-Budūr's table puts the rāwī with the other members of his footnote group: 'with
    footnote', 'apart', or '' (no entry, or not in it)."""
    mates = set()
    for g in c["groups"]:
        if r in g["readers"]:
            mates |= g["readers"] - {r}
    if not mates:
        return ""
    for e in entries:
        mine = [o for o in e["options"] if r in o["readers"]]
        if not mine:
            continue
        cite = mine[0]["cite"] or ""
        together = sum(1 for m in mates if any(m in o["readers"] for o in mine))
        return f"{'with footnote' if together * 2 > len(mates) else 'apart'} ({cite})"
    return ""


# --- report ------------------------------------------------------------------------------------

def report(res: dict, surahs) -> str:
    c = Counter(p["kind"] for p in res["pairs"])
    L = [f"# al-Futūḥ's footnotes against the books' farsh, sūrahs {', '.join(map(str, surahs))}", "",
         "`python3 -m checks.futuh.footnote_pilot`. Footnote side: checks.futuh.footnotes (no rows filled, no engine);",
         "book side: data/farsh_text, with al-Budūr's table (data/farsh) beside each difference. Words are the single",
         "word at issue; refs are al-Futūḥ's volume, PDF page and footnote or row; book refs are pages.", "",
         "| | count |", "|---|---|",
         f"| places both state | {len(res['both'])} |",
         f"| pairs that agree (word stated) | {c['agree']} |",
         f"| pairs that agree (footnote describes; most of its group's text) | {c['agree_inferred']} |",
         f"| pairs that differ | {c['differ']} |",
         f"| pairs where the bracket differs on another point (aspect) | {c['aspect']} |",
         f"| pairs partial (a khulf on one side) | {c['partial']} |",
         f"| pairs the books' text can't separate, their options do (text_same) | {c['text_same']} |",
         f"| pairs maybe (صحاب / صحبة) | {c['maybe']} |",
         f"| pairs named only for uṣūl, no والباقون | {c['unstated']} |",
         f"| places only the footnotes state | {len(res['footnote_only'])} (of them in data/farsh or farsh_books without text: {len(res['footnote_only_elsewhere'])}) |",
         f"| places only the books state | {len(res['books_only'])} |",
         f"| footnote items it could not read (problems) | {len({(p['fn'], p['head']) for p in res['problems']})} items, {len(res['problems'])} problems |",
         f"| (place, item) left out: an item over a run of words that shows no farsh at that word | {len(res['skipped'])} |",
         ""]
    for kind in ("differ", "partial", "text_same", "aspect", "maybe", "unstated"):
        ps = [p for p in res["pairs"] if p["kind"] == kind]
        L += [f"## {kind} ({len(ps)})", "", "| place | rāwī | footnote | books | al-Futūḥ | book pages | al-Budūr | |", "|---|---|---|---|---|---|---|---|"]
        for p in ps:
            L.append(f"| {p['slot']} | {p['rawi']} | {' / '.join(p['footnote'])} | {' / '.join(p['books'])} | {p['ref']} ({p['source']}) "
                     f"| {', '.join(p['cites'])} | {p['budur']} | {'problem item' if p['problem_item'] else ''} |")
        L.append("")
    L += ["## Places only the footnotes state", ""]
    for s in res["footnote_only"]:
        cs = res["claims"][s]
        L.append(f"- {s} {res['hafs'].get(s) or ''}: {', '.join(_ref(c['cite']) for c in cs)}"
                 f"{' (in data/farsh or farsh_books)' if s in res['footnote_only_elsewhere'] else ''}")
    L += ["", "## Places only the books state", ""]
    L.append(", ".join(f"{s} {res['hafs'].get(s) or ''}" for s in res["books_only"]))
    L += ["", "## Footnote items not read", ""]
    for p in res["problems"]:
        L.append(f"- {_ref(p['fn'])} ({p['fn']}) {p['head']}: {p['problem'][:60]}")
    return "\n".join(L) + "\n"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--surah", type=int, nargs="*", default=[1, 2, 3, 4, 5, 6])
    ap.add_argument("--out", default=None)
    a = ap.parse_args()
    res = run(a.surah)
    su = sorted(a.surah)  # a run of sūrahs as its ends (18-114 joined one by one is too long a file name)
    name = f"{su[0]}-{su[-1]}" if len(su) > 2 and su == list(range(su[0], su[-1] + 1)) else "-".join(map(str, a.surah))
    out = Path(a.out) if a.out else ROOT / "build" / f"footnote_pilot_{name}.md"
    out.parent.mkdir(exist_ok=True)
    out.write_text(report(res, a.surah), encoding="utf-8")
    c = Counter(p["kind"] for p in res["pairs"])
    print(f"places both state {len(res['both'])}; pairs: " + ", ".join(f"{k} {c[k]}" for k in KINDS))
    print(f"places only the footnotes state {len(res['footnote_only'])}, only the books {len(res['books_only'])}; "
          f"footnote items not read {len({(p['fn'], p['head']) for p in res['problems']})}")
    print(f"report: {out}")


if __name__ == "__main__":
    main()
