"""Apply the gap re-read of 2026-11-26 to the unified drafts (pipeline/unified/*.yaml).

    python3 -m pipeline.unify_gaps        edits the drafts in place, then records each finding in
                                          pipeline/open_sort.yaml `resolved`; run unify_merge after

Each gap (pipeline/open_sort.yaml `gaps`) was re-read from its page by a Sonnet reader
(pipeline/work/gaps/<id>.json: pages, quote, finding, change); the changes below were checked
against the pages before applying. Every edit names its page. Safe to run twice.
"""
from __future__ import annotations

import copy
import json

import yaml
from mushaf_data import yamlio

from mushaf_data.paths import ROOT
from mushaf_data.ruwat import RUWAT

DIR = ROOT / "pipeline/unified"
WORK = ROOT / "pipeline/work/gaps"
SORT = ROOT / "pipeline/open_sort.yaml"
SHATIBI = RUWAT[:14]
# gaps whose re-read leaves a choice for Eisa: the question to ask
QUESTIONS = {
    "idgham_kabir#2": "تأمنا (wafi 294): every reader has either ikhfāʾ of the first nūn's vowel (ikhtilās) or idghām with "
                      "ishmām, and the book calls ishmām the more famous. Should ishmām be the default and ikhtilās the "
                      "option? (Yaʿqūb and Khalaf al-ʿĀshir follow their aṣl here, idah 66.)",
    "silah_ha#2": "يؤده، نوله، نصله، نؤته for Ibn Jammāz: idah 71-72 give Abū Jaʿfar's two ruwāt sukūn, then give Ibn "
                  "Jammāz ishbāʿ (وامدد جد), without saying whether it replaces the sukūn. Ishbāʿ only, or both?",
}
# questions a re-read settled: (question id, finding)
SETTLED = {
    "sakt_al#0": ("sakt_al#1", "wafi 106: Khallād has no sakt on the first route and sakt on ال and شيء on the second, "
                               "so the reviewed table's two wujūh [sakt, none] are right in both words."),
}


def load(c):
    return yamlio.safe_load((DIR / f"{c}.yaml").read_text(encoding="utf-8"))


def save(c, t):
    (DIR / f"{c}.yaml").write_text(yaml.safe_dump(t, allow_unicode=True, sort_keys=False, width=140), encoding="utf-8")


def listed(t, pred):
    hits = [x for x in t.get("listed") or [] if pred(x)]
    assert hits, "listed entry not found"
    return hits


def vocab(t, wid, ar, en):
    if wid not in {w["id"] for w in t["wujuh"]}:
        t["wujuh"].append({"id": wid, "ar": ar, "en": en})


def cite(x, *pages):
    x["cite"] = list(dict.fromkeys(list(x.get("cite") or []) + list(pages)))


def apply() -> list[str]:
    done = []

    t = load("hamz_mufrad")  # idah 105-106: the thirteen words (four have entries of their own)
    x = listed(t, lambda x: x["words"] == ["قرئ"] or "استهزئ" in x["words"])[0]
    x["words"] = ["قرئ", "استهزئ", "ناشئة", "رئاء", "لنبوئنهم", "ليبطئن", "شانئك", "خاسئا", "ملئت"]
    cite(x, "idah 106")
    save("hamz_mufrad", t); done.append("hamz_mufrad#1")

    t = load("idgham_kabir")
    case = next(c for c in t["cases"] if c["case"].startswith("first mudgham carrying a damma or kasra"))
    if "idgham" not in case["ruwat"]["susi"]["wujuh"]:  # wafi 66: idghām maḥḍ is the first madhhab
        case["ruwat"]["susi"]["wujuh"] = ["idgham"] + case["ruwat"]["susi"]["wujuh"]
        cite(case["ruwat"]["susi"], "wafi 66")
    four = listed(t, lambda x: "نصيب برحمتنا" in x["words"])[0]
    four["ruwat"] = {"susi": ["idgham"]}
    four["why"] = "the four forms: idghām maḥḍ only, no ishmām, and no rawm on al-Shāṭibī's view (wafi 66)"
    cite(four, "wafi 66")
    old = [x for x in t["listed"] if "جَعَلَ" in x["words"] and len(x["words"]) == 3]
    if old:  # idah 63-64: three groups, Ruways idghām and iẓhār in each
        i = t["listed"].index(old[0])
        base = {"case": old[0]["case"], "ruwat": {"ruways": ["idgham", "izhar"]}, "cite": ["idah 63", "idah 64"]}
        t["listed"][i:i + 1] = [{"words": ["جَعَلَ"], **base, "note": "the eight places of al-Naḥl"},
                                {"words": ["لَا قِبَلَ لَهُم بِهَا"], **base, "note": "al-Naml 37 (printed هُم بِمَا on idah 63, بِهَا on 64)"},
                                {"words": ["وَأَنَّهُ هُوَ"], **base, "note": "the four places of al-Najm"}]
    save("idgham_kabir", t); done += ["idgham_kabir#4", "idgham_kabir#7"]

    t = load("idgham_saghir")  # wafi 130, 133
    for c in t["cases"]:
        c["case"] = (c["case"].replace("قد before the four other letters of the eight (not named in the rows)", "قد before س ج ص ش")
                     .replace("لام هل وبل before the three other letters of the eight (not named in the rows)", "لام هل وبل before ظ ز ط"))
    save("idgham_saghir", t); done.append("idgham_saghir#1")

    t = load("imala")  # wafi 153-154: من أنصارى is al-Dūrī ʿan al-Kisāʾī's exception, with imālah
    for x in t["listed"]:
        if str(x.get("case", "")).startswith("imala_ra"):
            x["words"] = [w for w in x["words"] if w != "من أنصارى"]
    y = listed(t, lambda x: x["words"] == ["أنصارى"] or x["words"] == ["من أنصارى إلى الله"])[0]
    y["words"] = ["من أنصارى إلى الله"]
    y["note"] = "Āl ʿImrān and al-Ṣaff"
    cite(y, "wafi 154")
    save("imala", t); done.append("imala#8")

    t = load("imala_ha_tanith")  # wafi 158: the tenth letter is غ
    c = t["cases"][0]
    c["case"] = c["case"].replace("ح ق ض ا ط ع ص خ ظ (the book's 'ten')", "ح ق ض ا ط ع ص خ ظ غ (the book's ten)")
    save("imala_ha_tanith", t); done.append("imala_ha_tanith#1")

    t = load("madd_arid")  # wafi 83: the three wujūh at waqf
    for slot in t["cases"][1]["ruwat"].values():
        if slot.get("via") is None:
            cite(slot, "wafi 83")
    save("madd_arid", t); done.append("madd_arid#0")

    t = load("silah_ha")  # wafi 71 (أرجئه); idah 77, 80 spell فألقه، أرجه with a hāʾ
    vocab(t, "hamz_damm_silah", "همز ساكن مع ضم الهاء وصلتها", "sākin hamzah, ḍamm of the hāʾ, ṣilah")
    vocab(t, "nohamz_kasr_silah", "ترك الهمز مع كسر الهاء وصلتها", "no hamzah, kasr of the hāʾ, ṣilah")
    x = listed(t, lambda x: "أرجئه" in x["words"])[0]
    x["ruwat"].update({r: ["hamz_damm_silah"] for r in ("bazzi", "qunbul", "hisham")})
    x["ruwat"].update({r: ["nohamz_kasr_silah"] for r in ("warsh", "abul_harith", "duri_kisai")})
    x["note"] = "the Durrah's nohamz_silah leaves the hāʾ's vowel unstated (idah 74, 78)"
    for y in t["listed"]:
        y["words"] = [w.replace("فَأَلْقِة", "فَأَلْقِهْ").replace("أَرْجِة", "أَرْجِهْ").replace("أرجة", "أرجه") for w in y["words"]]
        y["words"] = list(dict.fromkeys(y["words"]))
    if not any("hamz_silah" in (ws or []) for y in t["listed"] for ws in (y.get("ruwat") or {}).values()) and \
            not any("hamz_silah" in (s.get("wujuh") or []) for c in t["cases"] for s in c["ruwat"].values()):
        t["wujuh"] = [w for w in t["wujuh"] if w["id"] != "hamz_silah"]
    save("silah_ha", t); done += ["silah_ha#5", "silah_ha#7"]

    t = load("sakt_al")  # wafi 106: Khallād has both routes
    for c in t["cases"]:
        c["ruwat"]["khallad"] = {"wujuh": ["sakt", "none"], "cite": ["wafi 106"], "option": True}
    for x in t.get("listed") or []:
        if "khallad" in (x.get("ruwat") or {}):
            x["ruwat"]["khallad"] = ["sakt", "none"]
    save("sakt_al", t); done.append("sakt_al#1")

    t = load("ha_mim_jam")  # idah 57: all but Ruways kasr; Abū Jaʿfar and Khalaf al-ʿĀshir named
    x = listed(t, lambda x: "فتاتهم" in x["words"])[0]
    x["ruwat"].update({r: ["kasr_ha"] for r in ("ibn_wardan", "ibn_jammaz", "ishaq", "idris")})
    save("ha_mim_jam", t); done.append("ha_mim_jam#1")

    t = load("hamzatayn")  # idah 93: in al-Naml, the second hamzah as each one's aṣl, no idkhāl
    for x in [x for x in t.get("listed") or [] if x["words"] == ["النمل"]]:  # (retired 2026-12-02: usul_problems_from_the_page)
        x["ruwat"] = {"ruways": ["istifham_istifham", "tashil"], "rawh": ["istifham_istifham", "tahqiq"]}
        x["note"] = "the second id is the second hamzah: Ruways tashīl, Rawḥ taḥqīq, no idkhāl (idah 93)"
    save("hamzatayn", t); done.append("hamzatayn#5")

    t = load("waqf_rasm")  # wafi 180: no disagreement, stopped with hāʾ
    if not any(c["case"].startswith("hāʾ al-taʾnīth written with a hāʾ") for c in t["cases"]):
        rw = {r: {"wujuh": ["ha"], "cite": ["wafi 180"]} for r in SHATIBI}
        rw.update({r: {"wujuh": ["ha"], "cite": ["idah 40-43"], "via": "asl_unstated"} for r in RUWAT[14:]})
        i = next(i for i, c in enumerate(t["cases"]) if c["case"].startswith("hāʾ al-taʾnīth written with a tāʾ"))
        t["cases"].insert(i, {"case": "hāʾ al-taʾnīth written with a hāʾ (رحمة من الله، بقية)", "ruwat": rw})
    save("waqf_rasm", t); done.append("waqf_rasm#0")

    t = load("ya_idafa")  # wafi 191-192: each place names who opens it; the rest read sukūn
    c = next(c for c in t["cases"] if c["case"].startswith("yāʾ al-iḍāfah not before a hamzah"))
    for r in SHATIBI:
        c["ruwat"][r] = {"wujuh": ["sukun"], "cite": ["wafi 191", "wafi 192"]}
    x = listed(t, lambda x: "ومالي لا أعبد" in x["words"])[0]  # wafi 192: Ḥamzah sukūn, the rest open in waṣl
    x["ruwat"] = {r: (["sukun"] if r in ("khalaf_an_hamzah", "khallad") else ["opened"]) for r in SHATIBI}
    cite(x, "wafi 192")
    save("ya_idafa", t); done.append("ya_idafa#6")

    t = load("lin_hamz")  # wafi 82: ابنى آدم، ولو آمن are naql, not this rule
    t["listed"] = [x for x in t.get("listed") or [] if not any("آدم" in w or "ولو آمن" in w for w in x["words"])]
    save("lin_hamz", t); done.append("lin_hamz#1")

    # found by the al-Budūr crosscheck (2026-11-27): wafi 150 "وتقلل لورش بخلاف عنه" for the fuʿlā words;
    # the fill had given Warsh Ḥafṣ's fatḥ
    t = load("imala")
    c = next(c for c in t["cases"] if c["case"].startswith("imala_alif_tanith"))
    c["ruwat"]["warsh"] = {"wujuh": ["fath", "taqlil"], "cite": ["wafi 148", "wafi 150"]}
    # wafi 155-156: before a sākin in the next word the alif is dropped in waṣl (no fatḥ, taqlīl or
    # imālah); after a rāʾ al-Sūsī has a khulf on the rāʾ, fatḥ (named first) or imālah
    name = "imala_wasl_sakin: the final alif before a sākin in the next word, in waṣl (موسى الهدى، نرى الله)"
    if not any(c["case"] == name for c in t["cases"]):
        rw = {r: {"wujuh": ["fath"], "cite": ["wafi 156"]} for r in RUWAT}
        t["cases"].insert(next(i for i, c in enumerate(t["cases"]) if c["case"].startswith("named words")),
                          {"case": name, "ruwat": rw,
                           "note": "the alif is dropped for everyone (wafi 156); at a stop each reads as his aṣl"})
    name_ra = "imala_wasl_sakin_ra: the same, after a rāʾ (نرى الله، فسيرى الله، الكبرى اذهب)"
    if not any(c["case"] == name_ra for c in t["cases"]):
        rw = {r: {"wujuh": ["fath"], "cite": ["wafi 156"]} for r in RUWAT}
        rw["susi"] = {"wujuh": ["fath", "imala"], "cite": ["wafi 156"]}
        i = next(i for i, c in enumerate(t["cases"]) if c["case"] == name)
        t["cases"].insert(i + 1, {"case": name_ra, "ruwat": rw,
                                  "note": "al-Sūsī's khulf is on the rāʾ, the alif being dropped (wafi 156)"})
    t["listed"] = [x for x in t["listed"] if x.get("words") != ["نرى الله", "فسيرى الله", "الكبرى اذهب"]]
    # wafi 152 gives "ويولج النهار" (the rāʾ maftūḥah) as no imālah; the bare word made every النهار
    # fatḥ, against النهارِ (budur 62, 66: imālah for Abū ʿAmr and al-Dūrī)
    for x in t["listed"]:
        x["words"] = ["ويولج النهار" if w == "النهار" else w for w in x.get("words") or []]
    save("imala", t); done.append("crosscheck: imala_alif_tanith warsh, imala_wasl_sakin(_ra)")

    # found by the al-Budūr crosscheck on Āl ʿImrān (budur 60, أؤنبئكم): wafi 90-91, Hishām in the
    # maḍmūmah has idkhāl with a khulf ("ومدك قبل الهمزة المضمومة … هشام وأبو عمرو بخلف عنهما"); by the
    # other ahl al-adāʾ's view, at Ṣād and al-Qamar also tas-hīl with idkhāl, so three wujūh there
    t = load("hamzatayn")
    c = next(c for c in t["cases"] if "maḍmūmah" in c["case"])
    c["ruwat"]["hisham"] = {"wujuh": ["tahqiq_idkhal", "tahqiq"], "cite": ["wafi 90", "wafi 91"]}
    if not any("أؤنزل" in x.get("words", []) for x in t.get("listed") or []):
        t.setdefault("listed", []).append({
            "words": ["أؤنزل", "أؤلقي"], "case": c["case"],
            "ruwat": {"hisham": ["tahqiq_idkhal", "tahqiq", "tashil_idkhal"]}, "cite": ["wafi 90", "wafi 91"],
            "note": "Ṣād 8 and al-Qamar 25: Hishām's two wujūh plus tas-hīl with idkhāl, by the view the verse gives "
                    "(كفص في آل عمران وفي الباقي كقالون); Āl ʿImrān has no tas-hīl on either view (wafi 90)"})
    save("hamzatayn", t); done.append("crosscheck: hamzatayn maḍmūmah hisham")

    t = load("naql")  # idah 117 n. 2, 119
    cite(listed(t, lambda x: x["words"] == ["من أجل"])[0], "idah 119")
    save("naql", t); done.append("naql#0")

    done += ya_idafa_from_the_page()
    done += ha_mim_jam_split()
    done += iltiqa_sakinayn_from_the_page()
    done += mutaqaribayn_from_the_page()
    done += silah_before_idgham_from_the_page()
    done += mithlayn_stops_from_the_page()
    done += idgham_kabir_rulings()
    done += tawrah_from_the_page()
    done += ya_idafa_per_surah()
    done += uasul_rules_round2()
    done += imala_round2()
    done += batch2_from_the_page()
    done += usul_debt_from_the_page()
    done += twelve_from_the_page()
    done += eisa_rulings_debt()
    done += usul_problems_from_the_page()
    return done


