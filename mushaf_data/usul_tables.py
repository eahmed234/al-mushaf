"""The uṣūl as one rule table per category for all twenty ruwāt (data/usul/, Eisa 2026-11-26).

    tables()      {category: table}
    profiles(edition="sughra", options=())
                  the tables in the shape of mushaf_data.profiles.load, for the engine's categories
    extras()      every `options` entry (ahl al-adāʾ views, off by default) and `kubra` entry (other
                  ṭuruq), keyed `<table>:<id>`
    active(edition, options)
                  the extras switched on: options by id; with edition "kubra", every kubrā entry too

An extra with `adds` ({category, wujuh}) adds those wujūh to that engine category for its ruwāt;
one without is recorded but not modelled yet, and `active` says so (`modelled: False`).

Each engine category (mushaf_data.usul.WUJUH) is one case of a table: the case named after it, or
CASE, or the first (data/categories.yaml says which table holds it). A table's finer cases are
engine categories of their own (mushaf_data.cases.SUBCATS: hamzatayn_madmumah is the hamzatayn
table's third case), which the engine gives a word by its letters (cases.refine). Only wujūh ids the engine
knows are kept. The engine still reads data/profiles.yaml; tests hold the two to the same rules.
"""
from __future__ import annotations

import copy
import re
from functools import lru_cache

from . import yamlio

from .paths import DATA
from .cases import SUBCATS
from .ruwat import RUWAT
from .usul import HAMZATAYN_KAL, ILTIQA, WUJUH, YA_IDAFA

DIR = DATA / "usul"
CASE = {"silah_ha": 1, "tarqiq_ra": 1}  # Ibn Kathīr's ṣilah after a sākin; Warsh's condition for the rāʾ
# engine categories that aren't a profiles.yaml category: the table case that gives them. naql_word
# (a sākin at a word's end before the next word's hamzah, عَذَابٌ أَلِيمٌ) is the naql table's first
# case, the same rule as the article's (wafi 103); without it the engine read it as Ḥafṣ
# ha_mim_jam's cases 0, 1, 4, 5 and 3 (its case 2, the mīm after a kāf or tāʾ, reads ḍamm for everyone: no text differs)
ENGINE_ONLY = {"madd_lazim_haraka": ("madd_lazim", 3), "imala_fawatih_ra": ("imala", "imala_fawatih_ra:"), "imala_ras_ay_ha": ("imala", "imala_ras_ay_ha:"), "imala_adra": ("imala", "imala_adra:"),
               "iltiqa_sakinayn_kasr": ("iltiqa_sakinayn", "the hamzat waṣl opens with kasr"),
               **{c: ("imala", c + ":") for c in ("imala_fawatih_ta", "imala_fawatih_ya_yasin", "imala_fawatih_ya_maryam",
                                                  "imala_fawatih_ha_maryam", "imala_fawatih_ha_taha", "imala_fawatih_ha_mim")},
               "silah_ha_mutaharrik": ("silah_ha", 0), "hamzatayn_wasl": ("hamzatayn", "hamzat al-waṣl of the article"),
               "imala_raa": ("imala", "رأى before a moving"), "imala_raa_sakin": ("imala", "رأى before a sākin"),
               "imala_raa_pronoun": ("imala", "رأى with an attached pronoun"),
               "imala_tawrah": ("imala", 13), "idgham_saghir_word": ("idgham_saghir", 19), "silah_ha_listed": ("silah_ha", 0), "hamzatayn_listed": ("hamzatayn", 0),
               "hamz_mufrad_fa_damm": ("hamz_mufrad", 0), "hamz_mufrad_listed": ("hamz_mufrad", 0),  # the named words' case; its listed entry gives every rāwī at each place
               "idgham_kabir_mim": ("idgham_kabir", 4), "idgham_kabir_word": ("idgham_kabir", 3), "naql_word": ("naql", 0), "ha_jam_yaa": ("ha_mim_jam", 0), "ha_jam_yaqub": ("ha_mim_jam", 1), "ha_jam_dropped": ("ha_mim_jam", 1),
               "ha_jam_sakin_yaa": ("ha_mim_jam", 4), "ha_jam_sakin_kasra": ("ha_mim_jam", 5), "mim_jam_sakin": ("ha_mim_jam", 3),
               **{c: ("ya_idafa", k) for k, c in enumerate(YA_IDAFA)},
               **{c: ("iltiqa_sakinayn", k) for k, c in enumerate(ILTIQA)},
               **{c: ("hamzatayn_kalimatayn_" + ("muttafiq" if "_d" not in c else "mukhtalif"), k) for c, k in HAMZATAYN_KAL.items()}}


