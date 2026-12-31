"""The verses of the rulings (data/shawahid) held to the pages the rulings cite: a verse given for a ruling is one that
al-Wāfī (for al-Shāṭibiyyah) or al-Īḍāḥ (for the Durrah) comments on at a page the ruling cites.
`render.shawahid_data check` says that a verse is given; this says that it is the page's.

    python3 -m checks.shawahid_pages [check]     hold every verse to its cites; exit 1 on a finding (needs ./mushaf build)
    python3 -m checks.shawahid_pages index       write data/shawahid/pages.yaml from books/

**The pages** (data/shawahid/pages.yaml, numbers only): for each verse of the two poems, [the page of the commentary that
prints it, the last page of the commentary on it]. Both books print a few verses together and then comment on them, over as
many pages as that takes. A **block** is the verses printed with no commentary between them (a page break, its footnotes
and running head are none); its commentary ends on the page where the next block is printed, where some of it stands above
those verses, and else on the page before. A verse is found on a page by the runs of four letters it shares with it,
vowels aside, and by its printed number; the pages of a poem's verses only go forward. `SETTLED` holds the verses whose
pages were read by eye, where the rule does not give them.

**The rule**: a verse fits a cite of page N where printed <= N <= last. A verse passes when one of the cites of its ruling
fits: for a verse of a farsh row, the cites of all the row's places in data/farsh_books; for a verse of an uṣūl rule, the
cites of every ruling of the rule that it is shown for (by the readers, ways and words of its entries), as ./mushaf build
writes them into build/pack/options and build/stop. Only the cites of the poem's own book count. What rightly does not fit is listed with its reason in
data/shawahid/pages_except.yaml, each row every verse of its `verses` at every ruling of its `at`, and one of those that
is no longer needed is a finding. Where books/ is here, pages.yaml
is also made again and compared.
"""
from __future__ import annotations

import argparse
import collections
import functools
import json
import re
import sys

from mushaf_core import yamlio
from mushaf_core.paths import DATA, ROOT
from mushaf_core.ruwat import QARI, RUWAT, SEVEN
from render import shawahid_data as S
from tools import book

POEMS = {"shatibiyyah": "wafi", "durrah": "idah"}       # poem -> the commentary its rulings cite
PAGES = DATA / "shawahid/pages.yaml"
EXCEPT = DATA / "shawahid/pages_except.yaml"
READERS = {"shatibiyyah": frozenset(SEVEN), "durrah": frozenset(r for i in S.ASL for r in QARI[i])}
# (poem, verse) -> (first, last), read off the pages where the two halves of a verse are commented apart
SETTLED: dict[tuple[str, int], tuple[int, int]] = {
    ("durrah", 73): (202, 207),        # printed on 202; its second half printed again on 207 and commented there
    ("durrah", 210): (365, 366),       # its first words are commented on 365, under the sūrah before, and it is printed on 366
    ("shatibiyyah", 229): (105, 107),  # its first half is printed on 105 and commented on 106; the second printed again on 107
}
NEAR = 40       # letters: less than this between two verses is a verse number or a heading, not commentary
SHORT = 70      # letters: a line of print with a verse on it (one of commentary is far longer)
MARGIN = 0.15   # of a verse's letters: how much less the page that prints it may hold than one that quotes it
UNWRAPPED = {"wafi"}      # books whose file has a paragraph on one line
LAYOUT = "madinah15"      # the layout engine/src/shown.rs reads: every layout's stops are of the same words
CITE = re.compile(r"(\w[\w-]*) (\d+(?:-\d+)?(?:, \d+(?:-\d+)?)*)")

_MARKS = re.compile("[\u064b-\u065f\u0670\u06d6-\u06ed\u0640]")
_SAME = str.maketrans("أإآٱىیکةؤئ", "ااااييكهوي")
_NUMBER = re.compile(r"^[\s\-–—]*([0-9٠-٩۰-۹]+)\s*[-–—]")
_FOOT = re.compile(r"^[ \t]*[(（][١۱1][)）][ \t]*[\u0621-\u064a]", re.M)      # (a mark in the text that wraps stands alone)


# --- the index ------------------------------------------------------------------------------------------------------------

def letters(s: str) -> str:
    return re.sub("[^\u0621-\u064a]", "", _MARKS.sub("", s).translate(_SAME))


def grams(s: str) -> set[str]:
    return {s[i:i + 4] for i in range(len(s) - 3)}


def numbered(page: str) -> dict[int, set[str]]:
    """{number: the letters' runs of that line and the two under it} of each line of a page that opens with a number and a
    dash, as the books print a verse."""
    lines = page.split("\n")
    return {int(m.group(1)): grams(letters(" ".join(lines[i:i + 3]))) for i, line in enumerate(lines) if (m := _NUMBER.match(line))}


