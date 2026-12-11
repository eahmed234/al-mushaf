"""Parity of the new model's rules with the old engine (docs/usul-model.md §8 step 1, second half): base words
(mushaf_model/base.py), the rules ported so far (mushaf_model/rules.py: yāʾ al-iḍāfah, ṣilah, madd; hamz.py: the
hamz stratum; shape.py, idgham.py, imala.py; waqf.py: the waqf of Ḥamzah and Hishām) with each rāwī's values from the old tables
(the statements layer, mushaf_model/statements.py; `--params adapter`: the throwaway mushaf_model/adapter.py), and the
writer, against the spine and against `Mushaf.read()`.

    python3 tools/model_parity.py                  # all three parts, 114 sūrahs, twenty ruwāt (a few minutes on 10 cores)
    python3 tools/model_parity.py --quick          # sūrahs 1-2 and 18
    python3 tools/model_parity.py --surah 2-5 --rawi warsh,hafs --show 20
    python3 tools/model_parity.py --part hafs      # one part: hafs, default, wujuh, waqf, oracle, statements, relations, tags,
                                                   # sites, passage, choices, records
    python3 tools/model_parity.py --params adapter # the rules' parameters from the old tables through the adapter
    python3 tools/model_parity.py --passage model  # the new pipeline's passage from mushaf_model/span.py (default: old)
    python3 tools/model_parity.py --passage model --choices model   # and its choices from mushaf_model/choices.py
    python3 tools/model_parity.py --engine model   # both, and the statements: the old engine only as what is compared

Parts:

  hafs     base words + Ḥafṣ's values + the writer regenerate the spine, read as one passage (a stop at each sūrah's end).
           Every word that does not come back is listed, with the families its rules touched.
  default  each rāwī, default choices, each sūrah read whole: a word is compared when every rule that changed it in the
           old engine is of the ported families (FAMILY_CATS). A farsh word is compared too: its segments are the variant of its
           data/farsh_text group (mushaf_model/variants.py). A word is skipped, by family, when another family changed
           it (the old engine's own `apply` with and without the other families' occurrences differs there), when its
           stop form differs (waqf), when its farsh text has no written text (`farsh_no_text`) or is on
           variants.problems (`variant_data`: a text that needs fixing in data/farsh_edits). A word the new rules could
           not take (a value they do not model) is skipped as `unsupported`.
  waqf     the waqf stratum (mushaf_model/waqf.py, §6) for Ḥamzah's ruwāt and Hishām: āyāt whose last word has a
           hamzah the stop changes, up to --waqf-sample per shape of the stop, each read with every stop form the old
           engine offers there (the `waqf` choice); the stopped word compared.
  oracle   the old engine's stop forms (mushaf_data.waqf.forms) as the oracle of the waqf stratum's form sets
           (mushaf_model.waqf.forms) over every word with a hamzah for the three ruwāt: equal, or each difference under a
           named reason (`ORACLE`, or the page of the derivation the old engine lacks), or `differ`.
  wujuh    the non-default values of the ported families' keys: for each rāwī and each key with more than one value, a
           sample of āyāt holding it (up to --sample per key, in different sūrahs), every combination of the āyah's keys
           of these families, compared the same way; a combination taḥrīr refuses is read with the first allowed values
           of the other keys, or counted as refused.
  statements  the resolver (mushaf_model/statements.py) against the adapter (mushaf_model/adapter.values), value list
           and order, for every rāwī at every site: each (key, slot) the rules ask over the whole spine, each place of
           the tables (listed entries, place_wujuh, the yāʾ places, the lemmas) with every key of its table, and every
           key away from any place (the kubrā edition too); and the choice key against the old engine's (Mushaf._key).
           Not in the default --part list.
  tags     the base words' tags without the old engine (mushaf_model/base.py, patterns.py, base_tags.lexicon) against the
           code of 123851c that called the old engine's detectors and lists (tools/model_tags_oracle.py): every spine word
           and every text a farsh variant hands base.make; segments and tags equal, or listed (the tags added since,
           base.NEW_TAGS, left out). Not in the default list.
  sites    the three madd keys that change no text (madd_arid, lin_hamz, madd_lazim_haraka; rules.MADD_KEY_RULES): the
           tags their rules read against the old detectors on every spine word and farsh text alone, and for each rāwī
           their sites (slot, choice key, values in order) against the old engine's occurrences, each sūrah read whole
           and each āyah read alone with a stop. Not in the default list. (`relations` takes these keys' sites from the
           new model for a rāwī with a row over them.)
  passage  the model's passage (mushaf_model/span.py) against Mushaf.prepare, every rāwī: each sūrah read whole, each of
           the 604 pages as render.page reads it (page_span: its ref and stop), each āyah alone, a sample of ranges (each
           stop, across sūrahs, around the slots data/spine/slots.yaml adds or empties), and every non-default value of
           every `farsh:` key on its own (over its sūrah, āyah and page): the slots, the words before the uṣūl, the stop,
           the farsh options, text and group per slot, the `farsh:` keys and their values in order, the words given to
           the rules, the stop word (`passage_diff`). Not in the default list.
  choices  the model's choices (mushaf_model/choices.py) against the old engine's, every rāwī: each sūrah read whole,
           each page as render.page reads it, each āyah alone (stopped): the uṣūl keys (Mushaf.prepare's `avail`: which,
           in what order, their values in order, their cites), the ties (api.tied), the `farsh:` keys, the `waqf` key's
           labels in order, the default selection (Mushaf._resolve) and stop form (Word.waqf) (`choices_diff`); and a
           sample of non-default choices per key (--per-key āyāt), values a key does not offer, choices taḥrīr refuses
           and stop forms, each read by both (`resolve_diff`: accepted or refused and how, the selection, the stop form).
           A difference with a cause stated (`choice_reason`, CHOICE_REASONS and CHOICE_SITE_KEYS: an old fault, a site
           one engine has alone, the order that follows from one, a variant_data word) is counted under its reason, per
           rāwī; the rest `differ` (exit 1). Each reason holds only where the model's reading of the span shows its
           condition at every word the key is at (`_site_holds`: e.g. the ṣilah of the mīm the model wrote, the
           hamzatayn_kal seam, the named slots of the two-place reasons); a key's name alone names nothing. Not in the
           default list.
  records  the model's per-word rule records (mushaf_model/records.py) against Mushaf.read(marks=True), word by word,
           every rāwī: each sūrah read whole, each page as render.page reads it, a sample of non-default choices
           (--per-key) and each stop form of the waqf ruwāt: the word's fields (hafs, text, farsh, stop, waqf, tahrir,
           source, wanted) and each record (which, in what order, and its table, case, wujuh, chosen, text_visible, at,
           feature; RENDER_READS marks what render/ reads, the rest is reported apart). A difference under a reason
           (`record_reason`: RECORD_REASONS, the default part's FAULTS and order/boundary, the choices part's reasons
           tied to their conditions at the word) is counted under it; the rest `differ` (exit 1). Not in the default
           list.

Where the inputs come from. `--passage old` (the default): the new pipeline's passage (the span's slots, the context word,
the stop, the farsh group read at each slot and the words built from it) is built from Mushaf.prepare's span
(`_passage`). `--passage model`: it is mushaf_model/span.py's, in `compare`, `key_sites` (so `sites` and `relations`)
and `rawi_word` (so `oracle`, `relations` and the waqf seam). `--choices old` (the default): the choices come from the old
engine: which keys the span has (`avail`, `_rawi_default`'s keys for `wujuh`), the resolved choice handed to the
statements (`Mushaf._resolve`), the stop form chosen (`Word.waqf`), `Mushaf.choices` (the wujūh and waqf parts' choice
lists), and in `relations` the built packs' keys, ties and stop labels and the stop word's text (`Mushaf.stop_word`).
`--choices model`: all of these are mushaf_model/choices.py's (`choices_of`; `compare` resolves the choice with the
model first, so a choice the model refuses is refused there; `_RelPage._from_choices` gives a page's keys, ties, stop
forms, their combinations and the stop word's text from the model over render.page's span).

With `--passage model --choices model` the old engine supplies only what the model is compared against, and the
verdicts: the old text (`Mushaf.read`) and, to tell which words to compare, its occurrences, resolved choice and
`usul.apply` on its own words (`compare`'s family skips and FAULTS: which old rule changed a word is a fact of the old
text, not an input of the model); the old engine's occurrences in `sites` and `statements` (the thing compared); in
`relations`, the list of built page packs (which pages, each page's first slot for the report) and the old constraint
verdict (`constraints.allowed` on `at_stop`) the relation's is compared with; in `oracle`, `waqf.forms`.

`--engine model` (stage 0's acceptance): `--passage model --choices model` with the statements' parameters (it refuses
`--params adapter`). The spine's words and the ruwāt come from mushaf_model.sources everywhere (the same data file the
old engine reads; equal, checked). The calls into mushaf_data that remain, each on the side of what is compared:
  api.Mushaf.read (the old text, records, stop form and refusal: every part's verdict), .prepare (the passage part's
      span; `compare`'s old occurrences and words, to rebuild the old text without the stop form), .choices, ._resolve,
      ._live, .farsh_texts, .stop_word and api.tied (the choices part, and `_fault`'s reading of the old choice), api.span
      (the passage part's old spans)
  usul.apply (`compare`: the old text without the stop form, and with the ported families only), usul.detect (the
      sites part: the old detectors), usul.WUJUH and YA_IDAFA, generate.WAQF_HAMZ_CATS and WAQF_RAWI (the old engine's
      category names, to read which old rule changed a word and to leave out the categories it drops for the waqf
      chapter's ruwāt)
  waqf.forms, forms_initial, al_part (the waqf and oracle parts: the old stop forms)
  constraints.allowed, at_stop, CONSTRAINTS (the relations part: the old verdict)
  usul_tables, yamlio, paths.DATA (the statements part: the old tables the statements are compared with)
  api.RAS_COUNT (the adapter only: never under `--engine model`)
Open items, still taken from the old engine under `--engine model` and not an oracle:
  1. Which words the default, wujūh and waqf parts compare: `compare` skips a word another family changed by the old
     engine's occurrences and `usul.apply` with and without them. Replacing it would take reading the skip from the
     model's own hits (rules.Hit.touched per family) and accepting that the counts move; with every family ported, the
     skip itself could go (each word compared, each difference under a reason).
  2. Which spans are read as pages (the passage, choices and records parts' `page` kind; the relations part's packs):
     render.page.page_span and render.numbering import mushaf_data (counts, spine, api.Mushaf). It would take the page
     table read by mushaf_model (or render moved onto the model, stage 1).

The new words are written with the spine's sign set (mushaf_model/signs.py). A comparison is `equal`, `order` (the
same segments, the old text's marks in another order: a farsh text typed unsorted, which its variant normalised),
`boundary` (the letters agree, a pause sign or overline does not: the old engine's silah_mim drops the pause sign of
its mīm, its ṣilah of the hāʾ is written after the sign, and 14 farsh texts lack the spine's sign; the writer places
them at the word's end), one of the `FAULTS` headings (an old-engine fault of docs/usul-model.md §8, or a neighbour's
text on variants.problems: counted, not matched) or `differ`. Exit status 1 if anything differs.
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

from mushaf_data.usul import WUJUH, YA_IDAFA  # noqa: E402

# where the rules' parameters come from: "statements" (mushaf_model/statements.py) or "adapter" (mushaf_model/adapter.py,
# the throwaway it replaces; kept for comparison). An environment variable, so the worker processes see it.
import os  # noqa: E402
PARAMS_ENV = "MODEL_PARITY_PARAMS"


def params_source() -> str:
    return os.environ.get(PARAMS_ENV, "statements")


def make_params(m, rawi: str, slots: list[str], words=None, occs=(), ch=None, choice=None, waqf=None):
    """The rules' parameters for one passage. Statements: the reader's selection is `choice` with the old engine's
    resolved choice `ch` over it (which selection is valid is step 4's relation layer); values from the statements.
    Adapter: as before step 3."""
    if params_source() == "adapter":
        from mushaf_model.adapter import Params
        return Params(m, rawi, slots, occs, ch, choice, waqf=waqf)
    from mushaf_model.statements import Params
    return Params(rawi, slots, {**(choice or {}), **(ch or {})}, waqf=waqf, words=words)


# where the new pipeline's passage comes from (the span's slots, the context word, the stop and the farsh text chosen at
# each slot, and the words the rules run on): "old" builds it from Mushaf.prepare's span (`_passage`); "model" is the
# model's own (mushaf_model/span.py). An environment variable, so the worker processes see it.
PASSAGE_ENV = "MODEL_PARITY_PASSAGE"


def passage_source() -> str:
    return os.environ.get(PASSAGE_ENV, "old")


def new_passage(rawi: str, ref: str, stop: bool | None, choice: dict | None, old) -> tuple:
    """The new pipeline's passage for one span: (span slots, stop slot, sub, slots read, words, stops, nodata). `old` is
    Mushaf.prepare's result for the same arguments (used under `--passage old` only)."""
    if passage_source() == "model":
        from mushaf_model.span import read
        P = read(rawi, ref, stop, choice)
        return P.slots, P.stop, P.sub, P.all, P.words(), P.stops, P.nodata
    sl, ws, st, sub = old[:4]
    return (list(sl), st, sub, *_passage(ws, st, sub))


# where the choices come from (the choice lists of the `wujuh`, `waqf` and `relations` parts, the keys the wujūh part samples,
# the resolved choice handed to the statements and the stop form chosen): "old", the old engine's (Mushaf.choices,
# Mushaf.prepare's avail, Mushaf._resolve, Word.waqf, the built packs' keys and ties); "model", mushaf_model/choices.py.
# An environment variable, so the worker processes see it.
CHOICES_ENV = "MODEL_PARITY_CHOICES"


def choices_source() -> str:
    return os.environ.get(CHOICES_ENV, "old")


def choices_of(m, rawi: str, ref: str, stop: bool | None = None) -> dict:
    """The span's choice lists (Mushaf.choices' dict) from the old engine or the model (`--choices`)."""
    if choices_source() == "model":
        from mushaf_model.choices import of
        return of(rawi, ref, stop).choices()
    return m.choices(rawi, ref, stop)


def count_of(rawi: str) -> str:
    """The rāwī's verse count (Passage.count): the `count` statement's first value (adapter: api.RAS_COUNT)."""
    if params_source() == "adapter":
        from mushaf_data.api import RAS_COUNT
        return RAS_COUNT.get(rawi, ("kufi",))[0]
    from mushaf_model.statements import count_of as c
    return c(rawi)


def waqf_scope(rawi: str) -> str:
    """Which hamzahs the stop changes for the rāwī (the `waqf_hamz` statement; adapter: WAQF_SCOPE)."""
    if params_source() == "adapter":
        from mushaf_model.adapter import WAQF_SCOPE
        return WAQF_SCOPE.get(rawi, "none")
    from mushaf_model.statements import load
    return load().values(rawi, "waqf_hamz", "")[0]

# the imālah stratum's categories (mushaf_model/imala.py): every imala_* category of the old engine
IMALA_CATS = tuple(c for c in WUJUH if c.startswith("imala_"))

# the old engine's categories of the ported families (madd_arid, lin_hamz and madd_lazim_haraka are madd too, drawn by no
# sign: never a reason to skip, since they change no text; their sites are `--part sites`'s)
FAMILY_CATS = {**{c: "yaa" for c in YA_IDAFA},
               **{c: "silah" for c in ("silah_ha", "silah_ha_mutaharrik", "silah_ha_listed", "silah_mim", "silah_mim_hamza")},
               **{c: "madd" for c in ("munfasil", "muttasil", "badal", "madd_lazim_haraka", "madd_arid", "lin_hamz")},
               # the hamz stratum (mushaf_model/hamz.py); not the stop forms of the waqf chapter (hamz_waqf_*, §6)
               **{c: "hamz" for c in ("ibdal_sakin", "ibdal_sakin_ayn", "ibdal_sakin_lam", "ibdal_sakin_waqf", "naql",
                                      "naql_word", "naql_listed", "hamzatayn", "hamzatayn_maksurah", "hamzatayn_madmumah",
                                      "hamzatayn_waqf", "hamzatayn_listed", "hamzatayn_wasl", "hamz_mufrad_fa_damm",
                                      "hamz_mufrad_listed", "hadhf_damm", "sakt_huruf", "sakt_al", "sakt_mafsul",
                                      "hamzatayn_kal_fath", "hamzatayn_kal_kasr",
                                      *(f"hamzatayn_kal_d{k}" for k in range(1, 6)))},
               # the word-shape leftovers (mushaf_model/shape.py) and the idghām stratum (idgham.py)
               **{c: "ha_mim_jam" for c in ("ha_jam_yaa", "ha_jam_yaqub", "ha_jam_dropped", "ha_jam_sakin_yaa",
                                            "ha_jam_sakin_kasra", "mim_jam_sakin")},
               "ya_zaida_listed": "ya_zaida",
               **{c: "idgham" for c in ("idgham_kabir", "idgham_kabir_mim", "idgham_kabir_word", "idgham_saghir_word",
                                        "idgham_ghunna")},
               **{c: "iltiqa_sakinayn" for c in ("iltiqa_sakinayn", "iltiqa_sakinayn_tanwin", "iltiqa_sakinayn_aw",
                                                 "iltiqa_sakinayn_qul", "iltiqa_sakinayn_kasr")},
               **{c: "imala" for c in IMALA_CATS},
               # the waqf stratum (mushaf_model/waqf.py, §6): the old engine reads the waqf chapter's ruwāt's stop word by
               # mushaf_data.waqf.forms (`Word.waqf`), not by these categories, which are taḥqīq for everyone else
               **{c: "waqf" for c in ("hamz_waqf_final", "hamz_waqf_mid", "hamz_waqf_zaid")}}
BOUNDARY = re.compile("[ۖ-ۛۤ۩]")
COMPARED = ("equal", "order", "boundary", "differ")   # (and the FAULTS headings, counted as compared)


def family_of(cat: str) -> str:
    """A label for an old category's family (for the skip counts)."""
    if cat in FAMILY_CATS:
        return FAMILY_CATS[cat]
    for pre, fam in (("hamz_waqf", "hamz_waqf"), ("imala", "imala"), ("naql", "naql"), ("idgham", "idgham"), ("hamzatayn", "hamzatayn"),
                     ("hamz_", "hamz"), ("ibdal", "ibdal_sakin"), ("sakt", "sakt"), ("ha_jam", "ha_mim_jam"),
                     ("mim_jam", "ha_mim_jam"), ("iltiqa", "iltiqa_sakinayn"), ("ya_zaida", "ya_zaida"),
                     ("hadhf", "hamz"), ("tarqiq", "ra_lam"), ("taghliz", "ra_lam")):
        if cat.startswith(pre):
            return fam
    return cat


def status(old: str, new: str) -> str:
    """equal (the same text); order (the same segments and signs, the old text's marks in another order: a farsh text
    typed unsorted, which the variant normalised); boundary (the same segments, a pause sign or overline differs);
    differ."""
    from mushaf_model.decode import Undecodable, decode
    if new == old:
        return "equal"
    try:
        a, b = decode(old), decode(new)
    except Undecodable:
        return "differ"
    sa, sb = [x.but(order=None) for x in a], [x.but(order=None) for x in b]
    if sa != sb:
        return "differ"
    if any(getattr(a, k) != getattr(b, k) for k in a.BOUNDARY):
        return "boundary"
    return "order"


# --- one reading ----------------------------------------------------------------------------------------------------

# the rules whose sites are compared with the old engine's occurrences, rule → the old categories (badal is never
# drawn, so its text cannot show a missed site; the others are drawn for some ruwāt only, so a site the rule misses
# would show in the text of those ruwāt alone). A rule's site counts on the word whose parameter it asks (Site.ask).
SITE_RULES = {"badal": ("badal",), "muttasil": ("muttasil",), "munfasil": ("munfasil",),
              "ibdal_sakin": ("ibdal_sakin", "ibdal_sakin_ayn", "ibdal_sakin_lam", "ibdal_sakin_waqf"),
              "naql": ("naql",), "naql_word": ("naql_word",), "naql_listed": ("naql_listed",),
              "hamzatayn": ("hamzatayn", "hamzatayn_maksurah", "hamzatayn_madmumah", "hamzatayn_waqf"),
              "hamzatayn_listed": ("hamzatayn_listed",), "hamzatayn_wasl": ("hamzatayn_wasl",),
              "hamzatayn_kal": ("hamzatayn_kal_fath", "hamzatayn_kal_kasr", *(f"hamzatayn_kal_d{k}" for k in range(1, 6))),
              "fa_damm": ("hamz_mufrad_fa_damm",), "hamz_mufrad_listed": ("hamz_mufrad_listed",),
              "hadhf_damm": ("hadhf_damm",), "sakt_huruf": ("sakt_huruf",), "sakt_al": ("sakt_al",),
              "sakt_mafsul": ("sakt_mafsul",),
              "idgham_kabir": ("idgham_kabir", "idgham_kabir_mim"), "idgham_kabir_word": ("idgham_kabir_word",),
              "idgham_saghir_word": ("idgham_saghir_word",), "ghunna": ("idgham_ghunna",),
              "ha_jam": ("ha_jam_yaa", "ha_jam_yaqub", "ha_jam_dropped", "ha_jam_sakin_yaa", "ha_jam_sakin_kasra",
                         "mim_jam_sakin"), "ya_zaida": ("ya_zaida_listed",),
              "iltiqa": ("iltiqa_sakinayn", "iltiqa_sakinayn_tanwin", "iltiqa_sakinayn_aw", "iltiqa_sakinayn_qul",
                         "iltiqa_sakinayn_kasr"), "imala": IMALA_CATS}


def _spine_order() -> tuple[list, dict]:
    """The spine's slots in order and each slot's place in it, built once per spine (a slot's neighbour is looked up
    for every word compared)."""
    from mushaf_model.sources import words as spine
    w = spine()
    if _ORDER[0] is not w:
        order = list(w)
        _ORDER[:] = [w, order, {s: k for k, s in enumerate(order)}]
    return _ORDER[1], _ORDER[2]


_ORDER: list = [None, None, None]


def _passage(ws, st, sub) -> tuple[list, list, set, dict]:
    """The new model's passage for the old engine's prepared span (`Mushaf.prepare`'s ws, stop and farsh texts): the
    words as the old engine reads them (the base word, or the variant of the rāwī's data/farsh_text group), and after a
    stop the next spine word (its first segment is what the muṣḥaf's waṣl writing reads). (slots, words, stops, nodata:
    slot → why a farsh text has no variant, variants.problems, its edges only, not compared)."""
    from mushaf_model.sources import words as spine
    from mushaf_model.base import base
    from mushaf_model.decode import decode
    from mushaf_model.signs import bare
    from mushaf_model.variants import lookup, problems
    slots = [s for s, _ in ws]
    order, pos = _spine_order()
    stops = set()
    if st:
        stops.add(slots.index(st))
        k = pos.get(st.rstrip("abcdefgh"))
        if k is not None and k + 1 < len(order):
            slots.append(order[k + 1])
    pw, nodata = [], {}
    for s in slots:
        if s in sub and sub[s][0]:
            v = lookup(s, sub[s][2]) if sub[s][2] else None
            if v is not None:
                pw.append(v.segments())
            else:   # a text the variants cannot take without a guess (variants.problems): its edges only, not compared
                nodata[s] = next((f"{p.kind}" for p in problems() if p.slot == s and p.text == sub[s][0]), "no group")
                pw.append(bare(decode(sub[s][0])))
        else:
            pw.append(base(s) if s in spine() else bare(decode(dict(ws).get(s, ""))))
    return slots, pw, stops, nodata


def compare(m, rawi: str, ref: str, choice: dict | None = None, tamper=None, sites: list | None = None):
    """The old engine's reading of `ref` and the new pipeline's, word by word: a list of (slot, status, detail, old text,
    new text) where status is equal / boundary / differ / skip:<family>. `tamper(params) -> params` replaces the
    adapter (the tests' broken parameters). `sites`, a list, receives (slot, rule, "old only" | "new only") for each
    compared word where a rule of SITE_RULES has a site in one engine and not the other."""
    from mushaf_data.usul import apply
    from mushaf_model.rules import Passage, run
    from mushaf_model.signs import spine as spine_signs
    from mushaf_model.write import write

    choice = dict(choice or {})
    if choices_source() == "model":   # (first: a choice the model refuses raises here, as the old engine's read would)
        from mushaf_model.choices import of
        C = of(rawi, ref, None, choice)
        r = C.resolve(choice)
    old = m.read(rawi, ref, choice)
    prep = m.prepare(rawi, ref, choice=choice)
    sl, ws, st, sub, _, occs, avail = prep
    ch_old = m._resolve(rawi, choice, occs, avail)
    live = m._live(occs, ch_old)
    full = apply(ws, live, ch_old)   # (the old engine's text without the stop form: the oracle, on the old engine's words)
    fam = apply(ws, [o for o in live if o.cat in FAMILY_CATS], ch_old)
    by_word = defaultdict(list)
    for o in live:
        by_word[o.word].append(o.cat)
    _, st, _, slots, pw, stops, nodata = new_passage(rawi, ref, None, choice, prep)
    passage = Passage(pw, stops, count_of(rawi))
    if choices_source() == "model":   # the model's resolved choice and stop form
        ch = r.selection
        waqf = {C.span.stop_word: r.waqf} if r.waqf is not None else {}
    else:
        ch = ch_old
        waqf = {w.slot: w.waqf for w in old if w.waqf is not None}   # the old engine's stop form of the stopped word
    params = make_params(m, rawi, slots, pw, live, ch, choice, waqf=waqf)
    hits = run(passage, tamper(params) if tamper else params)
    errs = {slots[h.word]: f"{h.key}={h.value}" for h in hits if h.error}
    at = {x: i for i, x in enumerate(slots)}
    # (a munfaṣil on a ṣilah letter or a yāʾ al-iḍāfah the earlier stratum left is where the old engine read another
    # rule's choice instead of having an occurrence: not compared)
    from mushaf_data.generate import WAQF_HAMZ_CATS, WAQF_RAWI
    new_sites = {(h.word + h.ask, h.rule) for h in hits
                 if not (h.rule == "munfasil" and h.seg < len(pw[h.word]) and pw[h.word][h.seg].tags & {"silah", "ya_idafa", "ya_zaida_letter"})
                 and not (rawi in WAQF_RAWI and h.key in WAQF_HAMZ_CATS)}   # (the waqf chapter's: §6, dropped by the old)
    cross = {h.word for h in hits if h.rule == "munfasil" and h.seg < len(pw[h.word])
             and pw[h.word][h.seg].tags & {"silah", "ya_idafa", "ya_zaida_letter"}}
    out = []
    for w in old:
        s = w.slot
        if w.source not in ("hafs", "farsh_text") or w.text is None:
            out.append((s, "skip:farsh_no_text", None, w.text, None))
            continue
        if s in nodata:
            out.append((s, "skip:variant_data", nodata[s], w.text, None))
            continue
        if w.text != full[s] and not (s == st and w.waqf is not None):
            # (the stop word's waqf form is the waqf stratum's, compared below)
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
        new = write(pw[at[s]], spine_signs().get(s))
        st_ = status(w.text, new)
        if st_ == "differ":
            asked = {(x[0], x[1]): x[2] for x in params.asked}   # the adapter's values, before any tamper
            st_ = _fault(s, at[s], w.text, pw, hits, by_word, nodata, old, ch_old,
                         lambda: _read_on(m, rawi, s, choice), new, asked, stopped=s == st) or st_
        out.append((s, st_, by_word.get(s, []), w.text, new))
        if sites is not None:
            for rule, cats in SITE_RULES.items():
                a = any(c in cats for c in by_word.get(s, []))
                if rule == "munfasil" and at[s] in cross:
                    continue
                b = (at[s], rule) in new_sites
                if a != b:
                    sites.append((s, rule, ("old only" if a else "new only") + _moved(at[s], hits, pw)))
    return out


def _moved(i: int, hits, pw) -> str:
    """Why a site is in one engine only, where the new passage shows it: an earlier rule of the new model touched the
    word or the end of the word before (a ṣilah letter written before the hamzah, a hamzah dropped or eased), so the
    rule read the segments it left (the old detectors read Ḥafṣ's text). '' where nothing earlier touched it."""
    near = sorted({h.rule for h in hits if h.touched and h.rule not in ("muttasil", "munfasil", "lazim", "badal")
                   and any(w == i or (w == i - 1 and j >= len(pw[w]) - 2) for w, j in h.touched)})
    return f" after {'+'.join(near)}" if near else ""


# the old engine's faults of docs/usul-model.md §8 (spike B), counted under their own headings instead of matched, and
# a difference that comes from a neighbour's text on variants.problems
FAULTS = {
    "tie:model_only": "a word at a site of a key the model ties to another by data/ties.yaml (Qālūn's silah_mim_hamza "
                      "to silah_mim, wafi 51, decided 2026-12-09), or the word after it, under a choice the old engine, "
                      "which has no such tie, reads with the key apart (CHOICE_REASONS, `_tie_slots`)",
    "fault:span_end": "a listed rule not applied to the last word of the span the old engine reads (99:8:6)",
    "fault:farsh_munfasil": "a munfaṣil the next word's farsh text creates, which the old detector (it needs Ḥafṣ's madd "
                            "sign) does not see (57:13:6)",
    "fault:cross_read": "the madd sign of a ṣilah letter before a hamzah, or of the madd before a first hamzah dropped "
                        "(isqāṭ), drawn from another rule's choice (munfaṣil read inside the ṣilah or the hamzatayn "
                        "transform; None where the āyah has no munfaṣil)",
    "fault:naql_wasl": "the article's hamzat al-waṣl after the istifhām written as its ibdāl alif whatever the chosen "
                       "hamzatayn_wasl wajh, where naql_word dropped the istifhām's hamzah (6:143:10; wafi 87 gives both "
                       "wujūh to every reader)",
    "fault:ghunna_alif": "the wāw or yāʾ after a fatḥ tanwīn written before its alif (or ى) not doubled for an "
                         "idghām without ghunnah: the old idgham_ghunna detector reads only the word's last written "
                         "letter (wafi 138: Khalaf merges every nūn sākinah and tanwīn into wāw and yāʾ without ghunnah)",
    "fault:dabt": "the ḍabṭ of a final nūn sākinah or tanwīn, or the shaddah after it, that does not fit the next word's "
                  "first letter in the old text itself (iẓhār, iqlāb, ikhfāʾ, idghām: wafi 138), where the new text does: "
                  "the old engine keeps Ḥafṣ's ḍabṭ, or a farsh text's typed one, where the reading's next letter is "
                  "another (KFGQPC's Qālūn 12:76, 104:8, 11:111, 64:9, 8:18 and al-Dūrī 40:35 write the new one)",
    "fault:stop_madd": "the munfaṣil's madd sign the spine writes on an āyah's last word before the next āyah's hamzah, "
                       "kept by the old engine on that word read at a stop whatever the rāwī's munfaṣil: it has no "
                       "munfaṣil occurrence at a stop, so a rāwī's qaṣr (wafi 74: Qālūn, al-Dūrī ʿan Abī ʿAmr, al-Sūsī, "
                       "Ibn Kathīr) is not applied; KFGQPC's Qālūn and al-Bazzī write 20:73:14 without it, its Ḥafṣ and "
                       "Warsh with it",
    "fault:farsh_madd": "the madd sign on a farsh text's own madd letter left off: before a letter sākin or doubled in "
                        "both states (lāzim, every reader: wafi 73, 79; idah 85) or before the next word's hamzah, the "
                        "vocative's included, where the rāwī's munfaṣil is not qaṣr (wafi 73-74; idah 83). The old engine "
                        "takes a farsh text's madd signs as typed: its munfaṣil detector needs the sign already there and "
                        "it has no lāzim detector inside a word (Ḥafṣ's text carries them); KFGQPC prints none of these "
                        "ruwāt, and draws the sign in the same shapes (Ḥafṣ 6:80:4 and 4:135:29, Warsh 37:102:17)",
    "fault:farsh_silah": "the first mīm of a word left doubled (Ḥafṣ's idghām of the mīm al-jamʿ into it) after a farsh "
                         "text that writes that mīm with its ṣilah, so nothing merges (ṣilah before a mutaḥarrik: wafi 51, "
                         "idah 57; KFGQPC's al-Bazzī writes 16:66:7 and 23:21:7 undoubled after his ṣilah, its Qālūn, "
                         "without it, doubled)",
    "data:next_word": "the next word's text is on variants.problems, so the rule reads a guess-free neighbour it cannot "
                      "have (31:13:6 before 31:13:7)",
}


def _read_on(m, rawi: str, slot: str, choice: dict) -> str | None:
    """The old engine's text of `slot` read with its span run on into the next āyah (so it is not the span's last
    word), or None at the Qurʾān's end."""
    order, pos = _spine_order()
    k = pos[slot]
    if k + 1 >= len(order):
        return None
    su, ay = slot.split(":")[:2]
    ns, na = order[k + 1].split(":")[:2]
    if (ns, na) == (su, ay):
        k = next((j for j in range(k, len(order)) if order[j].split(":")[:2] != [su, ay]), None)
        if k is None:
            return None
        ns, na = order[k].split(":")[:2]
    return next((w.text for w in m.read(rawi, f"{su}:{ay}-{ns}:{na}", choice) if w.slot == slot), None)


def _nun_end(segs) -> int | None:
    """The index of a final tanwīn or vowel-less nūn (an alif or ى after a fatḥ tanwīn, silent letters passed over)."""
    j = len(segs) - 1
    while j >= 0 and (segs[j].silent or (segs[j].rasm in ("ا", "ى") and segs[j].vowel is None and not segs[j].small
                                         and j and segs[j - 1].tanwin)):
        j -= 1
    if j >= 0 and (segs[j].tanwin or (segs[j].rasm == "ن" and segs[j].vowel is None and not segs[j].shadda
                                      and not segs[j].small and not segs[j].madd)):
        return j
    return None


def _dabt_fits(segs, nxt) -> bool | None:
    """Whether the ḍabṭ of the word's final nūn sākinah or tanwīn fits the next word's first segment (wafi 138; an
    independent restatement of the rule, so that a broken rule is not its own judge), or None if the word has none or
    nothing follows."""
    j = _nun_end(segs)
    if j is None or not nxt:
        return None
    x, n = segs[j], nxt[0]
    form = ("closed" if x.tanwin == "closed" else "iqlab" if x.tanwin == "iqlab" else "open") if x.tanwin else \
        ("closed" if x.sukun else "iqlab" if x.iqlab else "open")
    if n.hamzah is not None or n.wasl or n.rasm in "ءهعحغخ" or n.tags & {"seat"}:
        return form == "closed"
    if n.rasm == "ب":
        return form == "iqlab"
    return form == "open" and (n.shadda or n.rasm not in "رلمن")


def _next_hamzah(slot: str) -> bool:
    """The spine word after `slot`, in the same sūrah, opens with a hamzah."""
    from mushaf_model.sources import words as spine
    from mushaf_model.decode import decode
    order, pos = _spine_order()
    k = pos[slot]
    if k + 1 >= len(order) or order[k + 1].split(":")[0] != slot.split(":")[0]:
        return False
    return decode(spine()[order[k + 1]])[0].hamzah is not None


def _fault(slot, i, old_text, pw, hits, by_word, nodata, old_words, ch, read_on=None, new_text=None, asked=None,
           stopped=False):
    """Which heading of FAULTS a difference falls under, or None (a plain difference). `read_on()`: the old engine's
    text of the word when it is not the span's last (the span-end fault holds only if the new text is that)."""
    from mushaf_model.sources import words as spine
    from mushaf_model.decode import Undecodable, decode
    from mushaf_model.rules import last_sounding
    nxt = old_words[[w.slot for w in old_words].index(slot) + 1].slot \
        if slot != old_words[-1].slot else None
    if nxt in nodata:
        return "data:next_word"
    mine = [h for h in hits if h.word == i and h.touched]
    try:
        a = [x.but(order=None) for x in decode(old_text)]
    except Undecodable:
        return None
    b = [x.but(tags=frozenset()) for x in pw[i]]
    diff = [j for j in range(max(len(a), len(b))) if j >= len(a) or j >= len(b) or a[j] != b[j]]
    only_madd = len(a) == len(b) and diff and all(a[j].but(madd=False) == b[j].but(madd=False) for j in diff)
    if slot == old_words[-1].slot and any(h.rule == "silah_listed" for h in mine) and read_on is not None \
            and read_on() == new_text:
        return "fault:span_end"
    cats = by_word.get(slot, [])
    if "naql_word" in cats and "hamzatayn_wasl" in cats and ch.get("hamzatayn_wasl") == "wasl_tashil" \
            and len(a) == len(b) + 1 and a[1].small == "alif" and b[0] == a[0].but(hamzah="above", tashil=True) and a[2:] == b[1:]:
        # (the old naql_word wrote ءَآل as an alif with a dagger alif and hamzatayn_wasl, after it, found no seat)
        return "fault:naql_wasl"
    prev = old_words[[w.slot for w in old_words].index(slot) - 1].slot if slot != old_words[0].slot else None
    k = _nun_end(a)
    dabt = [j for j in diff if j < len(a) and j < len(b) and
            ((j == k and a[j].but(tanwin=None, sukun=False, iqlab=False) == b[j].but(tanwin=None, sukun=False, iqlab=False))
             or (j == 0 and a[j].but(shadda=False) == b[j].but(shadda=False)))]
    if len(a) == len(b) and diff and dabt == diff:
        def segs_of(sl):
            t = next((w.text for w in old_words if w.slot == sl), None)
            try:
                return decode(t) if t else None
            except Undecodable:
                return None
        nxt = old_words[[w.slot for w in old_words].index(slot) + 1].slot if slot != old_words[-1].slot else None
        old_next, old_prev = segs_of(nxt) if nxt else None, segs_of(prev) if prev else None
        # (not over a sūrah's end: neither engine writes a word for the next sūrah's first letter, so a difference
        # there is no fault of the old engine's ḍabṭ: part 3c, 467 of the model's own were counted here)
        same_sura = lambda s: s is not None and s.split(":")[0] == slot.split(":")[0]   # noqa: E731
        ok = True
        if k is not None and k in diff:
            new_next = pw[i + 1] if i + 1 < len(pw) else None
            ok = (nxt is None or same_sura(nxt)) and \
                _dabt_fits(a, old_next or new_next) is False and _dabt_fits(b, new_next) is True
        if 0 in diff and ok:
            # (a doubled first letter after a word whose last letter has its vowel: nothing merges into it)
            voweled = lambda w: (j := last_sounding(w)) is not None and w[j].vowel and not w[j].tanwin  # noqa: E731
            ok = i > 0 and old_prev is not None and same_sura(prev) and (
                _dabt_fits(old_prev, a) is False or (a[0].shadda and voweled(old_prev))) and (
                _dabt_fits(pw[i - 1], b) is True or (not b[0].shadda and voweled(pw[i - 1])))
        if ok:
            return "fault:dabt"
    if i and len(a) == len(b) and diff == [0] and b[0] == a[0].but(shadda=True) and prev \
            and "idgham_ghunna" not in by_word.get(prev, []) \
            and any(h.word == i - 1 and h.rule == "ghunna" and h.value == "bila_ghunna" for h in hits) \
            and (asked or {}).get((prev, "idgham_ghunna")) == "bila_ghunna" \
            and pw[i - 1][-1].rasm in ("ا", "ى") and any(s.tanwin == "open" for s in pw[i - 1][-3:]):
        return "fault:ghunna_alif"
    if stopped and only_madd and "munfasil" not in by_word.get(slot, []) and slot in spine() \
            and all(a[j].madd and not b[j].madd for j in diff) and diff == [last_sounding(b)] \
            and decode(spine()[slot])[diff[0]].madd and _next_hamzah(slot) \
            and any(h.rule == "munfasil" and h.value == "qasr" and (asked or {}).get((slot, "munfasil")) == "qasr"
                    for h in hits if h.word == i):
        # (the stop word keeps the spine's madd sign of its waṣl into the next āyah whatever the rāwī's munfaṣil: the old
        # engine has no munfaṣil occurrence at a stop; the new rule gave his qaṣr)
        return "fault:stop_madd"
    munf = [h for h in hits if h.word == i and h.rule == "munfasil"]
    if only_madd and "munfasil" not in ch and munf \
            and all(h.value == "qasr" and (asked or {}).get((slot, "munfasil")) == "qasr" for h in munf):
        # (the rāwī's own munfaṣil is qaṣr, the new rule applied it; the old transform read None as «not qaṣr»: on a
        # ṣilah letter, or on the madd before a first hamzah it dropped)
        return "fault:cross_read"
    if only_madd and any(h.rule == "munfasil" for h in mine) and "munfasil" not in by_word.get(slot, []) and nxt \
            and next((w for w in old_words if w.slot == nxt)).source == "farsh_text" and nxt in spine() \
            and decode(spine()[nxt])[0].hamzah is None:
        return "fault:farsh_munfasil"
    word = next(w for w in old_words if w.slot == slot)
    if only_madd and word.source == "farsh_text" and all(not a[j].madd and b[j].madd for j in diff):
        old_next = next((w.text for w in old_words if w.slot == nxt), None) if nxt else None
        try:
            first = decode(old_next)[0] if old_next else None
        except Undecodable:
            first = None
        munfasil = (asked or {}).get((slot, "munfasil"))
        if all(_farsh_madd(a, j, first, munfasil) for j in diff):
            return "fault:farsh_madd"
    if diff == [0] and len(a) == len(b) and a[0].shadda and b[0] == a[0].but(shadda=False) and a[0].rasm == "م" \
            and prev and prev in spine():
        p = next(w for w in old_words if w.slot == prev)
        try:
            ps = decode(p.text)
        except Undecodable:
            ps = None
        hafs_prev = decode(spine()[prev])
        if ps and p.source == "farsh_text" and _silah_mim_end(ps) and hafs_prev[-1].rasm == "م" \
                and hafs_prev[-1].vowel is None:
            return "fault:farsh_silah"
    return None


def _farsh_madd(a, j: int, first, munfasil: str | None) -> bool:
    """`fault:farsh_madd` at segment j of the old text `a` (restated from the pages, not from the rules, so that a broken
    rule is not its own judge): j is a madd letter of the old text itself, and what follows it in that text makes a
    madd every reader draws (a letter sākin or doubled in both states: wafi 73, 79) or, where the rāwī's munfaṣil is
    not qaṣr, a hamzah (the next word's `first`, or the hamzah after the vocative's yāʾ or the hāʾ of tanbīh: wafi 73-74)."""
    s = a[j]
    if s.vowel or s.shadda or s.sukun or s.silent or s.hamzah is not None or s.wasl or s.tanwin:
        return False
    k = j - 1
    while k >= 0 and a[k].silent:
        k -= 1
    if s.small not in ("alif", "waw", "ya"):
        if k < 0 or a[k].tanwin or not ((s.rasm in ("ا", "ى") and a[k].vowel == "a") or (s.rasm == "و" and a[k].vowel == "u")
                                         or (s.rasm == "ي" and a[k].vowel == "i")):
            return False
    n = j + 1
    while n < len(a) and a[n].silent:
        n += 1
    long_munfasil = munfasil not in (None, "qasr")
    if n == len(a):
        return first is not None and first.hamzah is not None and long_munfasil
    x = a[n]
    if x.hamzah is not None:
        return long_munfasil and s.small == "alif" and k >= 0 and a[k].rasm in ("ي", "ه") and a[k].vowel == "a" \
            and (k == 0 or (k == 1 and a[0].rasm in ("و", "ف")))
    return x.shadda or x.sukun or (x.rasm is not None and not x.small and x.vowel is None and not x.wasl)


def _silah_mim_end(segs) -> bool:
    """The word ends in a mīm with ḍammah and the ṣilah's wāw after it (small or written)."""
    return len(segs) >= 2 and segs[-1].vowel is None and (segs[-1].small == "waw" or segs[-1].rasm == "و") \
        and segs[-2].rasm == "م" and segs[-2].vowel == "u"


# --- the parts ------------------------------------------------------------------------------------------------------

def part_hafs(suras: list[int], tamper=None) -> dict:
    """Base words + Ḥafṣ's values → the spine, one passage over the chosen sūrahs (a stop after each sūrah). `tamper`
    as in `compare`."""
    from mushaf_data.api import Mushaf
    from mushaf_model.sources import words
    from mushaf_model.base import base
    from mushaf_model.rules import FAMILY, Passage, run
    from mushaf_model.signs import spine as spine_signs
    from mushaf_model.write import write
    W = words()
    SG = spine_signs()
    keep = set(suras)
    slots = [s for s in W if int(s.split(":")[0]) in keep]
    ws = [base(s) for s in slots]
    stops = {i for i in range(len(slots)) if i + 1 == len(slots) or slots[i].split(":")[0] != slots[i + 1].split(":")[0]}
    # the word after the last sūrah, as context (the spine is written joined)
    order = list(W)
    k = order.index(slots[-1])
    ctx = [base(order[k + 1])] if k + 1 < len(order) else []
    p = make_params(Mushaf(), "hafs", slots + order[k + 1:k + 2], ws + ctx)
    hits = run(Passage(ws + ctx, stops), tamper(p) if tamper else p)
    fams = defaultdict(set)
    for h in hits:
        if h.touched or h.error:
            fams[h.word].add(FAMILY[h.rule])
    bad = [(s, W[s], write(w, SG.get(s)), sorted(fams.get(i, ()))) for i, (s, w) in enumerate(zip(slots, ws))
           if write(w, SG.get(s)) != W[s]]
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
            if status in ("differ", "boundary", "skip:unsupported") or status in FAULTS:
                ex[status].append((slot, old, new, detail))
        # the keys of these families with more than one value, and where (for the wujūh part)
        if choices_source() == "model":
            from mushaf_model.choices import of
            C = of(rawi, str(s))
            for x in C.sites:
                k = x.answer.key
                if x.answer.base in FAMILY_CATS and len(C.avail[k]) > 1:
                    keys[k].add(C.span.all[x.i])
            continue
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
            ch = choices_of(m, rawi, ref)
            fam = [k for k in ch if (k.split("@")[0] in FAMILY_CATS) and len(ch[k]) > 1]
            other = [k for k in ch if k not in fam and not k.startswith("farsh:") and k != "waqf" and len(ch[k]) > 1]
            for combo in itertools.product(*[list(ch[k]) for k in fam]):
                c = dict(zip(fam, combo))
                res = None
                for oc in itertools.islice(itertools.product(*[list(ch[k]) for k in other]), 64):
                    try:
                        sel = {**c, **dict(zip(other, oc))}
                        res = compare(m, rawi, ref, sel)
                        break
                    except ValueError as e:
                        if "taḥrīr" not in str(e):
                            raise
                if res is None:
                    refused[str(c)] += 1
                    continue
                for k, v in c.items():
                    hit[k].add(v)
                ts = None
                for slot, status, detail, old, new in res:
                    if status == "differ":   # (a key the old engine reads apart: tie:model_only, `_tie_slots`)
                        if ts is None:
                            from mushaf_model.choices import of
                            ts = _tie_slots(rawi, sel, of(rawi, ref))
                        if slot in ts:
                            status = "tie:model_only"
                    cnt[status] += 1
                    if status in ("differ", "boundary", "skip:unsupported") or status in FAULTS:
                        ex[status].append((slot, old, new, (detail, c)))
    return rawi, {"count": cnt, "ex": dict(ex), "hit": {k: sorted(v) for k, v in hit.items()},
                  "want": {k: None for k in keys}, "refused": dict(refused)}


def _waqf_ayat(rawi: str, suras: list[int], sample: int) -> list[str]:
    """Āyāt whose last word the waqf stratum changes for the rāwī at a stop: up to `sample` per shape of the stop (the
    old engine's labels for the spine word, mushaf_data.waqf.forms, and the classes of its hamzahs, mushaf_model.waqf),
    in different sūrahs where there are enough."""
    from mushaf_model.sources import words
    from mushaf_data.waqf import forms
    from mushaf_model.decode import decode
    from mushaf_model.waqf import spots
    last: dict[str, str] = {}
    for slot in words():
        if int(slot.split(":")[0]) in suras:
            last[_ayah(slot)] = slot
    by_shape: dict[tuple, list[str]] = defaultdict(list)
    for ref, slot in last.items():
        labs = tuple(lab for lab, _ in forms(words()[slot], rawi))
        if labs != ("tahqiq",):   # (the shape: the old labels and the new classes of the spine word)
            by_shape[labs + tuple(h.name for h in spots(decode(words()[slot]), waqf_scope(rawi)))].append(ref)
    picks = []
    for labs, refs in sorted(by_shape.items()):
        seen, pick = set(), []
        for r in refs:   # first one per sūrah, then the rest
            if r.split(":")[0] not in seen:
                seen.add(r.split(":")[0])
                pick.append(r)
        picks.append(pick + [r for r in refs if r not in pick])
    out = [r for p in picks for r in p[:sample]]
    n = sample
    while len(out) < 10 * sample and any(len(p) > n for p in picks):   # a rāwī with few shapes (Hishām): more of each
        out += [p[n] for p in picks if len(p) > n]
        n += 1
    return out


def _rawi_waqf(args) -> tuple[str, dict]:
    """The waqf stratum's sample: āyāt whose last word has a hamzah the stop changes (`_waqf_ayat`), read with each
    stop form the old engine offers there (`Mushaf.choices`' `waqf` key); a form taḥrīr refuses with the default
    choices is read with the first allowed values of the other keys."""
    rawi, suras, sample = args
    from mushaf_data.api import Mushaf
    m = Mushaf()
    cnt, ex, refused = Counter(), defaultdict(list), Counter()
    words_seen, pairs = set(), 0
    for ref in _waqf_ayat(rawi, suras, sample):
        ch = choices_of(m, rawi, ref)
        labs = list(ch.get("waqf") or [""])
        other = [k for k in ch if k != "waqf" and not k.startswith("farsh:") and len(ch[k]) > 1]
        for lab in labs:
            c = {"waqf": lab} if lab else {}
            res = None
            for oc in itertools.islice(itertools.product(*[list(ch[k]) for k in other]), 64):
                try:
                    res = compare(m, rawi, ref, {**c, **dict(zip(other, oc))})
                    break
                except ValueError as e:
                    if "taḥrīr" not in str(e) and "has no waqf" not in str(e):
                        raise
            if res is None:
                refused[lab] += 1
                continue
            stop = res[-1][0]
            for slot, status, detail, old, new in res:
                if slot != stop:
                    continue   # the āyah's other words are the default part's
                cnt[status] += 1
                if not status.startswith("skip:"):
                    words_seen.add(slot)
                    pairs += 1
                if status in ("differ", "boundary", "skip:unsupported") or status in FAULTS or status.startswith("skip:"):
                    ex[status].append((slot, old, new, (detail, c)))
    return rawi, {"count": cnt, "ex": dict(ex), "words": len(words_seen), "pairs": pairs, "refused": dict(refused)}


# the reasons a form set of the waqf stratum (mushaf_model.waqf.forms, al-Murādī's regular way) differs from the old
# engine's (mushaf_data.waqf.forms); a derivation the old engine lacks names its own reason (Derivation.new)
ORACLE = {
    "mixed": "a combination of a qiyāsī derivation of one hamzah with a rasmī one of another: the old engine's "
             "unrestricted product; al-Murādī's regular way is the product within one madhhab (muradi 225-226), the mixed "
             "one an option",
    "fault:imala_vowel": "the old function reads a hamzah whose fatḥah is drawn as the imālah sign as sākin "
                         "(mushaf_data.waqf.vowel finds no vowel mark), so its naql moves no vowel (ٱلسُّوٓأَىٰٓ 30:10 for "
                         "Ḥamzah's ruwāt, who tilt it); the naql moves the hamzah's vowel (wafi 112-113; muradi 194)",
    "budur65": "two tas-hīls after an alif with different lengths, which the old engine leaves out (budur 65) and "
               "al-Murādī's count of هؤلاء keeps (15 on the qiyās, muradi 225)",
}


def _imala_vowel(w, combo, old_text: str) -> bool:
    """`fault:imala_vowel`: the old text is the new one but for one letter that lacks the vowel the new one gives it,
    and that vowel is the vowel of a tilted hamzah the combination moved by naql or idghām."""
    from mushaf_model.decode import Undecodable, decode
    from mushaf_model.waqf import apply
    new = apply(w, combo)
    try:
        old = decode(old_text)
    except Undecodable:
        return False
    a = [x.but(tags=frozenset()) for x in new]
    b = [x.but(tags=frozenset(), order=None) for x in old]
    if len(a) != len(b):
        return False
    diff = [j for j in range(len(a)) if a[j] != b[j]]
    vowels = {d.takhfif: hz.vowel for hz, d in combo if hz.vowel and
              any(x.hamzah is not None and x.imala for x in w)}
    return len(diff) == 1 and b[diff[0]] == a[diff[0]].but(vowel=None) and \
        a[diff[0]].vowel in {v for t, v in vowels.items() if t in ("naql", "idgham")}


def rawi_word(m, rawi: str, slot: str):
    """The word at `slot` as the rāwī reads it, before any rule: the variant of his farsh text's group where he has one
    (the group `Mushaf.prepare` hands over with the default choices, as `compare` builds the passage), else the base
    word. None where his text is on variants.problems (`compare` skips it as variant_data)."""
    from mushaf_model.base import base
    from mushaf_model.variants import for_rawi, lookup
    if not for_rawi(rawi, slot):
        return base(slot)
    if passage_source() == "model":
        from mushaf_model.span import read
        sub = read(rawi, _ayah(slot)).sub
    else:
        sub = m.prepare(rawi, _ayah(slot))[3]
    if slot in sub and sub[slot][0]:
        v = lookup(slot, sub[slot][2]) if sub[slot][2] else None
        return v.segments() if v is not None else None
    return base(slot)


def stopped_word(m, rawi: str, slot: str):
    """`rawi_word` through the rāwī's strata a-e at a stop (the waqf stratum's input); None as `rawi_word`."""
    from mushaf_model.rules import RULES, Passage, run
    w = rawi_word(m, rawi, slot)
    if w is not None:
        run(Passage([w], {0}), make_params(m, rawi, [slot], [w]), [r for r in RULES if r.stratum != "f"])
    return w


def _prev_slot(slot: str) -> str | None:
    """The spine word before `slot` in its sūrah (the word read joined to it), or None at a sūrah's start."""
    order, pos = _spine_order()
    k = pos.get(slot)
    if not k or order[k - 1].split(":")[0] != slot.split(":")[0]:
        return None
    return order[k - 1]


def waqf_oracle(ruwat: list[str], suras: list[int]) -> dict:
    """The old engine's stop forms (mushaf_data.waqf.forms) as the oracle of the waqf stratum's (mushaf_model.waqf), over
    every word of the chosen sūrahs with a hamzah after its first letter, or opening with one after the sākin that ends
    the word before (waqf.initial_spot, against mushaf_data.waqf.forms_initial), for each rāwī of the waqf chapter: the word as
    the rāwī reads it (`rawi_word`: his farsh text's variant where he has one) through the new strata a-e at a stop,
    written, is given to the old function; the new forms are read from the segments. For each word: `equal` (the same combinations: every
    old label is a combination of the new default forms with the old text, and every default combination has an old
    label), else each difference under a reason (`ORACLE`, or the `new` of the derivation the old engine lacks), or
    `differ` (an old label with no combination, or another text)."""
    from mushaf_data.api import Mushaf
    from mushaf_model.sources import words
    from mushaf_data.waqf import forms as old_forms, forms_initial as old_forms_initial
    from mushaf_model import waqf as Q
    from mushaf_model.rules import RULES, Passage, run
    from mushaf_model.write import write
    m = Mushaf()
    rules = [r for r in RULES if r.stratum != "f"]
    out = {}
    for rawi in ruwat:
        scope = waqf_scope(rawi)
        words_n, cnt, why, ex = 0, Counter(), Counter(), defaultdict(list)
        for slot, t in words().items():
            if int(slot.split(":")[0]) not in suras:
                continue
            w = rawi_word(m, rawi, slot)
            if w is None:
                cnt["skip:variant_data"] += 1
                continue
            ps = _prev_slot(slot)
            prev = rawi_word(m, rawi, ps) if ps and w and w[0].hamzah is not None else None
            if prev is None and not any(Q._is_hamzah(c) for c in Q.clusters(w)[1:]):
                continue
            if prev is not None:   # (the word before, read joined to it: the first hamzah's class, waqf.initial_spot)
                run(Passage([prev, w], {1}), make_params(m, rawi, [ps, slot], [prev, w]), rules)
            else:
                run(Passage([w], {0}), make_params(m, rawi, [slot], [w]), rules)
            hz = Q.spots(w, scope, prev)
            if not hz:
                continue
            words_n += 1
            initial = hz[0].position == "initial"
            cnt["initial"] += initial
            text = write(w)
            old = old_forms_initial(text, rawi) if initial else old_forms(text, rawi)
            every = {}
            for c in Q.combos(w, scope, mixed=True, extra_length=True, prev=prev):
                every.setdefault(Q.label(tuple(d for _, d in c)), c)
            results = Q.forms(w, scope, prev=prev)
            keys = {}
            for r in results:
                for ds in r.derivations:
                    keys[tuple(ds)] = r
            olds = {lab for lab, _ in old}
            reasons = set()
            for lab, otext in old:
                c = every.get(lab)
                if c is None or write(Q.apply(w, c)) != otext:
                    tilted = c is not None and _imala_vowel(w, c, otext)
                    reasons.add("fault:imala_vowel" if tilted else "differ")
                    if not tilted:
                        ex["differ"].append((slot, lab, otext))
                    continue
                ds = tuple(d for _, d in c)
                if ds not in keys:
                    mixed = {d.madhhab for d in ds} >= {"q", "r"}
                    reasons.add("mixed" if mixed else "differ")
                    if not mixed:
                        ex["differ"].append((slot, lab, "(not among the default forms)"))
            for r in results:
                labs = set(r.labels)
                if labs & olds:
                    continue
                if labs:   # an old label the old engine did not offer for this word
                    tl = {d.length for d in r.derivations[0] if d.takhfif == "tashil" and d.length}
                    reasons.add("budur65" if len(tl) > 1 else "differ")
                    if len(tl) <= 1:
                        ex["differ"].append((slot, sorted(labs), "(not offered by the old engine)"))
                else:
                    reasons.add(next(d.new for d in r.derivations[0] if d.old is None))
            if not reasons:
                cnt["equal"] += 1
            for r in reasons:
                why[r] += 1
                if len(ex[r]) < 3 and r != "differ":
                    ex[r].append((slot, t))
        out[rawi] = {"words": words_n, "count": cnt, "why": why, "ex": dict(ex)}
    return out


# --- the statements layer against the adapter (§8 step 3) -------------------------------------------------------------

def table_places() -> dict[str, set[str]]:
    """Every slot today's tables name, raw (flagged and filtered places included), by the keys it concerns: a listed
    entry's places with every key of its table (as a case or as listed), place_wujuh's with its category, the yāʾ
    places with every yāʾ key, and the lemma slots with the keys of their table."""
    from mushaf_data import usul_tables as T
    from mushaf_data import yamlio
    from mushaf_data.paths import DATA
    from mushaf_model.statements import load
    S = load()
    keys_of = {}
    for k, v in S.keys.items():
        for t in {v.get("table"), v.get("listed")} - {None}:
            keys_of.setdefault(t, set()).add(k)
    out: dict[str, set[str]] = {}
    for t, tab in T.tables().items():
        for e in tab.get("listed") or []:
            for pl in e.get("places") or []:
                out.setdefault(pl, set()).update(keys_of.get(t, ()))
    for e in yamlio.safe_load((DATA / "place_wujuh.yaml").read_text(encoding="utf-8")) or []:
        out.setdefault(e["word"], set()).add(e["category"])
    for pl in T._ya_places():
        out.setdefault(pl, set()).update(k for k in S.keys if k.startswith("ya_idafa_"))
    for ss in S.lemma_slots.values():
        for pl in ss:
            out.setdefault(pl, set()).update(keys_of.get("ibdal_sakin", ()))
    return out


def _rawi_statements(args) -> tuple[str, dict]:
    """For one rāwī: the resolver's values and choice key against the adapter's (adapter.values, Mushaf._key)."""
    rawi, suras, places = args
    from types import SimpleNamespace
    from mushaf_data.api import Mushaf
    from mushaf_model.sources import words
    from mushaf_model import adapter as A
    from mushaf_model.base import base
    from mushaf_model.rules import Passage, run
    from mushaf_data.generate import WAQF_HAMZ_CATS, WAQF_RAWI
    from mushaf_model.statements import Params, load
    S = load()
    m, mk = Mushaf(), Mushaf("kubra")
    asked = set()
    W = words()
    slots = [x for x in W if int(x.split(":")[0]) in suras]

    class Rec(Params):
        def answer(self, key, i):
            asked.add((key, self.slots[i]))
            return super().answer(key, i)
    ws = [base(x) for x in slots]
    stops = {i for i in range(len(slots)) if i + 1 == len(slots) or slots[i].split(":")[0] != slots[i + 1].split(":")[0]}
    run(Passage(ws, stops, S.values(rawi, "count", "")[0]), Rec(rawi, slots, words=ws))
    sites = {(k, x) for k, x in asked if k != "waqf"}
    n_run = len(sites)
    sites |= {(k, x) for x, ks in places.items() for k in ks}
    away = [(k, "") for k in S.keys]
    cnt, bad, keybad = Counter(), [], []
    for (k, x), mm, ed in [(s_, m, "sughra") for s_ in sorted(sites)] + [(s_, m, "sughra") for s_ in away] \
            + [(s_, mk, "kubra") for s_ in away]:
        old, oldkey = A.values(mm, rawi, k, x)
        a = S.resolve(rawi, k, x, edition=ed)
        cnt["compared"] += 1
        if a.values != old:
            bad.append((k, x, ed, old, a.values, a.statement.get("row") if a.statement else None))
        if a.base != oldkey:
            bad.append((k, x, ed, f"key read {oldkey}", f"key read {a.base}", None))
        if oldkey in WUJUH and x and ed == "sughra" and not (rawi in WAQF_RAWI and oldkey in WAQF_HAMZ_CATS):
            # (no choice exists for the waqf chapter's keys of its ruwāt: Mushaf._occs drops those occurrences)
            o = SimpleNamespace(cat=oldkey, word=x, alt=A.alt_wujuh(m).get((rawi, x, oldkey), (None,))[0], key=None)
            m._key(rawi, o)
            cnt["keys"] += 1
            if (o.key or o.cat) != a.key:
                keybad.append((k, x, o.key or o.cat, a.key))
    return rawi, {"count": cnt, "run": n_run, "bad": bad, "keybad": keybad}


def part_statements(ruwat: list[str], suras: list[int], jobs=None, show: int = 30) -> int:
    places = table_places()
    with ProcessPoolExecutor(jobs) as ex:
        res = dict(ex.map(_rawi_statements, [(r, suras, places) for r in ruwat]))
    tot, nb, nk = Counter(), 0, 0
    print("\nThe statements layer against the adapter (values, their order, the key read; and the choice key):")
    for rawi, r in res.items():
        tot.update(r["count"])
        nb += len(r["bad"])
        nk += len(r["keybad"])
        print(f"  {rawi:18} {r['count']['compared']:7} sites ({r['run']} asked by the rules), {len(r['bad'])} differ; "
              f"choice keys {r['count']['keys']}, {len(r['keybad'])} differ")
        for x in r["bad"][:show]:
            print(f"      DIFFER {x}")
        for x in r["keybad"][:show]:
            print(f"      KEY {x}")
    print(f"  total {tot['compared']} (rāwī, key, site) compared, {nb} differ; choice keys {tot['keys']}, {nk} differ")
    return nb + nk


# --- the relation layer against the old engine's taḥrīr (§8 step 4) ---------------------------------------------------

PROVE_SEED, PROVE_DRAWS = 1, 20   # render.pack prove's defaults, as build/pack/proof.json records them


def _old_cons(rawi: str) -> list[dict]:
    """The constraints the old engine checks for the rāwī (mushaf_data.constraints.allowed: with `cats`, not enforced
    false)."""
    from mushaf_data.constraints import CONSTRAINTS
    return [c for c in CONSTRAINTS if "cats" in c and c.get("enforced") is not False and rawi in c["rawi"]]


class _RelPage:
    """One built page pack of one rāwī, read for the relation proof: its keys, the span's sites and tags, the stop word and
    each stop label's combination in the waqf stratum."""

    def __init__(self, m, rawi: str, pack: dict, R, need_tags: set, model_keys: bool = False):
        from render import page as P
        self.rawi, self.pack, self.R = rawi, pack, R
        self.page = pack["page"]
        self.u = [(k, w) for k, w, kind in pack["keys"] if kind == "u"]
        self.span = [k for k, _ in self.u]
        self.offered = {k: list(w) for k, w in self.u}
        self.model_bad: list = []
        if model_keys:
            self._from_model(m, P)
        if choices_source() == "model":
            self._from_choices(P, need_tags)
        else:
            self.labels = next((list(w) for k, w, kind in pack["keys"] if kind == "w"), None)
            self.sites = self._sites(m, need_tags)
            self.word, self.combo = None, {}
            if self.labels:
                self.word = m.stop_word(rawi, P.covering_ref(P.page_lines(self.page)))
                self.combo = self._combos()
        self.new_tied = R.tied(rawi, self.span, self.offered, self.sites)
        self.first = next((it["slot"] for ln in pack["view"]["lines"] for it in ln.get("items", []) if it["t"] == "word"),
                          "?")

    def _from_model(self, m, P) -> None:
        """The three madd keys that change no text (SITE_KEYS) in the span and their values from the new model's own sites
        (`key_sites` over the page's span as render.pack reads it), in place of the pack's: the relation then judges the
        rows over them from the model. `model_bad`: each key whose values the pack and the model give otherwise, or that
        one of them has and the other not."""
        ref, stop = P.page_span(self.rawi, P.page_lines(self.page))
        _, new, _ = key_sites(m, self.rawi, ref, stop)
        mk: dict[str, list] = {}
        for (_, k), v in new.items():
            mk.setdefault(k, v)
        pk = {k: list(w) for k, w in self.u if k.split("@")[0] in SITE_KEYS}
        self.model_bad = [(k, pk.get(k), mk.get(k)) for k in sorted(set(pk) | set(mk)) if pk.get(k) != mk.get(k)]
        self.span = [k for k in self.span if k.split("@")[0] not in SITE_KEYS] + list(mk)
        self.offered = {**{k: v for k, v in self.offered.items() if k.split("@")[0] not in SITE_KEYS}, **mk}
        self.model_keys = len(mk)

    def _from_choices(self, P, need: set) -> None:
        """`--choices model`: the page's keys, ties, stop forms and sites from mushaf_model/choices.py over the page's span
        as render.pack reads it, in place of the pack's (a copy of the pack with the model's `keys` and `tied`, which the
        enumeration and the draws read): the uṣūl keys (`avail`, in its order), the `farsh:` keys, the `waqf` key where the
        stop word has more than one form; the stop word's text is the model's (written with the spine's signs), which the
        old verdict's at_stop reads."""
        from mushaf_model.choices import of
        from mushaf_model.signs import spine
        from mushaf_model.write import write
        ref, stop = P.page_span(self.rawi, P.page_lines(self.page))
        C = of(self.rawi, ref, stop)
        keys = [[k, list(v), "u"] for k, v in C.avail.items()] + [[k, list(v), "f"] for k, v in C.farsh.items()]
        if len(C.forms) > 1:
            keys.append(["waqf", [lab for lab, _ in C.forms], "w"])
        self.pack = {**self.pack, "keys": keys, "tied": dict(C.tied)}
        self.u = [(k, w) for k, w, kind in keys if kind == "u"]
        self.span = [k for k, _ in self.u]
        self.offered = {k: list(w) for k, w in self.u}
        self.labels = [lab for lab, _ in C.forms] if len(C.forms) > 1 else None
        self.sites = {k: v for k, v in C.tag_sites().items() if k in need}
        self.word, self.combo = None, {}
        if self.labels:
            self.word = write(C.stop_text, spine().get(C.span.stop_word))
            self.combo = {lab: c for lab, c in C.forms}

    def _sites(self, m, need: set) -> dict:
        """key → the tag sets of its sites' words, for the keys an equality row selects by tag (the rules of the page view:
        the old engine's category per slot, the key `cat@slot` where the page has one; the tags of the word as the rāwī
        reads it, `rawi_word`: his farsh variant's, else the base word's)."""
        from mushaf_model.base import base
        out: dict[str, list] = {}
        names = set(self.span)
        for ln in self.pack["view"]["lines"]:
            for it in ln.get("items", []):
                if it["t"] != "word":
                    continue
                for r in it.get("rules", []):
                    slot = r.get("slot", it["slot"])
                    k = f"{r['cat']}@{slot}" if f"{r['cat']}@{slot}" in names else r["cat"]
                    if k in need:
                        w = rawi_word(m, self.rawi, slot)
                        w = base(slot) if w is None else w
                        out.setdefault(k, []).append(frozenset().union(*(s.tags for s in w)) if w else frozenset())
        return out

    def _combos(self) -> dict:
        """stop label → its combination of (Hamzah, Derivation) in the waqf stratum, the stop word decoded from the old
        engine's reading of it (every option and the mixed product on, as act_waqf looks a label up)."""
        from mushaf_model import waqf as Q
        from mushaf_model.decode import decode
        w = decode(self.word)
        out = {}
        for c in Q.combos(w, waqf_scope(self.rawi), **Q.ALL_OPTIONS):
            out.setdefault(Q.label(tuple(d for _, d in c)), c)
        missing = [lab for lab in self.labels if lab not in out]
        if missing:
            raise AssertionError(f"{self.rawi} p{self.page}: stop labels with no combination: {missing}")
        return out

    def selection(self, assign: dict[int, int], tied: dict) -> dict:
        """The uṣūl keys' values: `assign` (index into pack keys → wajh index; others the default), then `tied`."""
        keys = self.pack["keys"]
        ch = {}
        for i, (k, w, kind) in enumerate(keys):
            if kind == "u":
                ch[k] = w[assign.get(i, 0)]
        for k, p in tied.items():
            if k in ch and p in ch:
                ch[k] = ch[p]
        return ch

    # the two engines' verdicts: (label read at the stop, sorted ids of what refuses)
    def old(self, ch: dict, lab: str | None, free: bool, cons: list[dict]):
        from mushaf_data.constraints import allowed, at_stop
        if self.labels and free:
            lab = next((f for f in self.labels if allowed(self.rawi, at_stop(ch, self.word, f), cons)), self.labels[0])
        x = at_stop(ch, self.word, lab) if self.labels else ch
        return lab, sorted(c["id"] for c in cons if not allowed(self.rawi, x, [c]))

    def new(self, ch: dict, lab: str | None, free: bool, scope: str = "span", reading: dict | None = None):
        sel = reading if reading is not None else ch

        def ref(lb):
            return self.R.check(self.rawi, sel, scope=scope, span=self.span, offered=self.offered, sites=self.sites,
                                waqf=self.combo.get(lb) if lb is not None else None)
        if self.labels and free:
            lab = next((f for f in self.labels if not ref(f)), self.labels[0])
        return lab, sorted({r.row for r in ref(lab)})


def _reading_selection(R, rawi: str, ch: dict, everything: dict) -> dict:
    """The page's selection made whole for scope="reading": every key the rāwī has on any page (`everything`: key → its
    values, default first) at its default, except a key an equality row (with no site selector) makes follow a key of the
    selection that has the same values: that key's value (the reader chose it once)."""
    out = dict(ch)
    follow = {r["keys"][0]: r["keys"][1] for r in R.rows(rawi)[1] if "keys" in r and not (r.get("where") or {})}
    for k, vals in everything.items():
        if k in out:
            continue
        p = follow.get(k)
        if p in out and set(everything.get(p, ())) == set(vals):
            out[k] = out[p]
        else:
            out[k] = vals[0]
    return out


def _rawi_relations(args, R=None) -> tuple[str, dict]:
    """One rāwī: every built page pack (render.pack's), with constraint_proof's enumeration and prove's random draws
    (the same pages, seeds and order), each judged by the old engine (mushaf_data.constraints.allowed and at_stop, the
    stop form as Mushaf.read picks it) and by the relation (mushaf_model.relations, `scope`: "span" is today's); the
    equalities' ties against the pack's `tied`; and scope="reading" on the same cases. `pages_only`: those pages, and
    no draws (the tests' sample); `R`: a Relations of the caller's (a broken copy)."""
    rawi, limit, samples, pages_only, scope = args
    import random
    from mushaf_data.api import Mushaf
    from mushaf_model.relations import load
    from render.pack import load_rawi, prove_pages, random_choice
    R = R or load()
    m = Mushaf()
    cons = _old_cons(rawi)
    packs, _ = load_rawi(rawi)
    if pages_only:
        packs = {p: x for p, x in packs.items() if p in pages_only}
    need = {r["keys"][0] for r in R.rows(rawi)[1] if "keys" in r and (r.get("where") or {}).get("tag")}
    # a rāwī with a row over a key of SITE_KEYS (Warsh): those keys from the new model's sites, not the pack's
    imps, eqs = R.rows(rawi)
    named = [p.get("key", "") for r in imps for p in r["over"]] + [k for r in eqs for k in r.get("keys", [])]
    model_keys = any(k.split("@")[0] in SITE_KEYS for k in named)
    pages = {p: _RelPage(m, rawi, pk, R, need, model_keys) for p, pk in sorted(packs.items())}
    everything: dict[str, list] = {}
    for pg in pages.values():
        for k, w in pg.u:
            everything.setdefault(k, list(w))
    res = {"pages": len(pages), "tie_bad": [], "enum": Counter(), "draw": Counter(), "bad": [], "scope_ex": [],
           "scope_rows": Counter(),
           "waqf_pages": sum(1 for pg in pages.values() if pg.labels), "refusals": Counter(),
           "model": (sum(getattr(pg, "model_keys", 0) for pg in pages.values()),
                     [(p, x) for p, pg in pages.items() for x in pg.model_bad]) if model_keys else None}

    def judge(kind, pg, assign, choice_lab, free):
        ch_old = pg.selection(assign, pg.pack["tied"])
        ch_new = pg.selection(assign, pg.new_tied)
        lo, old = pg.old(ch_old, choice_lab, free, cons)
        whole = _reading_selection(R, rawi, ch_new, everything)
        ln, new = pg.new(ch_new, choice_lab, free, scope=scope, reading=whole if scope == "reading" else None)
        c = res[kind]
        c["cases"] += 1
        c["refused_old"] += bool(old)
        c["refused_new"] += bool(new)
        for x in old:
            res["refusals"][f"{kind}:{x}"] += 1
        if old != new or (lo != ln):
            c["differ"] += 1
            if len(res["bad"]) < 20:
                res["bad"].append((kind, pg.page, pg.first, {k: v for k, v in ch_new.items()
                                                             if v != pg.offered.get(k, [None])[0]}, lo, old, ln, new))
        _, rd = pg.new(ch_new, choice_lab, free, scope="reading", reading=whole)
        if bool(rd) != bool(new):
            c["scope_differ"] += 1
            c["span_only" if new else "reading_only"] += 1
            why = tuple(sorted(set(rd) - set(new))) or tuple(new)
            res["scope_rows"][f"{kind}:{'+'.join(why)}"] += 1
            if len(res["scope_ex"]) < 3 and all(x[-1] != why for x in res["scope_ex"]):
                res["scope_ex"].append((kind, pg.page, pg.first, {k: v for k, v in ch_new.items()
                                                                  if v != pg.offered.get(k, [None])[0]}, why))
        return bool(old)

    # the ties
    for p, pg in pages.items():
        if pg.new_tied != pg.pack["tied"]:
            res["tie_bad"].append((p, pg.pack["tied"], pg.new_tied))
    # constraint_proof's enumeration (render.pack): every combination of the switchable uṣūl and waqf keys up to `limit`,
    # else `samples` random ones, one rng for the rāwī in page order
    rng = random.Random(rawi)
    for p, pg in pages.items():
        keys = pg.pack["keys"]
        sw = [i for i, (k, w, kind) in enumerate(keys) if kind in ("u", "w") and len(w) > 1 and k not in pg.pack["tied"]]
        sizes = [len(keys[i][1]) for i in sw]
        total = 1
        for s in sizes:
            total *= s
        combos = (itertools.product(*[range(s) for s in sizes]) if total <= limit
                  else (tuple(rng.randrange(s) for s in sizes) for _ in range(samples)))
        wi = next((i for i, k in enumerate(keys) if k[2] == "w"), None)
        for combo in combos:
            assign = dict(zip(sw, combo))
            lab = keys[wi][1][assign.get(wi, 0)] if wi is not None else None
            judge("enum", pg, assign, lab, False)
    # prove's random draws: its pages (render.pack.prove_pages), four to a job, each job's rng seeded as _prove_job's; a
    # draw is a case when the old engine accepts it, else counted refused, up to 20 cases or 100 draws a page
    if not pages_only:
        sel = prove_pages([rawi])[rawi]
        for i in range(0, len(sel), 4):
            chunk = sel[i:i + 4]
            rng = random.Random(f"{PROVE_SEED}:{rawi}:{chunk[0]}")
            for p in chunk:
                pg = pages[p]
                pos = {k[0]: j for j, k in enumerate(pg.pack["keys"])}
                n = tries = 0
                while n < PROVE_DRAWS and tries < PROVE_DRAWS * 5:
                    tries += 1
                    choice = random_choice(pg.pack, rng)
                    assign = {pos[k]: pg.pack["keys"][pos[k]][1].index(v) for k, v in choice.items()
                              if pg.pack["keys"][pos[k]][2] == "u"}
                    lab = choice.get("waqf")
                    free = pg.labels is not None and lab not in (pg.labels or ())
                    if judge("draw", pg, assign, lab, free):
                        res["draw"]["refused"] += 1
                        continue
                    n += 1
                    res["draw"]["accepted"] += 1
    return rawi, res


def waqf_seam(ruwat: list[str], suras: list[int], R=None) -> dict:
    """The stop rows over the waqf stratum's derivations, against the old engine on every word of the chosen sūrahs:
    khallad_sakt_al_waqf (each stop label of every word with a hamzah after lām al-taʿrīf, with sakt_al sakt and none:
    the old at_stop + allowed against the row over the article hamzah's derivation), and hamzah_hishm_two_tashil (each
    combination of a word with two hamzahs or more whose label the old engine has: offered by mushaf_data.waqf.forms
    exactly when the equality row accepts it), and khalaf_sakt_mafsul_waqf (`_initial_seam`: each default stop form of every
    word opening with a hamzah after the sākin of the word before, with sakt_mafsul sakt and none; not enforced today, so
    judged as if it were)."""
    from mushaf_data.api import Mushaf
    from mushaf_data.constraints import allowed, at_stop
    from mushaf_model.sources import words
    from mushaf_data.waqf import al_part, forms as old_forms
    from mushaf_model import waqf as Q
    from mushaf_data.constraints import CONSTRAINTS
    from mushaf_model.relations import load
    from mushaf_model.rules import RULES, Passage, run
    from mushaf_model.write import write
    m, R = Mushaf(), R or load()
    rules = [r for r in RULES if r.stratum != "f"]
    out = {}
    for rawi in ruwat:
        scope = waqf_scope(rawi)
        cons = [c for c in _old_cons(rawi) if any(k == "waqf_al" for k in c["cats"])]
        # the rows over the first hamzah after the word before's sākin (khalaf_sakt_mafsul_waqf: not enforced today, so
        # both sides are judged as if it were, to say what enforcing it would refuse)
        ini_ids = {r["id"] for r in R.implications if rawi in (r.get("ruwat") or [])
                   and any((p.get("waqf") or {}).get("position") == "initial" for p in r["over"])}
        ini_cons = [dict(c, enforced=True) for c in CONSTRAINTS if "cats" in c and "waqf_initial" in c["cats"]
                    and rawi in c["rawi"]]
        cnt, bad = Counter(), []
        for slot in words():
            if int(slot.split(":")[0]) not in suras:
                continue
            w = rawi_word(m, rawi, slot)
            if ini_ids and w and w[0].hamzah is not None:
                _initial_seam(m, rawi, slot, scope, rules, R, ini_ids, ini_cons, cnt, bad)
            if w is None or not any(Q._is_hamzah(c) for c in Q.clusters(w)[1:]):
                continue
            w = stopped_word(m, rawi, slot)
            hz = Q.spots(w, scope)
            if not hz:
                continue
            text = write(w)
            olds = {lab for lab, _ in old_forms(text, rawi)}
            combos = Q.combos(w, scope, **Q.ALL_OPTIONS)
            by_label = {}
            for c in combos:
                by_label.setdefault(Q.label(tuple(d for _, d in c)), c)
            if cons and any(al_part(text, lab) is not None for lab in olds):
                for lab in sorted(olds):
                    for v in ("sakt", "none"):
                        o = all(allowed(rawi, at_stop({"sakt_al": v}, text, lab), [c]) for c in cons)
                        n = R.valid(rawi, {"sakt_al": v}, span=["sakt_al"], scope="span", waqf=by_label[lab])
                        cnt["sakt_al cases"] += 1
                        cnt["sakt_al refused"] += not o
                        if o != n:
                            bad.append(("sakt_al", slot, lab, v, o, n))
            if len(hz) > 1:
                for c in combos:
                    lab = Q.label(tuple(d for _, d in c))
                    if lab is None:
                        continue   # a derivation the old engine lacks: not the old engine's to judge
                    o = lab in olds
                    n = not [r for r in R.check(rawi, {}, scope="span", waqf=c) if r.row == "hamzah_hishm_two_tashil"]
                    cnt["two_tashil cases"] += 1
                    cnt["two_tashil refused"] += not n
                    if o != n:
                        bad.append(("two_tashil", slot, lab, o, n))
        out[rawi] = {"count": cnt, "bad": bad}
    return out


def _initial_seam(m, rawi, slot, scope, rules, R, ini_ids, ini_cons, cnt, bad) -> None:
    """`waqf_seam` for a word opening with a hamzah after the sākin that ends the word before (waqf.initial_spot): each
    default combination of its stop forms with sakt_mafsul sakt and none, the relation's rows over that hamzah (not
    enforced: `enforced=False`) against the constraint's tuples read as the old at_stop reads waqf_al (the stop's value
    naql where the hamzah's vowel moves, else the sakt_mafsul value; the old engine has no such stop form, so the
    derivation says which it is)."""
    from mushaf_data.constraints import allowed
    from mushaf_model import waqf as Q
    from mushaf_model.rules import Passage, run
    ps = _prev_slot(slot)
    prev = rawi_word(m, rawi, ps) if ps else None
    w = rawi_word(m, rawi, slot)
    if prev is None or w is None:
        return
    run(Passage([prev, w], {1}), make_params(m, rawi, [ps, slot], [prev, w]), rules)
    hz = Q.spots(w, scope, prev)
    if not hz or hz[0].position != "initial":
        return
    cnt["initial words"] += 1
    for c in Q.combos(w, scope, prev=prev):
        first = c[0][1]
        for v in ("sakt", "none"):
            oc = {"sakt_mafsul": v, "waqf_initial": "naql" if first.takhfif == "naql" else v}
            o = all(allowed(rawi, oc, [x]) for x in ini_cons)
            n = not [x for x in R.check(rawi, {"sakt_mafsul": v}, span=["sakt_mafsul"], scope="span", waqf=c,
                                        enforced=False) if x.row in ini_ids]
            cnt["sakt_mafsul cases"] += 1
            cnt["sakt_mafsul refused"] += not n
            if o != n:
                bad.append(("sakt_mafsul", slot, "+".join(d.id for _, d in c), v, o, n))


def part_relations(ruwat: list[str], suras: list[int], jobs=None, show: int = 30, seam: bool = True) -> int:
    """`--part relations`: the relation layer (mushaf_model/relations.py) against the old engine's taḥrīr on every built
    page pack, and the waqf seam over the spine (`waqf_seam`)."""
    import time
    t0 = time.time()
    with ProcessPoolExecutor(jobs) as ex:
        res = dict(ex.map(_rawi_relations, [(r, 4096, 2000, None, "span") for r in ruwat]))
    print("\nThe relation layer against the old engine's taḥrīr (render.pack's proof enumeration on every built page; "
          "prove's draws; scope span):")
    tot = {"enum": Counter(), "draw": Counter()}
    nbad = 0
    for rawi, r in res.items():
        e, d = r["enum"], r["draw"]
        tot["enum"].update(e)
        tot["draw"].update(d)
        nbad += e["differ"] + d["differ"] + len(r["tie_bad"])
        print(f"  {rawi:18} pages {r['pages']} (waqf {r['waqf_pages']}); enumeration {e['cases']} refused "
              f"{e['refused_old']}/{e['refused_new']} differ {e['differ']}; draws {d['cases']} (accepted {d['accepted']}, "
              f"refused {d['refused']}) differ {d['differ']}; ties differ {len(r['tie_bad'])}")
        for x in r["bad"][:show]:
            print(f"      DIFFER {x}")
        for x in r["tie_bad"][:show]:
            print(f"      TIE {x}")
        if r.get("model") is not None:
            n, mb = r["model"]
            nbad += len(mb)
            print(f"      {', '.join(SITE_KEYS)} from the new model's sites: {n} (page, key) on {r['pages']} pages, "
                  f"{len(mb)} differ from the pack's")
            for x in mb[:show]:
                print(f"      MODEL {x}")
    e, d = tot["enum"], tot["draw"]
    print(f"  total: enumeration {e['cases']} compared, refused {e['refused_old']} (old) / {e['refused_new']} (new), "
          f"{e['differ']} differ; draws {d['accepted']} cases, {d['refused']} refused, {d['differ']} differ")
    by = Counter()
    for r in res.values():
        by.update(r["refusals"])
    print("  refusals by constraint (old engine): " + ", ".join(f"{k} {v}" for k, v in sorted(by.items())))
    print("\nScope (docs/usul-model.md §10.1, decided: reading): the same cases judged with scope=\"reading\" (the page's "
          "selection made whole with the rāwī's defaults; a key tied to one it follows takes its value):")
    for rawi, r in res.items():
        e, d = r["enum"], r["draw"]
        if e["scope_differ"] or d["scope_differ"]:
            print(f"  {rawi:18} enumeration {e['scope_differ']} of {e['cases']} (refused by reading only "
                  f"{e['reading_only']}, by span only {e['span_only']}); draws {d['scope_differ']} of {d['cases']} "
                  f"({d['reading_only']} / {d['span_only']})")
            print("      by row: " + ", ".join(f"{k} {v}" for k, v in sorted(r["scope_rows"].items())))
            for x in r["scope_ex"]:
                print(f"      e.g. {x}")
    others = [rw for rw, r in res.items() if not (r["enum"]["scope_differ"] or r["draw"]["scope_differ"])]
    print(f"  no difference: {', '.join(others)}")
    if seam:
        wr = [x for x in ruwat if waqf_scope(x) != "none"]
        print("\nThe waqf seam (the stop rows over the waqf stratum's derivations, every word with a hamzah):")
        with ProcessPoolExecutor(jobs) as ex:
            sres = {}
            for part in ex.map(waqf_seam, [[x] for x in wr], [suras] * len(wr)):
                sres.update(part)
        for rawi, r in sres.items():
            print(f"  {rawi:18} " + (", ".join(f"{k} {v}" for k, v in sorted(r["count"].items())) or "no word a stop row binds") +
                  f"; differ {len(r['bad'])}")
            for x in r["bad"][:show]:
                print(f"      DIFFER {x}")
            nbad += len(r["bad"])
    print(f"  ({time.time() - t0:.0f} s)")
    return nbad


# --- the three madd keys that change no text (docs/history-usul-model.md, "Stage 0, part 1") ---------------------------------

SITE_KEYS = ("madd_arid", "lin_hamz", "madd_lazim_haraka")


def key_sites(m, rawi: str, ref: str, stop: bool | None = None, keys=SITE_KEYS, tamper=None, rules=None):
    """The sites of `keys` in one span by both engines: `old` {(slot, choice key): values} from Mushaf.prepare's
    occurrences (each occurrence's own wujūh, `_occ_wujuh`, in order); `new` the same from the new rules' hits over the
    passage `_passage` builds (the site's slot; the statements' answer there: its choice key and values; the reader's
    first value everywhere); `skip` {slot: reason} for the span's words the new model is not compared on: a farsh word
    with no written text (`farsh_no_text`: the old engine keeps no rule on it) and a text on variants.problems
    (`variant_data`). Sites on the word after the stop (context only) are not the span's. `tamper(params) -> params` and
    `rules` (in place of mushaf_model.rules.RULES): the tests' broken parameters and rules."""
    from mushaf_model.rules import Passage, run
    from mushaf_model.statements import Params
    prep = m.prepare(rawi, ref, stop)
    occs = prep.occs
    old = {}
    for o in occs:
        if o.cat in keys:
            old.setdefault((o.word, o.key or o.cat), list(m._occ_wujuh(rawi, o)))
    sl, _, sub, slots, pw, stops, nodata = new_passage(rawi, ref, stop, None, prep)
    p = Params(rawi, slots, {}, words=pw)
    if tamper:
        p = tamper(p)
    hits = run(Passage(pw, stops, count_of(rawi)), p, *([rules] if rules is not None else []))
    span = set(sl)
    new = {}
    for h in hits:
        i = h.word + h.ask
        if h.key in keys and slots[i] in span:
            a = p.answer(h.key, i)
            new.setdefault((slots[i], a.key), list(a.values))
    skip = {x: "variant_data" for x in nodata}
    skip.update({x: "farsh_no_text" for x in sl if sub.get(x, ("", ""))[1] == "none"})
    return old, new, skip


def _cmp_sites(where: str, old: dict, new: dict, skip: dict, cnt: Counter, bad: list, skipped: list) -> None:
    for k in sorted(set(old) | set(new)):
        slot, key = k
        if slot in skip:
            cnt["skip:" + skip[slot]] += 1
            skipped.append((where, slot, key, skip[slot], "old" if k in old else "", "new" if k in new else ""))
            continue
        cnt["compared"] += 1
        cnt["key:" + key.split("@")[0]] += 1
        if k not in old:
            bad.append((where, slot, key, "new only", new[k]))
        elif k not in new:
            bad.append((where, slot, key, "old only", old[k]))
        elif old[k] != new[k]:
            bad.append((where, slot, key, old[k], new[k]))


def _rawi_sites(args) -> tuple[str, dict]:
    """One rāwī: each sūrah read whole (waṣl, the stop at its end: `Mushaf.read`'s default) and each āyah read alone
    with a stop at its end, the three keys' sites by both engines (`key_sites`)."""
    rawi, suras = args
    from mushaf_data.api import Mushaf
    from mushaf_model.sources import words
    m = Mushaf()
    ayat: dict[int, list[str]] = {}
    for x in words():
        a, b, _ = x.split(":")
        if int(a) in suras and f"{a}:{b}" not in ayat.setdefault(int(a), []):
            ayat[int(a)].append(f"{a}:{b}")
    res = {"sura": Counter(), "ayah": Counter(), "bad": [], "skipped": []}
    for s in suras:
        _cmp_sites(str(s), *key_sites(m, rawi, str(s)), res["sura"], res["bad"], res["skipped"])
        for ref in ayat.get(s, []):
            _cmp_sites(ref + " stop", *key_sites(m, rawi, ref, True), res["ayah"], res["bad"], res["skipped"])
    return rawi, res


def sites_words(suras: list[int]) -> dict:
    """The tags the three keys' rules read (`arid`, `lin`) against the old engine's detectors on the word alone
    (mushaf_data.usul.detect with the word as the stop): every spine word of the sūrahs and every farsh group's text as
    data/farsh_text stores it (the old engine's input) against its variant's segments; a text with no variant
    (variants.problems) is listed with what the old detectors find in it."""
    from mushaf_model.sources import words
    from mushaf_data.usul import detect
    from mushaf_model import base as B
    from mushaf_model.variants import problems, variants
    pairs = (("arid", "madd_arid"), ("lin", "lin_hamz"))
    cnt, bad, nov = Counter(), [], []

    def one(slot, text, w, what):
        tags = set().union(*(x.tags for x in w)) if w else set()
        cats = {o.cat for o in detect([(slot, text)], stop=slot)}
        cnt[what] += 1
        for tag, cat in pairs:
            cnt[f"{what} {tag}"] += tag in tags
            if (tag in tags) != (cat in cats):
                bad.append((what, slot, text, tag, "old" if cat in cats else "new"))
    for slot, text in words().items():
        if int(slot.split(":")[0]) in suras:
            one(slot, text, B._base(slot), "spine")
    for slot, vs in variants().items():
        if slot[0].isdigit() and int(slot.split(":")[0]) not in suras:
            continue
        for v in vs:
            one(slot, v.text, v.word, "farsh")
    for pr in problems():
        cats = {o.cat for o in detect([(pr.slot, pr.text)], stop=pr.slot)}
        nov.append((pr.slot, pr.kind, ",".join(pr.readers), sorted(c for _, c in pairs if c in cats)))
    return {"count": cnt, "bad": bad, "no_variant": nov}


def part_sites(ruwat: list[str], suras: list[int], jobs=None, show: int = 30) -> int:
    """`--part sites`: the three madd keys that change no text (madd_arid, lin_hamz, madd_lazim_haraka), the new rules'
    sites against the old engine's occurrences."""
    import time
    t0 = time.time()
    w = sites_words(suras)
    c = w["count"]
    print("\nThe three madd keys that change no text (madd_arid, lin_hamz, madd_lazim_haraka): the rules' tags against the "
          "old detectors on the word alone (every spine word as a stop, every farsh text):")
    print(f"  spine words {c['spine']} (arid {c['spine arid']}, lin {c['spine lin']}); farsh texts {c['farsh']} (arid "
          f"{c['farsh arid']}, lin {c['farsh lin']}); {len(w['bad'])} differ")
    for x in w["bad"][:show]:
        print(f"      DIFFER {x}")
    for x in w["no_variant"]:
        print(f"  no variant (variants.problems): {x[0]} {x[1]} ({x[2]}); the old detectors find {x[3] or 'neither'} in it")
    res: dict[str, dict] = {}
    with ProcessPoolExecutor(jobs) as ex:   # (three jobs a rāwī, every third sūrah each: the āyāt are most of the time)
        for rawi, r in ex.map(_rawi_sites, [(r, [s for s in suras if s % 3 == k]) for r in ruwat for k in range(3)]):
            t = res.setdefault(rawi, {"sura": Counter(), "ayah": Counter(), "bad": [], "skipped": []})
            for k, v in r.items():
                t[k] += v
    print("\nTheir sites and values by both engines (each sūrah read whole; each āyah alone with a stop at its end): "
          "same (slot, choice key), same values in the same order:")
    tot = {"sura": Counter(), "ayah": Counter()}
    nbad = len(w["bad"])
    for rawi, r in res.items():
        tot["sura"].update(r["sura"])
        tot["ayah"].update(r["ayah"])
        nbad += len(r["bad"])
        sk = Counter(x[3] for x in r["skipped"])
        print(f"  {rawi:18} sūrahs {r['sura']['compared']} sites, āyāt {r['ayah']['compared']}; {len(r['bad'])} differ"
              + (f"; skipped {dict(sk)}: " + " ".join(sorted({f'{x[1]} {x[2]}' for x in r['skipped']})) if sk else ""))
        for x in r["bad"][:show]:
            print(f"      DIFFER {x}")
    for kind, t in tot.items():
        keys = ", ".join(f"{k[4:]} {v}" for k, v in sorted(t.items()) if k.startswith("key:"))
        skips = ", ".join(f"{k[5:]} {v}" for k, v in sorted(t.items()) if k.startswith("skip:"))
        print(f"  total, {'each sūrah whole' if kind == 'sura' else 'each āyah, stopped'}: {t['compared']} compared "
              f"({keys})" + (f"; skipped {skips}" if skips else ""))
    print(f"  {nbad} differ ({time.time() - t0:.0f} s)")
    return nbad


# --- the passage: mushaf_model/span.py against Mushaf.prepare --------------------------------------------------------

def passage_diff(m, rawi: str, ref: str, stop: bool | None = None, choice: dict | None = None, tamper=None,
                 cnt: Counter | None = None) -> list[tuple]:
    """The model's passage (mushaf_model.span.read) against the old engine's for one span: [(what, old, new)] for each
    part that differs. Compared: the span's slots; the words before the uṣūl (Mushaf.prepare's `ws`, the context word
    with them where the passage does not stop); the stop; each slot's farsh options (data/farsh_books) and the farsh text,
    source and group read there (`sub`); the group key read at each farsh word; the `farsh:` keys of the span with their
    values and options in order (Mushaf.farsh_texts, as Mushaf.choices and render.pack list them); the words the rules
    are given (`_passage` over the old span: slots, segments, stops, the texts without a variant); and the stop word
    (Mushaf.stop_word: whether there is one, and that it is the stop slot). `tamper(span) -> span`: the tests' broken
    passage. `cnt` receives what was compared."""
    from mushaf_model import span as S
    from mushaf_model.variants import group_key
    sl, ws, st, sub, farsh, _, _ = m.prepare(rawi, ref, stop, choice)
    P = S.read(rawi, ref, stop, choice)
    if tamper:
        P = tamper(P)
    out = []

    def cmp(what, a, b):
        if a != b:
            out.append((what, a, b))

    cmp("slots", list(sl), P.slots)
    cmp("texts", list(ws), P.texts)
    cmp("stop", st, P.stop)
    cmp("farsh", list(farsh.items()), list(P.farsh.items()))
    cmp("sub", list(sub.items()), list(P.sub.items()))
    cmp("chosen", {s: group_key(t[2]) for s, t in sub.items() if t[2]}, P.chosen)
    okeys = [(f"farsh:{s}", list(m.farsh_texts(rawi, s).items())) for s in sl if len(m.farsh_texts(rawi, s)) > 1]
    cmp("keys", okeys, [(k, list(v.items())) for k, v in P.keys.items()])
    oslots, opw, ostops, onodata = _passage(ws, st, sub)
    cmp("passage", oslots, P.all)
    cmp("stops", ostops, P.stops)
    cmp("nodata", onodata, P.nodata)
    pw = P.words()
    if len(opw) == len(pw):
        for s, a, b in zip(oslots, opw, pw):
            if a != b:
                out.append(("words", s, (a, b)))
    else:
        out.append(("words", len(opw), len(pw)))
    sw = m.stop_word(rawi, ref, stop)
    cmp("stop_word", st if sw is not None else None, P.stop_word)
    if cnt is not None:
        hafs = set(S.span("hafs", ref))
        cnt["spans"] += 1
        cnt["slots"] += len(sl)
        cnt["added"] += sum(1 for s in sl if s not in hafs)
        cnt["empty"] += len(hafs - set(sl))
        cnt["stops"] += st is not None
        cnt["stop words"] += sw is not None
        cnt["context"] += len(oslots) > len(sl)
        cnt["farsh words"] += len(sub)
        cnt["no text"] += sum(1 for t in sub.values() if t[1] == "none")
        cnt["khulf keys"] += len(okeys)
        cnt["no variant"] += len(onodata)
    return out


def _sample_refs(suras: list[int]) -> list[tuple[str, bool | None]]:
    """Āyah ranges for the passage part: in each sūrah its first half (the default stop), a run to its end read on
    (stop False), its last āyah into the next sūrah's first two (a stop), one āyah alone read on and one stopped; and the
    āyāt and ranges around the slots data/spine/slots.yaml adds or empties (a span ending on one, beginning after one,
    each stop)."""
    from mushaf_model import sources
    from mushaf_model.span import parse_ref
    n: dict[int, int] = {}
    for x in sources.words():
        a, b, _ = x.split(":")
        n[int(a)] = max(n.get(int(a), 0), int(b))
    out = []
    for s in suras:
        k = n[s]
        out += [(f"{s}:1-{max(1, k // 2)}", None), (f"{s}:{max(1, k // 3)}-{s}:{k}", False), (f"{s}:{(k + 1) // 2}", False),
                (f"{s}:{max(1, k // 4)}", True)]
        if s + 1 in n:
            out.append((f"{s}:{k}-{s + 1}:2", True))
    d = sources.slot_data()
    for x in [a["after"] for a in d.get("added") or []] + [e["slot"] for e in d.get("empty") or []]:
        s, a, _ = (int(y) for y in x.split(":"))
        if s not in suras:
            continue
        for ref in (f"{s}:{a}", f"{s}:{max(1, a - 1)}-{a}", f"{s}:{a}-{min(n[s], a + 1)}"):
            out += [(ref, st) for st in (None, True, False)]
    seen = set()
    return [r for r in out if not (r in seen or seen.add(r)) and parse_ref(r[0])]


def _page_refs(rawi: str, suras: list[int]) -> list[tuple[int, str, bool | None]]:
    """Each page of the 604 whose āyāt touch the sūrahs, as render.page reads it for the rāwī (page_span: ref and stop)."""
    from render import page as P
    keep = set(suras)
    out = []
    for p in range(1, 605):
        lines = P.page_lines(p)
        tw = P.text_words(lines)
        if int(tw[0][0].split(":")[0]) in keep or int(tw[-1][-1].split(":")[0]) in keep:
            ref, stop = P.page_span(rawi, lines)
            out.append((p, ref, stop))
    return out


def _rawi_passage(args) -> tuple[str, dict]:
    """One rāwī, one kind of span: `sura` (each read whole), `page` (each page as the render reads it), `ayah` (each āyah
    alone, the default stop), `range` (_sample_refs), `choice` (every non-default value of every `farsh:` key, each on
    its own, over the sūrah, the āyah and the page that hold it)."""
    rawi, kind, suras = args
    from mushaf_data.api import Mushaf, span
    from mushaf_model.sources import words
    m = Mushaf()
    cnt, bad = Counter(), []

    def one(where, ref, stop=None, choice=None):
        for d in passage_diff(m, rawi, ref, stop, choice, cnt=cnt):
            bad.append((where, ref, stop, choice, *d))

    if kind == "sura":
        for s in suras:
            one("sura", str(s))
    elif kind == "page":
        for p, ref, stop in _page_refs(rawi, suras):
            one(f"page {p}", ref, stop)
    elif kind == "ayah":
        keep, seen = set(suras), set()
        for x in words():
            a, b, _ = x.split(":")
            if int(a) in keep and (a, b) not in seen:
                seen.add((a, b))
                one("ayah", f"{a}:{b}")
    elif kind == "range":
        for ref, stop in _sample_refs(suras):
            one("range", ref, stop)
    elif kind == "choice":
        page_of = {}
        for p, ref, stop in _page_refs(rawi, suras):
            from render import page as P
            for ln in P.text_words(P.page_lines(p)):
                for w in ln:
                    page_of[w] = (p, ref, stop)
        for s in suras:
            for slot in span(rawi, str(s)):
                ts = list(m.farsh_texts(rawi, slot))
                if len(ts) < 2:
                    continue
                cnt["keys"] += 1
                for v in ts[1:]:
                    c = {f"farsh:{slot}": v}
                    cnt["values"] += 1
                    one("choice sura", str(s), None, c)
                    one("choice ayah", _ayah(slot), None, c)
                    if slot in page_of:
                        p, ref, stop = page_of[slot]
                        one(f"choice page {p}", ref, stop, c)
    return rawi, {"kind": kind, "count": cnt, "bad": bad}


PASSAGE_KINDS = ("sura", "page", "ayah", "range", "choice")


def part_passage(ruwat: list[str], suras: list[int], jobs=None, show: int = 30) -> int:
    """`--part passage`: the model's passage (mushaf_model/span.py) against Mushaf.prepare, every rāwī, each kind of span."""
    import time
    t0 = time.time()
    res: dict[str, dict] = {}
    with ProcessPoolExecutor(jobs) as ex:
        for rawi, r in ex.map(_rawi_passage, [(x, k, suras) for x in ruwat for k in PASSAGE_KINDS]):
            res.setdefault(rawi, {})[r["kind"]] = r
    print("\nThe passage without the old engine (mushaf_model/span.py) against Mushaf.prepare: slots, words before the "
          "uṣūl, stop, farsh options, farsh text and group per slot, the farsh: keys and their values in order, the words "
          "given to the rules, the stop word:")
    tot = {k: Counter() for k in PASSAGE_KINDS}
    nbad = 0
    for rawi, rs in res.items():
        line = []
        for k in PASSAGE_KINDS:
            c = rs[k]["count"]
            tot[k].update(c)
            line.append(f"{k} {c['spans']}")
        b = [x for k in PASSAGE_KINDS for x in rs[k]["bad"]]
        nbad += len(b)
        ch = rs["choice"]["count"]
        print(f"  {rawi:18} spans: {', '.join(line)}; farsh: keys {ch['keys']}, values {ch['values']}; {len(b)} differ")
        for x in b[:show]:
            print(f"      DIFFER {str(x)[:400]}")
    for k, c in tot.items():
        print(f"  total {k:6}: {c['spans']} spans, {c['slots']} slots (added {c['added']}, empty {c['empty']}), stops "
              f"{c['stops']} (stop words {c['stop words']}), context words {c['context']}, farsh words {c['farsh words']} "
              f"(no text {c['no text']}, no variant {c['no variant']}), farsh: keys {c['khulf keys']}"
              + (f"; non-default farsh: values {c['values']} of {c['keys']} keys" if k == "choice" else ""))
    print(f"  {nbad} differ ({time.time() - t0:.0f} s)")
    return nbad


# --- the model's choices (docs/history-usul-model.md, "Stage 0, part 3a") ------------------------------------------------------

def _old_stop_label(m, rawi: str, ref: str, stop, choice: dict):
    """(the stop form Mushaf.read takes, or None; the error it raises, or None)."""
    try:
        ws = m.read(rawi, ref, choice, stop)
    except ValueError as e:
        return None, str(e)
    return next((w.waqf for w in ws if w.stop), None), None


def _err_kind(e: str | None) -> str | None:
    """The kind of a refusal by its message (Mushaf.read's and mushaf_model.choices'): taḥrīr, a value a key does not
    offer, a stop form the word lacks, a farsh text the rāwī lacks."""
    if e is None:
        return None
    for k, pat in (("tahrir", "taḥrīr:"), ("waqf", "has no waqf"), ("farsh", "has no text"), ("value", "here; has")):
        if pat in e:
            return k
    return "other: " + e[:80]


def choices_diff(m, rawi: str, ref: str, stop=None, choice=None, cnt=None, C=None) -> list[tuple]:
    """The model's choices (mushaf_model/choices.py `of`) against the old engine's for one span: the uṣūl keys
    (Mushaf.prepare's `avail`: which keys, their order, each key's values in order and their cites), the ties (api.tied),
    the `farsh:` keys, Mushaf.choices' dict (the untied keys, farsh, the `waqf` key's labels in order), the default
    selection (Mushaf._resolve) and the default stop form (Word.waqf). [(kind, detail)] for each difference; `cnt`
    counts what was compared."""
    from mushaf_data.api import tied
    from mushaf_model.choices import of
    from mushaf_model.statements import load
    S = load()
    choice = dict(choice or {})
    cnt = cnt if cnt is not None else Counter()
    out = []
    prep = m.prepare(rawi, ref, stop, choice)
    occs, avail = prep.occs, prep.avail
    C = C or of(rawi, ref, stop, choice)
    cnt["spans"] += 1
    ok, nk = list(avail), list(C.avail)
    cnt["keys"] += len(ok)
    nodata = set(C.span.nodata)
    for k in ok:
        if k not in C.avail:
            at = [o.word for o in occs if (o.key or o.cat) == k]
            out.append(("key old only" + (" (variant_data)" if set(at) <= nodata else ""), k, list(avail[k]), at))
    for k in nk:
        if k not in avail:
            at = [C.span.all[s.i] for s in C.sites if s.answer.key == k]
            stop_only = C.span.stop is not None and set(at) == {C.span.stop} and \
                (S.keys.get(k.split("@")[0]) or {}).get("order", [0])[0] == 2   # (a listed key)
            out.append(("key new only" + (" at the stop" if stop_only else " (variant_data)" if set(at) <= nodata
                                          else ""), k, list(C.avail[k]), at))
    a, b = [k for k in ok if k in C.avail], [k for k in nk if k in avail]
    if a != b:
        # over the (key, word) pairs both engines have, the order is the same: a site difference moved a key's first word
        po = {((o.key or o.cat), o.word) for o in occs}
        pn = {(x.answer.key, C.span.all[x.i]) for x in C.sites}
        a2 = list(dict.fromkeys(o.key or o.cat for o in occs if ((o.key or o.cat), o.word) in pn
                                and (o.key or o.cat) in avail))
        b2 = list(dict.fromkeys(x.answer.key for x in C.sites if (x.answer.key, C.span.all[x.i]) in po))
        if a2 == b2:
            out.append(("order after sites", a, b))
        else:   # the same first word for every key both have: the keys of one word ranked otherwise
            fo = {k: next(o.word for o in occs if (o.key or o.cat) == k and (k, o.word) in pn) for k in a2}
            fn = {k: C.span.all[next(x.i for x in C.sites if x.answer.key == k and (k, C.span.all[x.i]) in po)]
                  for k in b2}
            out.append(("order within a word" if fo == fn else "order", a, b))
    for k in a:
        if list(avail[k]) != list(C.avail[k]):
            out.append(("values", k, list(avail[k]), list(C.avail[k])))
        elif {v: list(c) for v, c in avail[k].items()} != C.avail[k]:
            out.append(("cites", k, dict(avail[k]), C.avail[k]))
    to = tied(occs, avail)
    if {k: v for k, v in to.items() if k in C.avail} != {k: v for k, v in C.tied.items() if k in avail}:
        out.append(("tied", to, C.tied))
    cnt["tied"] += len(to)
    fk = {k: v for k, v in C.farsh.items()}
    fo = {f"farsh:{s}": m.farsh_texts(rawi, s) for s in prep.slots if len(m.farsh_texts(rawi, s)) > 1}
    if fk != fo or list(fk) != list(fo):
        out.append(("farsh keys", fo, fk))
    cnt["farsh keys"] += len(fo)
    if not choice:
        oc, nc = m.choices(rawi, ref, stop), C.choices()
        lo, ln = list(oc.get("waqf") or []), list(nc.get("waqf") or [])
        cnt["waqf keys"] += bool(lo)
        cnt["stop forms"] += len(lo)
        if lo != ln:
            out.append(("waqf labels", lo, ln))
        ok_c = [k for k in oc if k in nc]
        if ok_c != [k for k in nc if k in oc] and a == b:
            out.append(("choices order", ok_c, [k for k in nc if k in oc]))
    # the default selection and stop form
    ch_old = m._resolve(rawi, choice, occs, avail)
    try:
        r = C.resolve(choice)
        nerr = None
    except ValueError as e:
        r, nerr = None, str(e)
    olab, oerr = _old_stop_label(m, rawi, ref, stop, choice) if C.span.stop_word else (None, None)
    cnt["defaults"] += 1
    if _err_kind(oerr) != _err_kind(nerr):
        out.append(("default refused", oerr, nerr))
    elif r is not None:
        if {k: v for k, v in ch_old.items() if k in C.avail} != {k: v for k, v in r.selection.items() if k in avail}:
            out.append(("default selection", ch_old, r.selection))
        if C.span.stop_word and olab != r.waqf:
            out.append(("default stop form", olab, r.waqf))
        cnt["default stop forms"] += r.waqf is not None
    return out


def resolve_diff(m, rawi: str, ref: str, stop, choice: dict, cnt: Counter, C=None) -> list[tuple]:
    """The resolved choice under a (non-default) `choice`: mushaf_model.choices' Choices.resolve against the old engine's
    Mushaf.read (accepted or refused, and the kind of refusal: taḥrīr, a value not offered, a stop form the word lacks, a
    farsh text the rāwī lacks), Mushaf._resolve's selection and the stop form read (Word.waqf)."""
    from mushaf_model.choices import of
    cnt["choices"] += 1
    olab, oerr = _old_stop_label(m, rawi, ref, stop, choice)
    try:
        C = of(rawi, ref, stop, choice) if C is None or any(k.startswith("farsh:") for k in choice) else C
        r, nerr = C.resolve(choice), None
    except ValueError as e:
        r, nerr = None, str(e)
    ko, kn = _err_kind(oerr), _err_kind(nerr)
    cnt[f"refused {ko}" if ko else "accepted"] += 1
    if ko != kn:
        return [("refusal", choice, oerr, nerr)]
    if r is None:
        return []
    prep = m.prepare(rawi, ref, stop, choice)
    ch = m._resolve(rawi, choice, prep.occs, prep.avail)
    out = []
    if {k: v for k, v in ch.items() if k in r.selection} != {k: v for k, v in r.selection.items() if k in ch}:
        out.append(("selection", choice, ch, r.selection))
    if olab != r.waqf:
        out.append(("stop form", choice, olab, r.waqf))
    return out


def _resolve_samples(m, rawi: str, suras: list[int], per_key: int) -> list[tuple[str, dict]]:
    """(āyah, choice) to resolve: per key with more than one value, up to `per_key` āyāt in different sūrahs, each with
    every non-default value alone and a value the key does not offer; every key at its last value (often refused by
    taḥrīr), and each of the first eight keys back at its first; per `farsh:` key, each other text; per stop word with
    more than one form, each label with each value of each other key (up to 60) and a label it lacks."""
    from mushaf_model.choices import of
    from mushaf_model.sources import words
    keep, seen, ayat = set(suras), set(), []
    for x in words():
        a, b, _ = x.split(":")
        if int(a) in keep and (a, b) not in seen:
            seen.add((a, b))
            ayat.append(f"{a}:{b}")
    got: dict = {}
    out = []
    for ref in ayat:
        C = of(rawi, ref)
        new = [k for k, v in C.choices().items()
               if len(v) > 1 and len(got.setdefault(k.split(":")[0], set())) < per_key
               and ref.split(":")[0] not in got[k.split(":")[0]]]
        if not new:
            continue
        for k in new:
            got[k.split(":")[0]].add(ref.split(":")[0])
            vals = list(C.choices()[k])
            for v in vals[1:]:
                out.append((ref, {k: v}))
            if not k.startswith("farsh:"):
                out.append((ref, {k: "__none__"}))
        last = {k: list(v)[-1] for k, v in C.avail.items() if len(v) > 1}
        if last:
            out.append((ref, last))
            for k in list(last)[:8]:   # (each key back at its first value, the others at their last)
                out.append((ref, {**last, k: next(iter(C.avail[k]))}))
        labs = list(C.choices().get("waqf") or [])
        if labs:   # (each stop form with each value of each other key: the rows over the stop form)
            pairs = [(lab, k, v) for lab in labs for k, vs in C.avail.items() if len(vs) > 1 for v in vs]
            out += [(ref, {"waqf": lab, k: v}) for lab, k, v in pairs[:60]]
            out.append((ref, {"waqf": "__none__"}))
    return out


def _rawi_choices(args) -> tuple[str, dict]:
    """One rāwī, one kind: `sura` (each whole), `page` (render.page's span), `ayah` (each alone, stopped), `resolve`
    (non-default choices, _resolve_samples). Each difference is (where, ref, stop, difference, its reason or None):
    the reason is read here, where the model's reading of the span is (`choice_reason`)."""
    rawi, kind, suras, per_key = args
    from mushaf_data.api import Mushaf
    from mushaf_model.sources import words
    from mushaf_model.choices import of
    m = Mushaf()
    cnt, bad = Counter(), []

    def span(where, ref, stop=None):
        C = of(rawi, ref, stop)
        return [(where, ref, stop, d, choice_reason(d, C)) for d in choices_diff(m, rawi, ref, stop, cnt=cnt, C=C)]
    if kind == "sura":
        for s in suras:
            bad += span("sura", str(s))
    elif kind == "page":
        for p, ref, stop in _page_refs(rawi, suras):
            bad += span(f"page {p}", ref, stop)
    elif kind == "ayah":
        keep, seen = set(suras), set()
        for x in words():
            a, b, _ = x.split(":")
            if int(a) in keep and (a, b) not in seen:
                seen.add((a, b))
                bad += span("ayah", f"{a}:{b}")
    elif kind == "resolve":
        for ref, ch in _resolve_samples(m, rawi, suras, per_key):
            bad += [("resolve", ref, None, d, None) for d in resolve_diff(m, rawi, ref, None, ch, cnt)]
    return rawi, {"kind": kind, "count": cnt, "bad": bad}


CHOICE_KINDS = ("sura", "page", "ayah", "resolve")


# The differences of `--part choices` that have a reason, each counted under its id (docs/history-usul-model.md, "Stage 0, part
# 3a", says for each which engine is at fault and what it changes in a built pack). "site:<key>": a key with one value
# at a site one engine has alone (the sites part's differences: `--part sites`, SITE_RULES' «after R»); the text is
# the reason there.
CHOICE_SITE_KEYS = {
    "silah_ha_mutaharrik": "new only: the old detector finds the ṣilah of a hāʾ after a mutaḥarrik only where Ḥafṣ's text "
                           "writes no ṣilah letter (it reads the written one as text); the model asks on every such hāʾ",
    "silah_mim": "new only: a farsh text that writes the mīm's ṣilah (23:8:3, 70:32:3, 16:66:6, 23:21:6): the old reads "
                 "the written letter as text, as for silah_ha_mutaharrik",
    "idgham_ghunna": "new only: the model asks the ghunnah on a nūn sākinah or tanwīn the ḍabṭ stratum marked, where the "
                     "old detector has none (sites part: ghunna new only after dabt); and on the tanwīn of a sūrah's "
                     "last word read as the stop, which the spine writes for its waṣl into the next basmalah "
                     "(85:22:3: the model asks a waṣl key at a stop)",
    "sakt_mafsul": "old only: after a ṣilah of the mīm the model wrote, or a listed hāʾ the rāwī reads with a vowel "
                   "where Ḥafṣ's is sākin (27:28:4), the word no longer ends in a sākin before the hamzah (sites part: "
                   "old only after silah_*); new only: a listed hāʾ whose ṣilah (Ḥafṣ's madd letter, which the old "
                   "detector reads) the rāwī drops (3:75, 90:7)",
    "naql_word": "as sakt_mafsul (the naql into the word the ṣilah ends); new only also after Abū Jaʿfar's sakt on the "
                 "opening letters, where the next word begins with a hamzah the old reads as Ḥafṣ's hamzat waṣl (3:2:1)",
    "ha_jam_yaqub": "old only: after the ṣilah of the mīm (silah_mim_hamza), which the model writes first",
    "idgham_kabir_word": "old only: after the ṣilah of the mīm the model wrote",
    "ibdal_sakin": "new only: a hamzah the spine word lacks, which the old detector does not see (it reads Ḥafṣ's text): "
                   "al-Dūrī's farsh word and the hamzah the listed ṣilah rule writes (arjiʾhu) at 7:111:2 and "
                   "26:36:2; Ḥamzah's farsh word at 35:43:5, its hamzah a combining mark (docs/history-usul-model.md, «Hamz "
                   "stratum»)",
    "idgham_kabir": "old only: on a yāʾ zāʾidah kept (ya_zaida_listed, 18:24:12); new only: after ibdal_sakin "
                    "(idgham_kabir@2:247:22, al-Sūsī)",
    "hamz_waqf_mid": "old only, at the stop: the old detector's stop key (usul.detect) with the one value of a rāwī "
                     "outside the waqf chapter; the model has no such key, its stop hamzah being the stop form "
                     "(statements' waqf_form, the waqf stratum)",
    "hamz_waqf_final": "old only, at the stop (as hamz_waqf_mid)",
    "hamz_waqf_zaid": "old only, at the stop (as hamz_waqf_mid)",
    "muttasil": "the hamzatayn_kal seam (sites part); new only: a hamzah written as a combining mark on a kashida or a "
                "yāʾ seat, which the old detector does not read (it reads the letters ءئؤأ: «Hamz stratum»); old only: "
                "a listed hamzah the rāwī turns into a letter (hamz_mufrad_listed, 9:37:2), detected by the old on "
                "Ḥafṣ's text; new only: a listed hamzah the rāwī eases, written with no hamzah letter (Warsh's "
                "tashīl in al-lāʾī, 33:4:12, 58:2:12, 65:4)",
    "munfasil": "one value: the hamzatayn_kal seam; the stop word (munfasil:stop); new only, a farsh text whose madd "
                "letter carries no maddah (the old detector needs one: a dagger alif on alif maqṣūrah, 42:3:2), the "
                "ṣilah of the mīm on a word where Ḥafṣ's reading has a munfaṣil (part 3a's judgement «Munfaṣil on a "
                "letter a rule wrote», 3:119:1), or before a next word whose farsh text begins with a hamzah the "
                "spine word lacks (57:13:6; the default part's fault:farsh_munfasil); old only, a listed hāʾ whose "
                "ṣilah the rāwī drops (munfasil:silah_listed)",
    "badal": "old only: the old detector over-reaches at 6:54:18 and 60:4:14 (docs/history-usul-model.md, «Hamz stratum»); after "
             "a hamzah eased by hamzatayn_listed (the same doc: «Left for later», no text change); after al-Sūsī's "
             "idghām kabīr the model wrote (15:59:2, 17:26:1, …: detected by the old on Ḥafṣ's text)",
    "ha_jam_dropped": "new only: the listed hāʾ whose yāʾ the jazm dropped, before a hamzat waṣl: Mushaf._listed_occs "
                      "leaves it out there (its ḥukm is then ha_jam_sakin_kasra's, idah 58-60); the model keeps the "
                      "listed key (one value)",
}
CHOICE_REASONS = {
    "fault:span_end": "a listed key on the stop word: Mushaf._listed_occs leaves the stop slot out unless BOTH_STATES "
                      "(the old fault:span_end, 99:8:6); the model asks it there",
    "order:sites": "key order: the same over the (key, word) pairs both engines have; a site one engine has alone moves "
                   "a key's first word",
    "order:word": "key order: each key's first shared word the same, the keys of one word ranked otherwise",
    "munfasil:hamzatayn_kal": "munfaṣil with its values, new only: the second hamzah across words (hamzatayn_kal) left a "
                              "madd before the next word's hamzah where the old engine has a muttaṣil (sites part: "
                              "munfasil new only after hamzatayn_kal)",
    "munfasil:stop": "munfaṣil with its values, new only, on the stop word alone: the model asks it on the stop word's "
                     "madd before the next āyah's hamzah, the old engine has no munfaṣil occurrence at a stop (the "
                     "same place as the default part's fault:stop_madd; exposed in part 3b, part 3a counted it under "
                     "munfasil:hamzatayn_kal by the key's name)",
    "munfasil:silah_listed": "munfaṣil with its values, old only, on a listed hāʾ whose ṣilah (Ḥafṣ's madd letter, on "
                             "which the old detects) the rāwī drops (3:75:8, 3:75:16; sites part: munfasil old only "
                             "after dabt+silah_listed)",
    "sakt_mafsul:sura_end": "sakt_mafsul (a record, or the key where the page has no other) old only on a sūrah's last word that ends in a sākin, on a page read on into a "
                            "sūrah opening with a hamzah (93:11:4): the old engine's _across_suras does not drop "
                            "sakt_mafsul, so it keeps the one join over a sūrah's end its detector finds (it finds "
                            "none after a tanwīn written for the basmalah: 101:11:2, 104:9:3, 106:4:7). The sakt is "
                            "of waṣl (wafi 46), and the model joins no sūrah to the next; the way between two "
                            "sūrahs is to be an option (docs/decisions.md, 2026-12-09)",
    "badal:old_overreach": "badal with its values, old only at 6:54:18 and 60:4:14: the old detector over-reaches (a "
                           "tanwīn's alif; the madd between two hamzahs: docs/history-usul-model.md, «Hamz stratum»)",
    "badal:waw_ya": "badal, new only: a wāw or yāʾ of madd after a hamzah kept, eased, made a letter or moved by naql "
                    "(wafi 75-76; ruled 2026-12-09, docs/decisions.md), which the model finds after the switch "
                    "(mushaf_model/rules.py `_badal_waw_ya`) and the old detector does not (it reads the alif only); "
                    "the condition: the model's badal site on the word is gone when that detection is planted out "
                    "(`_waw_ya_slots`)",
    "tie:model_only": "a tie the model has and the old engine has not: a row of data/ties.yaml (decided after the "
                      "old engine's `tied`: Qālūn's silah_mim_hamza follows silah_mim, wafi 51, docs/decisions.md "
                      "2026-12-09) for the rāwī, both keys offered in the span with the same wujūh; every other tie "
                      "the same in both",
    "variant_data": "a key, a record or the text of a farsh word whose text is on variants.problems (the parity's "
                    "variant_data: the model decodes it bare, Span.nodata, and runs the uṣūl on it as on any word: "
                    "Ibn Wardān's sukūn at 39:56:4 takes the madd lāzim before it, idah 353, which the old engine "
                    "does not write)",
}


def _model_only_ties(old: dict, new: dict, C) -> bool:
    """tie:model_only's condition: the ties the model has beyond the old engine's are rows of data/ties.yaml naming the
    rāwī, each with both keys offered in the span (`C.avail`) with the same wujūh in the same order; the old engine's
    ties over the span's keys are all the model's."""
    from mushaf_model.relations import load
    own = {tuple(r["keys"]) for r in load().rows(C.rawi)[1] if r.get("from") == "data/ties.yaml"}
    extra = {(k, v) for k, v in new.items() if old.get(k) != v}
    gone = {(k, v) for k, v in old.items() if new.get(k) != v and k in C.avail}
    return bool(extra) and not gone and all(
        (k, v) in own and list(C.avail.get(k) or ()) == list(C.avail.get(v) or ()) != [] for k, v in extra)


def choice_reason(d: tuple, C) -> str | None:
    """The id of a choices_diff difference's reason (CHOICE_REASONS, or `site:<key>`), None where it has none. Each holds
    only where the model's default reading of the span (`C`, mushaf_model.choices.of: its span and its rules' hits) shows
    what it describes at every word the key is at (`_site_holds`); a key's name alone names nothing."""
    if d[0] == "order after sites":   # (the condition: choices_diff's, over the (key, word) pairs)
        return "order:sites"
    if d[0] == "order within a word":
        return "order:word"
    if d[0] == "key new only at the stop":   # (choices_diff: the key's only word is the stop, the key listed)
        return "fault:span_end" if d[1].split("@")[0] not in BOTH_STATES else None
    if d[0].endswith("(variant_data)"):   # (choices_diff: every word of the key in Span.nodata)
        return "variant_data"
    if d[0] == "tied":   # (old ties, new ties): the new has more, each one of data/ties.yaml's rows that binds here
        return "tie:model_only" if _model_only_ties(d[1], d[2], C) else None
    if d[0] not in ("key old only", "key new only"):
        return None
    base, kind, at = d[1].split("@")[0], d[0].removeprefix("key "), d[3]
    holds = lambda name: bool(at) and all(_site_holds(C.hits, C.span, C.rawi, kind, s, name) for s in at)  # noqa: E731
    if base == "sakt_mafsul" and kind == "old only" and at and all(_sura_end_read_on(C.span, s) for s in at):
        return "sakt_mafsul:sura_end"
    if base == "badal" and kind == "new only" and holds("badal:waw_ya"):
        return "badal:waw_ya"
    if len(d[2]) == 1:
        return f"site:{base}" if base in CHOICE_SITE_KEYS and holds(base) else None
    if base == "munfasil" and kind == "new only" and holds("munfasil:hamzatayn_kal"):
        return "munfasil:hamzatayn_kal"
    if base == "munfasil" and kind == "new only" and holds("munfasil:stop"):
        return "munfasil:stop"
    if base == "munfasil" and kind == "old only" and holds("munfasil:silah_listed"):
        return "munfasil:silah_listed"
    if base == "badal" and kind == "old only" and holds("badal"):
        return "badal:old_overreach"
    return None


def reason_text(r: str) -> str:
    return CHOICE_REASONS.get(r) or CHOICE_SITE_KEYS.get(r.removeprefix("site:"), "")


def part_choices(ruwat: list[str], suras: list[int], jobs=None, show: int = 30, per_key: int = 3) -> int:
    """`--part choices`: the model's choices (mushaf_model/choices.py) against Mushaf.choices / Mushaf.prepare: each sūrah
    whole, each page as render.page reads it, each āyah alone (stopped), and non-default choices (resolve)."""
    import time
    t0 = time.time()
    res: dict[str, dict] = {}
    with ProcessPoolExecutor(jobs) as ex:
        for rawi, r in ex.map(_rawi_choices, [(x, k, suras, per_key) for x in ruwat for k in CHOICE_KINDS]):
            res.setdefault(rawi, {})[r["kind"]] = r
    print("\nThe choices without the old engine (mushaf_model/choices.py) against the old engine's: the uṣūl keys (which, "
          "their order, their values in order, their cites), the ties, the farsh: keys, the waqf key's labels, the default "
          "selection and stop form; and the choice read under non-default choices (accepted or refused, and how; the "
          "selection; the stop form):")
    tot = {k: Counter() for k in CHOICE_KINDS}
    named, per, nbad = Counter(), defaultdict(Counter), 0
    for rawi, rs in res.items():
        line, b = [], []
        for k in CHOICE_KINDS:
            c = rs[k]["count"]
            tot[k].update(c)
            line.append(f"{k} {c['spans'] or c['choices']}")
            for x in rs[k]["bad"]:
                why = x[4]
                if why:
                    named[why] += 1
                    per[why][rawi] += 1
                else:
                    b.append(x)
        nbad += len(b)
        print(f"  {rawi:18} {', '.join(line)}; {sum(per[w][rawi] for w in per)} under a reason; {len(b)} differ")
        for x in b[:show]:
            print(f"      DIFFER {str(x[:4])[:400]}")
    for k, c in tot.items():
        print(f"  total {k:8}: " + ", ".join(f"{n} {v}" for n, v in sorted(c.items())))
    print(f"  under a reason ({sum(named.values())}; each a difference of the engines with its cause, counted apart):")
    for why, n in named.most_common():
        print(f"    {n:6}  {why}: {reason_text(why)}")
        print("            " + ", ".join(f"{r} {per[why][r]}" for r in res if per[why][r]))
    print(f"  {nbad} differ ({time.time() - t0:.0f} s)")
    return nbad


# --- the model's rule records (docs/history-usul-model.md, "Stage 0, part 3b") ---------------------------------------------------

RULE_FIELDS = ("table", "case", "wujuh", "chosen", "text_visible", "at", "feature")
WORD_FIELDS = ("hafs", "text", "farsh", "stop", "waqf", "tahrir", "source", "wanted")
# what render/ reads of a record (render.page.view: the bars, marks and rule rows; render.pack.facts: the catalogue;
# render.madd_place through the view's rows): the other fields are compared too, and reported apart
RENDER_READS = {"rule": ("cat", "chosen", "text_visible", "at", "table", "case"),
                "word": ("slot", "text", "stop", "farsh", "source")}   # (Word.waqf: the stop form's label, not read)


def _rule_view(r) -> dict:
    return {"cat": r.cat, "table": r.table, "case": r.case, "wujuh": {k: list(v) for k, v in r.wujuh.items()},
            "chosen": r.chosen, "text_visible": r.text_visible, "at": r.at, "feature": r.feature}


def records_diff(m, rawi: str, ref: str, stop=None, choice=None, cnt=None, tamper=None) -> list[tuple]:
    """The model's records (mushaf_model/records.py) against Mushaf.read(marks=True) for one span, word by word:
    [(reason or None, kind, slot, cat, old, new)] for each difference; `cnt` counts what was compared. A refusal is
    compared by its kind. `tamper(run)` changes the model's run before the comparison (the tests' broken inputs)."""
    from mushaf_model import records as RM
    choice = dict(choice or {})
    cnt = cnt if cnt is not None else Counter()
    cnt["spans"] += 1
    try:
        old, oerr = m.read(rawi, ref, choice or None, stop, marks=True), None
    except ValueError as e:
        old, oerr = None, str(e)
    try:
        R, nerr = RM.run_records(rawi, ref, choice, stop), None
    except ValueError as e:
        R, nerr = None, str(e)
    if _err_kind(oerr) != _err_kind(nerr):
        return [(None, "refusal", None, None, oerr, nerr)]
    if R is None:
        cnt["refused"] += 1
        return []
    if tamper:
        tamper(R)
    new = R.words
    if [w.slot for w in old] != [w.slot for w in new]:
        return [(None, "slots", None, None, [w.slot for w in old], [w.slot for w in new])]
    out = []
    X = _RecordCtx(m, rawi, ref, stop, choice, R, old)
    for a, b in zip(old, new):
        cnt["words"] += 1
        for f in WORD_FIELDS:
            u, v = getattr(a, f), getattr(b, f)
            if u != v:
                out.append((X.reason("word." + f, a.slot, None, u, v), "word." + f, a.slot, None, u, v))
        ca, cb = [r.cat for r in a.rules], [r.cat for r in b.rules]
        cnt["rules"] += len(ca)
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
                out.append((X.reason("rule old only", a.slot, r.cat, _rule_view(r), None), "rule old only", a.slot, r.cat,
                            _rule_view(r), None))
        for j, r in enumerate(b.rules):
            if j not in pn:
                out.append((X.reason("rule new only", a.slot, r.cat, None, _rule_view(r)), "rule new only", a.slot, r.cat,
                            None, _rule_view(r)))
        if [j for _, j in pairs] != sorted(j for _, j in pairs):
            out.append((X.reason("rule order", a.slot, None, ca, cb), "rule order", a.slot, None, ca, cb))
        for i, j in pairs:
            ra, rb = _rule_view(a.rules[i]), _rule_view(b.rules[j])
            cnt["rules compared"] += 1
            for f in RULE_FIELDS:
                if ra[f] != rb[f]:
                    k = f"rule.{f}"
                    out.append((X.reason(k, a.slot, ra["cat"], ra[f], rb[f]), k, a.slot, ra["cat"], ra[f], rb[f]))
            cnt["marks"] += bool(ra["at"])
    return out


class _RecordCtx:
    """What a record difference's reason reads: the span, the model's run, the old words; `text_reason`: slot → the
    reason of a word whose text differs (text:order, text:boundary, or the default part's FAULTS heading by `_fault`)."""

    def __init__(self, m, rawi, ref, stop, choice, R, old):
        from mushaf_model.statements import load
        self.m, self.rawi, self.ref, self.stop, self.choice, self.R, self.old = m, rawi, ref, stop, choice, R, old
        self.S = load()
        self.at = {s: i for i, s in enumerate(R.span.all)}
        self.oldw = {w.slot: w for w in old}
        self.neww = {w.slot: w for w in R.words}
        self.text_reason = {}
        for a in old:
            b = self.neww[a.slot]
            if a.text != b.text and a.text is not None and b.text is not None:
                st = status(a.text, b.text)
                self.text_reason[a.slot] = f"text:{st}" if st in ("order", "boundary") else \
                    ("variant_data" if a.slot in R.span.nodata else None) or \
                    self._fault(a.slot, a.text, b.text) or \
                    ("fault:cross_read" if self._cross_read(a.slot, a.text, b.text) else None)

    def _cross_read(self, slot, old_text, new_text) -> bool:
        """fault:cross_read under a choice that leaves munfaṣil out: the old transform reads the missing key as «not
        qaṣr» and draws the madd sign; the model read the rāwī's munfaṣil, qaṣr by his statement. The texts differ only
        in madd signs the old has and the model lacks."""
        from mushaf_model.decode import Undecodable, decode
        try:
            a, b = decode(old_text), decode(new_text)
        except Undecodable:
            return False
        diff = [j for j in range(len(a)) if j >= len(b) or a[j] != b[j]]
        return len(a) == len(b) and bool(diff) and "munfasil" not in (self.choice or {}) \
            and all(a[j].madd and not b[j].madd and a[j].but(madd=False) == b[j] for j in diff) \
            and (slot, "munfasil", "qasr", "statement") in {tuple(x[:4]) for x in self.R.asked}

    def _fault(self, slot, old_text, new_text):
        """The default part's FAULTS heading of a text difference (`_fault`, over the model's run), or None."""
        m, R = self.m, self.R
        if not hasattr(self, "_ch"):
            prep = m.prepare(self.rawi, self.ref, self.stop, self.choice)
            self._ch = m._resolve(self.rawi, self.choice, prep.occs, prep.avail)
        by_word = {w.slot: [r.cat for r in w.rules if r.cat != "farsh_feature"] for w in self.old}
        asked = {(x[0], x[1]): x[2] for x in R.asked}
        return _fault(slot, self.at[slot], old_text, R.after, R.hits, by_word, R.span.nodata, self.old, self._ch,
                      lambda: _read_on(m, self.rawi, slot, self.choice), new_text, asked,
                      stopped=slot == R.span.stop)

    def reason(self, kind, slot, cat, old, new) -> str | None:
        r = record_reason(self, kind, slot, cat, old, new)
        if r is None and slot in self.tie_slots:
            return "tie:model_only"
        return r

    @property
    def tie_slots(self) -> set:
        if not hasattr(self, "_tie_slots"):
            self._tie_slots = _tie_slots(self.rawi, self.choice, self.R.choices)
        return self._tie_slots


def _own_ties(rawi: str, C) -> dict:
    """{key: the key it follows} of the model's ties in the span (`C.tied`) that are rows of data/ties.yaml for the
    rāwī, with both keys offered the same wujūh in the same order (tie:model_only's condition on a key)."""
    from mushaf_model.relations import load
    own = {tuple(r["keys"]) for r in load().rows(rawi)[1] if r.get("from") == "data/ties.yaml"}
    return {k: p for k, p in (C.tied or {}).items() if (k, p) in own and k in C.avail and p in C.avail
            and list(C.avail[k]) == list(C.avail[p])}


def _tie_slots(rawi: str, choice: dict | None, C) -> set:
    """tie:model_only's condition on a record or word difference under a choice: the words of the sites of a key that
    follows another by a row of data/ties.yaml for the rāwī (the model's `C.tied`), where the key's value as the old
    engine reads the choice (the choice's own, else the first) differs from the model's (the key it follows: the
    choice's, else the first), and the word after each such site (the hamzah after the mīm)."""
    from mushaf_model.relations import load
    choice = choice or {}
    own = {tuple(r["keys"]) for r in load().rows(rawi)[1] if r.get("from") == "data/ties.yaml"}
    out = set()
    for k, p in (C.tied or {}).items():
        if (k, p) not in own or k not in C.avail or p not in C.avail:
            continue
        if choice.get(k, next(iter(C.avail[k]))) == choice.get(p, next(iter(C.avail[p]))):
            continue
        for s in C.sites:
            if s.answer.key == k:
                out |= {C.span.all[j] for j in (s.i, s.i + 1) if j < len(C.span.all)}
    return out


def _hit_on(hits, i: int, rules, value=None, touched: bool = False, near=(0,)) -> bool:
    """A hit of one of `rules` (rules.Hit) on word i (+ each offset of `near`: the hit's word, its asked word, or with
    `touched` a word it touched), with `value` (a value, or a predicate on it) and (`touched`) letters touched."""
    want = {i + d for d in near}

    def on(h):
        return h.word in want or h.word + h.ask in want or (touched and any(w in want for w, _ in h.touched))
    return any(h.rule in rules and on(h) and (value is None or (value(h.value) if callable(value) else h.value == value))
               and (not touched or h.touched) for h in hits)


_WY_LAST: list = [None, None, set()]


def _waw_ya_slots(span, rawi: str, choice: dict | None = None) -> set:
    """badal:waw_ya's condition: the words of the span whose badal site the model finds by its wāw and yāʾ detection
    alone (mushaf_model/rules.py `_badal_waw_ya`, 2026-12-11): the badal hits of the reading under `choice` (default:
    the default reading; a choice that keeps a hamzah, as Ibn Wardān's tahqiq at 56:72:6, can make the site), less
    those of the same reading with that detection planted out. The last answer is kept (a span's differences come
    together)."""
    choice = dict(choice or {})
    if _WY_LAST[0] is span and _WY_LAST[1] == (rawi, sorted(choice.items())):
        return _WY_LAST[2]
    from mushaf_model import choices as CH, rules as R

    def sites() -> set:
        _, _, hits = CH._run(span, rawi, choice)
        return {span.all[h.word + h.ask] for h in hits if h.rule == "badal"}
    found = sites()
    keep = R._badal_waw_ya
    R._badal_waw_ya = lambda ctx: []
    try:
        out = found - sites()
    finally:
        R._badal_waw_ya = keep
    _WY_LAST[:] = [span, (rawi, sorted(choice.items())), out]
    return out


SILAH_WRITTEN = re.compile("\u0647[\u064e-\u0650]\u0651?[\u06e5\u06e6]")   # a hāʾ with its ṣilah letter written after it
SILAH_MIM_WRITTEN = re.compile("\u0645\u064f\u06e5")                       # a mīm with its ṣilah written after it
# a hamzah written as a combining mark on a kashida or a yāʾ seat (the old detectors read the letters ءئؤأ only)
HAMZAH_COMBINING = re.compile("[\u0640\u064a\u0649][\u064b-\u0653\u0656-\u065f\u06e1\u08f0-\u08f2]*[\u0654\u0655]")
NOT_SILAH = lambda v: v != "silah"   # noqa: E731
HAMZA_LETTERS = "\u0621\u0623\u0625\u0624\u0626\u0622"   # the hamzah letters (the old detectors' reading)


def spine_words() -> dict:
    from mushaf_model.sources import words
    return words()


def _site_holds(hits, span, rawi: str, kind: str, slot: str, name: str, choice: dict | None = None) -> bool:
    """Whether the model's reading of `span` (its rules' `hits`) shows, at `slot`, what the reason `name` (a
    CHOICE_SITE_KEYS key, or a CHOICE_REASONS id) describes, for a key or record one engine has alone (`kind`: "new
    only" or "old only"). The two-place reasons hold at their named slots only, and there only with their condition."""
    i = span.all.index(slot) if slot in span.all else None
    if i is None:
        return False
    orig = dict(span.texts).get(slot, "")
    if name == "silah_ha_mutaharrik":   # the old detector skips a hāʾ whose ṣilah the text before the uṣūl writes
        return kind == "new only" and bool(SILAH_WRITTEN.search(orig))
    if name == "silah_mim":   # a farsh text that writes the mīm's ṣilah: the old reads the written letter as text
        return kind == "new only" and slot in span.sub and bool(SILAH_MIM_WRITTEN.search(orig))
    if name == "idgham_ghunna":   # the nūn or tanwīn the ḍabṭ stratum marked; the stop's tanwīn written for the basmalah
        return kind == "new only" and (_hit_on(hits, i, ("dabt",), touched=True) or (
            slot == span.stop and bool(span.words()[i]) and "before_basmalah" in span.words()[i][-1].tags))
    if name in ("sakt_mafsul", "naql_word"):
        # old only: after a ṣilah the model wrote (of the mīm, or a listed hāʾ's); new only: a listed hāʾ whose ṣilah
        # (Ḥafṣ's, which the old detector reads) the rāwī drops
        if kind == "old only":   # (the listed rule gives the hāʾ a vowel, with or without its ṣilah: 27:28:4)
            return _hit_on(hits, i, ("silah_mim",), "silah", touched=True, near=(0, -1)) or \
                _hit_on(hits, i, ("silah_listed",), touched=True, near=(0, -1))
        return _hit_on(hits, i, ("silah_listed",), NOT_SILAH, near=(0, -1)) or \
            (name == "naql_word" and _hit_on(hits, i, ("sakt_huruf",), touched=True, near=(0, -1)))
    if name in ("ha_jam_yaqub", "idgham_kabir_word"):   # after the ṣilah of the mīm the model wrote
        return kind == "old only" and _hit_on(hits, i, ("silah_mim",), "silah", touched=True, near=(0, -1))
    if name == "muttasil":
        # the hamzatayn_kal seam; new only: a hamzah written as a combining mark; old only: the listed hamzah the rāwī
        # turns into a letter (hamz_mufrad_listed)
        return _hit_on(hits, i, ("hamzatayn_kal",), touched=True, near=(0, -1, 1)) or \
            (kind == "new only" and bool(HAMZAH_COMBINING.search(orig))) or \
            (kind == "new only" and _hit_on(hits, i, ("hamz_mufrad_listed",))
             and not any(c in orig for c in HAMZA_LETTERS)) or \
            (kind == "old only" and _hit_on(hits, i, ("hamz_mufrad_listed",), touched=True))
    if name == "munfasil":
        # the seam, the stop word, a farsh text without the maddah, a listed hāʾ whose ṣilah the rāwī drops
        nxt = span.all[i + 1] if i + 1 < len(span.all) else None
        return _hit_on(hits, i, ("hamzatayn_kal",), touched=True, near=(0, 1)) or \
            _site_holds(hits, span, rawi, kind, slot, "munfasil:stop") or \
            (kind == "new only" and slot in span.sub and "\u0653" not in orig) or \
            (kind == "new only" and _hit_on(hits, i, ("silah_mim",), "silah", touched=True)
             and _hit_on(hits, i, ("munfasil",))) or \
            (kind == "new only" and nxt in span.sub and dict(span.texts).get(nxt, "")[:1] in tuple(HAMZA_LETTERS)
             and spine_words().get(nxt, "")[:1] not in tuple(HAMZA_LETTERS)) or \
            _site_holds(hits, span, rawi, kind, slot, "munfasil:silah_listed")
    if name == "munfasil:hamzatayn_kal":   # the hamzatayn_kal seam (the next word's first hamzah)
        return kind == "new only" and _hit_on(hits, i, ("hamzatayn_kal",), touched=True, near=(0, 1))
    if name == "munfasil:stop":   # the stop word's madd before the next āyah's hamzah
        return kind == "new only" and slot == span.stop and _hit_on(hits, i, ("munfasil",))
    if name == "munfasil:silah_listed":   # a listed hāʾ whose ṣilah (Ḥafṣ's madd letter) the rāwī drops
        return kind == "old only" and _hit_on(hits, i, ("silah_listed",), NOT_SILAH)
    if name == "badal:waw_ya":   # the model's wāw or yāʾ of the badal (after the switch; the old reads the alif only)
        return kind == "new only" and slot in _waw_ya_slots(span, rawi, choice)
    if name == "badal":   # named slots; after a hamzah eased by hamzatayn_listed; after al-Sūsī's idghām kabīr
        return kind == "old only" and (slot in ("6:54:18", "60:4:14")
                                       or _hit_on(hits, i, ("hamzatayn_listed",), touched=True)
                                       or _hit_on(hits, i, ("idgham_kabir",), "idgham", touched=True))
    if name in ("hamz_waqf_zaid", "hamz_waqf_final", "hamz_waqf_mid"):   # the old's stop key: the model's is a stop form
        return kind == "old only" and slot == span.stop
    if name == "ha_jam_dropped":   # before a hamzat waṣl (Mushaf._listed_occs leaves the listed hāʾ out there)
        nxt = span.all[i + 1] if i + 1 < len(span.all) else None
        return kind == "new only" and nxt is not None and dict(span.texts).get(nxt, "").startswith("\u0671")
    if name == "ibdal_sakin":
        # al-Dūrī's farsh word with a hamzah the spine word lacks; the hamzah a listed ṣilah rule wrote (arjiʾhu); the
        # combining hamzah of Ḥamzah's farsh word at 35:43:5
        return kind == "new only" and (
            (slot in ("7:111:2", "26:36:2") and (slot in span.sub or _hit_on(
                hits, i, ("silah_listed",), lambda v: str(v).startswith("hamz"), touched=True)))
            or (slot == "35:43:5" and bool(HAMZAH_COMBINING.search(orig))))
    if name == "idgham_kabir":
        return (kind == "old only" and slot == "18:24:12") or \
            (kind == "new only" and slot == "2:247:22" and _hit_on(hits, i, ("ibdal_sakin",), touched=True,
                                                                    near=(0, 1)))
    return False


def _cluster_marked(w, slot: str, k: int, but=None) -> bool:
    return any(e["slot"] == slot and k in e["clusters"] for r in w.rules if r is not but for e in r.at)


def _touched_by_other(X, slot: str, k: int, rule_cat: str) -> bool:
    """Cluster k of the written word at `slot` holds a segment another rule's hit touched (a rule without a record:
    madd_lazim; or another record's)."""
    from mushaf_model.records import _cluster_of
    i = X.at.get(slot)
    if i is None:
        return False
    cl = _cluster_of(X.R.after[i])
    return any(h.key != rule_cat and w == i and 0 <= j < len(cl) and cl[j] == k
               for h in X.R.hits for w, j in h.touched)


def _at_reason(X, slot: str, cat: str, old, new) -> str | None:
    """The reason of a record whose marks differ (RECORD_REASONS `at:*`), where the word shows it."""
    from mushaf_model.text import PAUSE, clusters
    o = {(e["slot"], c) for e in old for c in e["clusters"]}
    n = {(e["slot"], c) for e in new for c in e["clusters"]}
    ow = X.oldw.get(slot)
    for s in {x for x, _ in o ^ n}:   # (a word whose text differs under a reason)
        if s in X.text_reason:
            return "at:text"
    extra, lost = n - o, o - n
    rec = next((r for r in ow.rules if r.cat == cat and r.at == old), None) if ow else None
    nrec = next((r for r in X.neww[slot].rules if r.cat == cat and r.at == new), None) if slot in X.neww else None
    i = X.at.get(slot)
    if cat in ("silah_mim", "silah_mim_hamza", "silah_ha_listed") and not lost and extra and all(
            (s, c + 1) in o for s, c in extra) and i is not None and (
            any(r.cat == "naql_word" for x in (slot, _next_slot(X, slot)) if x in X.oldw for r in X.oldw[x].rules)
            or _hit_on(X.R.hits, i, ("ha_jam",))):
        return "at:silah_vowel"
    if lost and not extra and all(
            any(ch in PAUSE for ch in (clusters(dict(X.R.span.texts).get(s, ""))[c:c + 1] or [""])[0])
            and (s, c + 1) in o for s, c in lost):
        return "at:pause_sign"
    if cat == "munfasil" and not old and extra and i is not None and _hit_on(
            X.R.hits, i, ("silah_listed", "silah_ha"), "silah", touched=True):
        return "at:silah_letter"
    if (extra or lost) and ow and \
            all(s in X.oldw and _cluster_marked(X.oldw[s], s, c, but=rec) for s, c in extra) and \
            all(s in X.neww and (_cluster_marked(X.neww[s], s, c, but=nrec) or _touched_by_other(X, s, c, cat))
                for s, c in lost):
        return "at:shared"
    if extra and not lost and not old and ow and any(
            r is not rec and r.cat != cat and family_of(r.cat) == family_of(cat) and not r.at for r in ow.rules):
        return "at:alike"
    if lost and not extra and not new and _farsh_hafs_value(X, slot, cat, lost):
        return "at:farsh_hafs_value"
    return None


def _farsh_hafs_value(X, slot: str, cat: str, lost: set) -> bool:
    """at:farsh_hafs_value at the word: a farsh word (data/farsh_text), read with Ḥafṣ's value of the key (the
    statements' first for him at the slot, where his reading has the site), whose lost marks are on letters the farsh
    text as typed writes otherwise than the text read (11:69:3 typed without the madd sign the munfaṣil writes)."""
    from mushaf_model.records import ID, hafs_sites
    from mushaf_model.text import clusters
    span = X.R.span
    if span.sub.get(slot, ("", ""))[1] != "farsh_text" or slot not in X.neww or X.neww[slot].text is None:
        return False
    asked = [(k, v) for s, k, v, *_ in X.R.asked if s == slot and k.split(":")[0] == cat]
    if len(asked) != 1:
        return False
    key, v = asked[0]
    i = X.at[slot]
    tags = frozenset(t for x in X.R.after[i] for t in x.tags if not t.startswith(ID))
    if (slot, key) not in hafs_sites(X.ref, X.stop) or X.S.resolve("hafs", key, slot, tags=tags).values[0] != v:
        return False
    typed, read = clusters(dict(span.texts).get(slot, "")), clusters(X.neww[slot].text)
    return all(s == slot and c < len(read) and (typed[c:c + 1] or [""])[0] != read[c] for s, c in lost)


def _next_slot(X, slot: str) -> str | None:
    i = X.at.get(slot)
    return X.R.span.all[i + 1] if i is not None and i + 1 < len(X.R.span.all) else None


def _sura_end_read_on(span, slot: str) -> bool:
    """A sūrah's last word with the span reading on into the next sūrah, no stop after it (a page)."""
    i = span.all.index(slot) if slot in span.all else None
    return i is not None and slot != span.stop and i + 1 < len(span.all) \
        and span.all[i + 1].split(":")[0] != slot.split(":")[0]


def record_reason(X, kind, slot, cat, old, new) -> str | None:
    """The id of a record difference's reason (RECORD_REASONS, or a part 3a reason of CHOICE_REASONS /
    CHOICE_SITE_KEYS), each only where the word shows what it describes; None where none holds."""
    if kind == "word.text":
        return X.text_reason.get(slot)
    if kind in ("rule old only", "rule new only"):
        k = kind.removeprefix("rule ")
        if slot in X.R.span.nodata:
            return "variant_data"
        if k == "new only" and slot == X.R.span.stop and (X.S.keys.get(cat) or {}).get("order", [0])[0] == 2 \
                and cat not in BOTH_STATES:
            return "fault:span_end"
        if k == "old only" and cat == "sakt_mafsul" and _sura_end_read_on(X.R.span, slot):
            return "sakt_mafsul:sura_end"
        if cat == "badal" and _site_holds(X.R.hits, X.R.span, X.rawi, k, slot, "badal:waw_ya", X.choice):
            return "badal:waw_ya"
        if cat in CHOICE_SITE_KEYS and _site_holds(X.R.hits, X.R.span, X.rawi, k, slot, cat):
            return f"site:{cat}"
        return None
    if kind == "rule order":
        if set(old) != set(new):   # (a record one engine has alone, in between)
            return "order:sites"
        return "order:same_key" if old == new else None   # (the same keys in the same order: two of one key swapped)
    if kind == "rule.at":
        return _at_reason(X, slot, cat, old, new)
    return None


# the listed categories the old engine reads at a stop too (mushaf_data.api.BOTH_STATES): fault:span_end's other side
BOTH_STATES = ("hadhf_damm", "ya_zaida_listed", "ha_jam_dropped", "naql_listed")
RECORD_REASONS = {
    "text:order": "the word's text: the same segments, the old text's marks in another order (a farsh text typed "
                  "unsorted; the default part's `order`)",
    "text:boundary": "the word's text: the same segments, a pause sign or overline elsewhere (the default part's "
                     "`boundary`)",
    "at:text": "the marks of a word whose text differs between the engines under a reason above (its letters differ)",
    "at:silah_vowel": "a ṣilah (of the mīm, or a listed hāʾ's): the model marks the letter before it too (its vowel, not "
                      "Ḥafṣ's sukūn) and the ṣilah letter; the old only the ṣilah letter, since without its ṣilah "
                      "occurrence another occurrence of the word (naql_word, which the model does not find after the "
                      "ṣilah: site:naql_word; the hāʾ's ha_jam) still gives that letter its vowel",
    "at:silah_letter": "a munfaṣil on a ṣilah letter a ṣilah rule wrote: the old marks nothing (its ṣilah transform "
                       "writes the letter with the munfaṣil read from the choice, so without the munfaṣil occurrence "
                       "the letter is the same: compare's `cross`), the model marks the letter against Ḥafṣ's value",
    "at:pause_sign": "the old marks the letter that carries the pause sign in the text before the uṣūl when a letter is "
                     "written after it (the sign moves to the word's end, so its text diff sees that letter change); "
                     "the model's segments carry no sign (§5.7)",
    "at:shared": "a letter two rules write: each engine marks it under one of them only (the old's with/without diff "
                 "of one occurrence sees no change while the other writes the letter; the model marks the rule that "
                 "wrote it, which may have no record: madd_lazim at 6:162:5, munfasil at 20:30:2)",
    "order:same_key": "two records of one key on one word (the vocative's inner munfaṣil and the word's end, 12:17:2) "
                      "listed in the other order",
    "at:alike": "a letter two rules of one family would write alike: the old marks it under neither (without either "
                "occurrence the other still writes it), the model under the one that wrote it",
    "at:farsh_hafs_value": "a farsh word read with Ḥafṣ's value of the key (al-Dūrī ʿan Abī ʿAmr's munfaṣil tawassuṭ on "
                           "11:69:3, 29:31:3, 43:45:7): the model marks nothing, as on every spine word read with "
                           "Ḥafṣ's value (records: the letters are as Ḥafṣ reads them); the old marks the letter its "
                           "rule writes because the farsh text was typed without it (no madd sign), so its with/without "
                           "diff sees a change: an old-engine fault (it marks by how the text was typed)",
}


def _rawi_records(args) -> tuple[str, dict]:
    """One rāwī, one kind: `sura` (each whole), `page` (render.page's span), `resolve` (non-default choices and stop
    forms, _resolve_samples, each āyah read with its choice)."""
    rawi, kind, suras, per_key = args
    from mushaf_data.api import Mushaf
    m = Mushaf()
    cnt, bad = Counter(), []
    if kind == "sura":
        for s in suras:
            bad += [("sura", str(s), None, None, d) for d in records_diff(m, rawi, str(s), cnt=cnt)]
    elif kind == "page":
        for p, ref, stop in _page_refs(rawi, suras):
            bad += [(f"page {p}", ref, stop, None, d) for d in records_diff(m, rawi, ref, stop, cnt=cnt)]
    elif kind == "resolve":
        for ref, ch in _resolve_samples(m, rawi, suras, per_key):
            bad += [("resolve", ref, None, ch, d) for d in records_diff(m, rawi, ref, None, ch, cnt=cnt)]
    return rawi, {"kind": kind, "count": cnt, "bad": bad}


RECORD_KINDS = ("sura", "page", "resolve")


def part_records(ruwat: list[str], suras: list[int], jobs=None, show: int = 30, per_key: int = 3) -> int:
    """`--part records`: the model's per-word rule records (mushaf_model/records.py) against Mushaf.read(marks=True)."""
    import time
    t0 = time.time()
    res: dict[str, dict] = {}
    with ProcessPoolExecutor(jobs) as ex:
        for rawi, r in ex.map(_rawi_records, [(x, k, suras, per_key) for x in ruwat for k in RECORD_KINDS]):
            res.setdefault(rawi, {})[r["kind"]] = r
    print("\nThe rule records without the old engine (mushaf_model/records.py) against Mushaf.read(marks=True), word by "
          "word: the word's fields (" + ", ".join(WORD_FIELDS) + ") and each rule record (which, in what order, and its "
          + ", ".join(RULE_FIELDS) + "); render/ reads " + ", ".join(RENDER_READS["rule"]) + " of a record and "
          + ", ".join(RENDER_READS["word"]) + " of a word:")
    tot = {k: Counter() for k in RECORD_KINDS}
    named, per, nbad, kinds, fields = Counter(), defaultdict(Counter), 0, Counter(), Counter()
    for rawi, rs in res.items():
        line, b = [], []
        for k in RECORD_KINDS:
            c = rs[k]["count"]
            tot[k].update(c)
            line.append(f"{k} {c['spans']}")
            for x in rs[k]["bad"]:
                fields[x[4][1]] += 1
                why = x[4][0]
                if why:
                    named[why] += 1
                    per[why][rawi] += 1
                else:
                    b.append(x)
                    kinds[(x[4][1], x[4][3])] += 1
        nbad += len(b)
        print(f"  {rawi:18} {', '.join(line)}; {sum(per[w][rawi] for w in per)} under a reason; {len(b)} differ")
        for x in b[:show]:
            print(f"      DIFFER {str(x)[:600]}")
    for k, c in tot.items():
        print(f"  total {k:8}: " + ", ".join(f"{n} {v}" for n, v in sorted(c.items())))
    print(f"  under a reason ({sum(named.values())}; each a difference of the engines with its cause, counted apart):")
    for why, n in named.most_common():
        print(f"    {n:6}  {why}: {record_reason_text(why)}")
        print("            " + ", ".join(f"{r} {per[why][r]}" for r in res if per[why][r]))
    if kinds:
        print("  differ by kind: " + ", ".join(f"{k} {c} {n}" for (k, c), n in kinds.most_common()))
    reads = {f"rule.{f}" for f in RENDER_READS["rule"]} | {f"word.{f}" for f in RENDER_READS["word"]}
    print("  every difference by field (named or not), a field render/ reads first: "
          + ", ".join(f"{k} {n}" for k, n in sorted(fields.items(), key=lambda kn: (kn[0] not in reads and
                                                                                     kn[0].startswith(("rule.", "word."))
                                                                                     , -kn[1])))
          + "; in a field nothing reads: " + str(sum(n for k, n in fields.items()
                                                    if k.startswith(("rule.", "word.")) and k not in reads)))
    print(f"  {nbad} differ ({time.time() - t0:.0f} s)")
    return nbad


def record_reason_text(r: str) -> str:
    return RECORD_REASONS.get(r) or FAULTS.get(r) or reason_text(r)


def _tags_chunk(slots: list[str]) -> list[tuple[str, str, str]]:
    import model_tags_oracle as O
    from mushaf_model.sources import words
    W = words()
    return O.differences([(s, W[s]) for s in slots])


def part_tags(suras: list[int], jobs=None, show: int = 30) -> int:
    """`--part tags`: the run-time tags against the oracle, every spine word of the sūrahs and every farsh text."""
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    import model_tags_oracle as O
    from mushaf_model.sources import words
    keep = set(suras)
    slots = [s for s in words() if int(s.split(":")[0]) in keep]
    farsh = [(s, t) for s, t in O.farsh_inputs() if not s[0].isdigit() or int(s.split(":")[0]) in keep]
    chunks = [slots[k:k + 2000] for k in range(0, len(slots), 2000)]
    with ProcessPoolExecutor(jobs) as ex:
        bad = [d for r in ex.map(_tags_chunk, chunks) for d in r]
    bad_f = O.differences(farsh)
    print(f"\nTags without the old engine against the code of 123851c (tools/model_tags_oracle.py): spine words "
          f"{len(slots)} compared, {len(bad)} differ; farsh texts {len(farsh)} compared, {len(bad_f)} differ")
    for slot, w, d in (bad + bad_f)[:show]:
        print(f"  DIFFER {slot} {w}  {d}")
    return len(bad) + len(bad_f)


def _range(s: str) -> list[int]:
    out = []
    for part in s.split(","):
        a, _, b = part.partition("-")
        out += range(int(a), int(b or a) + 1)
    return out


def _table(results: dict, title: str) -> int:
    print(f"\n{title}")
    skips = sorted({k for r in results.values() for k in r["count"] if k.startswith("skip:")})
    print(f"{'rāwī':18} {'compared':>9} {'equal':>8} {'order':>6} {'boundary':>9} {'fault':>6} {'differ':>7} {'skipped':>8}  by family")
    tot = Counter()
    for rawi, r in results.items():
        c = r["count"]
        comp = sum(c[k] for k in COMPARED + tuple(FAULTS))
        sk = sum(c[k] for k in skips)
        tot.update(c)
        detail = ", ".join(f"{k[5:]} {c[k]}" for k in skips if c[k])
        fl = sum(c[k] for k in FAULTS)
        print(f"{rawi:18} {comp:9} {c['equal']:8} {c['order']:6} {c['boundary']:9} {fl:6} {c['differ']:7} {sk:8}  {detail}")
    comp = sum(tot[k] for k in COMPARED + tuple(FAULTS))
    print(f"{'total':18} {comp:9} {tot['equal']:8} {tot['order']:6} {tot['boundary']:9} {sum(tot[k] for k in FAULTS):6} "
          f"{tot['differ']:7} {sum(tot[k] for k in skips):8}  "
          + ", ".join(f"{k[5:]} {tot[k]}" for k in skips if tot[k]))
    for k, why in FAULTS.items():
        if tot[k]:
            print(f"  {k}: {tot[k]} — {why}")
    return tot["differ"]


def main(argv=None) -> int:
    from mushaf_model.sources import RUWAT
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--surah", default="1-114")
    ap.add_argument("--quick", action="store_true", help="sūrahs 1-2 and 18")
    ap.add_argument("--rawi", default=",".join(RUWAT))
    ap.add_argument("--part", default="hafs,default,wujuh,waqf,oracle")
    ap.add_argument("--sample", type=int, default=6, help="āyāt per key in the wujūh part (in different sūrahs)")
    ap.add_argument("--waqf-sample", type=int, default=12, help="āyāt per stop shape in the waqf part")
    ap.add_argument("--jobs", type=int, default=None)
    ap.add_argument("--params", choices=("statements", "adapter"), default=None,
                    help="where the rules' parameters come from (default: statements)")
    ap.add_argument("--show", type=int, default=30, help="list up to this many differences and boundary cases per rāwī")
    ap.add_argument("--passage", choices=("old", "model"), default=None,
                    help="where the new pipeline's passage comes from (default: old, built from Mushaf.prepare)")
    ap.add_argument("--choices", choices=("old", "model"), default=None,
                    help="where the choice lists, the resolved choice and the stop form come from (default: old)")
    ap.add_argument("--per-key", type=int, default=3, help="āyāt per key in the choices part's non-default choices")
    ap.add_argument("--engine", choices=("old", "model"), default=None,
                    help="model: --passage model --choices model, the statements' parameters; the old engine gives only "
                         "what is compared against (module docstring, «--engine model»)")
    a = ap.parse_args(argv)
    if a.engine == "model":
        if "old" in (a.passage, a.choices) or a.params == "adapter":
            ap.error("--engine model takes the passage, the choices and the parameters from the model")
        a.passage, a.choices, a.params = "model", "model", "statements"
    if a.params:
        os.environ[PARAMS_ENV] = a.params
    if a.passage:
        os.environ[PASSAGE_ENV] = a.passage
    if a.choices:
        os.environ[CHOICES_ENV] = a.choices
    print(f"parameters: {params_source()}; passage: {passage_source()}; choices: {choices_source()}"
          + ("; engine: model" if a.engine == "model" else ""))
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
                    for st in ("differ", *FAULTS, "boundary", "skip:unsupported"):
                        for slot, old, new, d in r["ex"].get(st, [])[:a.show]:
                            print(f"  {st.upper()} {rawi} {slot} old {old} new {new}  {d}")
                print("\nSites (SITE_RULES) where one engine has the rule on a compared word and the other does not (not "
                      "counted as differences: the text is compared above; «after R»: an earlier rule R of the new model "
                      "changed the word or the end of the word before, and the rule read what it left):")
                for rawi, r in res.items():
                    c = Counter((x[1], x[2]) for x in r["sites"])
                    print(f"  {rawi:18} {dict(c) or 0}")
                    for (rule, kind), _ in sorted(c.items()):
                        print(f"      {rule} {kind}: " + " ".join(x[0] for x in r["sites"] if (x[1], x[2]) == (rule, kind))[:a.show * 9])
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
                for st in ("differ", *FAULTS, "boundary", "skip:unsupported"):
                    for slot, old, new, d in r["ex"].get(st, [])[:a.show]:
                        print(f"  {st.upper()} {rawi} {slot} old {old} new {new}  {d}")
        if "waqf" in parts:
            wr = [x for x in ruwat if waqf_scope(x) != "none"]
            res = dict(ex.map(_rawi_waqf, [(x, suras, a.waqf_sample) for x in wr]))
            bad += _table(res, "The waqf stratum: stopped words with a hamzah, each stop form the old engine offers "
                               "(the stopped word only):")
            for rawi, r in res.items():
                print(f"  {rawi:18} {r['words']} stopped words, {r['pairs']} (word, form) pairs compared"
                      + (f"; refused by taḥrīr: {r['refused']}" if r["refused"] else ""))
            for rawi, r in res.items():
                for st in ("differ", *FAULTS, "boundary", "skip:unsupported"):
                    for slot, old, new, d in r["ex"].get(st, [])[:a.show]:
                        print(f"  {st.upper()} {rawi} {slot} old {old} new {new}  {d}")
                for st in sorted(k for k in r["ex"] if k.startswith("skip:") and k != "skip:unsupported"):
                    for slot, old, new, d in r["ex"][st][:5]:
                        print(f"  {st.upper()} {rawi} {slot} old {old}  {d}")
    if "statements" in parts:
        bad += part_statements(ruwat, suras, a.jobs, a.show)
    if "relations" in parts:
        bad += part_relations(ruwat, suras, a.jobs, a.show)
    if "sites" in parts:
        bad += part_sites(ruwat, suras, a.jobs, a.show)
    if "passage" in parts:
        bad += part_passage(ruwat, suras, a.jobs, a.show)
    if "tags" in parts:
        bad += part_tags(suras, a.jobs, a.show)
    if "choices" in parts:
        bad += part_choices(ruwat, suras, a.jobs, a.show, a.per_key)
    if "records" in parts:
        bad += part_records(ruwat, suras, a.jobs, a.show, a.per_key)
    if "oracle" in parts:
        print("\nThe old waqf.forms as oracle (every word with a hamzah after its first letter, and, against forms_initial, "
              "every word opening with one after the sākin of the word before; a word counts under each reason it has):")
        res = waqf_oracle([x for x in ruwat if waqf_scope(x) != "none"], suras)
        for rawi, r in res.items():
            print(f"  {rawi:18} {r['words']} words ({r['count']['initial']} opening with a hamzah after a sākin): "
                  f"equal {r['count']['equal']}; " +
                  (f"skipped (variant_data) {r['count']['skip:variant_data']}; "
                   if r['count']['skip:variant_data'] else "") +
                  "; ".join(f"{k} {v}" for k, v in r["why"].most_common()))
            for k, xs in r["ex"].items():
                for x in xs[:a.show if k == "differ" else 3]:
                    print(f"      {k}: {x}")
            bad += r["why"]["differ"]
        for k, v in ORACLE.items():
            print(f"  {k}: {v}")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