YAQUB_CASE = ("hāʾ of a plural, feminine-plural or dual pronoun after a sākin yāʾ, before a mutaḥarrik, "
              "other than the three words (Yaʿqūb: فيهم، عليهن، فيهما)")


def ha_mim_jam_split() -> list[str]:
    """Eisa 2026-12-01: ha_mim_jam's case 0 held two scopes; now two cases. Case 0: Ḥamzah's three words عليهم إليهم
    لديهم (wafi 51: "قرأ حمزة هذه الكلمات … وقرأ غير حمزة هذه الكلمات الثلاث بكسر الهاء"). Case 1: Yaʿqūb's rule
    (idah 54-55: ḍamm of the hāʾ of a plural, feminine-plural or dual pronoun after a sākin yāʾ, not the singular,
    not after a moving yāʾ, not after a letter other than yāʾ); Abū Jaʿfar and Khalaf al-ʿĀshir read kasr in all of
    it, Rawḥ kasr in what Ruways alone damms (idah 57)."""
    t = load("ha_mim_jam")
    zero = t["cases"][0]
    assert zero["case"].startswith("hāʾ after a sākin yāʾ, before a mutaḥarrik (عليهم")
    if not any(c["case"] == YAQUB_CASE for c in t["cases"]):
        rw = {}
        for r in RUWAT:
            if r in ("ruways", "rawh"):
                rw[r] = {"wujuh": ["damm_ha"], "cite": ["idah 54", "idah 55"]}
            elif r in ("ibn_wardan", "ibn_jammaz", "ishaq", "idris"):
                rw[r] = {"wujuh": ["kasr_ha"], "cite": ["idah 57"]}
            else:  # the Shāṭibiyyah: Ḥamzah's ḍamm is for the three words only (wafi 51); nothing else is stated
                rw[r] = {"wujuh": ["kasr_ha"], "cite": [], "via": "as_hafs"}
        t["cases"].insert(1, {"case": YAQUB_CASE, "ruwat": rw})
    for x in t["listed"]:  # the entries that state Yaʿqūb's scope or its limits (idah 55-56) belong to the second case
        if x.get("case") == zero["case"] and x.get("cite") and all(c.startswith("idah 5") for c in x["cite"]):
            x["case"] = YAQUB_CASE
    save("ha_mim_jam", t)
    return ["ha_mim_jam#0: two cases"]


ILTIQA = "iltiqa_sakinayn"
ILTIQA_CASES = [
    "the first sākin a letter, before a hamzat waṣl that opens with ḍamm and whose third letter has a lāzim ḍamm "
    "(فمن اضطر، ولقد استهزئ، وقالت اخرج، أن اعبدوا)",
    "the first sākin a tanwīn, on the same conditions (محظورا انظر، منيب ادخلوها)",
    "the wāw of أو, on the same conditions (أو ادعوا، أو انقص)",
    "the lām of قل, on the same conditions (قل ادعوا)",
    "the hamzat waṣl opens with fatḥ (the article: إن الحكم، قل الروح، غلبت الروم، كذبت عاد، بلغت الحلقوم): kasr for all",
    "the ḍamm of the third letter is ʿāriḍ: kasr for all (a dropped yāʾ: أن امشوا، ثم اقضوا؛ the hamzah's own vowel: إن امرؤ؛ "
    "iʿrāb: بغلام اسمه، عزير ابن؛ the qāf of اتقوا)",
]


def iltiqa_sakinayn_from_the_page() -> list[str]:
    """Eisa 2026-12-01: iltiqāʾ al-sākinayn, the ḍamm or kasr of a word's final sākin before a hamzat waṣl that opens
    with ḍamm, is a category of its own. Everything below is read from wafi 213-216 (the matn verses 51-54 with their
    explanation) and idah 206 (the Durrah's verse and its footnote 3); the table is built here, so a rebuild keeps it."""
    NAFI, IK, IA, KISAI = ("qalun", "warsh"), ("bazzi", "qunbul"), ("hisham", "ibn_dhakwan"), ("abul_harith", "duri_kisai")
    HAMZAH, ASIM, ABU_AMR = ("khalaf_an_hamzah", "khallad"), ("shuba", "hafs"), ("duri_abuamr", "susi")
    ABU_JAAFAR, YAQUB, KHALAF = ("ibn_wardan", "ibn_jammaz"), ("ruways", "rawh"), ("ishaq", "idris")
    # wafi 214: ḍamm for Nāfiʿ, Ibn Kathīr, Ibn ʿĀmir, al-Kisāʾī; kasr for Ḥamzah, ʿĀṣim, Abū ʿAmr
    # idah 206: Khalaf ḍamm; Yaʿqūb kasr for قل, ḍamm for أو and kasr elsewhere; Abū Jaʿfar ḍamm from his aṣl (n. 3)
    damm = [*NAFI, *IK, *IA, *KISAI]
    kasr = [*HAMZAH, *ASIM, *ABU_AMR]
    base = {**{r: (["damm"], ["wafi 213", "wafi 214"]) for r in damm}, **{r: (["kasr"], ["wafi 214"]) for r in kasr},
            **{r: (["damm"], ["idah 206"]) for r in (*ABU_JAAFAR, *KHALAF)}, **{r: (["kasr"], ["idah 206"]) for r in YAQUB}}
    order = RUWAT

    def case(name, over=None, note=None):
        rw = {r: {"wujuh": list(w), "cite": list(c)} for r, (w, c) in {**base, **(over or {})}.items()}
        out = {"case": name, "ruwat": {r: rw[r] for r in order}}
        if note:
            out["note"] = note
        return out

    every = lambda w, *c: {r: ([w], list(c)) for r in RUWAT}  # noqa: E731
    cases = [
        case(ILTIQA_CASES[0]),
        # wafi 216: the tanwīn is Ibn Dhakwān's exception ("بكسره لتنوينه"); no other reader is said to differ
        case(ILTIQA_CASES[1], {r: (["kasr"], ["wafi 216"]) for r in ("ibn_dhakwan",)},
             "al-Īḍāḥ speaks of the first sākin without naming the tanwīn, so the Durrah three read as in the first case (idah 206)"),
        # wafi 216: Abū ʿAmr leaves his aṣl for أو and قل only; idah 206: Yaʿqūb ḍamm in أو
        case(ILTIQA_CASES[2], {**{r: (["damm"], ["wafi 213", "wafi 216"]) for r in ABU_AMR},
                               **{r: (["damm"], ["idah 206"]) for r in YAQUB}}),
        case(ILTIQA_CASES[3], {r: (["damm"], ["wafi 213", "wafi 216"]) for r in ABU_AMR}),
        # wafi 215: the first condition: a hamzat waṣl that opens with fatḥ gets kasr "باتفاق"
        {"case": ILTIQA_CASES[4], "ruwat": {r: {"wujuh": ["kasr"], "cite": ["wafi 215"]} for r in order}},
        # wafi 215: the second condition: an ʿāriḍ ḍamm gets kasr "لجميع القراء"
        {"case": ILTIQA_CASES[5], "ruwat": {r: {"wujuh": ["kasr"], "cite": ["wafi 215"]} for r in order}},
    ]
    listed = [
        {"words": ["برحمة ادخلوا"], "case": ILTIQA_CASES[1], "ruwat": {"ibn_dhakwan": ["damm", "kasr"]},
         "cite": ["wafi 216"], "note": "al-Aʿrāf 49: Ibn Dhakwān's tanwīn has both ḍamm and kasr (\"واختلف عنه في موضعين\")"},
        {"words": ["خبيثة اجتثت"], "case": ILTIQA_CASES[1], "ruwat": {"ibn_dhakwan": ["damm", "kasr"]},
         "cite": ["wafi 216"], "note": "Ibrāhīm 26: the other of Ibn Dhakwān\u2019s two khulf"},
        {"words": ["أن امشوا", "ثم اقضوا"], "case": ILTIQA_CASES[5], "ruwat": {r: ["kasr"] for r in RUWAT}, "cite": ["wafi 215"],
         "note": "the dropped yāʾ: the page gives امشيوا / اقضيوا as the origin"},
        {"words": ["إن امرؤ", "بغلام اسمه", "عزير ابن", "أن اتقوا"], "case": ILTIQA_CASES[5], "ruwat": {r: ["kasr"] for r in RUWAT},
         "cite": ["wafi 215"], "note": "the page's other ʿāriḍ kinds (the hamzah's vowel, iʿrāb, the qāf of اتقوا)"},
    ]
    wujuh = [{"id": "damm", "ar": "ضم أول الساكنين", "en": "ḍamm of the first sākin"},
             {"id": "kasr", "ar": "كسر أول الساكنين", "en": "kasr of the first sākin"}]
    t = {"category": ILTIQA, "what": "Iltiqāʾ al-sākinayn: the ḍamm or kasr of a word's final sākin (a letter, or a tanwīn) before a hamzat waṣl "
         "that opens with ḍamm, the third letter's ḍamm being lāzim (فمن اضطر، قل ادعوا، أو انقص، ولقد استهزئ).",
         "wujuh": wujuh, "cases": cases, "listed": listed,
         "notes": ["wafi 213-216 (matn verses 51-54): the two conditions are the hamzat waṣl's ḍamm at the start and the lāzim ḍamm of the "
                   "third letter; where either fails the first sākin has kasr for everyone (wafi 215).",
                   "Ḥafṣ reads kasr everywhere, so the engine finds the places from his text (mushaf_data.usul)."],
         "questions": [
             {"id": f"{ILTIQA}#0", "q": "al-Īḍāḥ (idah 206) states the Durrah three's reading of the first sākin without the page's two "
                                          "conditions or the tanwīn. Do the conditions, and Ibn Dhakwān's kasr of the tanwīn, apply to "
                                          "Abū Jaʿfar, Yaʿqūb and Khalaf al-ʿĀshir as to the seven (Eisa 2026-11-26: one set of rules)? "
                                          "Here they do, and the three read ḍamm or kasr in the tanwīn as in a letter.",
              "from": "idah 206 n. 2, 3; wafi 214-216"},
             {"id": f"{ILTIQA}#1", "q": "The tanwīn's ḍamm has no written form in the sources here (KFGQPC prints none for the eight), so the "
                                          "tanwīn case is a choice with the text unchanged. Which sign should the Ibn ʿĀmir / Nāfiʿ text "
                                          "show on a tanwīn read with ḍamm?", "from": "wafi 214, 216"},
             {"id": f"{ILTIQA}#2", "q": "wafi 215 names ثم اقضوا among the ʿāriḍ words, but ثُمَّ ends in a mīm with fatḥah in Ḥafṣ's text "
                                          "(no sākin there). Is it the page's own slip, or a place where a first sākin is read?",
              "from": "wafi 215"}],
         "status": "built by pipeline.unify_gaps from wafi 213-216, idah 206"}
    save(ILTIQA, t)
    return ["iltiqa_sakinayn: the new table (wafi 213-216, idah 206)"]


