"""al-Futūḥ's farsh as stated in its footnotes ("تفصيل المقطع") and in its row labels, per place.

    python3 -m checks.futuh.footnotes --surah 7 8 9 [--show N] [--problems N]

al-Futūḥ is a jamʿ cheatsheet (STATUS, Decisions: "al-Futūḥ first"): its rows quote each piece as
read, and a footnote under the piece says who reads its farsh how:

    (وَلِبَاسُ) قرأها ابن كثير والبصريان وعاصم وحمزة والعاشر بضم السين، والباقون وهم المدنيان
    وابن عامر والكسائي بفتح السين (وَلِبَاسَ) ش: … د: …

A footnote holds items, each a head word in brackets and statements about it. A statement is a
run of reader names (read with ../mushaf futuh/readers.yaml), a description, and sometimes the
word as they read it in brackets; "والباقون" is everyone the item names nowhere else. The verses
(ش: Shāṭibiyyah, د: Durrah) are cut off: they are the book's text and are not stored, only that
the item cites them.

Items about uṣūl ("أمالها الأصحاب", "بالإبدال للسوسي") have no قرأ / الباقون statement and are left
out. A footnote item or statement this parser can't read ("ووافقه في الكلمة الأولى ابن ذكوان فقط",
a name it doesn't know) is reported, never guessed.

Rows that state farsh ("قالون واندرج من اندرج: بقراءة (وَلِبَاسَ) بفتح السين", "… وقراءة (يَقُولُ)
بحذف الواو") are the second source: the label names the word, the row prints it as its readers
read it.

The head word is anchored to the slots of the rows that refer to the footnote (and the rows of
their pieces), by its letters; a word met twice in the piece gives both places.

صحاب / صحبة (Eisa, 2026-11-29): decided per word from the footnote. The symbols name readers of the
seven only (v1 p42), so where the footnote itself says only صحاب, the Durrah three stay possible
(`maybe`), reported, not guessed.
"""
from __future__ import annotations

import argparse
import json
import re
import sys
import unicodedata
from collections import Counter, defaultdict
from dataclasses import dataclass, field
from functools import lru_cache

from mushaf_data.ruwat import RUWAT
from mushaf_data.text import normalize

from .rows import MUSHAF, VOLUMES, volume_path

ALL = set(RUWAT)


def lexicon():
    if str(MUSHAF) not in sys.path:
        sys.path.insert(0, str(MUSHAF))
    from futuh import readers
    return readers


@lru_cache(maxsize=1)
def _lex():
    return lexicon().Lexicon()


# --- loading ----------------------------------------------------------------------------------

_FN_START = re.compile(r"\((\d+)\)\s*تفا?صيل\s+المقطع")


@lru_cache(maxsize=8)
def footnotes(vol: int) -> dict[str, dict]:
    """id → footnote record of one volume. The extractor emits about a third of the footnotes as
    `text` records after the table instead ("(1) تفاصيل المقطع:" and its continuation, sometimes
    split over several records): those are joined per page and cut at each "(n) تفاصيل المقطع"."""
    out = {}
    pages: dict[int, list[str]] = defaultdict(list)
    for line in volume_path(vol).open():
        if '"type": "footnote"' in line:
            r = json.loads(line)
            out[r["id"]] = r
        elif '"type": "text"' in line and '"after_table"' in line:
            r = json.loads(line)
            pages[int(r["pdf_page"])].append(r["text"])
    for pg, texts in pages.items():
        joined = " ".join(texts)
        starts = list(_FN_START.finditer(joined))
        for k, m in enumerate(starts):
            end = starts[k + 1].start() if k + 1 < len(starts) else len(joined)
            fid = f"v{vol}-p{pg:03d}-fn{m.group(1)}"
            if fid not in out:
                out[fid] = {"type": "footnote", "id": fid, "text": joined[m.start():end].strip(), "from_text": True}
    return out


def vol_of(surah: int) -> list[int]:
    return [v for v, (lo, hi) in VOLUMES.items() if lo <= surah <= hi]


