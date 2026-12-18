"""The page view (schema 5): one page of one reading as plain JSON, for a renderer that knows no qirāʾāt and runs no Python.

This module reshapes `mushaf_model.api.Mushaf.read()` output and knows no rule. Per page and rāwī it gives the
lines (the Madinah muṣḥaf's 15-line breaks, from data/layout/madinah15.json: render.lines). Each text line holds the
words as read and the rāwī's own āyah ends (render.numbering). Each rule on the page carries its letters as code-point ranges into the word's
`text`, so a renderer never needs `mushaf_core.text.clusters`.

    .venv/bin/python -m render.page --page 3 19 --ruwat hafs warsh susi [--all]
    .venv/bin/python -m render.page --pages 1-604 --ruwat hafs warsh susi --shape-dump

Writes build/page/{layout}/{rāwī}_pNNN.json; with --shape-dump, build/page/shape/{rāwī}_pNNN.json (HarfBuzz's
output for every distinct word text on the page, for checking that the TypeScript renderer shapes the same).
Plain python3 is enough for the views; the shape dump needs uharfbuzz (the render extras: .venv, pyproject.toml).

Schema 5, per page:

    {"schema": 5, "rawi", "layout", "page",
     "ref": "first-last",            the page's first and last spine (Ḥafṣ) word
     "ayah_count": "madani2",        the count (ʿadd al-āy, data/counts.yaml) whose āyah ends and numbers the "ayah" items
                                     are: the rāwī's own (render.numbering, data/layout/numbering.yaml)
     "choice": {},                   the choice passed to the API ({} = the default reading)
     "font": {"file", "sha256", "map"},   the font the texts are meant for, and the code-point map to apply before
                                     shaping ({"U+0657": "U+08F0", ...}: the spine's open tanwīn → the font's)
     "signs": {"file", "own"},       the KFGQPC print whose ḥizb and sajdah places the page carries (render.marks,
                                     data/layout/signs.json); `own: false`: the rāwī has no print, Ḥafṣ's is used
     "ruku": {"set", "file", "marks"},  (schema 4) an edition mark set, the same for every rāwī: the rukūʿ marks of the
                                     13-line Indo-Pak print (render.ruku_marks, data/layout/ruku_indopak13.json; `set`
                                     "indopak13"). `marks`: {spine word id: {"in_surah", "ayat", "in_juz"}} for each
                                     rukūʿ that ends after a word of this page (the last word of the āyah the print
                                     ends it with); `in_juz` null where the print has none (al-Fātiḥah). Not a reading:
                                     no choice changes it. A renderer draws it only when asked (an option, off by
                                     default), after that word: over the āyah-end item that follows it, or over the
                                     word's end where the rāwī's count has no end there (none today: render.ruku_marks
                                     report), and the three numbers in the outer margin beside the line.
     "lines": [...],
     "rules": [{"id", "cat", "wajh", "slot", "differs", "text_visible", "placed"[, "off_page"]}],
     "notes": [{"kind", ...}]}       what could not be put on the page (a mark landing off it, ...)

Lines, in order (15 a page; 8 on pages 1-2):

- {"n", "type": "text"[, "width"], "items": [...]}: `width` (< 1) when the line is set to that fraction of the full
  line width and centred (pages 1-2, the short last lines of pages 600-604, a few others); otherwise it is justified
  to the full width.
- {"n", "type": "surah_header", "surah"[, "name"]}: `name` is the sūrah's Arabic name as KFGQPC's Ḥafṣ data writes
  it (sources/kfgqpc/mirror/hafs/hafsData_v18.json, `sora_name_ar`; omitted if that file is absent).
- {"n", "type": "basmalah", "surah", "text"[, "width"]}: the spine's 1:1 words, joined by spaces. Whether and how a
  rāwī reads the basmalah between two sūrahs is a qirāʾāt matter the API does not answer yet: the line is drawn as
  the muṣḥaf prints it.

Items of a text line, in reading order (right to left is the renderer's business):

- {"t": "word", "slot", "text"[, "pause"][, "sajdah"][, "hafs"][, "added"][, "farsh"][, "diff"][, "marks"][, "bars"][, "dot"]
  [, "overline"]}: `text` is the word as read without its pause sign and sajdah sign, code points as the API stores them (`font.map` not applied; null for a
  farsh word with no written text). `pause` is the pause sign printed over the word's end, {"mark": one of U+06D6-
  U+06DB, "at": k}: k is the code-point index in the word's drawn text (`text`, or `hafs` when `text` is null) where
  the sign stands, len(text) when it ends the word (always so in the spine; the API may put a ṣilah letter ۥ / ۦ
  after it, 138 word items of the packs). A renderer shapes text[:k] + mark + text[k:] as one run (`drawn`): the sign
  is a mark on the letter before it, and shaping it apart would change the word. The pause signs are
  mushaf_core.text.PAUSE without the ḥizb sign U+06DE and the sajdah sign U+06E9 (below).
  `sajdah` (schema 3) is the code-point index k of the bare drawn text where the sajdah sign U+06E9 stands, given where
  the rāwī's print (`signs`) has a sajdah at the word: the sign's place in the engine's text, else the word's end. The
  sign is never in `text` or `hafs`: where the print has none (Warsh and Qālūn have 11 of Ḥafṣ's 15 places, and one
  of their own, 41:37:19) it is not drawn. A renderer shapes the text with both signs put back (`drawn`: each at its
  index in the bare text; at the same index the pause sign first). `overline` (schema 3): the word is under the line
  the print draws over a sajdah's words (KFGQPC's U+06E4 marks, which stay in `text` as an invisible code point:
  `font.map`); a renderer draws one line over each run of consecutive `overline` words of a line.
  `hafs` is Ḥafṣ's text at the slot without its pause sign, given only when it differs from `text`. `added` marks a slot Ḥafṣ doesn't read
  (an added word, like Ibn Kathīr's مِن at 9:100:17a). `farsh` (schema 5) marks a farsh place of this rāwī where the
  reading is marked: letters that differ from Ḥafṣ's, no text, an added word, or a khulf at the slot (`farsh_mark`); a
  books' entry whose reading here is Ḥafṣ's text is not flagged. `diff` (schema 5, on a `farsh` word): the [start, end)
  code-point ranges of `text` that differ from `hafs` letter by letter (`diff_ranges`), less the letters a differing
  rule's `marks` colour; a renderer colours them in its farsh colour, and draws a bar only for a `farsh` word with no
  `diff`. `marks` are
  [{"rule": id, "cp": [[start, end), ...]}], code-point ranges into `text` (without the sign: a range over the
  letter the sign sits on covers the sign too once it is put back, `drawn`). `bars` are the ids of this word's rules
  that differ from Ḥafṣ but placed no letter (a madd length, ...): drawn as a bar under the word (labelled with the
  options catalogue's labels, web/src/labels.ts). `dot` are the
  [start, end) code-point ranges of the standalone tas-hīl dot letter (tatweel + its marks, U+06EC among them), which
  a renderer draws as a dot, not a tatweel; ranges into `text` too.
- {"t": "empty", "slot", "hafs"}: a slot of Ḥafṣ's this rāwī doesn't read (40:26:13 for the Madanīyān, ...); nothing
  is drawn for it (`hafs` without its pause and sajdah signs).
- {"t": "hizb", "slot", "text"} (schema 3): the ḥizb sign U+06DE (`text`), drawn as its own run in the line before
  the items of spine word `slot`, where the rāwī's print has one (199 in Ḥafṣ's print; 433-440 in the prints that
  mark smaller parts: render.marks). The margin's ḥizb and juzʾ names are not in the sources and not in the view.
- {"t": "ayah", "n", "slot", "text"}: an āyah end after word `slot`, numbered in `ayah_count`; `text` is U+06DD and
  the number in Arabic-Indic digits, shaped as one run. `n` is the verse's number in the rāwī's count (the verse that
  ends here). `slot` is a spine id, so it is also the Ḥafṣ reference of the same place: its first two numbers are the
  Ḥafṣ verse the word belongs to, which need not end there where the counts differ (Warsh's verse 1 of al-Baqarah ends
  after Ḥafṣ's 2:2, since the Madanī does not count الٓمٓ 2:1:1: its item is {"n": 1, "slot": "2:2:7"}). A renderer needs nothing more; a word card that shows the rāwī's verse takes it from the items
  (the `n` of the next "ayah" item of the word's sūrah; web/src/layout.ts `verseOf`).

Āyah numbering (render.numbering; ruled 2026-12-03): a rāwī's ends and numbers are those of the count KFGQPC's own
print of his riwāyah uses, derived from the print and proven equal to it (build/numbering_check.md): Ḥafṣ and Shuʿbah
the Kūfī, Warsh and Qālūn the Madanī akhīr, al-Bazzī and Qunbul the Makkī, al-Dūrī and al-Sūsī the Madanī awwal; at a
khulf place of the count the side the print takes (73:15, 78:40, 91:14 for the Makkī; 3:92, 3:97 for the Madanī
awwal: data/layout/numbering.yaml `overrides`, the owner's ruling of 2026-12-03). The other twelve ruwāt have no ruling and keep
the Kūfī numbering. `ayah_count` names the count; the overrides are the data file's. Consequences:

- 1:1: the basmalah of al-Fātiḥah is verse 1 in the Kūfī and the Makkī only. For the other counts its four words are
  drawn on page 1 as the same text line with no āyah end after them, and al-Fātiḥah's first end (number 1) follows
  ٱلۡعَٰلَمِينَ 1:2:4 (and 1:7:4 عَلَيۡهِمۡ ends verse 6).
- The line breaks are the Madinah muṣḥaf's, made for the Kūfī ends; they are not moved. A count's end where Ḥafṣ has
  none puts a marker more on that line, and a Kūfī end the count lacks one fewer: justification absorbs both (the line
  is set to its width with one run more or less; no line is re-broken).
- No Kūfī āyah crosses a page (render.lines proves it), but a verse of another count can: where the page's last word is
  a Kūfī end the rāwī's count lacks, the page ends with no marker and the verse goes on over the page.
- A page end is read as a verse end inside the page is (ruled 2026-12-12), whatever the rāwī's count: in waṣl. The page
  is read through the API as whole Kūfī āyahs (the spine's references are the API's), begun one āyah before the page and
  with no stop on its last word, so the last word is joined to the next page's first (the API reads the word after the
  span as context, not returned) and the first word is read after the last word of the page before: the tanwīn's
  idghām of Khalaf ʿan Ḥamzah's 67:12:9 into 67:13:1 (page 562-563), al-Sūsī's idghām kabīr of 2:105:25 into 2:106:1
  (16-17), Warsh's naql of 3:121:11 into 3:122:1 (65-66). A last word carries no stop-only rule (madd ʿāriḍ, the hamzah
  at a stop) and has no stop forms in the view. The words before the page are context, not drawn. Only a sūrah's last
  word is read at its stop, and a page that opens a sūrah begins fresh: nothing joins across two sūrahs
  (`page_span`). Ḥafṣ's reading the view compares with is read over the same span with the same stop (`hafs_read`).

Changed from schema 4 (schema 5): `farsh` is set only where the reading is marked (above; schema 4 set it on every
farsh place, 680-1,150 words a rāwī in sūrahs 1-15 whose text is Ḥafṣ's), and `diff` is new. Every other key is as
under schema 4.

Changed from schema 3 (schema 4): the `ruku` field only; every other key of every view is as under schema 3 (proven
by `python3 -m render.ruku_marks prove-views`, which compares two exports).

Changed from schema 2 (schema 3): the ḥizb sign is a line item ("hizb"); the sajdah sign is out of `text` / `hafs`
into `sajdah`, per the rāwī's print; `overline` on the words under the sajdah line; `signs` names the print. Where the
rāwī's print has the spine's sajdah places (Ḥafṣ, Shuʿbah, al-Bazzī, Qunbul, al-Dūrī, al-Sūsī and the twelve with no
print), every word is drawn as under schema 2 (`drawn` gives the same text: proven by `python3 -m render.marks
prove-views`, which compares two exports); the only new runs are the ḥizb signs.

Changed from schema 1: the pause signs were inside a word's `text` (and `hafs`), and `marks` and `dot` indexed that
text. Schema 2 takes the sign out into `pause`; `marks` and `dot` index the text without it; `hafs` is given when the
texts differ without their signs. Drawn as `drawn` gives back, every page is the same draw list as under schema 1.
Not in the view yet: the basmalah between sūrahs per rāwī. Since schema 2 was first written,
the āyah ends follow each rāwī's count (above): `ayah_count` and the "ayah" items' places and numbers changed, their
shape and meaning did not, so the schema stays 2.

No Kūfī āyah crosses a page in this muṣḥaf (render.lines proves it); a page cut mid-āyah (tests, another layout) is read as
whole āyahs (the API reads no less) and cut to the page's words here.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import re
import time
from functools import lru_cache
from pathlib import Path

from mushaf_model.api import Mushaf, Word
from mushaf_core.paths import BUILD, SOURCES
from mushaf_core.ruwat import RUWAT
from mushaf_core.spine import wid, words
from mushaf_core.text import PAUSE as _PAUSE, clusters

from . import lines as layout_file
from . import marks as signs_file
from . import numbering
from . import ruku_marks

SCHEMA = 5
OUT = BUILD / "page"
LAYOUTS = ("madinah15",)

# Font encoding, not a reading (one code point to one, so cluster and code-point indices still index `text`):
# - the spine keeps KFGQPC v2.0's code points for the open (mutatābiʿ) tanwīn, which DigitalKhatt doesn't map; it has
#   Unicode's open tanwīn (U+08F0-08F2) instead;
# - KFGQPC's imālah sign U+06EA (مَجۡر۪ىٰهَا 11:41:6) is DigitalKhatt's U+065C (checks.kfgqpc.norm treats them alike);
# - KFGQPC puts U+06E4 on each word under the sajdah overline (27 words, the 15 sajdah places); the font has no glyph
#   for it and DigitalKhatt writes nothing there (it draws the line itself): mapped to U+034F, which draws nothing.
#   The line is drawn by the renderer over the words the view marks `overline` (render.marks, per rāwī's print); the
#   code point stays in `text` so the words shape as before;
# - KFGQPC writes the round zero (a letter written and never read: the wāw of أُولَٰٓئِكَ, the plural's alif, the rasm's
#   letters a wajh does not read, 9:19 and 10:16) as U+0652; DigitalKhatt draws U+0652 as its sukūn (U+06E1's outline)
#   and has the round zero at U+06DF (ruled 2026-12-05, "The rasm's marks" in docs/decisions.md). No text the engine
#   makes has U+06DF of its own (2026-12-05: all twenty ruwāt over the packs' pages and the exported views), so the
#   two do not meet. The oval zero (U+06E0, أَنَا۠) is the font's own and stays.
FONT_MAP = str.maketrans({"\u0657": "\u08f0", "\u065e": "\u08f1", "\u0656": "\u08f2",
                          "\u06ea": "\u065c", "\u06e4": "\u034f", "\u0652": "\u06df"})
# An eased hamzah on a yāʾ seat: a bare seat with the dot under it, as KFGQPC (Ibn Kathīr, Abū ʿAmr) and the printed muṣḥafs
# draw it (the font sets U+06EC on the baseline, over the next letter). web/src/shape.ts `easedYa`, the same rule.
EASED_YA = re.compile("[\u064a\u0649][\u064b-\u065f\u0670\u06d6-\u06ed]*\u06ec")
FONT = SOURCES / "digitalkhatt/digitalkhatt-js/hb-madina.otf"     # checks.sheets.render.DK
# the standalone tas-hīl dot letter: checks.sheets.render._DOT_LETTER (tests check they are the same)
DOT_LETTER = re.compile("\u0640[\u064b-\u065f\u0670\u06d6-\u06ed]*\u06ec[\u064b-\u065f\u0670\u06d6-\u06ed]*")
AR_DIGITS = str.maketrans("0123456789", "٠١٢٣٤٥٦٧٨٩")
# The pause signs (the small waqf marks over a word's end, U+06D6-06DB): mushaf_core.text.PAUSE without the ḥizb sign U+06DE
# and the sajdah sign U+06E9, which stay in `text` (schema 2 does not take them out yet).
PAUSE_SIGNS = frozenset(_PAUSE) - {"\u06de", "\u06e9"}
HIZB_SIGN, SAJDAH_SIGN = "\u06de", "\u06e9"


def font_text(text: str) -> str:
    """`text` as given to the font, one code point to one: the eased yāʾ seat, then FONT_MAP."""
    return EASED_YA.sub(lambda m: "\u0649" + m[0][1:].replace("\u06ec", "\u065c", 1), text).translate(FONT_MAP)


def ayah_text(n: int) -> str:
    """The āyah-end string: U+06DD and the number in Arabic-Indic digits."""
    return "\u06dd" + str(n).translate(AR_DIGITS)


@lru_cache(maxsize=1)
def font_block() -> dict:
    return {"file": FONT.name, "sha256": hashlib.sha256(FONT.read_bytes()).hexdigest(),
            "map": {f"U+{k:04X}": f"U+{ord(v):04X}" for k, v in sorted(FONT_MAP.items())}}


@lru_cache(maxsize=1)
def surah_names() -> dict[int, str]:
    """Sūrah → its Arabic name in KFGQPC's Ḥafṣ data ({} when the file is absent)."""
    f = SOURCES / "kfgqpc/mirror/hafs/hafsData_v18.json"
    if not f.exists():
        return {}
    return {int(x["sora"]): x["sora_name_ar"] for x in json.loads(f.read_text(encoding="utf-8"))}