@lru_cache(maxsize=1)
def tables() -> dict[str, dict]:
    return {f.stem: yamlio.safe_load(f.read_text(encoding="utf-8")) for f in sorted(DIR.glob("*.yaml"))}


@lru_cache(maxsize=1)
def where() -> dict[str, tuple[str, int]]:
    cats = yamlio.safe_load((DATA / "categories.yaml").read_text(encoding="utf-8"))
    prof_cats = set(yamlio.safe_load((DATA / "profiles.yaml").read_text(encoding="utf-8"))["categories"])
    out = {}
    for c, v in cats.items():
        if c not in tables():
            continue
        names = [str(x.get("case", "")) for x in tables()[c].get("cases") or []]
        for old in v.get("rows", []):
            if old in prof_cats:
                out[old] = (c, next((i for i, n in enumerate(names) if n.startswith(old + ":")), CASE.get(old, 0)))
    for old, (t, k) in ENGINE_ONLY.items():
        if isinstance(k, str):  # a case named by its prefix
            k = next((i for i, c in enumerate(tables()[t]["cases"]) if str(c.get("case", "")).startswith(k)), None)
            if k is None:
                continue
        out.setdefault(old, (t, k))
    for sub, (t, k, _) in SUBCATS.items():  # the finer cases the engine picks per word (mushaf_data.cases)
        out.setdefault(sub, (t, k))
    return out


@lru_cache(maxsize=1)
def _profiles() -> dict:
    out = {r: {} for r in RUWAT}
    for old, (c, k) in where().items():
        case = tables()[c]["cases"][k]
        for r in RUWAT:
            v = case["ruwat"].get(r) or {}
            ws = [w for w in v.get("wujuh") or [] if w in WUJUH.get(old, [w])]
            if ws:
                e = {"wujuh": {w: list(v.get("cite") or [v.get("via", "")]) for w in ws}, "source": f"usul/{c}"}
                if v.get("option"):
                    e["option"] = True
                out[r][old] = e
    return out


@lru_cache(maxsize=1)
def listed_at() -> dict[str, list[dict]]:
    """slot → the listed entries anchored there (pipeline.anchor's `places`; a flagged entry has
    none): [{table, case, ruwat, cite, words}]. Bare words are never matched here."""
    from .spine import words
    order = list(words())
    nxt = dict(zip(order, order[1:]))
    prv = dict(zip(order[1:], order))
    out: dict[str, list[dict]] = {}
    for t, tab in tables().items():
        for x in tab.get("listed") or []:
            e = {"table": t, "case": x.get("case"), "ruwat": x.get("ruwat") or {}, "cite": list(x.get("cite") or []),
                 "words": x.get("words")}
            ps = set(x.get("places") or [])
            for p in x.get("places") or []:
                # an idghām entry names pairs: its wujūh are the merging word's (the next word is in the same run); the run's
                # last word merges, or not, into the word after the run by its own rule ("إذ دخلت جنتك" says nothing of جنتك قلت)
                if t == "idgham_kabir" and nxt.get(p) not in ps and prv.get(p) in ps:
                    continue
                out.setdefault(p, []).append(e)
    return out


# engine categories read from a table's listed entries only (no table case gives a rāwī the entry doesn't name his wujūh)
LISTED_ONLY = {"ya_zaida_listed": "ya_zaida", "imala_listed": "imala", "naql_listed": "naql"}
WASL_SAKIN_CATS = ("imala_wasl_sakin", "imala_wasl_sakin_ra")