# --- splitting --------------------------------------------------------------------------------

_HEADER = re.compile(r"\(\d+\)\s*تفا?صيل\s+المقطع\s*:?|^\s*\(\d+\)\s*")
_ARABIC_MARKS = re.compile("[ً-ٰٟۖ-ۭ]")
# a bracket group: the head word of an item or a reading's word (Qurʾānic text, with marks)
_PAREN = re.compile(r"\(([^()]{1,80})\)")
_VERSE = re.compile(r"(?:^|\s|[.،])([شد])\s*:")


def _quranic(s: str) -> bool:
    """Bracketed text that is a word of the muṣḥaf (marked) rather than (أل) or a number."""
    return bool(_ARABIC_MARKS.search(s)) and len(s.strip()) > 1


def cut_verses(text: str) -> tuple[str, list[str]]:
    """The text without its verse quotes, and which matns it quotes ("ش", "د"). A verse runs from
    "ش:" / "د:" to the next item head (a bracketed word after a full stop) or the end."""
    out, cites = [], []
    pos = 0
    while True:
        m = _VERSE.search(text, pos)
        if not m:
            out.append(text[pos:])
            break
        out.append(text[pos:m.start(1)].rstrip(" .") + ".")
        cites.append(m.group(1))
        # the verse ends at the next ". (head)" whose head is followed by a statement
        nxt = None
        for p in _PAREN.finditer(text, m.end()):
            before = text[m.end():p.start()].rstrip()
            if _quranic(p.group(1)) and before.endswith(".") and not before.endswith("..."):
                nxt = p.start()
                break
        if nxt is None:
            break
        pos = nxt
    return " ".join(x.strip() for x in out if x.strip()), cites


@dataclass
class Item:
    fn: str                    # footnote id
    head: list[str]            # the head word(s), as printed
    body: str                  # the statements, verses cut
    verses: list[str]          # "ش", "د"
    statements: list[dict] = field(default_factory=list)
    problems: list[str] = field(default_factory=list)
    recurs: bool = False       # "في القرآن كله", "حيث وقع": the statement holds wherever the word occurs
    brackets: list = field(default_factory=list)  # the head's bracketed words, one list per bracket


_RECURS = re.compile(r"في (?:القرآن|القران) كله|في كل القرآن|حيث (?:وقع|ورد|جاء|أتى|اتى)|كيف (?:وقع|جاء|أتى)|في جميع القرآن")


def items(fn: dict) -> list[Item]:
    """A footnote's items: (head) statements … . Merged footnotes ("(2)تفاصيل المقطع:") are split.
    A head may list several words: "(يَفۡعَلُواْ)، (يُكۡفَرُوهُ) قرأها صحاب بالياء فيهما"."""
    text = fn["text"]
    parts = [p for p in _HEADER.split(text) if p.strip()]
    out = []
    for part in parts:
        body, verses = cut_verses(part)
        parens = [p for p in _PAREN.finditer(body) if _quranic(p.group(1))]
        heads = []  # (brackets, start of the item's text)
        k = 0
        while k < len(parens):
            p = parens[k]
            before = body[:p.start()].rstrip()
            starts = not before or before.endswith(".") or before.endswith(":")
            qara = re.search(r"(?:^|[.\s])و?قرأ(?:ها|ه|هما)?$", before) and (not heads or before.rfind(".") > heads[-1][1])
            chain = [p]
            while k + 1 < len(parens) and re.fullmatch(r"[\s،و]*", body[chain[-1].end():parens[k + 1].start()]):
                k += 1
                chain.append(parens[k])
            after = body[chain[-1].end():].lstrip()
            # a reading's word ends its statement: "، و…" / "." / end follows it
            if (starts and not re.match(r"[،.]|$", after)) or qara:
                heads.append((chain, before.rfind("قرأ") if qara else p.start()))
            k += 1
        for k, (chain, at) in enumerate(heads):
            end = heads[k + 1][1] if k + 1 < len(heads) else len(body)
            stmt = (body[at:chain[0].start()] + " " + body[chain[-1].end():end]).strip()
            it = Item(fn["id"], [w for p in chain for w in p.group(1).split()], stmt, verses,
                      brackets=[p.group(1).split() for p in chain])
            it.recurs = bool(_RECURS.search(stmt))
            out.append(it)
    return out