def mutaqaribayn_from_the_page() -> list[str]:
    """Eisa 2026-12-01: al-Sūsī's idghām of the mutaqāribayn across two words, read from wafi 59-67. The table's case 2 named
    "the sixteen letters" but held neither the letters each one merges into nor the stopping conditions; both are now the
    table's `mutaqaribayn` (the engine reads them: mushaf_data.usul). Each row: the first letter (`first`), the letters it merges
    into (`into`), where (`scope`: every place, or only the listed places the page names), what the page requires of the letter
    before it (`needs`: prev_vowelled / not_fatha_after_sakin) and its exceptions, and the page."""
    t = load("idgham_kabir")
    ten = list("تسذشضثزصظج")  # wafi 62: the dāl's ten
    rows = [
        ("ح", ["ع"], "places", [], [], ["wafi 61"], "al-Nisāʾ... no: Āl ʿImrān 185 only (فمن زحزح عن النار); elsewhere iẓhār (ذبح على النصب، لن نبرح عليه، لا جناح عليكم، المسيح عيسى)"),
        ("ق", ["ك"], "all", ["prev_vowelled"], [], ["wafi 61"], "not after a sākin (وفوق كل ذي علم)"),
        ("ك", ["ق"], "all", ["prev_vowelled"], [], ["wafi 61"], "not after a sākin (وتركوك قائما)"),
        ("ج", ["ت", "ش"], "places", [], [], ["wafi 61"], "ذي المعارج تعرج (70:3-4) and أخرج شطأه (48:29) only"),
        ("ش", ["س"], "places", [], [], ["wafi 62"], "إلى ذي العرش سبيلا (17:42) only"),
        ("ض", ["ش"], "places", [], [], ["wafi 62"], "لبعض شأنهم (24:62) only"),
        ("س", ["ز", "ش"], "places", [], [], ["wafi 62"], "وإذا النفوس زوجت (81:7); الرأس شيبا (19:4) with a khulf"),
        ("د", ten, "all", ["not_fatha_after_sakin"], [{"into": ["ت"]}], ["wafi 62"],
         "a dāl with fatḥah after a sākin is not merged (لداود سليمان، بعد ذلك زنيم) except into tāʾ: من بعد ما كاد تزيغ (9:117), بعد توكيدها (16:91)"),
        ("ت", ["ث", "س", "ذ", "ش", "ض", "ز", "ص", "ظ", "ج", "ط"], "all", [], [], ["wafi 62", "wafi 63"],
         "the dāl's ten without tāʾ, with ṭāʾ; a tāʾ marbūṭah is the same letter (الملائكة صفا). Khulf at the listed words (wafi 63)"),
        ("ث", ["ت", "س", "ذ", "ش", "ض"], "all", [], [], ["wafi 63"], "حيث تؤمرون، وورث سليمان، والحرث ذلك، حيث شئتما، حديث ضيف"),
        ("ذ", ["س", "ص"], "places", [], [], ["wafi 63"], "فاتخذ / واتخذ سبيله (al-Kahf 61, 63); ما اتخذ صاحبة (72:3)"),
        ("ر", ["ل"], "all", ["not_fatha_after_sakin"], [], ["wafi 64"], "not a fatḥah after a sākin (وافعلوا الخير لعلكم)"),
        ("ل", ["ر"], "all", ["not_fatha_after_sakin"], [{"word": "قال"}], ["wafi 64"],
         "not a fatḥah after a sākin (فعصوا رسول ربهم) except قال (قال رب، قال رجلان)"),
        ("ن", ["ر", "ل"], "all", ["prev_vowelled"], [{"word": "نحن", "into": ["ل"]}], ["wafi 64"],
         "only after a vowelled letter (يخافون ربهم, أنى يكون له الملك) except نحن (ونحن له مسلمون)"),
        ("م", ["ب"], "all", ["prev_vowelled"], [], ["wafi 64"], "the mīm made sākin and hidden (ikhfāʾ), only after a vowelled letter (أعلم بكم)"),
        ("ب", ["م"], "places", [], [], ["wafi 64", "wafi 65"], "يعذب من يشاء only (the five places outside al-Baqarah); not أن يضرب مثلا، سنكتب ما قالوا"),
    ]
    stops = [
        {"id": "tanwin", "ar": "التنوين", "cite": ["wafi 60"], "examples": "نذير لكم، في ظلمات ثلاث، شديد تحسبهم"},
        {"id": "taa_mukhatab", "ar": "تاء المخاطب", "cite": ["wafi 60"], "examples": "وماكنت ثاويا، فلبثت سنين، خلقت طينا، إذ دخلت جنتك"},
        {"id": "jazm", "ar": "المجزوم", "cite": ["wafi 60"], "examples": "ولم يؤت سعة من المال (2:247, the only place)"},
        {"id": "shadda", "ar": "المشدد", "cite": ["wafi 60"], "examples": "أشد ذكرا، الحق كمن هو أعمى، لا يضل ربي، وهم بها، لنؤمنن لك"},
    ]
    out = []
    for first, into, scope, needs, exc, cites, note in rows:
        r = {"first": first, "into": into, "scope": scope, "cite": cites, "note": note.replace("al-Nisāʾ... no: ", "")}
        if needs:
            r["needs"] = needs
        if exc:
            r["except"] = exc
        if first == "م":
            r["kind"] = "ikhfa_mim"
        out.append(r)
    in_word = [  # the same bāb, inside one word: wafi 54 (the kāf into the kāf) and wafi 59 (the qāf into the kāf)
        {"first": "ك", "into": ["ك"], "scope": "places", "cite": ["wafi 54"], "note": "مناسككم (2:200) and سلككم (74:42) only"},
        {"first": "ق", "into": ["ك"], "scope": "all", "follows": "mim_jam", "needs": ["prev_vowelled"], "cite": ["wafi 59"],
         "note": "the qāf into the kāf when a letter with a vowel is before the qāf and a mīm al-jamʿ is after the kāf (يرزقكم، واثقكم، خلقكم); "
                 "not ميثاقكم (a sākin before the qāf) or نرزقك (no mīm)"},
        {"first": "ق", "into": ["ك"], "scope": "places", "cite": ["wafi 59", "wafi 60"],
         "note": "طلقكن (66:5): a nūn takes the mīm's place, with khulf (idghām and iẓhār)"},
    ]
    t["mutaqaribayn"] = {
        "what": "the sixteen letters that al-Sūsī merges into a near letter of the next word (wafi 60: شفا لم تضق نفسا بها رم دوان توى كان ذا حسن سأى "
                "منه قد جلا), what each merges into, and the four conditions that stop it (wafi 60-61)",
        "stops": stops, "letters": out, "in_word": in_word,
        "cite": ["wafi 59", "wafi 60", "wafi 61", "wafi 62", "wafi 63", "wafi 64", "wafi 65"]}
    save("idgham_kabir", t)
    return ["idgham_kabir: the sixteen letters, their targets and the four stops (wafi 59-65)"]


def ya_idafa_from_the_page() -> list[str]:
    """Eisa 2026-12-01: the ya_idafa rows are read from the page; `as_hafs` is not a wajh (no row says it).
    Each row below names its page (wafi 185-192, idah 161-169, all read again for this edit)."""
    SH = RUWAT[:14]
    ABU_JAAFAR = ("ibn_wardan", "ibn_jammaz")
    t = load("ya_idafa")
    case = lambda p: next(c for c in t["cases"] if c["case"].startswith(p))  # noqa: E731

    def row(c, rs, wujuh, *pages, via=None):
        for r in rs:
            c["ruwat"][r] = {"wujuh": list(wujuh), "cite": list(pages), **({"via": via} if via else {})}

    # wafi 185: ahl samā' (Nāfiʿ, Ibn Kathīr, Abū ʿAmr) open the yāʾ before a hamzat qaṭʿ maftūḥah; the rest are sākin
    # (the four exceptions and the words that follow are the listed entries)
    others = ["hisham", "ibn_dhakwan", "shuba", "hafs", "khalaf_an_hamzah", "khallad", "abul_harith", "duri_kisai"]
    row(case("yāʾ al-iḍāfah before hamzat al-qaṭʿ maftūḥah"), others, ["sukun"], "wafi 185")
    # wafi 188: "the general rule is that Nāfiʿ and Abū ʿAmr open it"; the others are sākin
    row(case("yāʾ al-iḍāfah before hamzat al-qaṭʿ maksūrah"), ["bazzi", "qunbul"] + others, ["sukun"], "wafi 188")
    # wafi 189-190: Ḥamzah sākin in all fourteen, Ḥafṣ with him only at عهدي الظالمين; the rest open (with listed exceptions)
    row(case("yāʾ al-iḍāfah before hamzat waṣl with lām"),
        ["qalun", "warsh", "bazzi", "qunbul", "duri_abuamr", "susi", "hisham", "ibn_dhakwan", "shuba", "hafs",
         "abul_harith", "duri_kisai"], ["opened"], "wafi 189", "wafi 190")
    # idah 161, 167: Abū Jaʿfar reads like Qālūn in every class (sukūn before a letter that is not a hamzah)
    row(case("yāʾ al-iḍāfah before hamzat waṣl with lām"), ABU_JAAFAR, ["opened"], "idah 161", "idah 167", via="asl")
    row(case("yāʾ al-iḍāfah not before a hamzah"), ABU_JAAFAR, ["sukun"], "idah 161", "idah 167", via="asl")

    def entry(first, opened=(), sukun=(), both=(), *pages):
        x = listed(t, lambda x: x["words"][0] in (first, "إلى ربي إن" if first == "رَبِّ إِنَّ" else first))[0]
        x["ruwat"] = {**(x.get("ruwat") or {}), **{r: ["opened"] for r in opened}, **{r: ["sukun"] for r in sukun},
                      **{r: ["opened", "sukun"] for r in both}}
        cite(x, *pages)

    rest = lambda *named: [r for r in SH if r not in named]  # noqa: E731
    A = list(ABU_JAAFAR)
    # wafi 186: Nāfiʿ alone opens ليبلوني أشكر / سبيلي أدعو ("وأسكنها غيره")
    entry("ليبلوني أشكر", ["qalun", "warsh"] + A, rest("qalun", "warsh"), (), "wafi 186", "idah 161", "idah 167")
    # wafi 186: Nāfiʿ and Abū ʿAmr open the eight, the others are sākin
    entry("قال أحدهما إني", ["qalun", "warsh", "duri_abuamr", "susi"] + A, rest("qalun", "warsh", "duri_abuamr", "susi"), (),
          "wafi 186", "idah 161", "idah 167")
    # wafi 186: Nāfiʿ, Abū ʿAmr and al-Bazzī open the four, the others are sākin
    entry("ولكني أراكم", ["qalun", "warsh", "bazzi", "duri_abuamr", "susi"] + A,
          rest("qalun", "warsh", "bazzi", "duri_abuamr", "susi"), (), "wafi 186", "idah 161", "idah 167")
    # wafi 186-187: Nāfiʿ and al-Bazzī open فطرني أفلا ("وأسكنها سواهما")
    entry("فطرني أفلا", ["qalun", "warsh", "bazzi"] + A, rest("qalun", "warsh", "bazzi"), (), "wafi 187", "idah 161", "idah 167")
    # wafi 187: the two Ḥaramī open the four, the others are sākin
    entry("ليحزنني أن", ["qalun", "warsh", "bazzi", "qunbul"] + A, rest("qalun", "warsh", "bazzi", "qunbul"), (),
          "wafi 187", "idah 161", "idah 167")
    # wafi 188: Nāfiʿ alone opens بناتي إن … ستجدني إن; "وأسكن هذه الياءات كلها غير نافع" (Abū ʿAmr leaves his rule)
    entry("بناتي إن", ["qalun", "warsh"] + A, rest("qalun", "warsh"), (), "wafi 188", "idah 161", "idah 167")
    # wafi 188: Warsh alone opens إخوتي إن (Qālūn sākin); Abū Jaʿfar opens it by name (idah 162, 167)
    entry("إخوتي إن", ["warsh"] + A, rest("warsh"), (), "wafi 188", "idah 162", "idah 167")
    # wafi 188: "فتح هذه الياءات كلها غيرهم": everyone but Ibn Kathīr, Shuʿbah, Ḥamzah and al-Kisāʾī opens
    entry("وأمي إلهين", ["qalun", "warsh", "duri_abuamr", "susi", "hisham", "ibn_dhakwan", "hafs"], (), (), "wafi 188")
    # wafi 188: دعائي، آبائي: the Kūfīs are sākin, "وفتح الياءين غيرهم"; حزني، توفيقي: Ibn Kathīr and the Kūfīs are sākin
    entry("دعائي", ["qalun", "warsh", "bazzi", "qunbul", "duri_abuamr", "susi", "hisham", "ibn_dhakwan"], (), (), "wafi 188")
    entry("حزني إلى", ["qalun", "warsh", "duri_abuamr", "susi", "hisham", "ibn_dhakwan"], (), (), "wafi 188")
    # idah 162: Abū Jaʿfar opens رب إن (Fuṣṣilat 50) and Qālūn has both wujūh there; wafi 188 does not take it up
    # (wafi 356, Fuṣṣilat 50: Nāfiʿ and Abū ʿAmr open it by the rule, Qālūn with a khilāf; the entry's words
    # "رَبِّ إِنَّ" anchored 32 places of other rabbī / إنّ, so the words are the verse's own)
    entry("رَبِّ إِنَّ", A + ["warsh", "duri_abuamr", "susi"], (), ["qalun"], "idah 162", "wafi 356")
    listed(t, lambda x: x["words"][0] in ("رَبِّ إِنَّ", "إلى ربي إن"))[0]["words"] = ["إلى ربي إن", "إِلَىٰ رَبِّيٓ إِنَّ"]
    save("ya_idafa", t)
    return ["ya_idafa: rows from wafi 185-190 and idah 161-169", "ya_idafa: listed entries of wafi 186-188"]