@lru_cache(maxsize=1)
def basmalah_text() -> str:
    return " ".join(t for w, t in words().items() if wid(w)[:2] == (1, 1))


def dot_ranges(text: str) -> list[list[int]]:
    """[start, end) code-point ranges of the standalone tas-hīl dot letter in `text`."""
    return [[m.start(), m.end()] for m in DOT_LETTER.finditer(text)]


def split_pause(text: str | None) -> tuple[str | None, dict | None]:
    """(`text` without its pause sign, {"mark", "at"} or None): `at` is the code-point index in the returned text where
    the sign stood (len(text) when it ends the word). A word has at most one (the spine has 4,272, each its word's last
    code point; the engine may put a ṣilah letter after it)."""
    if text is None:
        return None, None
    at = [k for k, c in enumerate(text) if c in PAUSE_SIGNS]
    if not at:
        return text, None
    if len(at) > 1:
        raise ValueError(f"two pause signs in {text!r}")
    q = at[0]
    return text[:q] + text[q + 1:], {"mark": text[q], "at": q}


def sajdah_out(it: dict, has: bool) -> dict:
    """A word item (pause already out) → the sajdah sign out of `text` and `hafs`; `sajdah`: the code-point index of the
    bare drawn text (`text`, else `hafs`) where the sign stands, when the rāwī's print has a sajdah at the word (at the
    sign's place in the engine's text, else at the word's end). `pause.at`, `marks` and `dot` follow the text without
    it."""
    def strip(t):
        return (None, None) if t is None else (t.replace(SAJDAH_SIGN, ""), t.find(SAJDAH_SIGN) if SAJDAH_SIGN in t else None)

    text, q = strip(it.get("text"))
    if q is not None:
        if it["text"].count(SAJDAH_SIGN) > 1:
            raise ValueError(f"{it['slot']}: two sajdah signs")
        it["text"] = text
        for m in it.get("marks", []):
            m["cp"] = _without(m["cp"], q, f"{it['slot']} mark")
        if "dot" in it:
            it["dot"] = _without(it["dot"], q, f"{it['slot']} dot")
    hq = None
    if it.get("hafs") is not None:
        it["hafs"], hq = strip(it["hafs"])
    at = q if it.get("text") is not None else hq
    for src in ([q] if it.get("text") is not None else [hq]):
        if src is not None and it.get("pause") and it["pause"]["at"] > src:
            it["pause"]["at"] -= 1
    if has:
        drawn_bare = it["text"] if it.get("text") is not None else it.get("hafs")
        if drawn_bare is not None:
            out = {}
            for k, v in it.items():   # `sajdah` beside `text` / `pause`, for reading the JSON
                out[k] = v
            out["sajdah"] = at if at is not None else len(drawn_bare)
            return out
    return it