def listed_wujuh(rawi: str, cat: str, slot: str) -> dict | None:
    """{wajh: cites} a listed entry gives the rāwī for the engine category at the slot (the entry
    of the category's table that names him there; its wujūh the engine knows), else None.
    Never for the alif before a sākin in waṣl (imala_wasl_sakin, _ra): a listed entry gives the word's own alif (its stop), but in
    waṣl that alif is dropped for every reader, so it has no fatḥ, taqlīl or imālah, and at the stop each reads his aṣl (wafi 155;
    al-Sūsī's khulf on the rāʾ is the table's own _ra case, wafi 156). usul_problems imala_ruya_wasl_sakin."""
    if cat in WASL_SAKIN_CATS:
        return None
    t = where().get(cat, (LISTED_ONLY.get(cat),))[0]
    for e in listed_at().get(slot, []):
        if e["table"] == t and rawi in e["ruwat"]:
            ws = [w for w in e["ruwat"][rawi] or [] if w in WUJUH.get(cat, [])]
            if ws:
                return {w: e["cite"] or [f"usul/{t} listed"] for w in ws}
    return None


EDITIONS = ("sughra", "kubra")


@lru_cache(maxsize=1)
def extras() -> dict[str, dict]:
    out = {}
    for c, t in tables().items():
        for kind in ("options", "kubra"):
            for e in t.get(kind) or []:
                key = f"{c}:{e['id']}"
                if key in out:
                    raise ValueError(f"two extras named {key}")
                add = e.get("adds")
                if add and not set(add["wujuh"]) <= set(WUJUH.get(add["category"], [])):
                    raise ValueError(f"{key}: adds {add} outside the engine's {add['category']} wujūh")
                if not set(e["ruwat"]) <= set(RUWAT):
                    raise ValueError(f"{key}: unknown ruwāt {set(e['ruwat']) - set(RUWAT)}")
                out[key] = {**e, "kind": kind, "table": c, "modelled": bool(add)}
    return out


def active(edition: str = "sughra", options=()) -> list[dict]:
    """The extras switched on. Options are named `<table>:<id>`; kubrā entries come with the
    kubrā edition (the sughrā leaves them out)."""
    if edition not in EDITIONS:
        raise ValueError(f"edition {edition!r} is not one of {EDITIONS}")
    ex = extras()
    unknown = [o for o in options if o not in ex or ex[o]["kind"] != "options"]
    if unknown:
        raise ValueError(f"unknown options {unknown}; offered: {sorted(k for k, e in ex.items() if e['kind'] == 'options')}")
    return [e for k, e in ex.items() if k in options or (edition == "kubra" and e["kind"] == "kubra")]


def profiles(edition: str = "sughra", options=()) -> dict:
    out = copy.deepcopy(_profiles())
    for e in active(edition, options):
        if not e["modelled"]:
            continue
        cat = e["adds"]["category"]
        for r in e["ruwat"]:
            slot = out[r].setdefault(cat, {"wujuh": {WUJUH[cat][0]: []}, "source": f"usul/{e['table']}"})
            for w in e["adds"]["wujuh"]:
                slot["wujuh"].setdefault(w, list(e["cite"]))
            slot.setdefault("extras", []).append(f"{e['table']}:{e['id']}")
    return out