def silah_before_idgham_from_the_page() -> list[str]:
    """Eisa 2026-12-01: the ṣilah of a hāʾ is not counted before an idghām kabīr: the hāʾ merges into the next word's hāʾ and its
    ṣilah goes (جاوزه هو 2:249). wafi 53: the condition of the idghām is that the two letters meet in writing, which takes in
    إنه هو; ghayth-1 40 (the third note): إنه هو and the ninety-five places like it (جاوزه هو، لعبادته هل) are counted among
    the mudgham, the ṣilah being only a lengthening of the hāʾ's vowel, dropped before a sākin and not counted; budur 53 lists
    جاوزه هو among the mudgham of its rubʿ; wafi 68: no reader joins the ṣilah to a hāʾ before a sākin."""
    t = load("idgham_kabir")
    t["silah"] = {
        "what": "the ṣilah (a small wāw or yāʾ) of a hāʾ al-kināyah whose hāʾ merges into the next word's hāʾ is dropped; the idghām "
                "stands (جاوزه هو، إنه هو، لعبادته هل)",
        "rule": "dropped",
        "cite": ["wafi 53", "wafi 68", "ghayth-1 40", "budur 53"]}
    save("idgham_kabir", t)
    return ["idgham_kabir: the ṣilah of a mudgham hāʾ is dropped (wafi 53, ghayth-1 40, budur 53)"]


def mithlayn_stops_from_the_page() -> list[str]:
    """2026-12-01, from al-Budūr's lists (checks.mudgham): the four things that stop the idghām of two like letters across two
    words, wafi 54-55 (matn verses 5-6 and the commentary): the speaker's tāʾ (كنت ترابا), the addressee's tāʾ (أفأنت تكره، وما
    كنت تتلو), a tanwīn (واسع عليم) and a shaddah (فتم ميقات، وخر راكعا). The engine had only the last two for like letters."""
    t = load("idgham_kabir")
    t["mithlayn"] = {
        "what": "what stops the idghām of two like letters across two words (wafi 54-55)",
        "stops": [
            {"id": "taa_mukhbir", "ar": "تاء المخبر", "cite": ["wafi 54", "wafi 55"], "examples": "كنت ترابا"},
            {"id": "taa_mukhatab", "ar": "تاء المخاطب", "cite": ["wafi 54", "wafi 55"], "examples": "أفأنت تكره، وما كنت تتلو"},
            {"id": "tanwin", "ar": "التنوين", "cite": ["wafi 54", "wafi 55"], "examples": "واسع عليم"},
            {"id": "shadda", "ar": "المشدد", "cite": ["wafi 55"], "examples": "فتم ميقات، وخر راكعا"}],
        "cite": ["wafi 54", "wafi 55"]}
    save("idgham_kabir", t)
    return ["idgham_kabir: the mithlayn's four stops (wafi 54-55)"]


def idgham_kabir_rulings() -> list[str]:
    """Eisa's rulings of 2026-12-01 on the questions of checks.mudgham (build/mudgham_check.md)."""
    t = load("idgham_kabir")
    m = t["mithlayn"]
    # a tāʾ marbūṭah before a tāʾ is two like letters: al-Budūr's kabīr lists merge it (each page's list re-read); the stops still apply
    m["taa_marbutah"] = {
        "rule": "like_letters",
        "what": "a tāʾ marbūṭah before a tāʾ is two like letters for al-Sūsī (الشوكة تكون، النخلة تساقط، الساعة تكون …)",
        "places": ["8:7", "12:101", "19:25", "25:25", "27:48", "29:45", "33:63", "39:60", "53:27", "79:6"],
        "cite": ["budur 130", "budur 169", "budur 200", "budur 228", "budur 237", "budur 246", "budur 259", "budur 278",
                 "budur 309", "budur 337"],
        "ruling": "Eisa 2026-12-01: merge, citing al-Budūr (wafi 54-58 give no example)"}
    # the hamzah is never a letter of the idghām kabīr: two hamzahs in two words follow their own tables
    m["hamzah"] = {
        "rule": "excluded",
        "what": "idghām kabīr never applies to a hamzah; two hamzahs across words (جاء آل، هؤلاء آلهة، السماء آية، الملأ أفتوني) follow "
                "the two-hamzahs tables",
        "cite": [],
        "ruling": "Eisa 2026-12-01 (no page states it)"}
    x = listed(t, lambda x: "حملوا التوراة" in x["words"])[0]
    x["ruwat"]["susi"] = ["idgham", "izhar"]
    x["ruling"] = "Eisa 2026-12-01: idghām first at 19:27 جئتِ شيئا (budur 200 gives it first; wafi 63 names iẓhār first)"
    save("idgham_kabir", t)
    return ["idgham_kabir: ة before ت as like letters, the hamzah left out, 19:27 idghām first (Eisa 2026-12-01)"]


def tawrah_from_the_page() -> list[str]:
    """التوراة wherever it comes (full-coverage pass of 1-9, 2026-12-02; was STATUS's open "imālah missing from the table"): wafi 230
    (farsh of Āl ʿImrān, its rule general: «حيث وقع»): imālah for Ibn Dhakwān, al-Kisāʾī and Abū ʿAmr, taqlīl for Ḥamzah and Warsh,
    Qālūn fatḥ and taqlīl (the page's order), the rest fatḥ; idah 142: Khalaf al-ʿĀshir imālah (against his aṣl); idah 143: Yaʿqūb
    no imālah but the words he names; idah 144: Abū Jaʿfar no imālah at all (its note names التوراة)."""
    t = load("imala")
    case = next(c for c in t["cases"] if c["case"].startswith("named words"))["case"]
    t["listed"] = [x for x in t.get("listed") or [] if not set(x.get("words") or []) & {"التوراة", "التورىة"}]  # idah 142's row
    r = {"qalun": ["fath", "taqlil"], "warsh": ["taqlil"], "bazzi": ["fath"], "qunbul": ["fath"], "duri_abuamr": ["imala"],
         "susi": ["imala"], "hisham": ["fath"], "ibn_dhakwan": ["imala"], "shuba": ["fath"], "hafs": ["fath"],
         "khalaf_an_hamzah": ["taqlil"], "khallad": ["taqlil"], "abul_harith": ["imala"], "duri_kisai": ["imala"],
         "ibn_wardan": ["fath"], "ibn_jammaz": ["fath"], "ruways": ["fath"], "rawh": ["fath"], "ishaq": ["imala"], "idris": ["imala"]}
    # spelt as the rasm writes it (ٱلتَّوۡرَىٰةَ), which the anchor matches; idah 142's row had التوراة and was placed nowhere
    t["listed"].append({"words": ["التورىة"], "case": case, "ruwat": r, "cite": ["wafi 230", "idah 142", "idah 143", "idah 144"]})
    save("imala", t)
    return ["imala: التوراة (wafi 230, idah 142-144)"]


def ya_idafa_per_surah() -> list[str]:
    """The places of the general yāʾ al-iḍāfah cases in sūrahs 2-9 (full-coverage pass of 1-9, 2026-12-02): al-Wāfī closes each
    sūrah's farsh with a verse naming its yāʾāt (wafi 230 al-Baqarah, 242 Āl ʿImrān, 255 al-Māʾidah, 269 al-Anʿām, 278 al-Aʿrāf,
    281 al-Anfāl, 284 al-Tawbah; al-Fātiḥah and al-Nisāʾ have none); the table's general rows say who opens (wafi 185, 188-190) but
    had no places, and the engine finds a yāʾ al-iḍāfah only at a listed place. Each yāʾ below is named on its sūrah's page and
    not in an existing entry. wafi 189's list of the maḍmūmah ten had the OCR's إلي for إني (6:14 was placed nowhere)."""
    t = load("ya_idafa")
    case = lambda p: next(c for c in t["cases"] if c["case"].startswith(p))["case"]  # noqa: E731
    x = listed(t, lambda x: "إني أعيذها" in x["words"])[0]
    x["words"] = [{"إلي أمرت": "إني أمرت", "إلي أريد": "إني أريد"}.get(w, w) for w in x["words"]]
    x["words"] = list(dict.fromkeys(x["words"]))
    t["listed"] = [x for x in t["listed"] if not x.get("per_surah")]
    sh = RUWAT[:14]
    t["listed"] += [
        {"words": ["إني أعلم", "أني أخلق", "إني أخاف", "لي أن", "إني أرىك", "بعدي أعجلتم", "إني أرى"],
         "case": case("yāʾ al-iḍāfah before hamzat al-qaṭʿ maftūḥah"), "per_surah": True,
         "note": "2:30 2:33 3:49 5:28 5:116 6:15 6:74 7:59 7:150 8:48",
         "cite": ["wafi 185", "wafi 230", "wafi 242", "wafi 255", "wafi 269", "wafi 278", "wafi 281"]},
        # wafi 186: «اجعل لي آية» (Āl ʿImrān, Maryam) is one of the eight Nāfiʿ and Abū ʿAmr open; that entry is flagged and placed
        # nowhere (its words name seven of the eight), so the Āl ʿImrān place is given here with its readers
        {"words": ["لي ءاية"], "case": case("yāʾ al-iḍāfah before hamzat al-qaṭʿ maftūḥah"), "per_surah": True,
         "note": "3:41 19:10", "ruwat": dict(listed(t, lambda x: "قال أحدهما إني" in x["words"])[0]["ruwat"]),
         "cite": ["wafi 186", "wafi 242"]},
        {"words": ["مني إلا", "مني إنك", "ربي إلى"], "case": case("yāʾ al-iḍāfah before hamzat al-qaṭʿ maksūrah"), "per_surah": True,
         "note": "2:249 3:35 6:161", "cite": ["wafi 188", "wafi 189", "wafi 230", "wafi 242", "wafi 269"]},
        {"words": ["ربي الذي", "ربي الفواحش", "ءايتي الذين"], "case": case("yāʾ al-iḍāfah before hamzat waṣl with lām"),
         "per_surah": True, "note": "2:258 7:33 7:146", "cite": ["wafi 189", "wafi 190", "wafi 230", "wafi 278"]},
        # wafi 192: معي in eight places, Ḥafṣ alone opens (7:105, 9:83's second); Abū Jaʿfar as Qālūn (idah 161, 167)
        {"words": ["معي بني", "معي عدوا"], "case": case("yāʾ al-iḍāfah not before a hamzah"), "per_surah": True,
         "note": "7:105 9:83", "ruwat": {**{r: ["sukun"] for r in sh if r != "hafs"}, "hafs": ["opened"],
                                          "ibn_wardan": ["sukun"], "ibn_jammaz": ["sukun"]},
         "cite": ["wafi 192", "wafi 278", "wafi 284", "idah 161", "idah 167"]},
        # batch 2 (2026-12-02): Yūnus's yāʾāt (wafi 289's list) and Hūd's (wafi 293's), those no named entry holds
        {"words": ["لي أن", "إني أخاف", "فإني أخاف", "وإني أخاف", "إني أعظك", "إني أعوذ", "شقاقي أن"],
         "case": case("yāʾ al-iḍāfah before hamzat al-qaṭʿ maftūḥah"), "per_surah": True,
         "note": "10:15 11:3 11:26 11:46 11:47 11:84 11:89", "cite": ["wafi 185", "wafi 289", "wafi 293"]},
        {"words": ["نفسي إن", "وربي إنه", "عني إنه", "إني إذا", "نصحي إن"],
         "case": case("yāʾ al-iḍāfah before hamzat al-qaṭʿ maksūrah"), "per_surah": True,
         "note": "10:15 10:53 11:10 11:31 11:34", "cite": ["wafi 188", "wafi 289", "wafi 293"]},
        # usul debt (2026-12-02): the yāʾāt of sūrahs 12-114 that al-Wāfī lists at each sūrah's end and no named entry holds, by
        # case; their slots are pipeline/anchor.py PINS (the lists name the word and its neighbour, read with the spine)
        {"words": ["ربي أحسن"], "case": case("yāʾ al-iḍāfah before hamzat al-qaṭʿ maftūḥah"), "per_surah": True, "usul_debt": True,
         "note": "12:43:3 12:69:9 12:96:14 12:23:17 12:36:8 12:36:14 12:80:30 14:37:2 15:49:2 15:49:3 15:89:2 18:22:16 18:38:7 18:40:2 18:42:18 19:18:2 19:45:2 20:10:7 20:12:1 20:14:1 26:12:3 26:135:1 26:188:2 27:7:5 28:29:15 28:30:15 28:34:11 28:22:7 28:37:3 28:85:10 36:25:1 37:102:7 37:102:11 38:32:2 39:13:2 40:26:8 40:30:5 40:32:2 44:19:6 46:21:20 59:16:13 71:9:2 72:25:10 89:15:10 89:16:9", "cite": ["wafi 185", "wafi 297", "wafi 303", "wafi 305", "wafi 316", "wafi 318", "wafi 322", "wafi 333", "wafi 337", "wafi 338", "wafi 350", "wafi 352", "wafi 353", "wafi 354", "wafi 355", "wafi 359", "wafi 361", "wafi 369", "wafi 373", "wafi 374", "wafi 380"]},
        {"words": ["ربي إني"], "case": case("yāʾ al-iḍāfah before hamzat al-qaṭʿ maksūrah"), "per_surah": True, "usul_debt": True,
         "note": "12:37:15 12:53:11 12:98:5 12:53:3 12:100:21 17:100:7 19:47:6 20:14:11 20:39:22 20:94:7 21:29:4 26:77:3 26:86:2 29:26:8 34:50:13 36:24:1 38:35:12 40:44:6", "cite": ["wafi 188", "wafi 297", "wafi 310", "wafi 318", "wafi 322", "wafi 323", "wafi 333", "wafi 340", "wafi 347", "wafi 350", "wafi 353", "wafi 355"]},
        {"words": ["ءاتىني الكتب"], "case": case("yāʾ al-iḍāfah before hamzat waṣl with lām"), "per_surah": True, "usul_debt": True,
         "note": "19:30:5 21:83:6 21:105:11 34:13:18 38:41:8 39:38:17 67:28:4", "cite": ["wafi 189", "wafi 318", "wafi 323", "wafi 347", "wafi 353", "wafi 354", "wafi 371"]},
    ]
    save("ya_idafa", t)
    return ["ya_idafa: the per-sūrah places of 2-9 (wafi 230-284)"]


