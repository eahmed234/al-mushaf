"""The page ledgers as a standing check: every ruling read off a page, tested again against the engine as it is now.

    python3 -m checks.ledger [--write [--accept]] [--show N] [--jobs N]   test every ruling, compare with its stored state
    python3 -m checks.ledger --unbuilt [--book idah|wafi]                 the rulings not built, by page
    python3 -m checks.ledger --quick                                      the first file of each book only

`data/ledger/BOOK/*.yaml` has one row for each ruling of al-Īḍāḥ 38-395 and al-Wāfī 40-382, its id (book, `page`, `n`):

    state, reason    what this check last found; written by `--write`, never by hand
    data, engine     the judgement against the page: of the data (`agrees`, `differs`, `missing`, `not_built`, `not_ours`)
                     and of the engine at the places tried (`agrees`, `differs`, `not_checked`)
    ruling           what the page rules, in English; a farsh row says it in `readings`, with the `word` and its `sura`
    places           the words the page names, as sūrah:āyah:word
    engine_checked   what the engine gave there when the row was judged: the expected values
    stop, same_as    the ruling is about a stop or a start; the rows this one repeats

The engine's text at each recorded place is read again (waṣl, at a stop, or by default) and set beside the record:

  * a row judged right whose places still read as recorded is `holds`; one whose text has moved is `differs`. A move may
    be wanted (a later fix): `--write` records it after the maintainer has seen the words;
  * a row judged wrong whose places still read as recorded is `not_built` where the data says so, `differs` otherwise. One
    whose text has moved is `not_testable`: a fix may have built it, and the page, not this check, says whether it is right;
  * `not_ours` rows, and rows with nothing that can be paired with a place, are `not_testable`, each with its reason.

**A stop or a start inside an āyah** is asked with an entry of its own form, which says every form the engine offers there, in
its order, the default first:

    ruways 12:84:4 stopped on → TEXT (ha_sakt)
    duri_abuamr, susi 28:82:7 stopped on → TEXT (whole_word) | TEXT (on_kaf)
    all twenty 17:110:7 started on → TEXT

The word is read as the app's stop data reads it: stopped on, as the last of a passage begun two words before it
in its sūrah (`Mushaf.read`, a run of words); started on, as the first (`Mushaf.starts`). A label in brackets is the
stop form's own (data/labels.yaml, `waqf`) and is compared too: two forms may have the same letters. A list ending
`| …` names the first forms only. An entry of this form that cannot be parsed is an error, not a row left out.

**What is no text of a word** is asked with an entry `RĀWĪS PLACE KIND → ANSWER`, one form a kind (KINDS), each answer in the
engine's order, the first its default; ` | …` at the end where the list names the first only:

    all twenty 1:5:4 ends → sukun+qasr | ishmam+qasr | …         Mushaf.stop_ways, stopped on the word; `sukun` alone: no length
    hafs 101:6:4 ends → sukun (more: ishmam | rawm)              … and what only the second madhhab of the hāʾ allows
    warsh 2 to 3 between → none | sakt | wasl                    Mushaf.between
    hafs 9:1:1 basmalah → no_basmala                             Mushaf.basmalah
    warsh 8:43:8 offers imala_ya_ra → taqlil | fath              Mushaf.choices, of a key this word's own record has
    hafs 77:32:3 ra → tafkhim ; tarqiq                           Mushaf.letters, `;` each letter, `|` its wujūh; also `lam`
    hafs 77:32:3 ra stopped → tafkhim ; tafkhim | tarqiq         … stopped on the word (`ra rawm`: with rawm)
    abul_harith 28:82:7 resumes on_ya_wayka → 28:82:7 TEXT       Mushaf.resumes after that stop; the rest of the word
    warsh 69:19-28 refuses → KEY=VALUE, KEY=VALUE                two choices no reading joins, each of them being offered
    warsh 69:19-28 allows → KEY=VALUE, KEY=VALUE
    warsh 2:94:6 rule badal started lam with badal=tul → qasr    what the word's own record says of the rule: also `stopped`,
    khalaf_an_hamzah 93:11:4 in 93:11-94:1 rule sakt_mafsul with bayn_suratayn=wasl → sakt     … in a longer passage, under
                                                                 choices (`rule waqf stopped`: the name of the stop's form)

`offers KEY → not offered` and `rule KEY → none said` say it is not there. An entry of a kind that cannot be read is an error.

Of the older entries, a word given 'at a stop', '(stop)' or '--stop' is read stopped on, and a list 'waqf [a, b]' beside a
word is compared with the labels offered there; an entry that puts them any other way is left out as before.

The recorded text being what the page says was the reader's judgement, never proved here. Failing: a `holds` that is lost; a stored state that is not the one found, or none (`--write` records it); a book with no
rulings, two rows of one id, a field that is not one of the above. No row holds a book's words (`checks.book_quotes`).
"""
from __future__ import annotations