@lru_cache(maxsize=1)
def _ya_places() -> dict[str, list[str]]:
    """slot → the engine categories of the yāʾ al-iḍāfah entries that list it. pipeline.anchor stores the yāʾ word of each
    listed phrase (ya_idafa_places); a place must end in a yāʾ (the transform leaves a word that doesn't)."""
    from .spine import words
    cases = [str(c["case"]) for c in tables()["ya_idafa"]["cases"]]
    out: dict[str, list[str]] = {}
    for e in tables()["ya_idafa"].get("listed") or []:
        if e.get("case") not in cases:
            continue
        cat = YA_IDAFA[cases.index(e["case"])]
        places = set(e.get("places") or [])
        for p in places:
            # (the yāʾ word itself: an anchor on a word with no final yāʾ, صِرَٰطٖ for «صراطي», is not a place; batch 2)
            # (the run rule, a place whose previous word is a place is a phrase's neighbour, goes: pipeline.anchor has stored the
            # yāʾ words alone since 2026-12-02, and the one pair it keeps side by side is two yāʾāt, عِبَادِيٓ أَنِّيٓ 15:49:2-3,
            # wafi 305; usul_problems ya_idafa_hijr_anni_unplaced, Eisa's thaw 2026-12-03)
            # (or a word whose yāʾ Ḥafṣ drops, يَٰعِبَادِ 43:68, ending in its kasrah, where the entry has readers who drop it: the
            # others' yāʾ is written by the transform; thaw of 2026-12-07, usul_problems ya_idafa_ya_ibadi_no_letter)
            dropped = any("dropped" in (v or []) for v in (e.get("ruwat") or {}).values())
            if (re.search("[\u064a\u0649][^\u0621-\u064a]*$", words().get(p, "")) or
                    (dropped and re.search("\u0650[^\u0621-\u064a]*$", words().get(p, "")))) \
                    and cat not in out.setdefault(p, []):
                out[p].append(cat)
    return out


@lru_cache(maxsize=1)
def _saghir_word_places() -> set[str]:
    """The slots of idgham_saghir's named one-word entries (wafi 136-137, idah 130-133: أخذتم، اتخذتم، لبثت، أورثتموها، عذت،
    فنبذتها): a letter merging into the tāʾ of the same word. Only these are an engine category so far; the idghām across two
    words is not modelled (STATUS). Of a named pair whose first word is an opening (يس والقرآن، ن والقلم: wafi 136-137, idah
    133-134), the opening is a place too: the nūn of the letter's name merges into the next word's wāw, which the muṣḥaf leaves
    unmarked as it does in طسم (KFGQPC's Shuʿbah يٜسٓ وَٱلۡقُرۡءَانِ), so the rule is a label on the word (thaw of 2026-12-07,
    usul_problems idgham_saghir_yasin_nun_not_applied)."""
    from .spine import words
    w = words()
    named = next(str(c["case"]) for c in tables()["idgham_saghir"]["cases"] if str(c["case"]).startswith("named words"))
    out = set()
    for e in tables()["idgham_saghir"].get("listed") or []:
        if e.get("case") == named and all(" " not in str(x) for x in e.get("words") or []):
            out |= set(e.get("places") or [])
        elif e.get("case") == named:
            out |= {p for p in e.get("places") or [] if p.endswith(":1:1") and not re.search("[\u064e-\u0652]", w.get(p, ""))}
    return out


@lru_cache(maxsize=1)
def _silah_listed_places() -> set[str]:
    """The pronoun-hāʾ words of silah_ha's listed entries for the hāʾ between two mutaḥarriks (يؤده، نوله، نصله، نؤته، فألقه، يتقه،
    يرضه، يأته، يره، أرجه، بيده، ترزقانه، أهله: wafi 69-71, idah 71-79): the word of each anchored phrase that ends in the hāʾ."""
    from .spine import words
    w = words()
    order = list(w)
    nxt = dict(zip(order, order[1:]))
    cases = [str(c["case"]) for c in tables()["silah_ha"]["cases"][:2]]
    out = set()
    for e in tables()["silah_ha"].get("listed") or []:
        if any(c.startswith(str(e.get("case") or "-")) for c in cases):
            # (also case 1's فيه مهانا 25:69, whose entry names every rāwī: Ḥafṣ's written ṣilah goes for the others, wafi 68; usul debt)
            # never before a sākin: «لم يصلوا ها مضمر قبل ساكن» for every qāriʾ (wafi 68; بيده 67:1 before ٱلۡمُلۡكُ; usul debt)
            out |= {p for p in e.get("places") or [] if re.search("\u0647[\u064b-\u065f\u06d6-\u06ed\u06e5\u06e6]*$", w.get(p, ""))
                    and not w.get(nxt.get(p, ""), "").startswith("\u0671")}
    return out