def uasul_rules_round2() -> list[str]:
    """Three rules the coverage check found with no table (full coverage of 1-9, round 2, 2026-12-02), each read on its page.
    wafi 109: starting on الأولى after a stop on عاداً (al-Najm 50): Qālūn with hamzat al-waṣl, without it, or as Ibn ʿĀmir (no
    naql), in that order; Warsh the first two (all three badal lengths on the first, qaṣr only on the second); Abū ʿAmr Warsh's two
    and Ibn ʿĀmir's; the rest as Ibn ʿĀmir. (Qālūn's sākin hamzah after the lām is hamz_mufrad's entry.)
    wafi 155: the ʿāriḍ sukūn of a stop, or rawm, does not cancel the imālah an alif has in waṣl for a kasrah after it (بدينار،
    الأبرار، الأشرار): every rāwī stops with his waṣl wajh.
    wafi 178-179: rawm and ishmām in the pronoun hāʾ at a stop: two madhāhib of ahl al-adāʾ, in the page's order: (1) neither after
    a ḍammah, a wāw, a kasrah or a yāʾ (both allowed after a fatḥah, an alif or a sākin); (2) both allowed in all seven kinds.
    The first is the table's case, the second its option (default off: the page's order, nothing more)."""
    done = []
    t = load("naql")
    t["listed"] = [x for x in t.get("listed") or [] if x.get("round2") != "wafi 109"]
    case = next(c for c in t["cases"] if c["case"].startswith("starting a word"))["case"]
    t["listed"].append({"words": ["عاداً الأولى"], "case": case, "round2": "wafi 109",
                        "ruwat": {"qalun": ["begin_wasl", "begin_lam", "none"], "warsh": ["begin_wasl", "begin_lam"],
                                  "duri_abuamr": ["begin_wasl", "begin_lam", "none"], "susi": ["begin_wasl", "begin_lam", "none"],
                                  **{r: ["none"] for r in RUWAT[:14] if r not in ("qalun", "warsh", "duri_abuamr", "susi")}},
                        "cite": ["wafi 109"],
                        "why": "starting on الأولى after stopping on عاداً; Warsh's badal: three lengths with begin_wasl, qaṣr only with "
                               "begin_lam (wafi 109)"})
    # آلآن: wafi 107 "في الموضعين من سورة يونس … أما قالون فهو الذي خالف أصله في النقل في هذه الكلمة": Qālūn's naql is Yūnus's
    # two places only (10:51, 10:91); idah 118-119: Ibn Wardān has it in الآن everywhere (against Qālūn's, his aṣl, outside
    # Yūnus), Ibn Jammāz none. The entry had been anchored to all seven places.
    x = next((x for x in t["listed"] if x.get("words") == ["آلآن"]), None)
    if x:
        x["note"] = "10:51 10:91"
        x["ruwat"] = {"qalun": ["naql"], "warsh": ["naql"], "ibn_wardan": ["naql"], "ibn_jammaz": ["none"]}
        cite(x, "wafi 107", "idah 118", "idah 119")
    t["listed"] = [x for x in t["listed"] if x.get("round2") != "idah 118"]
    t["listed"].append({"words": ["الآن"], "case": x["case"] if x else t["cases"][0]["case"], "round2": "idah 118",
                        "note": "2:71 2:187 4:18 8:66 12:51", "ruwat": {"ibn_wardan": ["naql"], "ibn_jammaz": ["none"]},
                        "cite": ["idah 118", "idah 119"],
                        "why": "الآن without the istifhām: Ibn Wardān's naql (idah 118); Qālūn none (wafi 107), Warsh by his rule"})
    save("naql", t); done.append("naql: عاداً الأولى, the start (wafi 109); آلآن / الآن (wafi 107, idah 118-119)")

    t = load("imala")
    t["cases"] = [c for c in t["cases"] if not str(c.get("case", "")).startswith("the stop keeps")]
    ra = next(c for c in t["cases"] if str(c["case"]).startswith("imala_ra"))
    t["cases"].append({"case": "the stop keeps the waṣl's imālah for a kasrah after the alif (a stop with sukūn or rawm: بدينار، "
                               "الأبرار، الأشرار)", "ruwat": copy.deepcopy(ra["ruwat"]),
                       "note": "wafi 155: the ʿāriḍ sukūn does not cancel it; with rawm all the more. Each rāwī as in waṣl (the "
                               "imala_ra row's wujūh)", "cite": ["wafi 155"]})
    save("imala", t); done.append("imala: kept at a stop (wafi 155)")

    t = load("rawm_ishmam")
    t["cases"] = [c for c in t["cases"] if not str(c.get("case", "")).startswith("the pronoun hāʾ")]
    rs = list(t["cases"][0]["ruwat"])
    t["cases"].append({"case": "the pronoun hāʾ after a ḍammah, a wāw, a kasrah or a yāʾ (يعلمه، قتلوه، ربه، فيه، عليه)",
                       "ruwat": {r: {"wujuh": ["sukun"], "cite": ["wafi 178", "wafi 179"]} for r in rs},
                       "note": "the first madhhab of wafi 178-179 (no rawm, no ishmām); the second (both allowed) is the option "
                               "ha_damir_rawm_ishmam"})
    t["cases"].append({"case": "the pronoun hāʾ after a fatḥah, an alif or a sākin (تخلفه، اجتباه، فليصمه): rawm and ishmām by its "
                               "vowel, as the first two cases", "ruwat": copy.deepcopy(t["cases"][0]["ruwat"]),
                       "note": "both madhāhib of wafi 178-179 allow them here (wafi 179: «متفق عليه فيهما»)"})
    t["options"] = [o for o in t.get("options") or [] if o.get("id") != "ha_damir_rawm_ishmam"]
    t["options"].append({"id": "ha_damir_rawm_ishmam", "about": "the pronoun hāʾ after a ḍammah, a wāw, a kasrah or a yāʾ",
                         "ruwat": rs, "reads": "rawm and ishmām as in any other word (the second madhhab)",
                         "cite": ["wafi 178", "wafi 179"], "view": "ahl al-adāʾ", "default": "off"})
    save("rawm_ishmam", t); done.append("rawm_ishmam: the pronoun hāʾ, two madhāhib (wafi 178-179)")
    return done


def imala_round2() -> list[str]:
    """Full coverage of 1-9, round 2 (2026-12-02), each from its page.
    wafi 152-153: «ينفرد» al-Dūrī ʿan al-Kisāʾī alone imāles جبارين and والجار (al-Nisāʾ's two); Warsh fatḥ and taqlīl in both
    (wafi 153); every other rāwī of the seven fatḥ (the imala_ra row had given Abū ʿAmr his imālah there).
    wafi 148: Warsh has fatḥ and taqlīl in every alif not after a rāʾ that Ḥamzah and al-Kisāʾī, al-Kisāʾī alone or al-Dūrī ʿan
    al-Kisāʾī alone imāle, except مرضاة, الربا, كلاهما (al-Isrāʾ) and كمشكاة, which he opens: added to the listed entries of
    al-Kisāʾī's words (wafi 144-145), with an entry first for the four exceptions."""
    t = load("imala")
    sh = RUWAT[:14]
    x = listed(t, lambda x: "جبارين" in x["words"] and str(x.get("case", "")).startswith("imala_ra"))[0]
    x["ruwat"] = {**{r: ["fath"] for r in sh}, "warsh": ["fath", "taqlil"], "duri_kisai": ["imala"]}
    cite(x, "wafi 152", "wafi 153")
    t["listed"] = [y for y in t["listed"] if y.get("round2") != "wafi 148"]
    for y in t["listed"]:
        r = y.get("ruwat") or {}
        if str(y.get("case", "")).startswith("imala_ya") and "imala" in (r.get("duri_kisai") or []) and "warsh" not in r \
                and not set(y.get("words") or []) <= {"مرضات", "الربا", "كلاهما", "كمشكاة"}:
            r["warsh"] = ["fath", "taqlil"]
            cite(y, "wafi 148")
    case = next(c for c in t["cases"] if str(c["case"]).startswith("imala_ya:"))["case"]
    t["listed"].insert(0, {"words": ["مرضات", "الربا", "كلاهما", "كمشكاة"], "case": case, "round2": "wafi 148",
                           "ruwat": {"warsh": ["fath"]}, "cite": ["wafi 148"],
                           "why": "the words wafi 148 excepts from Warsh's taqlīl: fatḥ only"})
    save("imala", t)
    # wafi 259-260: the past verb رأى. Before a moving letter: Ibn Dhakwān, Shuʿbah, Ḥamzah, al-Kisāʾī the rāʾ and the hamzah
    # (Ibn Dhakwān with a khulf before a pronoun, not in 1-9); Abū ʿAmr the hamzah only (al-Sūsī's rāʾ "لم تصح من طريق الناظم");
    # Warsh taqlīl of both. Before a sākin (waṣl): Ḥamzah the rāʾ; Shuʿbah the rāʾ, and the hamzah with a khulf ("فروى عن كل منهما
    # فتحها وإمالتها"); al-Sūsī the rāʾ with a khulf and the hamzah with a khulf. Abū Jaʿfar and Yaʿqūb no imālah (idah 143-144);
    # Khalaf al-ʿĀshir as Ḥamzah, his aṣl (idah 40; idah 139-142 name no difference here).
    vocab(t, "imala_both", "إمالة الراء والهمزة", "imālah of the rāʾ and the hamzah")
    vocab(t, "imala_hamza", "إمالة الهمزة", "imālah of the hamzah only")
    vocab(t, "imala_rah", "إمالة الراء", "imālah of the rāʾ only")
    vocab(t, "taqlil_both", "تقليل الراء والهمزة", "taqlīl of the rāʾ and the hamzah")
    t["cases"] = [c for c in t["cases"] if not str(c.get("case", "")).startswith("رأى")]
    fath = {r: {"wujuh": ["fath"], "cite": ["wafi 260"]} for r in sh}
    fath.update({r: {"wujuh": ["fath"], "cite": ["idah 143", "idah 144"]} for r in ("ibn_wardan", "ibn_jammaz", "ruways", "rawh")})
    a = copy.deepcopy(fath)
    a.update({r: {"wujuh": ["imala_both"], "cite": ["wafi 260"]} for r in
              ("ibn_dhakwan", "shuba", "khalaf_an_hamzah", "khallad", "abul_harith", "duri_kisai")})
    a.update({r: {"wujuh": ["imala_hamza"], "cite": ["wafi 260"]} for r in ("duri_abuamr", "susi")})
    a["warsh"] = {"wujuh": ["taqlil_both"], "cite": ["wafi 260"]}
    a.update({r: {"wujuh": ["imala_both"], "cite": ["idah 40"], "via": "asl"} for r in ("ishaq", "idris")})
    b = copy.deepcopy(fath)
    b.update({r: {"wujuh": ["imala_rah"], "cite": ["wafi 260"]} for r in ("khalaf_an_hamzah", "khallad")})
    b["shuba"] = {"wujuh": ["imala_rah", "imala_both"], "cite": ["wafi 260"]}
    b["susi"] = {"wujuh": ["fath", "imala_rah", "imala_both"], "cite": ["wafi 260"]}
    b.update({r: {"wujuh": ["imala_rah"], "cite": ["idah 40"], "via": "asl"} for r in ("ishaq", "idris")})
    # wafi 145: al-Dūrī ʿan al-Kisāʾī alone imāles رؤياك، مثواي (Yūsuf)، محياي (al-Anʿām)، مشكاة، هداي (al-Baqarah, Ṭāhā); wafi 148:
    # Warsh fatḥ and taqlīl in what he alone imāles, but مشكاة (in the first entry above)
    t["listed"] = [y for y in t["listed"] if y.get("round2") != "wafi 145"]
    t["listed"].append({"words": ["هداي", "ومحياي", "مثواي", "رؤياك"], "case": case, "round2": "wafi 145",
                        "ruwat": {**{r: ["fath"] for r in sh}, "duri_kisai": ["imala"], "warsh": ["fath", "taqlil"]},
                        "cite": ["wafi 145", "wafi 148"]})
    t["cases"] += [{"case": "رأى before a moving letter (رَءَا كَوۡكَبٗا)", "ruwat": a},
                   {"case": "رأى before a sākin, in waṣl (رَءَا ٱلۡقَمَرَ)", "ruwat": b}]
    save("imala", t)
    # wafi 89: أئمة "قد مد بين همزتيه هشام بخلف عنه … وسهل سما … من غير إدخال لأحد منهم": the entry had no readers, so the
    # maksūrah case's idkhāl reached Qālūn and Abū ʿAmr (KFGQPC prints none)
    t = load("hamzatayn")
    x = listed(t, lambda x: "أئمة" in x["words"])[0]
    x["ruwat"] = {**{r: ["tahqiq"] for r in sh}, **{r: ["tashil"] for r in ("qalun", "warsh", "bazzi", "qunbul", "duri_abuamr", "susi")},
                  "hisham": ["tahqiq_idkhal", "tahqiq"]}
    cite(x, "wafi 89")
    save("hamzatayn", t)
    return ["imala: جبارين / الجار (wafi 152-153); Warsh in al-Kisāʾī's words (wafi 148)", "hamzatayn: أئمة (wafi 89)"]