def printed_on(verses: list[str], pages: list[str], unwrapped: bool) -> list[int]:
    """The page of each verse (its letters): the pages only going forward, with the most letters shared in all, and then
    the earliest page that comes within MARGIN of that, since a commentary quotes a verse after it is printed. A line that
    opens with the verse's number outweighs all else. `pages` as the file has them; `unwrapped`: a paragraph of the
    commentary is one line of the file, so what the short lines hold (a printed verse) counts again."""
    on = []
    for p in pages:
        text = body(p)
        short = "\n".join(x for x in text.split("\n") if len(letters(x)) < SHORT) if unwrapped else text
        on.append((grams(letters(text)), grams(letters(short)), numbered(text)))
    scores = []
    for n, v in enumerate(verses, 1):
        g = grams(v)
        scores.append([(len(g & has) + len(g & short)) / max(1, 2 * len(g)) + 2 * (len(g & nums.get(n, set())) > 0.3 * len(g))
                       for has, short, nums in on])
    best, back = [0.0] * len(pages), []
    for score in scores:
        run, arg, row, came = -1.0, 0, [], []
        for p, x in enumerate(score):
            if best[p] > run:
                run, arg = best[p], p
            row.append(run + x)
            came.append(arg)
        best = row
        back.append(came)
    p = max(range(len(pages)), key=best.__getitem__)
    out = []
    for came in reversed(back):
        out.append(p)
        p = came[p]
    out.reverse()
    for i, p in enumerate(out):
        out[i] = next(q for q in range(out[i - 1] if i else 0, p + 1) if scores[i][q] >= scores[i][p] - MARGIN)
    return out


def body(page: str) -> str:
    """A page without its footnotes."""
    return page[:m.start()] if (m := _FOOT.search(page)) else page


def locate(page: str, verse: str) -> tuple[int, int]:
    """(start, end) in the page's letters of the stretch that holds most of the verse."""
    g = grams(verse)
    hits = [i for i in range(len(page) - 3) if page[i:i + 4] in g]
    best = (0, 0, 0)
    for k, i in enumerate(hits):
        seen = set()
        for j in hits[k:]:
            if j - i > len(verse) * 1.4:
                break
            seen.add(page[j:j + 4])
            if len(seen) > best[0]:
                best = (len(seen), i, j + 4)
    return best[1], best[2]


def spans(verses: list[str], pages: list[str], unwrapped: bool = False) -> list[tuple[int, int]]:
    """(printed, last page of its commentary) of each verse (their letters), in a book given as the text of its pages."""
    text = [letters(p) for p in pages]
    at = printed_on(verses, pages, unwrapped)
    where = [locate(text[p], v) for p, v in zip(at, verses)]
    under = [len(letters(body(p))) for p in pages]        # where the footnotes begin
    blocks = [[0]]
    for i in range(1, len(verses)):
        p, q = at[i - 1], at[i]
        if p == q:
            together = where[i][0] - where[i - 1][1] <= NEAR
        else:
            together = q == p + 1 and under[p] - where[i - 1][1] <= NEAR and where[i][0] <= NEAR
        if together:
            blocks[-1].append(i)
        else:
            blocks.append([i])
    out = []
    for block, after in zip(blocks, blocks[1:] + [None]):
        if after is None:
            last = len(pages) - 1
        else:
            q = at[after[0]]
            last = max(at[block[-1]], q if where[after[0]][0] > NEAR else q - 1)
        out += [(at[i], last) for i in block]
    return out


def index() -> dict[str, dict[int, tuple[int, int]]]:
    out = {}
    for poem, slug in POEMS.items():
        verses = yamlio.safe_load((DATA / f"matn/{poem}.yaml").read_text(encoding="utf-8"))["verses"]
        got = spans([letters(" ".join(h)) for h in verses.values()], book.pages(slug), slug in UNWRAPPED)
        out[poem] = {v: SETTLED.get((poem, v), span) for v, span in zip(verses, got)}
    return out


def dump(pages: dict) -> str:
    head = ("# Where each verse of the two poems is commented: verse: [the page that prints it, the last page of its commentary], in\n"
            "# al-Wāfī for al-Shāṭibiyyah and al-Īḍāḥ for the Durrah (the pages of books/). Numbers only. Made by\n"
            "# `python3 -m checks.shawahid_pages index`, which says how; not edited by hand.\n")
    return head + "".join(f"{poem}:\n" + "".join(f"  {v}: [{a}, {b}]\n" for v, (a, b) in vs.items()) for poem, vs in pages.items())


def load_pages() -> dict[str, dict[int, tuple[int, int]]]:
    got = yamlio.safe_load(PAGES.read_text(encoding="utf-8"))
    return {poem: {v: tuple(x) for v, x in vs.items()} for poem, vs in got.items()}