@lru_cache(maxsize=1)
def _hamz_mufrad_places() -> set[str]:
    """The words of hamz_mufrad's listed entries that carry a hamzah in Ḥafṣ's text (لئلا، النسيء، جزءا، مائة …; wafi 99-103,
    idah 104-115). The النبيء family has none in his text (his reading is already the ibdāl with idghām)."""
    from .spine import words
    w = words()
    out = set()
    for e in tables()["hamz_mufrad"].get("listed") or []:
        out |= {p for p in e.get("places") or [] if re.search("[\u0621\u0623\u0624\u0626\u0654]", w.get(p, ""))}
    return out


@lru_cache(maxsize=1)
def _ya_zaida_places() -> set[str]:
    """The yāʾāt al-zawāʾid the ya_zaida table lists (wafi 194-197, idah 175-184), at the anchored places whose Ḥafṣ word is one of
    the entry's words and ends in the kasrah the dropped yāʾ leaves (ٱلدَّاعِ، دَعَانِ، وَخَافُونِ): an anchor that landed on a
    neighbour or on a tanwīn (نذيرًا) is not one."""
    from .spine import words
    w = words()
    # (alif maqṣūrah as alif: the entry's هدان is the muṣḥaf's هَدَىٰنِ 6:80, wafi 195)
    # (a hamzah on a tatweel as an alif seat: the entry's تسألن is the muṣḥaf's تَسۡـَٔلۡنِ 11:46, wafi 195; batch 2)
    plain = lambda x: re.sub("^[وف]", "", re.sub("[\u0623\u0625\u0622\u0671\u0649]", "\u0627", re.sub("[^\u0621-\u064a\u0671]", "",  # noqa: E731
                                                                                             re.sub("\u0640[\u064b-\u0652]*\u0654", "\u0627", x))))
    order = list(w)
    prev = {s: order[i - 1] for i, s in enumerate(order) if i}
    out = set()
    for e in tables()["ya_zaida"].get("listed") or []:
        phrases = [[plain(t) for t in str(x).split()] for x in e.get("words") or []]
        toks = {t for ph in phrases for t in ph}
        for p in e.get("places") or []:
            h = re.sub("[\u06d6-\u06db]", "", w.get(p, ""))
            t = plain(h)
            if re.search("\u0650\u06e6\u064e?$", h):
                # a zāʾidah Ḥafṣ keeps, written small (ءَاتَىٰنِۦَ 27:36, wafi 195): the anchored word is the entry's (the skeleton has
                # placed it; its letters, with Ḥafṣ's hamzah, are not the book's spelling; thaw of 2026-12-07, usul_problems
                # ya_zaida_places_not_applied)
                out.add(p)
                continue
            if t not in toks or len(t) < 3 or not re.search("\u0650$", h) or re.search("\u064a\u0650?$", h):
                # (len: a phrase's particle, وَمَنِ of «ومن اتبعن», is not the word with the yāʾ)
                continue
            # a word the entry also quotes inside a phrase («يوم يأت») must have the phrase's word before it (not 2:148 يَأۡتِ بِكُمُ)
            before = {ph[ph.index(t) - 1] for ph in phrases if t in ph and ph.index(t) > 0}
            if before and plain(w.get(prev.get(p, ""), "")) not in before:
                continue
            out.add(p)
    return out