def _without(ranges: list[list[int]], q: int, what: str) -> list[list[int]]:
    """[start, end) ranges into a text → into the text without its code point `q`. A range never starts or ends at the
    sign (the sign is a mark of the letter before it: a cluster, or the dot letter's greedy marks, ends after it)."""
    out = []
    for a, b in ranges:
        if a == q or b == q:
            raise ValueError(f"{what} range {[a, b]} starts or ends at the pause sign {q}")
        out.append([a - (a > q), b - (b > q)])
    return out


def pause_out(it: dict, hafs_text: str | None) -> dict:
    """A schema-1 word item → schema 2: the pause sign out of `text` (into `pause`; `marks` and `dot` follow the text
    without it) and out of `hafs`; when the word has no text, `pause` is Ḥafṣ's (the text drawn)."""
    text, pause = split_pause(it["text"])
    if pause:
        q = pause["at"]
        it["text"] = text
        for m in it.get("marks", []):
            m["cp"] = _without(m["cp"], q, f"{it['slot']} mark")
        if "dot" in it:
            it["dot"] = _without(it["dot"], q, f"{it['slot']} dot")
    if "hafs" in it:
        it["hafs"], hp = split_pause(it["hafs"])
        if it["text"] is None:
            pause = hp
    elif it["text"] is None and hafs_text is not None:
        pause = split_pause(hafs_text)[1]
    if pause:
        out = {}
        for k, v in it.items():   # `pause` beside `text`, for reading the JSON
            out[k] = v
            if k == "text":
                out["pause"] = pause
        return out
    return it