def pages_problems(pages: dict) -> list[str]:
    out = []
    for poem in POEMS:
        vs = pages.get(poem) or {}
        if missing := [v for v in range(1, S.VERSES[poem] + 1) if v not in vs]:
            out.append(f"pages.yaml: no page for {poem} {', '.join(map(str, missing[:10]))}{' …' if len(missing) > 10 else ''}")
        rows = [vs[v] for v in sorted(vs)]
        if any(a > b for a, b in rows) or any(x[0] > y[0] or x[1] > y[1] for x, y in zip(rows, rows[1:])):
            out.append(f"pages.yaml: the pages of {poem} do not go forward")
    return out


def stale(pages: dict, made: dict) -> list[str]:
    """pages.yaml against what the books give."""
    return [f"pages.yaml: {poem} {v} is {list(pages.get(poem, {}).get(v, ()))}, the book gives {list(x)}: `index` again"
            for poem, vs in made.items() for v, x in vs.items() if pages.get(poem, {}).get(v) != x]


# --- the cites ------------------------------------------------------------------------------------------------------------

@functools.cache
def parse(cite: str) -> tuple[str, frozenset[int]]:
    """('wafi', {75, 76, 80}) of "wafi 75-76, 80"; ('', {}) of what names no page."""
    if not (m := CITE.match(cite)):
        return "", frozenset()
    pages = set()
    for part in m.group(2).split(", "):
        a, _, b = part.partition("-")
        pages |= set(range(int(a), int(b or a) + 1))
    return m.group(1), frozenset(pages)


@functools.cache
def _form_rules(labels: tuple) -> list[list[str]]:
    return S.form_rules(list(labels))


def named(usul: dict) -> dict[str, set[str]]:
    """{rule: the words some entry of it names}."""
    return {rule: {w for poem in POEMS for e in row.get(poem) or [] for k in ("words", "but_words") for w in e.get(k) or []}
            for rule, row in usul.items() if not isinstance(row.get("none"), str)}


def usul_cites(words: dict[str, set[str]], build=ROOT / "build") -> dict[str, set[tuple]]:
    """{rule: {(rawi, wajh, slot, cites)}} of every ruling a build shows: its options, its relation's rows and its stops
    (the names of engine/src/shown.rs). The slot is None of a ruling of no word, and "*" for any word that `words`
    (named()) does not name for the rule: no entry tells those apart."""
    out: dict[str, set[tuple]] = collections.defaultdict(set)
    none = frozenset()

    def add(rawi, rule, wajh, slot, cites):
        if slot is not None and slot not in words.get(rule, none):
            slot = "*"
        out[rule].add((rawi, wajh, slot, tuple(cites)))
    for rawi in RUWAT:
        f = build / "pack/options" / f"{rawi}.json"
        if not f.exists():
            continue
        o = json.loads(f.read_bytes())
        for k in o["keys"]:
            if k["kind"] != "farsh":
                rule, _, slot = k["key"].partition("@")
                for w in k["wujuh"]:
                    add(rawi, rule, w["wajh"], slot or None, w["cites"])
        for x in (o.get("relations") or {}).get("rows", ()):
            add(rawi, "rel:" + re.sub(r"(_\d+)+$", "", x["id"]), "", None, x["cite"])
        for f in sorted((build / "stop" / LAYOUT / rawi).glob("*.json")):
            b = json.loads(f.read_bytes())
            for page in b["pages"].values():
                for slot, s in page["stops"].items():
                    for form, rules in zip(s["f"], _form_rules(tuple(x[0] for x in s["f"]))):
                        for rule in rules:
                            add(rawi, rule, "", slot, form[1])
                    for label, cites, items in s.get("n", ()):
                        add(rawi, f"start:{label}", "", next((t for t in items if t != slot), slot), cites)
                    for r in s.get("r", ()):
                        if r:
                            add(rawi, "resume:", "", slot, r[2])
                    if s.get("o"):
                        key, values = s["o"]
                        for wajh, cites, _ in values:
                            add(rawi, "stopopt:" + key.partition("@")[0], wajh, slot, cites)
                    if e := s.get("e"):
                        add(rawi, f"ends:{e}", "", slot, b["ends"][e]["cites"])
                    for w in s.get("w", ()):
                        if w is not None:
                            add(rawi, f"ways:{b['ways'][w][2] or 'plain'}", "", slot, b["ways"][w][3])
    return out


# --- the holding ----------------------------------------------------------------------------------------------------------