# --- statements -------------------------------------------------------------------------------

# spellings of the book the reader lexicon (../mushaf futuh/readers.yaml) doesn't have
TYPOS = {"المدينان": "المدنيان", "الكافيون": "الكوفيون"}
# a remark after the statements, not a statement ("ولا يخفى ضم الهاء", "وهي كالتالي: …")
NOTE = re.compile(r"^(?:و?لا يخفى|وهي|وهو|وأما|وكل|ويلاحظ|وذلك|ومن|وعلى|وفيها|وفيه|والله)\b")
# the description going on after a comma ("بضم الهمزة، وفتح الدال"), not a new statement
CONTINUES = re.compile(r"^و?(?:ب|فتح|ضم|كسر|إسكان|اسكان|تشديد|تخفيف|حذف|إثبات|اثبات|زيادة|نصب|نصبها|رفع|جر|خفض|مع|ترك|إبدال|ابدال|تسهيل|تحقيق|\()")
_LEAD = re.compile(r"^\s*(?:و\s*)?(?:قرأ(?:ها|ه|هما|ن)?|قرأهن|وقرأ(?:ها|ه|هما)?)\s+")
_FILL = re.compile(r"\b(?:وحده|وحدهما|فقط)\b")


def _names(text: str) -> tuple[dict, str]:
    """(parse of the leading reader names, the rest of the text: the description)."""
    R = lexicon()
    p = R.parse_head(_lex(), text, names_only=False)
    rest = " ".join(p["unparsed"]) if p["unparsed"] else ""
    return p, rest


def statements(it: Item) -> None:
    """Split the item's body into statements: names, description, the reading's word (if printed).
    Fills it.statements with {named, maybe, khulf, rest, desc, word}."""
    body = it.body
    # "قرأ (W) X …": the head was after قرأ; drop the verb
    body = _LEAD.sub("", body)
    # clauses: "، و…" or ". و…" or "؛" start a new statement when what follows begins with names
    for typo, right in TYPOS.items():
        body = body.replace(typo, right)
    # "ابن ذكوان وصحب حفص وحمزة …": صحب before the names it lists is not a name
    body = re.sub("(?<=\\s)و\\s*[\"«]?\\s*ص[\u064b-\u0652]*ح[\u064b-\u0652]*ب[\u064b-\u0652]*[\"»]?\\s+(?=(?:حفص|حمزة|الكسائي|شعبة))", "و", body)
    chunks = re.split(r"\s*[،؛.]\s*(?=و|ول|ل|الباقون|قرأ)|\s+(?=و(?:قرأ(?:ها|ه)?\s+)?الباقون)", body)
    R = lexicon()
    for ch in chunks:
        ch = ch.strip(" .،")
        if not ch:
            continue
        ch = _LEAD.sub("", ch)
        if NOTE.match(ch) or CONTINUES.match(ch):
            continue
        # "ولقالون الخلف" / "ولهشام الوجهان": a khulf for the named
        m = re.match(r"^و?ل(\S+(?:\s\S+)?)\s+(?:الخلف|بالخلف|الخلاف|بخلف|خلف|الوجهان|وجهان)\b", ch)
        if m:
            p, _ = _names(m.group(1) if not m.group(1).startswith("ل") else m.group(1)[1:])
            named = set(p["named"])
            if not named:
                p, _ = _names(m.group(1))
                named = set(p["named"])
            if named:
                it.statements.append({"named": sorted(named), "khulf": sorted(named), "desc": "khulf", "word": None, "khulf_only": True})
                continue
        ch2 = _FILL.sub("", ch)
        ch2 = re.sub(r"^(والباقون|الباقون|وقرأها الباقون|وقرأ الباقون)\s+وهم\s*:?\s*", r"\1 ", ch2)
        p, rest = _names(ch2)
        words = [x.group(1) for x in _PAREN.finditer(ch) if _quranic(x.group(1))]
        named = set(p["named"]) | set(p["included"])
        if not named and not p["rest"] and not p["all"]:
            it.problems.append("no names: " + ch[:40])
            continue
        if p["unread"] is not None and not rest:
            it.problems.append("unread: " + ch[:40])
        st = {"named": sorted(named), "maybe": sorted(set(p["open"]) - named), "khulf": sorted(p["khulf"]),
              "rest": bool(p["rest"]), "all": bool(p["all"]) and not p["excluded"],
              "desc": re.sub(_PAREN, "", rest).strip(" ،.")[:60], "word": words[-1] if words else None,
              "words": words}
        if p["excluded"]:
            st["excluded"] = sorted(p["excluded"])
        if re.search(r"ووافق|إلا في|عدا في|في الموضع|في الكلمة|الموضعين|الأولى|الأول\b", ch):
            it.problems.append("conditional: " + ch[:50])
        it.statements.append(st)