def drawn_item(it: dict) -> dict:
    """A schema-3 word item as drawn (web/src/layout.ts `drawnItem`): the pause sign and the sajdah sign back in `text`
    (else `hafs`) at `pause.at` and `sajdah` (both index the bare text; at the same index the pause sign comes first),
    and `marks`, `dot` and `diff` indexing that text (an index at or after a sign's place moves by one, so a range ending at it,
    over the letter the sign sits on, covers it): the schema-1 item."""
    ins = []
    if it.get("pause"):
        ins.append((it["pause"]["at"], 0, it["pause"]["mark"]))
    if it.get("sajdah") is not None:
        ins.append((it["sajdah"], 1, SAJDAH_SIGN))
    if not ins:
        return it
    ins.sort()
    out = {k: v for k, v in it.items() if k not in ("pause", "sajdah")}

    def put(t):
        cps = list(t)
        for n, (q, _, c) in enumerate(ins):
            cps.insert(q + n, c)
        return "".join(cps)

    def mv(rs):
        def f(x):
            return x + sum(1 for q, _, _ in ins if x >= q)
        return [[f(a), f(b)] for a, b in rs]
    if it.get("text") is not None:
        out["text"] = put(it["text"])
        if "marks" in it:
            out["marks"] = [{**m, "cp": mv(m["cp"])} for m in it["marks"]]
        if "dot" in it:
            out["dot"] = mv(it["dot"])
        if "diff" in it:
            out["diff"] = mv(it["diff"])
    elif it.get("hafs") is not None:
        out["hafs"] = put(it["hafs"])
    return out


def bare(text: str | None) -> str | None:
    """A text without its pause and sajdah signs."""
    t = split_pause(text)[0]
    return None if t is None else t.replace(SAJDAH_SIGN, "")


def drawn(it: dict) -> str | None:
    """The text a renderer shapes for a word item: `text` (else `hafs`) with the pause sign back at `pause.at`."""
    d = drawn_item(it)
    return d.get("text") if d.get("text") is not None else d.get("hafs")


def base(slot: str) -> str:
    """An added slot's spine word (9:100:17a → 9:100:17); a spine slot itself."""
    return slot.rstrip("abcdefgh")


def differences(word: Word, hafs: Word | None) -> list:
    """The word's rules whose (category, wajh) Ḥafṣ doesn't have at the same slot."""
    h = {(r.cat, r.chosen) for r in (hafs.rules if hafs else [])}
    return [r for r in word.rules if (r.cat, r.chosen) not in h]


def is_farsh(w: Word) -> bool:
    """A farsh place for this rāwī (a non-base farsh option, or a text not Ḥafṣ's): the books have an entry. Whether the
    view marks it is `farsh_mark`'s call."""
    return any(not o["base"] for o in w.farsh) or w.source != "hafs"