def farsh_pairs(rows: list[dict], places: list[dict]) -> list[tuple]:
    """(where, poem, verse, the pages cited in the poem's book) for every verse of every farsh row."""
    cites: dict = collections.defaultdict(lambda: collections.defaultdict(set))
    for p in places:
        for s in p["slots"]:
            for slug, ns in p["cites"].items():
                cites[s][slug] |= ns
    out = []
    for r in rows:
        for poem, verses in (("shatibiyyah", r.get("shatibiyyah") or []),
                             ("durrah", sorted({v for vs in (r.get("durrah") or {}).values() for v in vs}))):
            pages = frozenset().union(*(cites[s][POEMS[poem]] for s in r["places"]))
            out += [(f"farsh {r['places'][0]}", poem, v, pages) for v in verses]
    return out


def usul_pairs(usul: dict, cites: dict) -> list[tuple]:
    """(where, poem, verse, the pages cited) for every verse of every rule of the uṣūl: the cites, in the poem's book, of
    the rule's rulings that the verse is shown for, by whichever of its entries."""
    out: dict[tuple, set[int]] = collections.defaultdict(set)
    for rule, row in usul.items():
        if isinstance(row.get("none"), str):
            continue
        rulings = cites.get(rule, ())
        for poem, slug in POEMS.items():
            for e in row.get(poem) or []:
                e = {**e, **({"readers": set(S.ruwat(e["readers"]))} if "readers" in e else {})}
                for k in ("words", "but_words"):
                    if k in e:
                        e[k] = set(e[k])
                pages = set()
                for rawi, wajh, slot, cs in rulings:
                    # (a ruling of no one word may be on any of an entry's words)
                    if rawi in READERS[poem] and S.fits(e if slot else {k: v for k, v in e.items() if k != "words"}, rawi, wajh, slot):
                        for c in cs:
                            book_, ns = parse(c)
                            if book_ == slug:
                                pages |= ns
                for v in e["verses"]:
                    out[f"usul {rule}", poem, v] |= pages
    return [(*key, frozenset(pages)) for key, pages in out.items()]


def held(pairs: list[tuple], pages: dict, excepted: list[dict]) -> list[str]:
    """A line for every verse no cite of its ruling fits and no exception lists, and for every exception not needed."""
    out, listed = [], []
    for x in excepted:
        if not (all(x.get(k) for k in ("at", "poem", "verses", "why")) and isinstance(x["at"], list)):
            out.append(f"pages_except.yaml: {x.get('at')}: an exception wants `at`, `poem`, `verses` and a `why`")
            continue
        listed += [(at, x["poem"], v) for at in x["at"] for v in x["verses"]]
    off = {}
    for where, poem, v, cited in pairs:
        span = pages.get(poem, {}).get(v)
        if span is None or any(span[0] <= n <= span[1] for n in cited):
            continue                                      # (a verse with no page is pages_problems')
        off[where, poem, v] = (f"{where}: {poem} {v} is on {POEMS[poem]} {span[0]}-{span[1]}; "
                               + (f"cited: {', '.join(map(str, sorted(cited)))}" if cited else "no cite of that book"))
    out += [line for key, line in off.items() if key not in set(listed)]
    out += [f"pages_except.yaml: {at}: {poem} {v} is listed and is not needed" for at, poem, v in listed if (at, poem, v) not in off]
    return out


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="python3 -m checks.shawahid_pages", description=__doc__.split("\n")[0])
    ap.add_argument("what", nargs="?", choices=("check", "index"), default="check")
    ap.add_argument("--all", action="store_true", help="every problem (the default prints sixty)")
    a = ap.parse_args(argv)
    books = all((book.BOOKS / f"{slug}.txt").exists() for slug in POEMS.values())
    if a.what == "index":
        if not books:
            print("shawahid pages: books/wafi.txt and books/idah.txt are not here (tools/fetch_books.py)")
            return 1
        made = index()
        PAGES.write_text(dump(made), encoding="utf-8")
        print(f"shawahid pages: {', '.join(f'{len(v)} verses of {p}' for p, v in made.items())} written to {PAGES.relative_to(ROOT)}")
        return 0
    d, pages = S.load(), load_pages()
    cites = usul_cites(named(d["usul"]))
    if not cites:
        print("shawahid pages: nothing in build/pack/options: run ./mushaf build first")
        return 1
    excepted = yamlio.safe_load(EXCEPT.read_text(encoding="utf-8")) or []
    farsh, usul = farsh_pairs(d["farsh"], S.farsh_places()), usul_pairs(d["usul"], cites)
    bad = pages_problems(pages) + (stale(pages, index()) if books else []) + held(farsh + usul, pages, excepted)
    for x in bad if a.all else bad[:60]:
        print("  " + x)
    n = sum(len(x.get("at") or ()) * len(x.get("verses") or ()) for x in excepted)
    print(f"shawahid pages: {len(farsh)} farsh and {len(usul)} uṣūl verses held to their cites, {n} listed exceptions, "
          f"{len(bad)} problems; " + ("pages.yaml held to al-Wāfī and al-Īḍāḥ" if books else
                                     "books/ not here, pages.yaml not held to the books (skipped)"))
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