def groups(it: Item) -> list[dict]:
    """The item's statements as reader groups: {readers, maybe, khulf, desc, word, rest}. "والباقون"
    (`rest`) is every rāwī no other statement names (nor may name)."""
    out = []
    named = set()
    maybe = set()
    for st in it.statements:
        if not st.get("rest") and not st.get("all") and not st.get("khulf_only"):
            named |= set(st["named"])
            maybe |= set(st.get("maybe", []))
    for st in it.statements:
        if st.get("khulf_only"):
            continue
        if st.get("all"):
            readers = ALL - set(st.get("excluded", []))
            mb = set()
        elif st.get("rest"):
            readers = ALL - named - maybe
            mb = maybe - named
            if st["named"] and set(st["named"]) != readers | (mb & set(st["named"])):
                # "والباقون وهم …": the footnote's own list of the rest disagrees with the complement
                it.problems.append("rest listed differs: " + ",".join(sorted(set(st["named"]) ^ readers)))
        else:
            readers = set(st["named"])
            mb = set(st.get("maybe", []))
        out.append({"readers": sorted(readers), "maybe": sorted(mb), "khulf": sorted(st["khulf"]),
                    "desc": st["desc"], "word": st["word"], "words": st.get("words") or [],
                    "rest": bool(st.get("rest"))})
    # "ولقالون الخلف" after a statement: he reads with it and (khulf) with the group he'd be in otherwise
    k = -1
    for st in it.statements:
        if not st.get("khulf_only"):
            k += 1
            continue
        if k < 0:
            continue
        for x in st["named"]:
            for g in out:
                if x in g["readers"] and x not in g["khulf"]:
                    g["khulf"].append(x)
            if x not in out[k]["readers"]:
                out[k]["readers"] = sorted(out[k]["readers"] + [x])
                out[k]["khulf"] = sorted(set(out[k]["khulf"]) | {x})
    return out


# --- anchoring --------------------------------------------------------------------------------

def skel(word: str) -> str:
    """Letters only, alif forms and hamzah seats unified (a variant head word still matches)."""
    w = normalize(word)
    w = "".join(c for c in w if unicodedata.category(c) != "Mn" and c not in "ـ")
    return w.translate(str.maketrans({"ٱ": "ا", "أ": "ا", "إ": "ا", "آ": "ا", "ى": "ي", "ؤ": "ء", "ئ": "ء", "ة": "ه"}))


def loose(word: str) -> str:
    """Without long-vowel letters and hamzah (مالك / ملك, تذكرون / تذّكّرون)."""
    return re.sub("[اويء]", "", skel(word))