def diff_ranges(text: str, hafs: str) -> list[list[int]]:
    """[start, end) code-point ranges of `text` where it differs from `hafs`, compared cluster by cluster
    (mushaf_core.text.clusters: a letter and its marks; a mark changed changes the letter). A letter Ḥafṣ has and
    `text` lacks colours the letter before the gap (the first letter when the gap opens the word). Where the
    comparison is not clean (fewer than half of the longer word's letters match) the whole word."""
    from difflib import SequenceMatcher
    ct, ch = clusters(text), clusters(hafs)
    off = [0]
    for c in ct:
        off.append(off[-1] + len(c))
    sm = SequenceMatcher(None, ct, ch, autojunk=False)
    same = sum(b.size for b in sm.get_matching_blocks())
    if not ct or 2 * same < max(len(ct), len(ch)):
        return [[0, len(text)]] if text else []
    ks = set()
    for op, i1, i2, _, _ in sm.get_opcodes():
        if op in ("replace", "delete"):        # letters of `text` that Ḥafṣ writes otherwise or not at all
            ks.update(range(i1, i2))
        elif op == "insert":                   # Ḥafṣ's letters missing from `text`
            ks.add(max(i1 - 1, 0))
    out: list[list[int]] = []
    for k in sorted(ks):
        a, b = off[k], off[k + 1]
        if out and out[-1][1] == a:
            out[-1][1] = b
        else:
            out.append([a, b])
    return out


def _minus(rs: list[list[int]], cover: set[int]) -> list[list[int]]:
    """Ranges with the code points in `cover` taken out."""
    out: list[list[int]] = []
    for a, b in rs:
        for k in range(a, b):
            if k in cover:
                continue
            if out and out[-1][1] == k:
                out[-1][1] = k + 1
            else:
                out.append([k, k + 1])
    return out


def farsh_mark(it: dict, khulf: bool, differs: set[int]) -> dict:
    """On a farsh place's word item (pause and sajdah signs out): `farsh` and `diff` where the reading is marked.

    The difference from Ḥafṣ is what is marked, not the books' entry: `diff` are the ranges of `text` that differ from
    `hafs` (`diff_ranges`) less the letters a differing rule already colours (`marks` of a rule in `differs`); `farsh`
    is set where `diff` is not empty, where the rāwī reads a word Ḥafṣ does not (`added`) or has no written text, or
    where he has a khulf at the slot (more than one farsh text: a `farsh:` choice), even when the text read equals
    Ḥafṣ's. A farsh entry whose reading here is Ḥafṣ's text gets neither."""
    text = it.get("text")
    diff: list[list[int]] = []
    if text is not None and (it.get("added") or it.get("hafs") is not None):
        rs = [[0, len(text)]] if it.get("added") else diff_ranges(text, it["hafs"])
        cover = {k for mk in it.get("marks", []) if mk["rule"] in differs for a, b in mk["cp"] for k in range(a, b)}
        diff = _minus(rs, cover)
    if diff or text is None or it.get("added") or khulf:
        it["farsh"] = True
    if diff:
        it["diff"] = diff
    return it


# --- the page's words ---------------------------------------------------------------------------

@lru_cache(maxsize=1)
def _order() -> tuple[list[str], dict[str, int]]:
    order = list(words())
    return order, {w: k for k, w in enumerate(order)}


def page_lines(page: int, layout: str = "madinah15") -> list:
    """The page's lines from data/layout/madinah15.json: a text line as a row {"type": "text", "words": [spine ids]
    [, "width"]}, a header or basmalah as its row."""
    if layout not in LAYOUTS:
        raise ValueError(f"unknown layout {layout!r}; one of {LAYOUTS}")
    order, pos = _order()
    out = []
    for r in layout_file.page_rows(page):
        if r["type"] == "text":
            row = {"type": "text", "words": order[pos[r["first"]]:pos[r["last"]] + 1]}
            if "width" in r:
                row["width"] = r["width"]
            out.append(row)
        else:
            out.append(dict(r))
    return out


def rows(lines: list) -> list[dict]:
    """Lines as rows: a bare list of spine ids is a text line."""
    return [{"type": "text", "words": list(x)} if isinstance(x, (list, tuple)) else x for x in lines]


def text_words(lines: list) -> list[list[str]]:
    return [r["words"] for r in rows(lines) if r["type"] == "text"]


def covering_ref(lines: list) -> str:
    """The whole āyahs that cover the text lines, as an API reference (the API reads no less than an āyah)."""
    tl = text_words(lines)
    s1, a1, _ = wid(tl[0][0])
    s2, a2, _ = wid(tl[-1][-1])
    return f"{s1}:{a1}-{s2}:{a2}"


def ref_last(lines: list) -> str:
    """The last spine word of `covering_ref(lines)`: the word the API reads with a stop by default."""
    order, pos = _order()
    last = text_words(lines)[-1][-1]
    i = pos[last]
    while i + 1 < len(order) and wid(order[i + 1])[:2] == wid(last)[:2]:
        i += 1
    return order[i]


def page_span(rawi: str, lines: list) -> tuple[str, bool | None]:
    """(ref, stop): how the page is read for `rawi` (Mushaf.read's `ref` and `stop`). A page end is read as any verse end
    inside a page is (ruled 2026-12-12): in waṣl, the last word joined to the first word of the next page, and the
    first word of a page read after the last word of the page before. Nothing joins across two sūrahs, and a sūrah's
    last word is read at its stop, as the model reads it.

    - `ref`: the covering āyahs (`covering_ref`), begun one āyah earlier while the page's first word is not its sūrah's
      first. The words before the page are context only: the view keeps the page's words, and a rule of an earlier word
      only where its letters land on the page (`off_page`: Khalaf ʿan Ḥamzah's idghām of a tanwīn on 67:13:1, al-Sūsī's
      idghām kabīr of 24:36:14 on 24:37:1). A page cut mid-āyah (tests, another layout) begins at its āyah's start.
    - `stop`: False where a word of the same sūrah follows the covering āyahs: the last word is read in waṣl into the
      next page's first word, which the API reads as context and does not return. None, the API's default (a stop on
      the last word), where the last āyah ends the sūrah. The same for every rāwī (`page_stop`), whatever his count."""
    order, pos = _order()
    first = text_words(lines)[0][0]
    i = pos[first]

    def ayah_start(k: int) -> int:
        while k > 0 and wid(order[k - 1])[:2] == wid(order[k])[:2]:
            k -= 1
        return k

    i = ayah_start(i)
    if i > 0 and wid(order[i - 1])[0] == wid(order[i])[0] and pos[first] == i:
        i = ayah_start(i - 1)
    s1, a1, _ = wid(order[i])
    s2, a2, _ = wid(text_words(lines)[-1][-1])
    return f"{s1}:{a1}-{s2}:{a2}", page_stop(rawi, lines)