FAWATIH_CASE = ("imala_fawatih_ra: the alif of the rāʾ's name in the fawātiḥ الر (Yūnus, Hūd, Yūsuf, Ibrāhīm, al-Ḥijr) and المر "
                "(al-Raʿd)")


ADRA_CASE = "imala_adra: the alif of أدرى wherever and however it comes (ولا أدراكم، وما أدراك)"


def batch2_from_the_page() -> list[str]:
    """Two uṣūl gaps sūrahs 10-11 exposed (batch 2, 2026-12-02; the uṣūl guards), each a general rule from its page.
    wafi 284 (Yūnus's chapter opens with the fawātiḥ, a rule for all six sūrahs): the alif of را in the six sūrahs' fawātiḥ (الر، المر) tilted for Abū ʿAmr, Ibn ʿĀmir,
    Shuʿbah, Ḥamzah, al-Kisāʾī; Warsh «بين بين»; the others (Qālūn, Ibn Kathīr, Ḥafṣ) fatḥ. The Durrah: Abū Jaʿfar opens
    all that Nāfiʿ tilts, (idah 144; its note names Nāfiʿ's letters of the fawātiḥ, Yūnus); Yaʿqūb tilts nothing but
    أعمى، كافرين، يس (idah 143); Khalaf as his aṣl Ḥamzah (idah 140-141 list where he leaves Ḥamzah's imālah: not the fawātiḥ).
    Batch 1 had dropped wafi 284's rows as uṣūl, and no table held them.
    wafi 87: the article's hamzat al-waṣl after the istifhām's hamzah (آلذكرين ×2, آلآن ×2, آلله أذن, آلله خير): ibdāl with full
    madd, «فللكل ذا أولى», or tas-hīl; where Nāfiʿ's naql moves the lām's sākin (آلآن, Yūnus 51 and 91) the ibdāl takes the full
    madd «نظراً للأصل» or qaṣr «نظراً للحركة العارضة». The table had the case (4); the engine had no category for it."""
    t = load("imala")
    if not any(str(c.get("case", "")).startswith("imala_fawatih_ra:") for c in t["cases"]):
        rw = {}
        for r in RUWAT:
            if r in ("duri_abuamr", "susi", "hisham", "ibn_dhakwan", "shuba", "khalaf_an_hamzah", "khallad", "abul_harith", "duri_kisai"):
                rw[r] = {"wujuh": ["imala"], "cite": ["wafi 284"]}
            elif r == "warsh":
                rw[r] = {"wujuh": ["taqlil"], "cite": ["wafi 284"]}
            elif r in ("ibn_wardan", "ibn_jammaz"):
                rw[r] = {"wujuh": ["fath"], "cite": ["idah 144"]}
            elif r in ("ruways", "rawh"):
                rw[r] = {"wujuh": ["fath"], "cite": ["idah 143"]}
            elif r in ("ishaq", "idris"):
                rw[r] = {"wujuh": ["imala"], "cite": ["idah 140", "idah 141"], "via": "asl"}
            else:
                rw[r] = {"wujuh": ["fath"], "cite": ["wafi 284"]}
        t["cases"].append({"case": FAWATIH_CASE, "ruwat": rw})
    if not any(str(c.get("case", "")).startswith("imala_adra:") for c in t["cases"]):
        rw = {}
        for r in RUWAT:
            if r in ("duri_abuamr", "susi", "shuba", "khalaf_an_hamzah", "khallad", "abul_harith", "duri_kisai"):
                rw[r] = {"wujuh": ["imala"], "cite": ["wafi 285"]}
            elif r == "ibn_dhakwan":
                rw[r] = {"wujuh": ["fath", "imala"], "cite": ["wafi 285"]}  # «وجهان الفتح والإمالة», the page's order
            elif r == "warsh":
                rw[r] = {"wujuh": ["taqlil"], "cite": ["wafi 285"]}
            elif r in ("ibn_wardan", "ibn_jammaz"):
                rw[r] = {"wujuh": ["fath"], "cite": ["idah 144"]}
            elif r in ("ruways", "rawh"):
                rw[r] = {"wujuh": ["fath"], "cite": ["idah 143"]}
            elif r in ("ishaq", "idris"):
                rw[r] = {"wujuh": ["imala"], "cite": ["idah 140", "idah 141"], "via": "asl"}
            else:
                rw[r] = {"wujuh": ["fath"], "cite": ["wafi 285"]}
        t["cases"].append({"case": ADRA_CASE, "ruwat": rw})
    save("imala", t)
    t = load("hamzatayn")
    vocab(t, "wasl_ibdal_qasr", "إبدال همزة الوصل ألفا مع القصر (بعد النقل)",
          "the hamzat al-waṣl turned into an alif, with qaṣr (after the naql moves the lām)")
    case = next(c["case"] for c in t["cases"] if str(c.get("case", "")).startswith("hamzat al-waṣl of the article"))
    t["listed"] = [x for x in t.get("listed") or [] if x.get("round2") != "wafi 87 naql"]
    t["listed"].append({"words": ["آلآن"], "case": case, "round2": "wafi 87 naql",
                        "ruwat": {"qalun": ["wasl_ibdal_alif", "wasl_ibdal_qasr", "wasl_tashil"],
                                  "warsh": ["wasl_ibdal_alif", "wasl_ibdal_qasr", "wasl_tashil"]},
                        "cite": ["wafi 87", "wafi 107"],
                        "why": "Nāfiʿ's naql in آلآن (wafi 107) moves the lām: the ibdāl takes madd or qaṣr (wafi 87), tas-hīl the other"})
    save("hamzatayn", t)
    # idah 120-121 (Khalaf's naql in the imperative of السؤال after a wāw or fāʾ) lives in the farsh with wafi 245's row of the same
    # word (pipeline/farsh_books.py EXTRA and FORMS); the listed entry the anchor never placed is dropped so the rule has one home
    t = load("naql")
    t["listed"] = [x for x in t.get("listed") or [] if set(x.get("words") or []) != {"واسأل", "فاسأل"}]
    note = ("idah 120-121 (Khalaf al-ʿĀshir's naql in وسل / فسل, wherever after a wāw or a fāʾ) is carried in the farsh with wafi 245's "
            "row of the same word: data/farsh_books, pipeline/farsh_books.py EXTRA (batch 2 audit)")
    if note not in (t.get("notes") or []):
        t.setdefault("notes", []).append(note)
    save("naql", t)
    return ["imala: the fawātiḥ's rāʾ and أدرى (wafi 284-285, idah 140-144)", "hamzatayn: آلآن after Nāfiʿ's naql (wafi 87)"]


RAS_AY_HA_CASE = ("imala_ras_ay_ha: a verse-end alif of the eleven sūrahs with the feminine pronoun ها after it (دحاها، سواها، "
                  "مرعاها، ضحاها، تلاها), not after a rāʾ")