def _near(a: str, b: str) -> bool:
    """One letter changed, added or dropped (the head printed as the variant: نُشُرًا / بُشۡرًا,
    تُغۡفَرۡ / نَّغۡفِرۡ, سِرَٰط / صِرَٰط)."""
    if a == b:
        return True
    if abs(len(a) - len(b)) > 1 or min(len(a), len(b)) < 2:
        return False
    if len(a) == len(b):
        return sum(x != y for x, y in zip(a, b)) == 1
    s, t = (a, b) if len(a) < len(b) else (b, a)
    return any(t[:i] + t[i + 1:] == s for i in range(len(t)))


def _near_key(w: str) -> str:
    return loose(w).replace("ص", "س")


def anchor(head: list[str], slots: list[tuple[str, str]], near: bool = False) -> list[str]:
    """The places of the head word(s) among the piece's slots [(slot, Ḥafṣ text)], in order. A run of
    words is matched as a run; a word met more than once gives every place. With `near`, a run one
    letter off per word also matches, when that gives a single place."""
    keys = [(skel, None), (loose, None)] + ([(_near_key, _near)] if near else [])
    for key, eq in keys:
        hk = [key(h) for h in head]
        found = []
        for i in range(len(slots) - len(hk) + 1):
            if all((eq or str.__eq__)(key(slots[i + j][1]), hk[j]) for j in range(len(hk))):
                found += [slots[i + j][0] for j in range(len(hk))]
        if found and (eq is None or len(found) == len(hk)):
            return list(dict.fromkeys(found))
    return []


# --- entries ----------------------------------------------------------------------------------

def _qara(it: Item) -> bool:
    return bool(re.search(r"قرأ|الباقون", it.body))


def surah_rows(surah: int):
    from mushaf_data.spine import words
    from .rows import load_rows, rebuild
    rows = load_rows(lambda s, a: s == surah)
    rebuild(rows, words())
    return rows


def entries(surah: int, rows=None) -> tuple[list[dict], list[dict]]:
    """(entries, problems) for one sūrah. An entry: {place, words, groups, cite, verses, source,
    recurs}; source "footnote" or "row". Groups as `groups`, plus `text`: the reading's word as
    printed (the footnote's bracket, or the row's own word)."""
    from mushaf_data.spine import words as hafs_words
    hafs = hafs_words()
    rows = rows if rows is not None else surah_rows(surah)
    seg_slots: dict[str, list[str]] = defaultdict(list)
    for r in rows:
        for w in r.full or r.quoted:
            if w.id and w.id not in seg_slots[r.segment] and w.id in hafs:
                seg_slots[r.segment].append(w.id)
    by_fn: dict[str, list] = defaultdict(list)
    for r in rows:
        for f in r.fn:
            by_fn[f].append(r)
    out, problems = [], []
    for v in vol_of(surah):
        fns = footnotes(v)
        for fid, rs in sorted(by_fn.items()):
            if fid not in fns or not fid.startswith(f"v{v}-"):
                continue
            segs = list(dict.fromkeys(r.segment for r in rs))
            slots = sorted({s for g in segs for s in seg_slots[g]}, key=lambda s: list(map(int, s.split(":"))))
            pairs = [(s, hafs[s]) for s in slots]
            for it in items(fns[fid]):
                if not _qara(it):
                    continue
                statements(it)
                place = []
                for br in it.brackets or [it.head]:
                    place += [x for x in (anchor(br, pairs) or anchor(br, pairs, near=True)) if x not in place]
                if not place:
                    problems.append({"fn": fid, "head": " ".join(it.head), "problem": "head not anchored"})
                    continue
                gs = groups(it)
                kept = []
                for g in gs:  # a statement whose own word is another word of the piece is about that word
                    if g["word"] and not set(anchor(g["word"].split(), pairs)) & set(place) and anchor(g["word"].split(), pairs):
                        problems.append({"fn": fid, "head": " ".join(it.head), "problem": "statement about another word: " + g["word"]})
                        continue
                    kept.append(g)
                gs = kept
                left = ALL - set().union(*(set(g["readers"]) | set(g["maybe"]) for g in gs)) if gs else set()
                if gs and "hafs" in left:
                    # only the readers who differ are named: the others read the muṣḥaf's word
                    gs.append({"readers": sorted(left), "maybe": [], "khulf": [], "desc": "", "word": None, "implied": True})
                for p in it.problems:
                    problems.append({"fn": fid, "head": " ".join(it.head), "problem": p})
                if not gs:
                    continue
                covered = set().union(*(set(g["readers"]) | set(g["maybe"]) for g in gs))
                if covered != ALL:
                    problems.append({"fn": fid, "head": " ".join(it.head),
                                     "problem": "not everyone covered: " + ",".join(sorted(ALL - covered))})
                out.append({"place": place, "words": " ".join(it.head), "groups": gs, "cite": fid,
                            "verses": it.verses, "source": "footnote", "recurs": it.recurs,
                            "problems": list(it.problems)})
    out += row_entries(rows, hafs)
    return out, problems