def page_stop(rawi: str, lines: list) -> bool | None:
    """`page_span`'s stop: False (read on into the next word) unless the page's last āyah ends its sūrah, then None."""
    order, pos = _order()
    i = pos[ref_last(lines)]
    return False if i + 1 < len(order) and wid(order[i + 1])[0] == wid(order[i])[0] else None


def hafs_read(m: Mushaf, rawi: str, lines: list, *, marks: bool = False) -> list[Word]:
    """Ḥafṣ's default reading over `rawi`'s span of the page (`page_span`), with the same stop: what `view` compares the
    rāwī's words with (a rule differs from Ḥafṣ only where Ḥafṣ, read the same way, lacks it)."""
    ref, stop = page_span(rawi, lines)
    return m.read("hafs", ref, stop=stop, marks=marks)


def _check_read(ws: list[Word], ref: str, stop: bool | None, what: str):
    """A read passed to `view` must be of the page's span (`page_span`): its first word the ref's, a stop on its last
    word exactly when `stop` is not False."""
    s1, a1 = (int(x) for x in ref.split("-")[0].split(":"))
    if not ws or wid(base(ws[0].slot))[:2] != (s1, a1) or any(w.stop for w in ws) != (stop is not False):
        raise ValueError(f"{what} is not a read of {ref} with stop={stop}")

def _ranges(text: str, ks: list[int]) -> tuple[list[list[int]], list[int]]:
    """Cluster indices of `text` → merged [start, end) code-point ranges, and the indices out of range."""
    cls = clusters(text)
    off = [0]
    for c in cls:
        off.append(off[-1] + len(c))
    out, bad = [], []
    for k in sorted(set(ks)):
        if not 0 <= k < len(cls):
            bad.append(k)
            continue
        s, e = off[k], off[k + 1]
        if out and out[-1][1] == s:
            out[-1][1] = e
        else:
            out.append([s, e])
    return out, bad


def view(m: Mushaf, rawi: str, lines: list, *, page: int | None = None, layout: str = "madinah15",
         choice: dict | None = None, hafs: list[Word] | None = None, words: list[Word] | None = None) -> dict:
    """The page view of `lines` (rows as page_lines gives them, or bare lists of spine word ids for text lines) for
    `rawi`. `hafs` / `words`: the reads of the page's span for `rawi` (`page_span`: Ḥafṣ's default, `hafs_read`, and
    the rāwī's with marks) when the caller has them; a read of another span raises ValueError."""
    ref, stop = page_span(rawi, lines)
    choice = dict(choice or {})
    if words is None:
        words = m.read(rawi, ref, choice or None, stop=stop, marks=True)
    _check_read(words, ref, stop, f"{rawi}'s words")
    if hafs is None:
        hafs = words if rawi == "hafs" and not choice else m.read("hafs", ref, stop=stop)
    _check_read(hafs, ref, stop, "Ḥafṣ's read")
    on_page = [b for ln in text_words(lines) for b in ln]
    page_set = set(on_page)
    hafs_by = {w.slot: w for w in hafs}
    by_base: dict[str, list[Word]] = {}
    for w in words:
        by_base.setdefault(base(w.slot), []).append(w)
    here = {w.slot: w for w in words if base(w.slot) in page_set}
    ends = numbering.numbers(rawi)   # slot → the rāwī's verse number of the verse ending after it
    sig = signs_file.signs(rawi)     # his print's ḥizb, sajdah and overline places (render.marks)

    # rules: every rule of a page word, and a rule of a word off the page whose letters land on it
    rules, notes, marks = [], [], {}   # marks: slot → [{"rule", "cp"}]
    for w in words:
        own = w.slot in here
        hw = hafs_by.get(w.slot)
        diff = {id(r) for r in differences(w, hw)}
        for r in w.rules:
            targets = [a for a in (r.at or []) if a["clusters"]]
            if not own and not any(a["slot"] in here for a in targets):
                continue
            rid = len(rules) + 1
            placed = False
            for a in targets:
                tw = here.get(a["slot"])
                if tw is None:
                    notes.append({"kind": "mark_off_page", "rule": rid, "slot": a["slot"]})
                    continue
                if tw.text is None:
                    notes.append({"kind": "mark_on_word_without_text", "rule": rid, "slot": a["slot"]})
                    continue
                cp, bad = _ranges(tw.text, a["clusters"])
                if bad:
                    notes.append({"kind": "mark_cluster_out_of_range", "rule": rid, "slot": a["slot"], "clusters": bad})
                # a stop word in its waqf form (tw.waqf) needs no note: since the API thaw of 2026-12-03 (B) `Rule.at`
                # indexes the waqf form (the model's records); a cluster past it is still caught above
                if cp:
                    marks.setdefault(a["slot"], []).append({"rule": rid, "cp": cp})
                    placed = True
            row = {"id": rid, "cat": r.cat, "wajh": r.chosen, "slot": w.slot, "differs": id(r) in diff,
                   "text_visible": r.text_visible, "placed": placed}
            if not own:
                row["off_page"] = True
            rules.append(row)

    bars: dict[str, list[int]] = {}
    for row in rules:
        if row["differs"] and not row["placed"] and not row.get("off_page"):
            bars.setdefault(row["slot"], []).append(row["id"])

    differ_ids = {row["id"] for row in rules if row["differs"]}
    out_lines = []
    names = surah_names()
    for n, r in enumerate(rows(lines), 1):
        if r["type"] == "surah_header":
            row = {"n": n, "type": "surah_header", "surah": r["surah"]}
            if r["surah"] in names:
                row["name"] = names[r["surah"]]
            out_lines.append(row)
            continue
        if r["type"] == "basmalah":
            row = {"n": n, "type": "basmalah", "surah": r["surah"], "text": basmalah_text()}
            if "width" in r:
                row["width"] = r["width"]
            out_lines.append(row)
            continue
        items = []
        for b in r["words"]:
            if b in sig["hizb"]:
                items.append({"t": "hizb", "slot": b, "text": HIZB_SIGN})
            ws = by_base.get(b, [])
            if not any(w.slot == b for w in ws):
                items.append({"t": "empty", "slot": b, "hafs": bare(hafs_by[b].text) if b in hafs_by else None})
            for w in ws:
                it = {"t": "word", "slot": w.slot, "text": w.text}
                h = hafs_by.get(w.slot)
                if h is None:
                    it["added"] = True
                elif split_pause(h.text)[0] != split_pause(w.text)[0]:
                    it["hafs"] = h.text
                farsh_place = is_farsh(w)
                if w.slot in marks:
                    it["marks"] = marks[w.slot]
                if w.slot in bars:
                    it["bars"] = bars[w.slot]
                if w.text is not None and DOT_LETTER.search(w.text):
                    it["dot"] = dot_ranges(w.text)
                if w.slot in sig["overline"]:
                    it["overline"] = True
                it = sajdah_out(pause_out(it, h.text if h is not None else None), w.slot in sig["sajdah"])
                if farsh_place:
                    farsh_mark(it, khulf=len(m.farsh_texts(rawi, w.slot)) > 1, differs=differ_ids)
                items.append(it)
            if b in ends:
                n_ = ends[b]
                items.append({"t": "ayah", "n": n_, "slot": b, "text": ayah_text(n_)})
        line = {"n": n, "type": "text"}
        if "width" in r:
            line["width"] = r["width"]
        line["items"] = items
        out_lines.append(line)

    return {"schema": SCHEMA, "rawi": rawi, "layout": layout, "page": page,
            "ref": f"{on_page[0]}-{on_page[-1]}", "ayah_count": numbering.count(rawi),
            "choice": {k: choice[k] for k in sorted(choice)}, "font": font_block(),
            "signs": signs_file.source(rawi), "ruku": ruku_marks.view_field(on_page),
            "lines": out_lines, "rules": rules, "notes": notes}