import argparse
import json
import os
import re
import sys
import unicodedata
from collections import Counter
from itertools import groupby
from pathlib import Path

import yaml

from mushaf_core.paths import DATA

LEDGER = DATA / "ledger"
BOOKS = ("idah", "wafi", "idah_farsh", "wafi_farsh")   # the ledgers: a directory of data/ledger each
STATES = ("holds", "differs", "not_built", "not_testable")
FIELDS = ("page", "n", "state", "reason", "data", "engine", "stop", "same_as", "sura", "word", "ruling", "places",
          "readings", "engine_checked")   # a row's, in the order it is written
NEEDED = ("page", "n", "data", "engine")

RAWI = ("qalun|warsh|bazzi|qunbul|duri_abuamr|susi|hisham|ibn_dhakwan|shuba|hafs|khalaf_an_hamzah|khallad|abul_harith|"
        "duri_kisai|ibn_wardan|ibn_jammaz|ruways|rawh|ishaq|idris")
ALL_TWENTY = RAWI.split("|")
_AR = "[\u0600-\u06ff\u0750-\u077f\u0870-\u08ff\ufb50-\ufdff\ufe70-\ufeff]"
_RUN = f"{_AR}+(?:[ ]{_AR}+)*"
_TOKEN = re.compile(
    rf"(?P<rawi>\b(?:{RAWI})\b)"
    rf"|(?P<guil>«(?P<g>[^»]*)»)"
    rf"|(?P<arrow>→\s*(?P<a>{_RUN}))"
    rf"|(?P<slot>\b(?P<s>\d+:\d+:\d+)\b(?:[ ]+(?P<sr>{_RUN}))?)"
    rf"|(?P<aya>\b(?P<y>\d+:\d+)\b(?!:))"
    rf"|(?P<cut>;|→(?!\s*{_AR}))")
_CUT = re.compile(r"\bchoices?\b|--choice|@=|\bwith\b|\boffered\b|\bor\b")
_CHOICE_HEAD = re.compile(rf"^\s*(?:(?:{RAWI})[ ,]+)+((?:\w+=\w+\s+)+)")


_FORMS = re.compile(rf"^\s*(?P<who>all twenty|(?:{RAWI})(?:\s*,\s*(?:{RAWI}))*)\s+(?P<slot>\d+:\d+:\d+)\s+"
                    rf"(?P<how>stopped|started) on\s*→\s*(?P<forms>.+?)\s*$", re.S)
_FORM = re.compile(rf"^(?P<t>{_RUN})(?:\s*\((?P<lab>[a-z_+]+)\))?$")
_FORMS_SAID = re.compile(r"\b(?:stopped|started) on\s*→")
_WAQF_LIST = re.compile(rf"(?P<who>\b(?:{RAWI})(?:\s*,\s*(?:{RAWI}))*)\s+(?P<slot>\d+:\d+:\d+)\b(?![^\[\]]*\d+:\d+)"
                        r"(?:(?!\bwith\b)[^\[\]×=])*?\bwaqf:?\s*\[(?P<labs>[a-z_+]+(?:\s*,\s*[a-z_+]+)*)\]")
_SAID_STOP = re.compile(r"\d+:\d+:\d+\s*(?:\((?:āyah-final, )?stop(?: form)?\)|at a stop)\s*(?:→|«)")


def _clean(t: str) -> str:
    return unicodedata.normalize("NFC", t.replace("\u200c", "").replace("\u200d", "")).strip()


def parse_forms(entry) -> list[dict]:
    """The tests of an entry of the form 'RĀWĪS S:A:W stopped on → TEXT (label) | TEXT' (or 'started on'), one a rāwī: {rawi,
    slot, how, forms: [(text, label or None)…], more: the list is not whole}. [] for any other entry; ValueError for one that
    says 'stopped on →' and cannot be read, so that a slip is seen."""
    entry = str(entry)
    if not _FORMS_SAID.search(entry):
        return []
    m = _FORMS.match(entry)
    if not m:
        raise ValueError(f"checks.ledger: an entry says 'stopped on' or 'started on' and is not of the form: {entry[:60]!a}")
    parts = [p.strip() for p in m["forms"].split("|")]
    more = len(parts) > 1 and parts[-1] == "…"
    forms = []
    for p in parts[:-1] if more else parts:
        f = _FORM.match(p)
        if not f:
            raise ValueError(f"checks.ledger: {m['slot']}: a form that is not 'TEXT (label)': {p[:60]!a}")
        forms.append((_clean(f["t"]), f["lab"]))
    who = ALL_TWENTY if m["who"] == "all twenty" else re.split(r"\s*,\s*", m["who"])
    return [{"rawi": r, "slot": m["slot"], "how": m["how"], "forms": forms, "more": more} for r in who]