def usul_debt_from_the_page() -> list[str]:
    """The uṣūl debt for sūrahs 12-114 (checks.usul_debt, 2026-12-02), each a general rule from its page.
    wafi 148-149: Warsh's taqlīl of the ruʾūs al-āy of the eleven sūrahs is one wajh «غير ما ها فيه»: a verse-end alif with the
    feminine ها (دحاها سواها ومرعاها وضحاها تلاها) «تأخذ حكم سواها … ولورش فيها الفتح والتقليل», except after a rāʾ (ذكراها: taqlīl
    only). Abū ʿAmr (wafi 149) has no such exception: taqlīl (imālah after a rāʾ); Ḥamzah and al-Kisāʾī imālah (wafi 146). The
    others as the ruʾūs case (10)."""
    t = load("imala")
    if not any(str(c.get("case", "")).startswith("imala_ras_ay_ha:") for c in t["cases"]):
        base = next(c for c in t["cases"] if str(c.get("case", "")).startswith("imala_ras_ay:"))
        rw = copy.deepcopy(base["ruwat"])
        rw["warsh"] = {"wujuh": ["fath", "taqlil"], "cite": ["wafi 148", "wafi 149"]}
        t["cases"].append({"case": RAS_AY_HA_CASE, "ruwat": rw})
    for x in t.get("listed") or []:
        if x.get("words") == ["دحاها", "سواها", "مرعاها", "ضحاها", "تلاها"]:  # now the case above (it named no places)
            x["note"] = "the examples of case imala_ras_ay_ha (wafi 149), which carries the rule"
    # The count that places the ruʾūs al-āy (Eisa's auditor, 2026-12-02: the books answer it). budur 203: «ورشا يعتمد في عد رءوس
    # الآي على المدنى الأخير … وأما أبو عمرو فيعتمد … على العدد البصرى، وذهب الجعبرى تبعا للداني إلى أن ورشا وأبا عمرو يعتمدان المدنى
    # الأول. والقول الأول أرجح وعليه العمل» (Ibn al-Jazarī's); ghayth-1 182-183: the counts differ in these sūrahs at nine verses only,
    # and Ḥamzah and al-Kisāʾī (the Kūfī) «لا يخرجان عن أصولهما»; of the nine, only these change a reading of Warsh or Abū ʿAmr from the
    # Kūfī count the engine places them by (the others: طه 20:1 is read as a letter, budur 203-204; موسى 20:77 and هدى 20:123 have no
    # change in waṣl or none for them; تولى، الدنيا 53:29 and ينهى 96:9 the Kūfī counts too):
    #   «فأما من طغى» 79:37: «عدها رأس آية البصرى والشامي والكوفى، ولم يعدها المدنى الأول ولا المدنى الأخير ولا المكي … لورش فيه الفتح
    #   والتقليل على كلا القولين … للبصرى التقليل … على الرأى الأول، والفتح … على الرأى الثانى» (budur 337; ghayth-1 182, 300: «وعلى هذا
    #   عمل شيوخنا المغاربة» for the fatḥ). The Madanī awwal view is Abū ʿAmr's second wajh.
    #   «زهرة الحياة الدنيا» 20:131: «عدهما الجماعة كلهم سوى الكوفي» (ghayth-1 182): a verse end for Warsh on both views, so his
    #   ruʾūs taqlīl, one wajh (wafi 148; budur 203). Abū ʿAmr's taqlīl is the same either way (fuʿlā, wafi 149).
    #   «وإله موسى» 20:88: counted by the Makkī and the Madanī awwal only (budur 207; ghayth-1 182): on the stronger view Warsh's fatḥ and
    #   taqlīl, on the Madanī awwal his taqlīl alone; no new text (a narrower set), so not an entry: noted.
    # (cc10dfa placed 79:37 من طغى and 20:131 الدنيا here by hand as `ras_ay_count` entries, and noted 20:88 وإله موسى.) Since the
    # verse-count table (data/counts.yaml, mushaf_data.counts; faraid, bayan) the engine places each rāwī's ruʾūs by his own count:
    # mushaf_data/api.py RAS_COUNT (Warsh the Madanī akhīr, Abū ʿAmr the Baṣrī, the Madanī awwal view the second wajh), so the
    # entries are retired and the table's case carries those places.
    t["listed"] = [x for x in t.get("listed") or [] if not x.get("ras_ay_count")]
    ras = next(c["case"] for c in t["cases"] if str(c.get("case", "")).startswith("imala_ras_ay:"))
    note = ("ruʾūs al-āy by each rāwī's count (budur 203, ghayth-1 182): Warsh the Madanī akhīr, Abū ʿAmr the Baṣrī, the Madanī awwal "
            "the second wajh, the rest the Kūfī; verse ends from data/counts.yaml (mushaf_data/api.py RAS_COUNT); replaces the hand-placed "
            "ras_ay_count entries of 79:37 and 20:131 and the note on 20:88")
    t["notes"] = [n for n in (t.get("notes") or []) if "ras_ay_count" not in n and "20:88" not in n]
    t["notes"].append(note)
    # wafi 144-145: تلاها، طحاها (al-Shams), سجى (al-Ḍuḥā), دحاها (al-Nāziʿāt) are among the words al-Kisāʾī alone imāles (v. 13; v. 14
    # «وأما ضحاها والضحى … فأمالاها» is the four both imāle); budur 344 «وأمالها كلها حمزة وخلف إلا تلاها وطحاها فلهما فيهما الفتح», budur
    # 336 «إلا دعاها فلا يميلها إلا الكسائي». So Ḥamzah's two and Khalaf al-ʿĀshir (as Ḥamzah, idah 40; budur 344 names him) open them,
    # though they are ruʾūs al-āy (ghayth-1 182: Ḥamzah and al-Kisāʾī «لا يخرجان عن أصولهما»). Warsh at سجى: the ruʾūs taqlīl, one wajh
    # (wafi 148); at the three with ها his fatḥ and taqlīl. Placed first so it is the entry these places read (the Kisāʾī list also
    # names 93:2 with Warsh's fatḥ and taqlīl for al-Kisāʾī's words elsewhere)
    t["listed"] = [x for x in t["listed"] if not x.get("kisai_ruus")]
    hz = {r: ["fath"] for r in ("khalaf_an_hamzah", "khallad", "ishaq", "idris")}
    kis = {"abul_harith": ["imala"], "duri_kisai": ["imala"]}
    t["listed"][:0] = [
        {"words": ["سجى"], "case": ras, "kisai_ruus": True, "ruwat": {**hz, **kis, "warsh": ["taqlil"],
                                                                        "duri_abuamr": ["taqlil"], "susi": ["taqlil"]},
         "cite": ["wafi 144", "wafi 145", "wafi 148", "wafi 149", "budur 344"], "note": "93:2: al-Kisāʾī alone of the two imāles"},
        {"words": ["تلاها", "طحاها", "دحاها"], "case": RAS_AY_HA_CASE, "kisai_ruus": True,
         "ruwat": {**hz, **kis, "warsh": ["fath", "taqlil"], "duri_abuamr": ["taqlil"], "susi": ["taqlil"]},
         "cite": ["wafi 144", "wafi 145", "wafi 148", "wafi 149", "budur 336", "budur 344"],
         "note": "91:2, 91:6, 79:30: al-Kisāʾī alone of the two imāles"},
    ]
    # wafi 146-147: «وأمال حمزة وحده راء تراء مع الألف بعدها في سورة الشعراء في الحالين، وعند الوقف على تراءى يميل حمزة والكسائي الهمزة
    # مع الألف التي بعدها»: in waṣl (the alif dropped before ٱلۡجَمۡعَانِ) only Ḥamzah's rāʾ; al-Kisāʾī's is the stop's (budur 232)
    x = listed(t, lambda x: x["words"] == ["تراءى"])[0]
    x["ruwat"].update({"khalaf_an_hamzah": ["imala"], "khallad": ["imala"], "ishaq": ["imala"], "idris": ["imala"],
                       "abul_harith": ["fath"], "duri_kisai": ["fath"]})
    x["note"] = "26:61, read in waṣl: Ḥamzah's imālah of the rāʾ (the engine dots the rāʾ); al-Kisāʾī's hamzah and alif at a stop only"
    cite(x, "budur 232")
    # wafi 260: «وخلف فيهما مع مضمر مصيب … ابن ذكوان اختلف عنه في إمالة الراء والهمزة إذا كان الحرف الذى بعد الفعل ضميراً فروى عنه
    # إمالتهما وروى عنه فتحهما»: a case of its own (رأى with a pronoun), the moving-letter case's rows with Ibn Dhakwān's khulf
    if not any(str(c.get("case", "")).startswith("رأى with an attached pronoun") for c in t["cases"]):
        base = next(c for c in t["cases"] if str(c.get("case", "")).startswith("رأى before a moving"))
        rw = copy.deepcopy(base["ruwat"])
        rw["ibn_dhakwan"] = {"wujuh": ["imala_both", "fath"], "cite": ["wafi 260"]}
        t["cases"].append({"case": "رأى with an attached pronoun (رَءَاكَ، رَءَاهُ، رَءَاهَا), before a moving letter or not", "ruwat": rw})
    save("imala", t)  # (the 20:88 note is retired: data/counts.yaml places it, above)
    # wafi 68: «ابن كثير يصلها … ويوافقه حفص فى لفظ فيه مهانا فى الفرقان … وباقى القراء يقرءون بترك الصلة»: Ḥafṣ's text writes the
    # ṣilah, so the entry names everyone (the Durrah three as their aṣl, none)
    t = load("silah_ha")
    x = listed(t, lambda x: x["words"] == ["فيه مهانا"])[0]
    x["ruwat"] = {r: (["silah"] if r in ("hafs", "bazzi", "qunbul") else ["none"]) for r in RUWAT}
    cite(x, "wafi 68")
    save("silah_ha", t)
    # wafi 197: al-Sūsī's open yāʾ in «فبشر عباد» (al-Zumar 17) in waṣl is the verse's, «ولكن ذكر السيد هاشم أن فتح الياء للسوسى
    # وصلا وسكونها وقفاً ليس من طريق الحرز، بل طريقه الحذف في الحالين … ينبغى لمن يقرأ للسوسى من طريق الحرز أن يقتصر له على
    # الحذف»: the ṭarīq's ḥadhf first, the verse's wajh the other (ikhtilāf as options; KFGQPC's al-Sūsī prints the ḥadhf)
    # wafi 188: «وفتح نافع وابن عامر ياء: لأغلين أنا ورسلى إن الله فى المجادلة. وأسكنها غيرهما»: Abū ʿAmr, who opens before a
    # maksūrah elsewhere (the case row), is sākin here, so the entry names the fourteen (KFGQPC's al-Dūrī and al-Sūsī print the sukūn)
    t = load("ya_idafa")
    x = listed(t, lambda x: x["words"] == ["ورسلي إن"])[0]
    x["ruwat"] = {r: (["opened"] if r in ("qalun", "warsh", "hisham", "ibn_dhakwan") else ["sukun"]) for r in RUWAT[:14]}
    cite(x, "wafi 188")
    save("ya_idafa", t)
    # wafi 80-81: «الم الله … يجوز وجهان المد المشبع نظراً للأصل، والقصر نظراً لعروض حركة الميم … جائزان لكل القراء ومثل ذلك الم أحسب
    # الناس … فى مذهب ورش لأنه ينقل»: at 29:1 the two wujūh are Warsh's (his naql moves the mīm); every other rāwī keeps the mīm sākin
    # and its madd mushbaʿ (wafi 80 «يجب مد حرف المد لأجل الساكن اللازم مداً مشبعاً لجميع القراء»; idah 85 the Durrah three «كأصولهم في
    # المد اللازم بجميع أنواعه»), so the entry names the twenty
    t = load("madd_lazim")
    x = listed(t, lambda x: x["words"] == ["الم أحسب الناس"])[0]
    x["ruwat"] = {r: (["ishba", "qasr"] if r == "warsh" else ["ishba"]) for r in RUWAT}
    cite(x, "wafi 80", "idah 85")
    save("madd_lazim", t)
    # wafi 85: أعجمي in Fuṣṣilat: Shuʿbah, Ḥamzah, al-Kisāʾī taḥqīq, Hishām drops the first, «قراءة الباقين بتحقيق الأولى وتسهيل
    # الثانية بين بين»: Ḥafṣ is among «الباقين» (his spine ءَا۬عۡجَمِيّٞ), so the entry names him too
    t = load("hamzatayn")
    x = listed(t, lambda x: x["words"] == ["أعجمي"])[0]
    x["ruwat"].setdefault("hafs", ["tashil"])
    # wafi 84: Warsh's second hamzah maftūḥah in one word «ولورش وجه آخر وهو الإبدال» beside the tas-hīl (the table's case 0); wafi 85
    # names no exception for أعجمي, so his two wujūh, tas-hīl first as the page orders them (KFGQPC's Warsh prints the ibdāl)
    x["ruwat"]["warsh"] = ["tashil", "ibdal"]
    cite(x, "wafi 84")
    save("hamzatayn", t)
    # wafi 94: two hamzahs maftūḥah across words with an alif after the second (جاء آل, al-Ḥijr 61, al-Qamar 41): Warsh tas-hīl (with
    # the badal's three), then ibdāl with qaṣr (one alif dropped) or ishbāʿ (both kept, a third added between); Qunbul the same three
    t = load("hamzatayn_kalimatayn_muttafiq")
    vocab(t, "ibdal_thaniya_ishba", "إبدال الثانية ألفا مع إثبات الألفين والإشباع",
          "the second hamzah turned into an alif, both alifs kept, with ishbāʿ (an alif after it: جاء آل)")
    case0 = t["cases"][0]["case"]
    t["listed"] = [x for x in t.get("listed") or [] if x.get("words") != ["جاء آل"]]
    t["listed"].append({"words": ["جاء آل"], "case": case0,
                        "ruwat": {"warsh": ["tashil_thaniya", "ibdal_thaniya", "ibdal_thaniya_ishba"],
                                  "qunbul": ["tashil_thaniya", "ibdal_thaniya", "ibdal_thaniya_ishba"]},
                        "cite": ["wafi 94"], "note": "15:61, 54:41: «فعلى الوجه الأول وهو حذف إحدى الألفين يتعين القصر: وعلى الوجه "
                                                     "الثانى يتعين الإشباع»"})
    save("hamzatayn_kalimatayn_muttafiq", t)
    t = load("ya_zaida")
    x = listed(t, lambda x: x["words"] == ["فبشر عباد"])[0]
    x["ruwat"]["susi"] = ["dropped", "kept_both"]
    cite(x, "wafi 197")
    save("ya_zaida", t)
    return ["imala: the ruʾūs al-āy with ها (wafi 148-149)", "silah_ha: فيه مهانا for every rāwī (wafi 68)",
            "ya_zaida: al-Sūsī's فبشر عباد, ḥadhf first (wafi 197)"]


def twelve_from_the_page() -> list[str]:
    """The twelve ruwāt KFGQPC does not print, at the rules and entries the uṣūl debt added (audit of 2026-12-02; reports
    build/usul_debt_twelve_imala.md and build/usul_debt_twelve_yaat.md, each line with its page)."""
    # idah 174: «فيعقوب من الروايتين يثبت في الحالين جميع الياءات التي أوردها الإمام الشاطبي في الحرز»: every Ḥirz zāʾidah entry that
    # does not name Ruways and Rawḥ (their own departures are named where they differ: يتق, عباد …) gives them kept_both (the engine
    # reads an unnamed rāwī as dropped). Not يهديني (28:22), a yāʾ of the rasm.
    t = load("ya_zaida")
    for x in t.get("listed") or []:
        if x.get("words") == ["يهديني", "فهو يهدين"] or not any(str(c).startswith("wafi") for c in x.get("cite") or []):
            continue
        rw = x.setdefault("ruwat", {})
        if "ruways" not in rw and "rawh" not in rw:
            rw["ruways"], rw["rawh"] = ["kept_both"], ["kept_both"]
            cite(x, "idah 174")
    save("ya_zaida", t)
    # اللائي (33:4, 58:2, 65:4 ×2): idah 111-113 Abū Jaʿfar «وسهلا … مع اللاء» the hamzah between hamzah and yāʾ in waṣl, the yāʾ
    # dropped (budur 253 «وقرأ ورش وأبو جعفر بتسهيل الهمزة … وصلا»); idah 114 Yaʿqūb keeps the hamzah, the yāʾ dropped. The stop
    # (hamz_waqf): Ḥamzah's two «تسهيل الهمزة مع المد والقصر» (budur 253; wafi 114: a medial hamzah after an alif), Hishām the hamzah
    # and the sākin yāʾ «وصلا ووقفا» (wafi 342). The madd before a changed hamzah (madd_hamz_mughayyar) is Abū Jaʿfar's only: the
    # others keep the hamzah and read their muttaṣil (budur 253 «وهم على أصولهم في المد»; idah 114, 121).
    t = load("hamz_mufrad")
    vocab(t, "tashil_hadhf_ya", "تسهيل الهمزة بين بين مع حذف الياء بعدها", "the hamzah eased, the yāʾ after it dropped (اللائي)")
    vocab(t, "tahqiq_hadhf_ya", "تحقيق الهمزة مع حذف الياء بعدها", "the hamzah kept, the yāʾ after it dropped (اللائي)")
    x = listed(t, lambda x: x["words"] == ["التى"])[0]
    x["ruwat"] = {"ibn_wardan": ["tashil_hadhf_ya"], "ibn_jammaz": ["tashil_hadhf_ya"], "ruways": ["tahqiq_hadhf_ya"],
                  "rawh": ["tahqiq_hadhf_ya"]}
    cite(x, "idah 107", "idah 111", "idah 113", "budur 253")
    save("hamz_mufrad", t)
    t = load("hamz_waqf")
    vocab(t, "tashil_madd", "تسهيل الهمزة مع المد", "the hamzah eased, with madd")
    vocab(t, "tashil_qasr", "تسهيل الهمزة مع القصر", "the hamzah eased, with qaṣr")
    x = listed(t, lambda x: x["words"] == ["التى"])[0]
    x["ruwat"].update({"khalaf_an_hamzah": ["tashil_madd", "tashil_qasr"], "khallad": ["tashil_madd", "tashil_qasr"],
                       "hisham": ["tahqiq"]})
    x["note"] = "a medial hamzah after an alif at the stop; the engine reads the stop's tables only for a word-final hamzah (not applied)"
    cite(x, "budur 253", "wafi 114", "wafi 342")
    save("hamz_waqf", t)
    t = load("madd_hamz_mughayyar")
    note = ("the case «words Abū Jaʿfar changes» gives qaṣr to the others by the table's convention; they keep the hamzah and read "
            "their own muttaṣil there (budur 253 «وهم على أصولهم في المد»; idah 114, 121): the row has effect only for Abū Jaʿfar")
    if note not in (t.get("notes") or []):
        t.setdefault("notes", []).append(note)
    save("madd_hamz_mughayyar", t)
    # أن يؤتى أحد 3:73: «قرأ المكى بزيادة همزة قبل أن على الاستفهام … وقرأ الباقون بهمزة واحدة على الخبر» (budur 66; wafi 86 for
    # the seven; al-Īḍāḥ silent, so the Durrah three as their aṣl, idah 40-43): the entry named the fourteen only, and the case row
    # had given Yaʿqūb and Khalaf two hamzahs (and, once the engine knew tashil_idkhal, Abū Jaʿfar too)
    t = load("hamzatayn")
    x = listed(t, lambda x: x["words"] == ["أن يؤتى أحد"])[0]
    x["ruwat"].update({r: ["single_hamza"] for r in ("ibn_wardan", "ibn_jammaz", "ruways", "rawh", "ishaq", "idris")})
    cite(x, "budur 66", "idah 40")
    save("hamzatayn", t)
    # أعجمي 41:44: Abū Jaʿfar «يسهل الثانية مطلقا، ويدخل بينهما ألفا» (idah 88; budur 284)
    t = load("hamzatayn")
    vocab(t, "tashil_idkhal", "تسهيل الثانية مع الإدخال", "the second hamzah eased, with an alif between")
    x = listed(t, lambda x: x["words"] == ["أعجمي"])[0]
    x["ruwat"].update({"ibn_wardan": ["tashil_idkhal"], "ibn_jammaz": ["tashil_idkhal"]})
    cite(x, "idah 88", "budur 284")
    save("hamzatayn", t)
    return ["ya_zaida: Yaʿqūb keeps the Ḥirz zawāʾid (idah 174)", "اللائي for the Durrah (idah 111-114)", "أعجمي Abū Jaʿfar (idah 88)"]