def page_view(m: Mushaf, rawi: str, page: int, layout: str = "madinah15", choice: dict | None = None, *,
              lines: list | None = None, hafs: list[Word] | None = None) -> dict:
    """The page view of `page` for `rawi` (see the module's docstring). `lines`: the page's rows when already known."""
    lines = lines or page_lines(page, layout)
    return view(m, rawi, lines, page=page, layout=layout, choice=choice, hafs=hafs)


def dumps(v: dict) -> str:
    return json.dumps(v, ensure_ascii=False, indent=1) + "\n"


def page_words(v: dict) -> list[dict]:
    return [it for ln in v["lines"] for it in ln.get("items", []) if it["t"] == "word"]


KASHIDA_ALIF = re.compile("\u0640\u0670")


def kashida_alif(raw, small_ya: int, text: str) -> list[dict]:
    """The glyphs of `text` (`raw`: text → [{g, cl, ax, dx, dy}], the font alone), a tatweel directly under a dagger alif
    drawn as a stretched joint, as web/src/shape.ts `withKashidaAlif` does (the same rule: its docstring has the reasons).
    The font ligates U+0640 U+0670 into the dagger alif alone and shapes the letter before plain; with U+06E7 in the dagger
    alif's place it takes its long form, its marks carried with it. So `text` is shaped that way and the dagger alif's
    glyph, as the plain shaping sets it, put on the small yāʾ's place, moved by what its base moved (advance, offset,
    rise). Where the font gives no such pair of shapings the plain shaping stays."""
    plain = raw(text)
    at = [m.start() for m in KASHIDA_ALIF.finditer(text)]
    if not at:
        return plain
    kash = raw("".join("\u06e7" if i - 1 in at else c for i, c in enumerate(text)))
    if len(kash) != len(plain):
        return plain
    out = list(kash)

    def base(gs: list[dict], k: int):
        return next((g for g in gs[k + 1:] if g["ax"] > 0), None)

    for i in at:
        k = next((n for n, g in enumerate(plain) if g["cl"] == i and g["ax"] == 0), -1)
        if k < 0 or kash[k]["cl"] != i or kash[k]["g"] != small_ya:
            return plain
        b0, b1 = base(plain, k), base(kash, k)
        if b0 is None or b1 is None or b1["ax"] <= b0["ax"]:
            return plain
        out[k] = {**plain[k], "dx": plain[k]["dx"] + (b1["ax"] - b0["ax"]) + (b1["dx"] - b0["dx"]),
                  "dy": plain[k]["dy"] + (b1["dy"] - b0["dy"])}
    return out


# --- the shaping dump ---------------------------------------------------------------------------

def shape_dump(views: dict[str, dict]) -> dict[str, dict]:
    """rāwī → HarfBuzz's plain shaping (hb-madina.otf, no features) of every distinct run text on the page, after
    FONT_MAP, a tatweel under a dagger alif drawn as a stretched joint (`kashida_alif`): the words (`slots`: their slots), the āyah ends (`slots`: "ayah:" + the slot it follows) and the
    basmalah's words (`slots`: ["basmalah"]). The raw mapped text is shaped: checks.sheets.render's ZWNJ wrapping of
    the tas-hīl dot letter is not applied, and the words that have that letter are listed under `dot_letter`."""
    import uharfbuzz as hb

    font_bytes = FONT.read_bytes()
    font = hb.Font(hb.Face(hb.Blob(font_bytes)))
    meta = {"file": FONT.name, "sha256": hashlib.sha256(font_bytes).hexdigest(), "upem": font.face.upem}
    fmap = font_block()["map"]

    def raw(text: str) -> list[dict]:
        buf = hb.Buffer()
        buf.add_str(text)
        buf.guess_segment_properties()
        buf.cluster_level = hb.BufferClusterLevel.MONOTONE_CHARACTERS
        hb.shape(font, buf, {})
        return [{"g": i.codepoint, "cl": i.cluster, "ax": p.x_advance, "dx": p.x_offset, "dy": p.y_offset}
                for i, p in zip(buf.glyph_infos, buf.glyph_positions)]

    def shape(text: str) -> dict:
        gl = kashida_alif(raw, font.get_nominal_glyph(0x06E7), text)
        return {"glyphs": gl, "advance": sum(g["ax"] for g in gl)}

    out = {}
    for rawi, v in views.items():
        seen: dict[str, dict] = {}
        dot = []

        def add(text: str, slot: str):
            if text not in seen:
                mapped = font_text(text)
                seen[text] = {"text": text, "shaped": mapped, "slots": [], **shape(mapped)}
            seen[text]["slots"].append(slot)

        for ln in v["lines"]:
            if ln["type"] == "basmalah":
                for t in ln["text"].split(" "):
                    add(t, "basmalah")
            for it in ln.get("items", []):
                if it["t"] == "ayah":
                    add(it["text"], "ayah:" + it["slot"])
                if it["t"] == "hizb":
                    add(it["text"], "hizb:" + it["slot"])
                if it["t"] != "word":
                    continue
                text = drawn(it)   # the text with its pause sign: what a renderer shapes
                if text is None:
                    continue
                add(text, it["slot"])
                if DOT_LETTER.search(text):
                    dot.append({"slot": it["slot"], "text": text})
        out[rawi] = {"schema": SCHEMA, "rawi": rawi, "layout": v["layout"], "page": v["page"],
                     "font": meta, "uharfbuzz": hb.__version__, "harfbuzz": hb.version_string(),
                     "shaping": {"features": {}, "cluster_level": "MONOTONE_CHARACTERS",
                                 "segment": "guess_segment_properties", "cl": "code-point index into `shaped`"},
                     "font_map": fmap, "dot_letter": dot, "words": list(seen.values())}
    return out