def parse_labels(entry) -> list[dict]:
    """The lists of stop forms an older entry gives by label beside a word, in the order the choice offers them
    ('khallad 2:91:30 --stop → text; waqf [a, b]')."""
    return [{"rawi": r, "slot": m["slot"], "how": "stopped", "forms": [(None, x) for x in re.split(r"\s*,\s*", m["labs"])], "more": False,
             "offered": True}
            for m in _WAQF_LIST.finditer(str(entry)) for r in re.split(r"\s*,\s*", m["who"])]


def parse_entry(entry, places: list[str]) -> list[dict]:
    """The (rāwī, place, text) tests one `engine_checked` entry carries; [] where it carries none that can be paired.

    Entries are free text written by the readers ('ruways 17:2:9 → text (records)', 'hafs «text» 3:15:19',
    'ibn_wardan «a» «b»' with the places in the row, 'hisham, hafs 2:9:6 → text; qalun 2:9:6 → text'). A text is the Arabic
    after an arrow or a slot, or inside «»; it goes with the rāwīs named before it, with the slots beside it, else with the
    row's places by order (as many places as texts), else it is left out. An entry that speaks of a switched choice, of
    'all twenty', or gives two texts for a place ('«a»/«b»') is not asked: its text is not the default reading's alone.
    """
    entry = str(entry)
    choice = {}
    head = _CHOICE_HEAD.match(entry)
    if head:
        choice = dict(kv.split("=", 1) for kv in head[1].split())
        entry = entry[:head.start(1)] + entry[head.end(1):]
    cut = _CUT.search(entry)
    if cut:     # what follows 'choice', 'with', '@=' is another wajh than the default one
        entry = entry[:cut.start()]
    if entry.lstrip().startswith("all twenty") or re.search(r"»\s*/\s*«", entry) or re.search(r"\w=\w|wasl_|\bonly\b", entry):
        return []
    stop = True if "--stop" in entry or _SAID_STOP.search(entry) else None
    items: list[dict] = []          # {"text", "slots", "aya", "rawis"}
    rawis: list[str] = []
    fresh = True                    # the next rāwī named starts a new list
    pending: list[tuple[str, str]] = []
    awaiting = None
    for t in _TOKEN.finditer(entry):
        if t["rawi"] is not None:
            if fresh:
                rawis, fresh = [], False
            rawis.append(t["rawi"])
            continue
        if t["guil"] is not None:
            parts = [_clean(x) for x in re.split(r"\s*(?:…|\.\.\.)\s*", t["g"]) if x.strip()]
            parts = [x for x in parts if re.fullmatch(_RUN, x)]
            for k, x in enumerate(parts):
                it = {"text": x, "rawis": list(rawis), "slots": [s for kind, s in pending if kind == "slot"] if k == 0 else [],
                      "aya": [s for kind, s in pending if kind == "aya"] if k == 0 else []}
                items.append(it)
                awaiting = it if not it["slots"] and not it["aya"] and len(parts) == 1 else None
            pending, fresh = [], True
        elif t["arrow"] is not None:
            items.append({"text": _clean(t["a"]), "rawis": list(rawis), "slots": [s for kind, s in pending if kind == "slot"],
                          "aya": [s for kind, s in pending if kind == "aya"]})
            awaiting, pending, fresh = None, [], True
        elif t["slot"] is not None:
            if t["sr"]:
                items.append({"text": _clean(t["sr"]), "rawis": list(rawis), "slots": [t["s"]], "aya": []})
                awaiting, pending, fresh = None, [], True
            elif awaiting is not None:
                awaiting["slots"].append(t["s"])
            else:
                pending.append(("slot", t["s"]))
        elif t["aya"] is not None:
            pending.append(("aya", t["y"]))
        else:       # a ';' or an arrow with no text: what was pending belongs to nothing
            pending, awaiting, fresh = [], None, True
    loose = [it for it in items if not it["slots"] and not it["aya"]]
    if loose and len(loose) == len(places):
        for it, p in zip(loose, places):
            it["slots"] = [p]
    out = []
    for it in items:
        for r in it["rawis"]:
            for s in it["slots"]:        # (a text given with an āyah only, not a word, is not asked)
                out.append({"rawi": r, "choice": choice, "stop": stop, "text": it["text"], "slot": s})
    return out


_READS: dict = {}


def engine_words(m, rawi: str, aya: str, choice: dict, stop) -> list | None:
    """The engine's words of the āyah as (slot, text), read once per engine (the entry keeps `m` alive, so its id is not reused)."""
    reads = _READS.setdefault(id(m), (m, {}))[1]
    key = (rawi, aya, tuple(sorted(choice.items())), stop)
    if key not in reads:
        try:
            reads[key] = [(w.slot, _clean(w.text)) for w in m.read(rawi, aya, choice=choice or None, stop=stop)]
        except Exception:   # noqa: BLE001  (a choice refused, a rāwī with no such āyah: the test cannot be asked)
            reads[key] = None
    return reads[key]