_ROW_FARSH = re.compile(r"(?:بقراءة|وقراءة|وقرءاة|بقرءاة|قراءة)\s*\(([^()]+)\)")


def row_entries(rows, hafs) -> list[dict]:
    """Rows whose label states a farsh reading ("بقراءة (W)"): its sure readers read the row's own
    word there (as printed, with their uṣūl)."""
    out = []
    for r in rows:
        for m in _ROW_FARSH.finditer(r.label):
            head = m.group(1).split()
            q = [(w.id, hafs[w.id]) for w in (r.full or r.quoted) if w.id in hafs]
            place = anchor(head, q)
            sure = sorted(set(r.ruwat or r.ruwat_min))
            if not place or not sure:
                continue
            printed = {w.id: (w.alts or [w.t]) for w in (r.full or r.quoted) if w.id}
            out.append({"place": place, "words": m.group(1), "cite": r.id, "source": "row", "recurs": False,
                        "groups": [{"readers": sure, "maybe": [], "khulf": sorted(set(r.parse.get("khulf", [])) & set(sure)),
                                    "desc": "", "word": None, "printed": {s: printed.get(s, []) for s in place}}]})
    return out


def summary(surahs) -> dict:
    c = Counter()
    probs = Counter()
    for su in surahs:
        es, ps = entries(su)
        for e in es:
            c[e["source"]] += 1
            if e["source"] == "footnote":
                c["footnote groups"] += len(e["groups"])
                c["with a printed word"] += sum(1 for g in e["groups"] if g["word"])
                c["maybe (صحاب / صحبة)"] += sum(1 for g in e["groups"] if g["maybe"])
                c["recurs"] += e["recurs"]
        for p in ps:
            probs[p["problem"].split(":")[0]] += 1
    return {"entries": dict(c), "problems": dict(probs)}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--surah", type=int, nargs="*", default=[7])
    ap.add_argument("--show", type=int, default=0)
    ap.add_argument("--problems", type=int, default=0)
    a = ap.parse_args()
    for su in a.surah:
        es, ps = entries(su)
        fe = [e for e in es if e["source"] == "footnote"]
        print(f"sūrah {su}: {len(fe)} footnote entries, {len(es) - len(fe)} row entries, {len(ps)} problems")
        for e in fe[: a.show]:
            print(f"  {e['place']} {e['words']} [{e['cite']}]{' recurs' if e['recurs'] else ''}")
            for g in e["groups"]:
                print(f"     {','.join(g['readers'])}{' | maybe ' + ','.join(g['maybe']) if g['maybe'] else ''}"
                      f"{' | khulf ' + ','.join(g['khulf']) if g['khulf'] else ''}  {g['desc'][:30]}  {g['word'] or ''}")
        for p in ps[: a.problems]:
            print(f"  ! {p['fn']} {p['head']}: {p['problem']}")
    print(json.dumps(summary(a.surah), ensure_ascii=False))


if __name__ == "__main__":
    main()