def eisa_rulings_debt() -> list[str]:
    """Eisa's rulings of 2026-12-02 on the uṣūl debt's open items. آتيك 27:39-40 and ضعافا 4:9: al-Budūr is right, al-Wāfī had been
    misread: wafi 153 «ضعافا وحرفا النمل آتيك قولا بخلف ضممناه», wafi 154 «ضعافا … أمال … خلاد بخلاف عنه وخلف بلا خلاف وأمال أيضاً
    خلاد … آتيك» (the أيضاً carries the same ruling over). budur 237 (al-Naml): «آتيك معا بالإمالة … لخلف عن حمزة وفى اختياره ولخلاد
    بخلف عنه»; budur 76 (al-Nisāʾ): «ضعافا بالإمالة لحمزة بخلف عن خلاد» (Khalaf al-ʿĀshir not with them); idah 140: Khalaf (al-ʿĀshir)
    «قرأ بفتح الألف في … (ضعفا) … بالنساء», and does not name آتيك among his departures from Ḥamzah (idah 140-141), so his aṣl there.
    Khallād's two wujūh: no page orders them (wafi 154 «بخلاف عنه», budur 76 and 237 «بخلف عنه»): fatḥ first, a judgement call."""
    t = load("imala")
    x = listed(t, lambda x: x["words"] == ["آتيك"])[0]
    x["ruwat"] = {"khalaf_an_hamzah": ["imala"], "khallad": ["fath", "imala"], "ishaq": ["imala"], "idris": ["imala"]}
    cite(x, "wafi 153", "budur 237", "idah 140", "idah 141")
    x = listed(t, lambda x: x["words"] == ["ضعافا"])[0]
    x["ruwat"] = {"khalaf_an_hamzah": ["imala"], "khallad": ["fath", "imala"], "ishaq": ["fath"], "idris": ["fath"]}
    cite(x, "wafi 153", "budur 76")
    save("imala", t)
    # Abū Jaʿfar at الٓمٓ ٱللَّهُ 3:1-2 (Eisa: follow al-Budūr where it speaks): budur 58 «وقرأ أبو جعفر بالسكت من غير تنفس على ألف ولام
    # وميم. ويترتب على هذا السكت لزوم المد الطويل فى ميم وعدم جواز القصر فيه … كما يترتب عليه إثبات همزة الوصل حالة الوصل»
    t = load("madd_lazim")
    c = t["cases"][3]
    for r in ("ibn_wardan", "ibn_jammaz"):
        c["ruwat"][r] = {"wujuh": ["ishba"], "cite": ["budur 58"]}
    save("madd_lazim", t)
    return ["imala: آتيك and ضعافا (Eisa 2026-12-02; wafi 153-154, budur 76, 237, idah 140)",
            "madd_lazim: Abū Jaʿfar's sakt at الم الله (budur 58)"]


def usul_problems_from_the_page() -> list[str]:
    """data/usul_problems.yaml's entries fixed from their pages (the orchestrator's audited thaw, 2026-12-02).

    ibdal_sakin «الذئب»: wafi 102 v. 9 «ووالاه في بئر وفي بئس ورشهم وفي الذئب ورش والكسائي فأبدلا» («تابع ورش السوسي في إبدال الهمزة
    التى هى عين الكلمة فى هذه الألفاظ بئر … بئس … الذئب وهو في ثلاثة مواضع في سورة يوسف»): Warsh with al-Kisāʾī. (wafi 99-102 read
    whole; every other word of the lists is in its entry with its ruwāt: Warsh's بئر، بئس and the إيواء words, al-Sūsī's exceptions,
    Shuʿbah's لؤلؤ, بارئكم.)
    imala «رؤيا»: wafi 149 the alif of taʾnīth in فعلى «مثلث الفاء … يقلل للبصري», wafi 150 lists الرؤيا among the fuʿlā words; budur 160
    «رؤياك … وبالتقليل للبصري وورش بخلف عنه», budur 164 «رؤیای … والتقليل للبصري», «للرؤيا … وبالتقليل للبصرى», budur 167: Abū ʿAmr's
    two taqlīl (the entry of al-Kisāʾī's words had left them fatḥ).
    imala «مزجاة» (12:88): budur 167 «ومزجاة … بالإمالة للأصحاب والتقليل لورش بخلف عنه»; wafi 148 Warsh's fatḥ and taqlīl in every alif
    Ḥamzah and al-Kisāʾī tilt that is not after a rāʾ; Khalaf al-ʿĀshir as Ḥamzah (idah 140-141 do not list it). No detector reads an
    alif written ى before a tāʾ marbūṭah.
    ya_zaida «وإليه مآب» (13:36): idah 176 «وفي الرعد أربعة: … وإليه متاب [٣٦]» (the print repeats متاب, the verse number is مآب's), idah 179
    «مآبي متابي», budur 171 «مآب أثبت الياء فى الحالين يعقوب وحذفها غيره».
    hamzatayn: the repeated istifhām is farsh (the orchestrator, 2026-12-02: al-Wāfī's placement, wafi 298-300; the Durrah's readings,
    idah 92-94, as farsh EXTRA rows), and Abū Jaʿfar's «أئنك لأنت يوسف» (idah 90) is carried by a farsh EXTRA row: the four entries
    are retired, a note says where the rule lives.
    badal «آلآن» (wafi 76-77): «وبعضهم … آلآن»: some ahl al-adāʾ give Warsh qaṣr only in its second alif, the others his badal's three;
    qaṣr first, the one length both views allow (a judgement call, for Eisa)."""
    t = load("ibdal_sakin")
    x = listed(t, lambda x: x["words"] == ["الذئب"])[0]
    x["ruwat"] = {"warsh": ["ibdal"], **{k: v for k, v in x["ruwat"].items() if k != "warsh"}}
    cite(x, "wafi 102")
    save("ibdal_sakin", t)
    t = load("imala")
    ya = next(c["case"] for c in t["cases"] if str(c.get("case", "")).startswith("imala_ya:"))
    tan = next(c["case"] for c in t["cases"] if str(c.get("case", "")).startswith("imala_alif_tanith:"))
    t["listed"] = [x for x in t.get("listed") or [] if x.get("round2") not in ("usul_problems ruya", "usul_problems mizjah")]
    t["listed"].insert(0, {"words": ["رؤياك", "رؤياى", "الرؤيا"], "case": tan, "round2": "usul_problems ruya",  # first: the entry these
                        # places read for Abū ʿAmr (the al-Kisāʾī and al-Dūrī ʿan al-Kisāʾī entries name him with fatḥ)
                        "ruwat": {"duri_abuamr": ["taqlil"], "susi": ["taqlil"]},
                        "cite": ["wafi 149", "wafi 150", "budur 160", "budur 164", "budur 167"],
                        "why": "Abū ʿAmr's taqlīl of fuʿlā (wafi 149-150 list الرؤيا); al-Budūr at each place of Yūsuf"})
    t["listed"].append({"words": ["مزجاة"], "case": ya, "round2": "usul_problems mizjah",
                        "ruwat": {"khalaf_an_hamzah": ["imala"], "khallad": ["imala"], "abul_harith": ["imala"], "duri_kisai": ["imala"],
                                  "ishaq": ["imala"], "idris": ["imala"], "warsh": ["fath", "taqlil"]},
                        "cite": ["budur 167", "wafi 148", "idah 140", "idah 141"],
                        "why": "an alif written ى before the tāʾ marbūṭah, which no detector reads"})
    save("imala", t)
    t = load("ya_zaida")
    case = t["listed"][0]["case"]
    t["listed"] = [x for x in t["listed"] if x.get("round2") != "usul_problems maab"]
    # (the word alone, as the muṣḥaf seats its hamzah on a tatweel: «مـٔاب», which _ya_zaida_places reads as the spine's مَـَٔابِ; quoted
    # with وإليه the phrase's first word had taken the yāʾ too. Alone it matches 13:36 only: 3:14 has the article, the others a tanwīn)
    t["listed"].append({"words": ["مـٔاب"], "case": case, "round2": "usul_problems maab",
                        "ruwat": {"ruways": ["kept_both"], "rawh": ["kept_both"]}, "cite": ["idah 176", "idah 179", "budur 171"],
                        "why": "idah 176's fourth of al-Raʿd, printed متاب with the verse number of مآب (13:36)"})
    save("ya_zaida", t)
    t = load("hamzatayn")
    gone = [["أعنك لأنت يوسف"], ["أبذا متنا وكنا ترابا وعظاما أعنا لمبعوثون (الواقعة)", "أول الذبح (الصافات)"], ["العنكبوت"], ["النمل"]]
    t["listed"] = [x for x in t.get("listed") or [] if x.get("words") not in gone]
    notes = [n for n in (t.get("notes") or []) if "usul_problems" not in n]
    notes.append("The repeated istifhām (أإذا … أإنا) lives in the farsh (usul_problems, 2026-12-02): al-Wāfī's rows of al-Raʿd (wafi 298-300, "
                 "listed rows applied as each sūrah is built) and the Durrah's from idah 92-94 as farsh EXTRA rows "
                 "(pipeline/farsh_books.py); Abū Jaʿfar's khabar in «أئنك لأنت يوسف» 12:90 likewise (idah 90). The case «repeated "
                 "istifhām» stays for the tas-hīl and idkhāl of whichever word keeps two hamzahs.")
    t["notes"] = notes
    save("hamzatayn", t)
    t = load("badal")
    x = listed(t, lambda x: x["words"] == ["آلآن وقد كنتم", "آلآن وقد عصيت قبل"])[0]
    x["ruwat"] = {"warsh": ["qasr", "tawassut", "tul"]}
    cite(x, "wafi 76")
    x["why"] = ("wafi 77 «بعض أهل الأداء عن ورش استثنى … آلآن … فمنع التوسط والمد فيها وأوجب فيها القصر»: the others give the badal's three; "
                "qaṣr first, the one both views allow (judgement call)")
    save("badal", t)
    return ["ibdal_sakin: Warsh's الذئب (wafi 102)", "imala: Abū ʿAmr's taqlīl in رؤيا (wafi 149-150, budur 160-167); مزجاة (budur 167)",
            "ya_zaida: Yaʿqūb's مآب 13:36 (idah 176, 179, budur 171)", "hamzatayn: four farsh entries retired (idah 90, 92-94)",
            "badal: Warsh's آلآن (wafi 76-77)"]


def record():
    s = yamlio.safe_load(SORT.read_text(encoding="utf-8"))
    res = {}
    for k in s["gaps"]:
        d = json.loads((WORK / f"{k.replace('#', '_')}.json").read_text(encoding="utf-8"))
        r = {"pages": d["pages"], "finding": d["finding"], "becomes": "question" if k in QUESTIONS else "note"}
        if k in QUESTIONS:
            r["q"] = QUESTIONS[k]
        res[k] = r
    res["ya_idafa#6"]["finding"] += " ومالي لا أعبد: Ḥamzah sukūn, the others open in waṣl (wafi 192), now in its entry."
    for q, (via, finding) in SETTLED.items():
        res[q] = {"pages": ["wafi 106"], "finding": finding, "becomes": "note", "by": via}
        s["questions"].pop(q, None)
    s["resolved"] = res
    text = SORT.read_text(encoding="utf-8")
    head = text[: text.index("questions:")]
    body = yaml.safe_dump({k: s[k] for k in ("questions", "gaps", "noise")}, allow_unicode=True, sort_keys=False, width=110)
    pol = yaml.safe_dump({"policies": s["policies"]}, allow_unicode=True, sort_keys=False, width=110)
    tail = ("\n# Findings of the gap re-read (pipeline.unify_gaps, from pipeline/work/gaps/): each gap becomes a note,\n"
            "# or a question where the books leave a choice.\n"
            + yaml.safe_dump({"resolved": res}, allow_unicode=True, sort_keys=False, width=110))
    SORT.write_text(head[: head.index("policies:")] + pol + "\n" + body + tail, encoding="utf-8")


def main():
    print("applied:", ", ".join(apply()))
    record()
    print("recorded", SORT)


if __name__ == "__main__":
    main()