def _tidy(text: str) -> str:
    """The recorded text with the engine's sign tidy (`checks.farsh_written.fix_signs`: no sukūn on a nūn before an ikhfāʾ
    letter or on a long yāʾ or wāw): a recorded text may carry the sign."""
    from checks.farsh_written import fix_signs
    return fix_signs(text)


# -- what is no text of a word: one form and one question a kind --------------------------------------------------------
_WHO = rf"(?P<who>all twenty|(?:{RAWI})(?:\s*,\s*(?:{RAWI}))*)"
_SLOT, _SPAN = r"\d+:\d+:\d+", r"\d+:\d+(?:-\d+)?(?::\d+)?"
_END = r"(?:sukun|ishmam|rawm)(?:\+(?:qasr|tawassut|ishba|tul))?"
_NAME = r"[a-z][a-z_+]*"
_PICK = r"[a-z_]+(?:[@:]\d+:\d+:\d+)?=[^\s,=]+"


def _list(item: str, sep: str = r"\|") -> str:
    return rf"{item}(?:\s*{sep}\s*{item})*"


# kind → (its place, what may follow its name, its answer)
KINDS = {
    "ends": (_SLOT, "", rf"(?:no ways|{_list(_END)}(?:\s*\|\s*…)?(?:\s*\(more: {_list(_END)}\))?)"),
    "between": (r"\d+ to \d+", "", _list(_NAME)),
    "basmalah": (_SLOT, "", r"(?:basmala|no_basmala)(?:\s*\|\s*(?:basmala|no_basmala))?"),
    "offers": (_SLOT, r"\s+[a-z_]+(?: stopped)?", rf"(?:not offered|{_list(_NAME)}(?:\s*\|\s*…)?)"),
    "ra": (_SLOT, r"(?: stopped| rawm)?", "none|" + _list(_list("(?:tafkhim|tarqiq)"), ";")),
    "lam": (_SLOT, r"(?: stopped| rawm)?", "none|" + _list(_list("(?:taghliz|tarqiq)"), ";")),
    "resumes": (_SLOT, r"(?:\s+[a-z_]+)?", rf"(?:the next word|{_SLOT}(?:\s+{_RUN})?)"),
    "refuses": (_SPAN, "", _list(_PICK, ",")),
    "allows": (_SPAN, "", _list(_PICK, ",")),
    "rule": (rf"{_SLOT}(?: in {_SPAN})?", rf"\s+[a-z_]+(?: stopped| started [a-z_]+)?(?: with {_list(_PICK, ',')})?",
             rf"(?:none said|{_NAME})"),
}
_KIND_SAID = re.compile(rf"\d\s+({'|'.join(KINDS)})\b[^→]*→")
_KIND = {k: re.compile(rf"^\s*{_WHO}\s+(?P<place>{pl})\s+{k}(?P<arg>{arg})\s*→\s*(?P<ans>{ans})\s*$")
         for k, (pl, arg, ans) in KINDS.items()}


def _flat(s: str) -> str:
    return _key(_clean(re.sub(r"\s*([|;,])\s*", r" \1 ", s)))


def parse_kind(entry) -> list[dict]:
    """The tests of an entry 'RĀWĪS PLACE KIND → ANSWER' (KINDS), one a rāwī: {rawi, place, kind, arg, answer}; [] for any
    other entry; ValueError for one that names a kind before its arrow and is not of that kind's form."""
    entry = str(entry)
    said = _KIND_SAID.search(entry)
    if not said:
        return []
    m = _KIND[said[1]].match(entry)
    if not m:
        raise ValueError(f"checks.ledger: an entry of the kind {said[1]!r} is not of its form: {entry[:70]!a}")
    who = ALL_TWENTY if m["who"] == "all twenty" else re.split(r"\s*,\s*", m["who"])
    return [{"rawi": r, "place": m["place"], "kind": said[1], "arg": m["arg"].strip(), "answer": _flat(m["ans"])} for r in who]


def _stop_ref(slot: str) -> str:
    """The āyah up to the word, for a read that stops on it."""
    return ":".join(slot.split(":")[:2]) + ":1-" + slot


def _ends(m, rawi, slot, arg):
    w = m.stop_ways(rawi, _stop_ref(slot))
    if w is None:
        return "no ways"

    def say(pairs):
        return " | ".join(e + (f"+{v}" if v else "") for e, v in pairs)
    return say(w.ways) + (f" (more: {say(w.more)})" if w.more else "")