@lru_cache(maxsize=1)
def _imala_listed_places() -> set[str]:
    """The words of the imālah table's listed entries that tilt a word for some rāwī (taqlīl or imālah: al-Kisāʾī's dhawāt al-yāʾ,
    wafi 144-145; Ibn Dhakwān's المحراب، عمران، الإكرام, wafi 154-155; al-Dūrī ʿan al-Kisāʾī's أنصاري، الجوار, wafi 153-154 …): the
    engine's detectors miss the ones written with an alif (أَحۡيَا، خَطَٰيَٰكُمۡ، هُدَايَ، تُقَىٰةٗ) or outside their case's shape
    (ٱلۡمِحۡرَابَ، عِمۡرَٰنَ); a word they find keeps the detector's category (api). An entry that gives only fatḥ (an exception: حتى،
    إلى، على …) is no occurrence; it acts through listed_wujuh on the detector's category. The places are pipeline.anchor's (its
    PINS keep a phrase's context words and a skeleton's misanchors out)."""
    from .spine import words
    w = words()
    out = set()
    for e in tables()["imala"].get("listed") or []:
        # (and imala_fiil's listed ران 83:14, wafi 150 «وقل صحبة بل ران»: no detector finds it; usul debt)
        # (the named words: ضعافا 4:9, آتيك 27:39-40, Hishām's مشارب، آنية، عابدون … had been placed and never read: usul debt, Eisa's
        # ruling on آتيك; التوراة has its own category, يس is a letter's name)
        if e.get("words") in (["التورىة"], ["يس"]):
            continue
        named = str(e.get("case", "")).startswith("named words")
        # (until the thaw of 2026-12-05, third, an entry counted only when it gave al-Dūrī ʿan al-Kisāʾī imālah, so Ibn Dhakwān's
        # entries, al-Dūrī's own imala_duri_kisai words and تترا were placed and never read: usul_problems listed_sura3_unapplied)
        tilts = any(set(v or []) - {"fath"} for v in (e.get("ruwat") or {}).values())
        if named or tilts:
            out |= {p for p in e.get("places") or [] if re.search("[اىٰ]", w.get(p, ""))}
    return out


@lru_cache(maxsize=1)
def _naql_listed_places() -> set[str]:
    """The naql table's one-word entries whose hamzah is inside the word after a sākin (ملء 3:91, Ibn Wardān «في الحالين», idah 120;
    ردءا 28:34, Nāfiʿ and Abū Jaʿfar, wafi 109, idah 119): naql_word sees a hamzah at the start of the next word only, so these were
    placed and never read (usul_problems listed_sura3_unapplied). Their listed ruwāt only (`naql_listed`, LISTED_ONLY)."""
    from .spine import words
    from .text import clusters
    w = words()
    out = set()
    for e in tables()["naql"].get("listed") or []:
        if not any("naql" in (v or []) for v in (e.get("ruwat") or {}).values()) or any(" " in str(x) for x in e.get("words") or []):
            continue
        for p in e.get("places") or []:
            cls = clusters(w.get(p, ""))
            if any(k and c[0] == "ء" and ("ۡ" in cls[k - 1] or "ْ" in cls[k - 1]) for k, c in enumerate(cls)):
                out.add(p)
    return out


@lru_cache(maxsize=1)
def _badal_listed_places() -> set[str]:
    """Warsh's badal where no detector finds it: the badal table's entries that give more than qaṣr (الآن، آلآن after the naql,
    wafi 77-78), at their places whose word carries a hamzah (the badal is text-invisible: the occurrence carries the wujūh)."""
    from .spine import words
    w = words()
    out = set()
    for e in tables()["badal"].get("listed") or []:
        if any(set(v or []) - {"qasr"} for v in (e.get("ruwat") or {}).values()):
            out |= {p for p in e.get("places") or [] if re.search("[\u0621\u0654]", w.get(p, ""))}
    return out


@lru_cache(maxsize=1)
def alan_places() -> set[str]:
    """The lām of آلآن after the istifhām (10:51:7, 10:91:1): a badal listed place (wafi 76-77) that is also a place of the hamzatayn
    table's hamzat al-waṣl entry. Its badal is a choice of its own for a rāwī with more than one length, bound to the hamzat al-waṣl
    and to the other badal by data/constraints.yaml (budur 146-147; api._key; thaw of 2026-12-05, third, usul_problems
    alan_badal_one_choice)."""
    wasl = set()
    for e in tables()["hamzatayn"].get("listed") or []:
        if str(e.get("case", "")).startswith("hamzat al-waṣl"):
            wasl |= set(e.get("places") or [])
    return _badal_listed_places() & wasl


