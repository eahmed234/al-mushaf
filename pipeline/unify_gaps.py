"""Apply the gap re-read of 2026-11-26 to the unified drafts (pipeline/unified/*.yaml).

    python3 -m pipeline.unify_gaps        edits the drafts in place, then records each finding in
                                          pipeline/open_sort.yaml `resolved`; run unify_merge after

Each gap (pipeline/open_sort.yaml `gaps`) was re-read from its page by a Sonnet reader
(pipeline/work/gaps/<id>.json: pages, quote, finding, change); the changes below were checked
against the pages before applying. Every edit names its page. Safe to run twice.
"""
from __future__ import annotations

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
    x = listed(t, lambda x: x["words"] == ["النمل"])[0]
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