def _offers(m, rawi, slot, arg):
    from mushaf_model.statements import meta
    key, stop = arg.split()[0], arg.endswith(" stopped")
    ref = _stop_ref(slot) if stop else slot.rsplit(":", 1)[0]
    ch = m.choices(rawi, ref, stop=stop)
    got = ch.get(f"{key}@{slot}")
    if got is None and key in ch:    # (a key of the whole passage: this word's only where its own record has the rule)
        cat = (meta("keys").get(key) or {}).get("cat", key)
        word = next(w for w in m.read(rawi, ref, stop=stop, marks=True) if w.slot == slot)
        if any(r.cat == cat and set(ch[key]) <= set(r.wujuh) for r in word.rules):
            got = ch[key]
    return " | ".join(got) if got else "not offered"


def _sounds(letter: str):
    def ask(m, rawi, slot, arg):
        if arg:
            got = m.letters(rawi, _stop_ref(slot), stop=True, rawm=arg == "rawm")
        else:
            got = m.letters(rawi, slot.rsplit(":", 1)[0], stop=False)
        return " ; ".join(" | ".join(x["values"]) for x in got if x["slot"] == slot and x["letter"] == letter) or "none"
    return ask


def _resumes(m, rawi, slot, arg):
    r = m.resumes(rawi, slot, arg or None)
    return "the next word" if r is None else r["slot"] + (f" {r['text']}" if r["text"] else "")


def _picks(text: str) -> dict:
    return dict(p.split("=") for p in re.split(r"\s*,\s*", text)) if text else {}


def _rule(m, rawi, place, arg):
    said, _, picks = arg.partition(" with ")
    key, how, form = (said.split() + ["", ""])[:3]
    picks, (slot, _, ref) = _picks(picks), place.partition(" in ")
    ayah = slot.rsplit(":", 1)[0]
    if how == "started":
        f = next((f for f in m.starts(rawi, slot) if f["label"] == form), None)
        if f is None:
            return "no such start"
        ws = m.read(rawi, f"{ayah}@{slot}", {**f["choice"], **picks}, stop=False, marks=True)
    elif how == "stopped":
        ws = m.read(rawi, _stop_ref(slot), picks, stop=True, marks=True)
    else:
        ws = m.read(rawi, ref or ayah, picks, stop=False, marks=True)
    w = next(w for w in ws if w.slot == slot)
    got = [w.waqf] if key == "waqf" else [r.chosen for r in w.rules if r.cat == key]
    return got[0] if got and got[0] else "none said"


def _between(m, rawi, place, arg):
    return " | ".join(m.between(rawi, *(int(x) for x in place.split(" to "))))


def _basmalah(m, rawi, slot, arg):
    return " | ".join(m.basmalah(rawi, slot))


_ASK = {"ends": _ends, "between": _between, "basmalah": _basmalah, "offers": _offers, "resumes": _resumes, "rule": _rule,
        "ra": _sounds("ر"), "lam": _sounds("ل")}


def engine_answer(m, rawi: str, place: str, kind: str, arg: str = "") -> str:
    """What the engine says now, written as an entry of the kind has it (`refuses` and `allows` are asked by `joined`)."""
    return _flat(_ASK[kind](m, rawi, place, arg))


def joined(m, rawi: str, ref: str, picks: dict) -> bool:
    """Whether the engine reads the choices together. ValueError where one of them is not offered at all: that proves nothing
    of the two."""
    for k, v in picks.items():
        if v not in (m.choices(rawi, ref, stop=False).get(k) or {}):
            raise ValueError(f"{rawi} {ref}: no {k}={v}")
    try:
        m.read(rawi, ref, picks, stop=False)
    except ValueError:
        return False
    return True


def run_kind(m, t: dict) -> str:
    """'same' where the engine's answer is the recorded one, whole and in order, else 'moved'; 'unasked' where the rāwī has no
    such place, or not one of the choices named."""
    want, kind = t["answer"], t["kind"]
    try:
        if kind in ("refuses", "allows"):
            return "same" if joined(m, t["rawi"], t["place"], _picks(want)) is (kind == "allows") else "moved"
        got = engine_answer(m, t["rawi"], t["place"], kind, t["arg"])
    except (ValueError, KeyError, StopIteration):
        return "unasked"
    if " | …" in want:
        head, _, more = want.partition(" | …")
        got_head, _, got_more = got.partition(" (more")
        return "same" if got_head.startswith(head + " | ") and more == (f" (more{got_more}" if got_more else "") else "moved"
    return "same" if got == want else "moved"


def engine_forms(m, rawi: str, slot: str, how: str, offered: bool = False) -> list | None:
    """[(text, label or None)…], the default first (`offered`: in the order the choice lists them): the word `slot`
    stopped on, or started on, inside its āyah, as the app shows it for a tapped word. None where the rāwī has no such
    word."""
    slots = m.span(rawi, slot.split(":")[0])
    if slot not in slots:
        return None
    if how == "started":
        return [(_clean(f["text"]), f["label"]) for f in m.starts(rawi, slot)]
    ref = f"{slots[max(slots.index(slot) - 2, 0)]}-{slot}"
    last = m.read(rawi, ref, stop=True)[-1]
    labels = list(m.choices(rawi, ref, stop=True).get("waqf") or {})
    if not labels:
        return [(_clean(last.text), last.waqf)]

    def form(label):
        try:
            return _clean(m.read(rawi, ref, {"waqf": label}, stop=True)[-1].text), label
        except ValueError:      # refused with the other choices at their default
            return None, label
    forms = [form(x) for x in labels]
    d = labels.index(last.waqf) if last.waqf in labels else 0
    return forms if offered else [forms[d], *forms[:d], *forms[d + 1:]]