@lru_cache(maxsize=1)
def _hadhf_damm_places() -> set[str]:
    """Abū Jaʿfar's named ḥadhf words (hadhf_damm's listed entries, idah 108-110: يطئون، تطئوها، تطئوهم، متكأ، خاطئين، متكئين،
    المستهزئين، المنشئون): no general rule reaches the maftūḥah or maksūrah ones, so every anchored place whose word carries a
    hamzah is an occurrence (they had been placed and never read: usul_problems hadhf_damm_listed_not_applied)."""
    from .spine import words
    w = words()
    out = set()
    for e in tables()["hadhf_damm"].get("listed") or []:
        out |= {p for p in e.get("places") or [] if re.search("[\u0621\u0654]", w.get(p, ""))}
    return out


@lru_cache(maxsize=1)
def _hamzatayn_listed_places() -> set[str]:
    """The hamzatayn table's listed words where Ḥafṣ reads one hamzah and others two (ءَامَنتُم 7:123 …, أَن يُؤۡتَىٰٓ 3:73: wafi
    85-87): the first slot of each anchored run, whose word opens with its one hamzah (no detector sees two hamzahs there)."""
    from .spine import words
    w = words()
    order = list(w)
    prev = {s: order[i - 1] for i, s in enumerate(order) if i}
    out = set()
    for e in tables()["hamzatayn"].get("listed") or []:
        if str(e.get("case", "")).startswith("hamzat al-waṣl"):
            continue  # the article's hamzat al-waṣl (آلآن): its own category, hamzatayn_wasl
        ps = set(e.get("places") or [])
        for p in ps:
            h = w.get(p, "")
            if prev.get(p) not in ps and re.match("^(?:\u0621\u064e\u0627|\u0623\u064e)(?![\u0621\u0623\u0625\u0624\u0626])", h):
                out.add(p)
    return out


@lru_cache(maxsize=1)
def _ha_dropped_places() -> set[str]:
    """The places of ha_mim_jam's listed entries whose plural hāʾ follows a kasrah, not a yāʾ: the words whose yāʾ the jazm or the
    imperative dropped (idah 56: Ruways' fifteen), an occurrence of `ha_jam_dropped` (thaw 2026-12-04: they had been
    placed and never read before a mutaḥarrik, usul_problems ha_jam_yaqub_misses)."""
    from .spine import words
    from .text import clusters
    from .usul import KASRA, _core
    w = words()
    out = set()
    for e in tables()["ha_mim_jam"].get("listed") or []:
        if "damm_ha" not in ((e.get("ruwat") or {}).get("ruways") or []):
            continue  # (يولهم 8:16, idah 56's exception: kasr for all, as the case reads it: no occurrence)
        for p in e.get("places") or []:
            cls = [c for c in (_core(c) for c in clusters(w.get(p, ""))) if c]
            if len(cls) >= 3 and cls[-1][0] == "\u0645" and cls[-2][0] == "\u0647" and KASRA in cls[-2] and KASRA in cls[-3] \
                    and cls[-3][0] != "\u064a":
                out.add(p)
    return out


def listed_cats(slot: str) -> list[str]:
    """The engine categories of the yāʾ al-iḍāfah places the table lists at the slot. The yāʾāt
    have no detector (a pronoun's yāʾ is told from another's by the book's lists, not by letters),
    so a listed place (pipeline.anchor's stored slots) is an occurrence of its case's category. So is a named
    word of the idghām ṣaghīr inside one word (`idgham_saghir_word`)."""
    return list(_ya_places().get(slot, [])) + (["idgham_saghir_word"] if slot in _saghir_word_places() else []) + \
        (["silah_ha_listed"] if slot in _silah_listed_places() else []) + \
        (["hamz_mufrad_listed"] if slot in _hamz_mufrad_places() else []) + \
        (["ya_zaida_listed"] if slot in _ya_zaida_places() else []) + \
        (["imala_listed"] if slot in _imala_listed_places() else []) + \
        (["naql_listed"] if slot in _naql_listed_places() else []) + \
        (["hamzatayn_listed"] if slot in _hamzatayn_listed_places() else []) + \
        (["hadhf_damm"] if slot in _hadhf_damm_places() else []) + \
        (["ha_jam_dropped"] if slot in _ha_dropped_places() else []) + \
        (["badal"] if slot in _badal_listed_places() else [])