# --- export -------------------------------------------------------------------------------------

def census(v: dict) -> dict:
    """What a page view holds that a reader of the export should know about: notes by kind, words with no text."""
    nulls = [it["slot"] for it in page_words(v) if it["text"] is None]
    kinds: dict[str, int] = {}
    for n in v["notes"]:
        kinds[n["kind"]] = kinds.get(n["kind"], 0) + 1
    return {"notes": kinds, "text_null": nulls}


def export(pages: list[int], ruwat: list[str], layout: str = "madinah15", shape: bool = False,
           minify: bool = False) -> dict:
    """Write the views (and shape dumps); returns a summary: files, bytes, seconds, and per page the errors and the
    census of pages with notes or null texts."""
    from mushaf_model.api import Mushaf
    m = Mushaf()
    t0 = time.time()
    summary = {"pages": len(pages), "ruwat": ruwat, "files": 0, "bytes": {"views": 0, "shape": 0},
               "errors": [], "census": []}
    dv, ds = OUT / layout, OUT / "shape"
    dv.mkdir(parents=True, exist_ok=True)
    if shape:
        ds.mkdir(parents=True, exist_ok=True)

    def write(f: Path, v: dict, key: str):
        txt = json.dumps(v, ensure_ascii=False, separators=(",", ":")) + "\n" if minify else dumps(v)
        f.write_text(txt, encoding="utf-8")
        summary["files"] += 1
        summary["bytes"][key] += f.stat().st_size

    for p in pages:
        try:
            lines = page_lines(p, layout)
            href, hstop = page_span("hafs", lines)
            hafs = m.read("hafs", href, stop=hstop, marks=True)
        except Exception as e:   # noqa: BLE001 - reported, not hidden
            summary["errors"].append({"page": p, "rawi": "*", "error": f"{type(e).__name__}: {e}"})
            continue
        views = {}
        for r in ruwat:
            try:
                h = hafs if page_span(r, lines) == page_span("hafs", lines) else hafs_read(m, r, lines)
                views[r] = view(m, r, lines, page=p, layout=layout, hafs=h, words=hafs if r == "hafs" else None)
            except Exception as e:   # noqa: BLE001
                summary["errors"].append({"page": p, "rawi": r, "error": f"{type(e).__name__}: {e}"})
        for r, v in views.items():
            write(dv / f"{r}_p{p:03}.json", v, "views")
            c = census(v)
            if c["notes"] or c["text_null"]:
                summary["census"].append({"page": p, "rawi": r, **c})
        if shape and views:
            for r, v in shape_dump(views).items():
                write(ds / f"{r}_p{p:03}.json", v, "shape")
    summary["seconds"] = round(time.time() - t0, 1)
    return summary


def parse_pages(specs: list[str]) -> list[int]:
    """["3", "19", "1-49"] → sorted page numbers."""
    out = set()
    for x in specs:
        a, _, b = x.partition("-")
        out.update(range(int(a), int(b or a) + 1))
    bad = [p for p in out if not 1 <= p <= 604]
    if bad:
        raise ValueError(f"pages out of 1-604: {sorted(bad)[:5]}")
    return sorted(out)


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--page", nargs="+", default=[], help="page numbers (also A-B)")
    ap.add_argument("--pages", default=None, metavar="A-B", help="a range of pages, e.g. 1-604")
    ap.add_argument("--ruwat", nargs="+", default=["hafs", "warsh", "susi"])
    ap.add_argument("--all", action="store_true", help="all twenty ruwāt")
    ap.add_argument("--layout", default="madinah15", choices=LAYOUTS)
    ap.add_argument("--shape-dump", action="store_true", help="also write build/page/shape/")
    ap.add_argument("--minify", action="store_true", help="no indentation")
    ap.add_argument("--summary", default=None, help="write the export summary (JSON) here")
    a = ap.parse_args(argv)
    ruwat = list(RUWAT) if a.all else a.ruwat
    bad = [r for r in ruwat if r not in RUWAT]
    if bad:
        ap.error(f"unknown ruwāt {bad}")
    try:
        pages = parse_pages(a.page + ([a.pages] if a.pages else []) or ["19"])
    except ValueError as e:
        ap.error(str(e))
    s = export(pages, ruwat, a.layout, a.shape_dump, a.minify)
    if a.summary:
        Path(a.summary).write_text(json.dumps(s, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    print(f"{s['pages']} pages × {len(ruwat)} ruwāt: {s['files']} files, views {s['bytes']['views']:,} B, "
          f"shape {s['bytes']['shape']:,} B, {s['seconds']} s; errors {len(s['errors'])}, "
          f"views with notes or null texts {len(s['census'])}")
    for e in s["errors"][:20]:
        print("ERROR", e)


if __name__ == "__main__":
    main()