def run_forms(m, t: dict) -> str:
    """'same' where the engine's forms at the stop or start are the recorded ones in their order, else 'moved'."""
    got = engine_forms(m, t["rawi"], t["slot"], t["how"], t.get("offered", False))
    if got is None:
        return "unasked"
    want = t["forms"]
    if len(got) < len(want) or (len(got) != len(want) and not t["more"]):
        return "moved"
    ok = all((text is None or (g is not None and _key(g) == _key(text))) and (lab is None or lab == glab)
             for (text, lab), (g, glab) in zip(want, got))
    return "same" if ok else "moved"


_PAUSE = re.compile("[\u06d6-\u06db]")


def _key(t: str) -> str:
    """A text without the pause signs (ۖ ۗ ۘ ۙ ۚ ۛ): the readers copied a word with or without the sign that follows it."""
    return _PAUSE.sub("", t)


def windows(words: list, i: int, n: int = 4):
    """The texts of 1 to n words starting at word i, or at the word before it (a merged pair is written from the first)."""
    for j in (i, i - 1):
        if j < 0:
            continue
        for k in range(1, n + 1):
            if j + k <= len(words):
                yield _key(" ".join(t for _, t in words[j:j + k]))


def run_test(m, t: dict) -> str:
    """'same' where the engine's text at the place is the recorded one (in waṣl, at a stop, or by default), else 'moved'
    ('unasked' where the engine cannot be asked)."""
    aya = ":".join(t["slot"].split(":")[:2])
    modes = [t["stop"]] if t["stop"] is not None else [False, True, None]
    asked = False
    for stop in modes:
        words = engine_words(m, t["rawi"], aya, t["choice"], stop)
        if t["stop"] and words and words[-1][0] != t["slot"] and any(s == t["slot"] for s, _ in words):
            words = engine_words(m, t["rawi"], _stop_ref(t["slot"]), t["choice"], True)   # (stopped on inside the āyah)
        if words is None:
            continue
        asked = True
        idx = [i for i, (s, _) in enumerate(words) if s == t["slot"]]
        if idx and {_key(t["text"]), _key(_tidy(t["text"]))} & set(windows(words, idx[0])):
            return "same"
    return "moved" if asked else "unasked"


# -- the rows -----------------------------------------------------------------------------------------------------------
BAD_DATA = ("differs", "missing", "not_built")
_LOADER = getattr(yaml, "CSafeLoader", yaml.SafeLoader)


def row_id(r: dict) -> tuple:
    return (r["book"], int(r["page"]), int(r["n"]))


HEADER = "# Rulings read off the books' pages. The fields, and the check that writes `state`: checks/ledger.py."


def load(root: Path = LEDGER, quick: bool = False) -> list[dict]:
    """Every ruling, in file order: the row plus `book` (its directory) and `file`. (Pages 199-200 of al-Wāfī are in both
    its ledgers, so the id names the ledger.) ValueError for a book with no rulings, a row without NEEDED, a field that is
    not one of FIELDS, or two rows of one id."""
    out, seen = [], set()
    for d in BOOKS:
        files = sorted((root / d).glob("*.yaml"))
        before = len(out)
        for f in files[:1] if quick else files:
            for r in (yaml.load(f.read_text(encoding="utf-8"), Loader=_LOADER) or {}).get("rulings") or []:
                where = f"{d}/{f.name} page {r.get('page')} n{r.get('n')}"
                if missing := [k for k in NEEDED if k not in r]:
                    raise ValueError(f"{where}: no {', '.join(missing)}")
                if unknown := [k for k in r if k not in FIELDS]:
                    raise ValueError(f"{where}: a field that is not kept: {', '.join(unknown)}")
                r = {**r, "book": d, "file": f.name}
                if row_id(r) in seen:
                    raise ValueError(f"{where}: a second row of this id")
                seen.add(row_id(r))
                out.append(r)
        if len(out) == before:
            raise ValueError(f"no rulings in {root / d}")
    return out


def dump(rows: list[dict]) -> str:
    """One file's text: a field a line, a line for each entry and reading, every value in JSON (which YAML reads), so that
    the same rows give the same bytes."""
    out = [HEADER, "rulings:"]
    for r in rows:
        if re.search(_AR, r.get("reason") or ""):
            raise ValueError(f"the reason of page {r['page']} n{r['n']} holds Arabic: a reason is English")
        lead = "- "
        for k in FIELDS:
            v = r.get(k)
            if v is None or v is False or v == "" or v == []:
                continue
            if k == "engine_checked":
                out += [f"{lead}{k}:", *(f"  - {json.dumps(x, ensure_ascii=False)}" for x in v)]
            elif k == "readings":
                out.append(f"{lead}{k}:")
                for x in v:
                    out += [f"  {'  ' if i else '- '}{a}: {json.dumps(b, ensure_ascii=False)}" for i, (a, b) in enumerate(x.items())]
            else:
                out.append(f"{lead}{k}: {json.dumps(v, ensure_ascii=False)}")
            lead = "  "
    return "\n".join(out) + "\n"


def write(ev: list[dict], root: Path = LEDGER) -> int:
    """Puts each row's state and reason into it and writes the files whose text that changes; their number."""
    files: dict[Path, list] = {}
    for e in ev:
        r = {**e["row"], "state": e["state"], "reason": e["reason"]}
        files.setdefault(root / r["book"] / r["file"], []).append(r)
    changed = 0
    for f, rows in files.items():
        text = dump(rows)
        if text != f.read_text(encoding="utf-8"):
            f.write_text(text, encoding="utf-8")
            changed += 1
    return changed


def retest(m, r: dict) -> dict:
    """What the engine says now at the places the row recorded: {tests, same, moved: [(rāwī, slot)…], unasked}."""
    tests, forms, kinds = [], [], []
    for e in r.get("engine_checked") or []:
        other = parse_kind(e)
        if other:
            kinds += other
            continue
        said = parse_forms(e)
        forms += said or parse_labels(e)
        tests += [] if said else parse_entry(e, [str(p) for p in r.get("places") or []])
    res = {"tests": len(tests) + len(forms) + len(kinds), "same": 0, "moved": [], "unasked": 0}
    for t, run in [(t, run_test) for t in tests] + [(t, run_forms) for t in forms] + [(t, run_kind) for t in kinds]:
        v = run(m, t)
        if v == "same":
            res["same"] += 1
        elif v == "moved":
            res["moved"].append((t["rawi"], t.get("slot") or t["place"]))
        else:
            res["unasked"] += 1
    return res


def classify(r: dict, res: dict) -> tuple[str, str]:
    """(state, English reason) of one row from its judgement and the retest."""
    data, eng = r.get("data"), r.get("engine")
    if data == "not_ours":
        return "not_testable", "not_ours at the ledger (outside this book's scope, or not a reading)"
    asked = res["same"] + len(res["moved"])
    bad = data in BAD_DATA or eng == "differs"
    judged = f"data {data}, engine {eng}"
    first = f"{res['moved'][0][0]} {res['moved'][0][1]}" if res["moved"] else ""
    if bad:
        if res["moved"]:
            return "not_testable", (f"judged wrong at the ledger ({judged}); the engine's text moved at {len(res['moved'])} of "
                                    f"{asked} places since, first {first}: a fix may have built it, re-judge from the page")
        if data == "not_built":
            return "not_built", "no rule carries it (data not_built at the ledger)"
        if data == "missing":
            return "not_built", "no statement holds it (data missing at the ledger)"
        return "differs", f"judged wrong at the ledger ({judged}); " + (
            f"the engine's text is unchanged at its {asked} places" if asked else "no place of it can be asked here")
    if res["moved"]:
        return "differs", (f"the engine's text moved at {len(res['moved'])} of {asked} places since the row agreed with the "
                           f"page, first {first}")
    if asked:
        return "holds", ""
    if r.get("same_as") and not r.get("engine_checked"):
        return "not_testable", "repeats or sums up other rows (same_as); tested there"
    if res["tests"] == 0 and r.get("engine_checked"):
        why = "the recorded readings cannot be paired with places"
    elif res["unasked"]:
        why = "the engine refused every place"
    elif r.get("stop") and eng == "not_checked":
        why = "a stop or start with no form recorded ('stopped on', 'started on')"
    elif eng == "not_checked":
        why = "engine not asked at the ledger (no place, or a stop)"
    else:
        why = "no engine reading was recorded"
    return "not_testable", why


_M = None


def _eval_chunk(rows: list[dict]) -> list[tuple]:
    global _M
    if _M is None:
        from mushaf_model.api import Mushaf
        _M = Mushaf()
    return [(*classify(r, res), res) for r, res in ((r, retest(_M, r)) for r in rows)]


def evaluate(rows: list[dict], jobs: int = 1) -> list[dict]:
    """Every row with its `state`, `reason`, retest counts `res` and `id`. The rows are read in chunks of one ledger file
    (they share their āyāt), `jobs` processes at a time."""
    chunks = [list(g) for _, g in groupby(rows, key=lambda r: (r["book"], r["file"]))]
    if jobs > 1:
        from concurrent.futures import ProcessPoolExecutor
        with ProcessPoolExecutor(jobs) as ex:
            done = list(ex.map(_eval_chunk, chunks))
    else:
        done = [_eval_chunk(c) for c in chunks]
    return [{"id": row_id(r), "state": state, "reason": reason, "row": r, "res": res}
            for chunk, found in zip(chunks, done) for r, (state, reason, res) in zip(chunk, found)]


def problems(ev: list[dict]) -> list[str]:
    """What the stored states and the ones found now disagree on, the lost `holds` first."""
    lost, other = [], []
    for e in sorted(ev, key=lambda e: e["id"]):
        (book, page, n), old, new = e["id"], e["row"].get("state"), e["state"]
        if old == new:
            continue
        if old == "holds":
            lost.append(f"LOST {book} {page} n{n}: was holds, now {new}")
        elif old is None:
            other.append(f"{book} {page} n{n}: no state recorded; `--write`")
        else:
            other.append(f"{book} {page} n{n}: {old} → {new}; `--write` to record it")
    return lost + other


def unbuilt(rows: list[dict], book: str | None = None) -> list[str]:
    """Lines for `--unbuilt` (from the stored states): the rulings not built, by page; then the judged-wrong ones whose text
    is unchanged; then those whose text moved since they were judged wrong (a fix may have built them)."""
    def line(r):
        what = str(r.get("ruling") or "")
        if r.get("word"):
            what = f"sūrah {r.get('sura', '?')} {','.join(map(str, (r.get('places') or [])[:3]))}: {r['word']}: {what}"
        return f"  {r['book']} {r['page']} n{r['n']}: " + " ".join(what.split())[:200]

    def group(r):
        state, wrong = r.get("state"), r["data"] in BAD_DATA or r["engine"] == "differs"
        if state == "not_built" or state == "differs" and wrong:
            return state
        return "moved" if state == "not_testable" and "moved at" in (r.get("reason") or "") else None
    out = []
    for name, title in (("not_built", "not built (no rule or no statement carries it)"),
                        ("differs", "judged wrong at the ledger, text unchanged"),
                        ("moved", "judged wrong, text moved since (re-judge from the page)")):
        sel = sorted((r for r in rows if group(r) == name and (book is None or r["book"] == book)), key=row_id)
        out.append(f"== {title}: {len(sel)}")
        out += [line(r) for r in sel]
    return out


def summary(ev: list[dict]) -> list[str]:
    out = []
    for b in BOOKS:
        c = Counter(e["state"] for e in ev if e["id"][0] == b)
        places = sum(e["res"]["same"] + len(e["res"]["moved"]) for e in ev if e["id"][0] == b)
        out.append(f"{b}: {sum(c.values())} rulings: " + ", ".join(f"{c[s]} {s}" for s in STATES) + f"; {places} places re-read")
    return out


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--write", action="store_true", help="store in each row the state and reason found now")
    ap.add_argument("--accept", action="store_true", help="with --write: a `holds` that is lost is accepted")
    ap.add_argument("--unbuilt", action="store_true", help="print the rulings not built, by page")
    ap.add_argument("--book", choices=BOOKS)
    ap.add_argument("--quick", action="store_true", help="the first file of each book only")
    ap.add_argument("--show", type=int, default=15, help="how many lines of problems to print")
    ap.add_argument("--jobs", type=int, default=os.cpu_count() or 1, help="processes (default the CPU count)")
    ap.add_argument("--ledger", type=Path, default=LEDGER)
    a = ap.parse_args(argv)
    if a.write and a.quick:
        print("checks.ledger: --quick does not write")
        return 1
    try:
        rows = load(a.ledger, a.quick)
    except ValueError as e:
        print(f"checks.ledger: FAILED: {e}")
        return 1
    if a.unbuilt:       # from the stored states: no engine run
        print("\n".join(unbuilt(rows, a.book)))
        return 0
    ev = evaluate(rows, a.jobs)
    print("\n".join(summary(ev)))
    probs = problems(ev)
    lost = sum(p.startswith("LOST") for p in probs)
    held = sum(e["state"] == "holds" for e in ev)
    if a.write:
        if lost and not a.accept:
            print("\n".join(probs[:a.show]))
            print(f"checks.ledger: NOT written: {lost} ruling(s) lost their `holds`; --accept if that is wanted")
            return 1
        print(f"checks.ledger: wrote {write(ev, a.ledger)} file(s): {len(ev)} rulings, {held} hold")
        return 0
    for p in probs[:a.show]:
        print(p)
    if len(probs) > a.show:
        print(f"… and {len(probs) - a.show} more")
    if probs:
        print(f"checks.ledger: FAILED: {len(probs)} difference(s) from data/ledger ({held} rulings hold)")
        return 1
    print(f"checks.ledger: OK: {len(ev)} rulings, {held} hold, as data/ledger has them")
    return 0


if __name__ == "__main__":
    sys.exit(main())
