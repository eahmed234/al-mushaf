"""Anchor the listed words of every data/usul table to places of the Ḥafṣ text.

    python3 -m pipeline.anchor [--show] [--flags]     # report
    python3 -m pipeline.anchor --write                # recompute every listed entry's places in data/usul, in place

A table's `listed` entries name words, not places (al-Wāfī's "يؤده، نؤته…", al-Īḍāḥ's "النبي،
النبيين"). Matching a bare word when the engine runs reached every occurrence (النهار at wafi 152
meant ويولج النهار only), so each entry stores its slots here, once, and the engine and the checks
read the slots (docs/06 §3 item 3). Each listed word or phrase is matched to consecutive Ḥafṣ words
by skeleton (occurrences.skel; a book word may lack the Ḥafṣ word's prefix و ف ب ل ك, and a
phrase may be written with its words joined or apart: وماكنت), and data/usul gets, per entry:

  places      every word id of every match (all the words of a phrase: the entry speaks of it)
  anchor      all: every form matched somewhere; some: some forms matched; none
  unanchored  the forms nothing matched
  flag        why the places can't be told from the entry without a reading: the note names a
              condition or a count that doesn't hold, the word is a description ("ميم الجمع"), or
              a short word matches too much. A flagged entry keeps its matches as `candidates` and
              has no `places`: nothing reads it as a place until it is pinned (PINS) from the page.

Narrowing, from the entry itself:
- a sūrah in brackets after a word ("بيتي (نوح)", "أول الذبح (الصافات)") or "(قبل X)" (the next word);
- sūrahs and āyāt named in the note or `place` ("al-Tawbah", "al-Naml 27:43", "Ṣād 8 and al-Qamar 25");
- "the first …" in the note: the first match left;
- a count in the note ("both places", "the eight places of al-Naḥl"): checked, flagged if it differs.
Where the book says "wherever it occurs", or names a word with no condition, every match is kept.

data/usul is edited by hand (by review, with the page); after changing a listed entry's words, `--write` recomputes the
places. On unchanged tables it rewrites every file byte for byte (tests/test_anchor_write.py).
"""
from __future__ import annotations

import argparse
import re
import unicodedata
from collections import defaultdict
from functools import lru_cache

from mushaf_data.occurrences import skel
from mushaf_data.spine import words

YA = ("ya_idafa", "ya_zaida")
PREFIX = "وفبلك"
SHORT = 2           # a single word with a skeleton this short …
MANY = 40           # … matching more places than this is flagged

# notes that name a condition the matching can't see (resolved only by PINS)
CONDITION = re.compile(r"\b(?:second|third|last|only in|not in|when |with the article|without the article|"
                       r"joined|bare|in the jarr|with fāʾ|before |except|places?\b)", re.I)

# Hand resolutions from the page, keyed (table, the entry's first word): what the note means.
#   ok: the note explains, it doesn't restrict (all matches stand)
#   surahs / ayat: restrict to these; nth: keep the nth match; flag: a question for Eisa
#   also: more forms of the entry's word, from the page
#   prefix / not_prefix: the Ḥafṣ word starts / doesn't start with it; jarr: its last letter has a
#   kasrah; ayah_end: the āyah's last word; slots: these word ids; also_slots: these word ids added to the matches
#   (a spelling the skeleton fold does not reach)
OK = {"ok": True}
PINS: dict[tuple[str, str], dict] = {
    # notes that explain the rule, not where it holds
    ("idgham_saghir", "وَالصَّتَفْتِ صَفًا"): OK, ("idgham_saghir", "أو يغلب فسوف"): OK,
    ("idgham_kabir", "والصافات صفا"): OK,  # Ḥamzah's four (wafi 350; thaw of 2026-12-07)
    ("idgham_saghir", "ومن لم يتب فأولئك"): OK, ("idgham_saghir", "واصبر لحكم ربك"): OK,
    ("imala", "الأبرار"): OK,
    ("imala", "لدى الحناجر"): OK,  # wafi 142-143: the five words by name, wherever they occur
    ("hamz_waqf", "جاء"): OK,  # wafi 115: instances of the final hamzah after an alif, wherever they occur
    ("imala", "جبارين"): OK,  # جبارين 5:22, 26:130; والجار 4:36 twice: the 4 the note names
    ("imala", "الرؤيا"): OK, ("imala", "رؤياي"): OK,  # the words carry (or lack) the article themselves
    ("tarqiq_ra", "سرا"): OK, ("tarqiq_ra", "إرصادا"): OK, ("tarqiq_ra", "فراق"): OK,
    ("waqf_rasm", "فمال هؤلاء"): OK,  # the four phrases are the four places (4:78, 18:49, 25:7, 70:36)
    ("ya_idafa", "محياي"): OK,
    # conditions the word shows
    ("imala", "أحيا"): {"prefix": "و"},  # wafi 144: "when joined with wāw" (the second entry: the rest)
    ("imala", "المحراب"): {"jarr": True},  # wafi 155: al-Miḥrāb in the jarr
    ("taghliz_lam", "صلى"): {"ayah_end": True},  # wafi 172: the alif at a verse end
    ("imala", "زاد"): {"slots": ["2:10:4"]},  # wafi 151: the first place, 2:10 فَزَادَهُمُ
    # idah 56: Ruways' fifteen places of the hāʾ after a dropped yāʾ, each named with its sūrah and āyah (the words had matched
    # فوقهم، صدقهم … by skeleton and missed ويخزهم 9:14, ءاتهم 33:68; thaw 2026-12-04, usul_problems ha_jam_yaqub_misses)
    ("ha_mim_jam", "فتاتهم"): {"slots": ["7:38:30", "7:169:15", "7:203:3", "9:14:5", "9:70:2", "10:39:8", "15:3:4", "20:133:8",
                                        "24:32:11", "29:51:2", "33:68:2", "37:11:1", "37:149:1", "40:7:25", "40:9:1"]},
    # wafi 51: Ḥamzah's ḍamm is for the three plural words only («هذه الكلمات»), with a wāw or fāʾ before them; the skeleton matched the
    # dual عليهما (8 places: 5:23:8 read ḍamm after the thaw, 37:119:2 before it) and وليهم، أولىهم … (thaw 2026-12-04, Ḥamzah's
    # print at 5:23 leaves the dual plain; usul_problems ha_jam_hamzah_dual)
    ("ha_mim_jam", "عليهم"): {"word_re": "[وف]?(عليهم|إليهم|لديهم)"},
    # forms the page gives that the listed word doesn't spell: wafi 102 بئس "حيث جاء وكيف أتى", with
    # wāw, fāʾ, lām or fāʾ and lām (لبئس ما: Ḥafṣ writes بِئۡسَمَا joined)
    # (idah 118: Ibn Wardān's naql in الآن with the istifhām (Yūnus 51, 91) and without it, "نحو" 2:71, 12:51, 8:66; the
    # entry آلآن is Yūnus's two places since round 2, below, and الآن the others: the skeleton لن is too short to search)
    # wafi 99 (Warsh keeps the hamzah in الإيواء "كيف جاء") and wafi 100 (al-Sūsī keeps it in تسؤ): the forms with a pronoun, which
    # the entries' words spell with an alif and the muṣḥaf with ى, or which they name bare (full coverage of 1-9, round 2)
    # wafi 107: Qālūn's naql in آلآن is Yūnus's two places only (round 2); الآن elsewhere is its own entry (idah 118)
    ("naql", "آلآن"): {"slots": ["10:51:7", "10:91:1"]},
    # 2026-12-02 (usul_problems): Warsh's badal after the naql in آلآن (wafi 77) and الآن (wafi 78; the OCR's «جنت» missed 2:71)
    ("badal", "آلآن وقد كنتم"): {"slots": ["10:51:7", "10:91:1"]},
    ("imala", "مزجاة"): {"slots": ["12:88:12"]},
    ("ya_zaida", "مـٔاب"): {"slots": ["13:36:25"]},  # idah 176 «[٣٦]», budur 171 (the other مآب carry a tanwīn or the article)  # budur 167 (the muṣḥaf writes مُّزۡجَىٰةٖ, which the skeleton of «مزجاة» misses)
    ("badal", "الآن جنت بالحق"): {"slots": ["2:71:18", "12:51:20"]},
    # wafi 145: خطايا, تقاة in their muṣḥaf spellings (خَطَٰيَٰكُمۡ 2:58, تُقَىٰةٗ 3:28), which the entries' words miss (round 2)
    # wafi 144 (خطايا however it comes) and 145 (أنسانيه, al-Kahf): al-Kisāʾī alone; their muṣḥaf spellings خَطَٰيَٰنَا 20:73, 26:51,
    # خَطَٰيَٰهُم 29:12 and أَنسَىٰنِيهُ 18:63, by slot (the skeleton خطين is also خَٰطِـِٔينَ's; thaw of 2026-12-07,
    # usul_problems imala_kisai_alone_unanchored)
    ("imala", "رؤياى"): {"also": ["خطيكم"], "also_slots": ["18:63:11", "20:73:6", "26:51:7", "29:12:14"]},
    # thaw of 2026-12-07, usul_problems imala_ya_alif_spelling: dhawāt al-yāʾ written with an alif, by slot (the skeleton of
    # اجتباه also takes ٱجۡتَبَىٰهُ 16:121, which the detector already reads)
    ("imala", "اجتباه"): {"slots": ["20:122:2", "68:50:1", "22:4:5", "23:37:7", "45:24:8"]},
    ("imala", "سيماهم"): {"slots": ["48:29:19"]},  # the one written with its alif (budur 298)
    ("imala", "عقباها"): {"slots": ["91:15:3"]},
    ("imala", "هداي"): {"slots": ["2:38:11", "6:162:5", "12:5:5", "12:23:19", "20:123:14"]},  # wafi 145's five, by name (round 2)
    # wafi 86: آمنتم in al-Aʿrāf, Ṭāhā, al-Shuʿarāʾ (the entry had matched أَمِنتُمۡ, another word); Qunbul's wāw in al-Aʿrāf
    # (in waṣl, after فرعون) and his single hamzah in Ṭāhā (round 2)
    ("hamzatayn", "آمنتم"): {"slots": ["7:123:3", "20:71:2", "26:49:2"]},
    # wafi 86: «وقرأ قنبل بإبدال الهمزة الأولى واواً فى قال فرعون وآمنتم به في الأعراف، وإليه النشور وأمنتم في الملك» (67:16; usul debt)
    ("hamzatayn", "قال فرعون وآمنتم به"): {"slots": ["7:123:3", "67:16:1"]},
    ("hamzatayn", "آمنتم طه"): {"slots": ["20:71:2"]},
    ("imala", "تقاة"): {"also": ["تقىة"]},
    ("ibdal_sakin", "المأوى"): {"also": ["مأوىهم", "ومأوىهم", "مأوىه", "ومأوىه", "فمأوىه", "مأوىكم", "ومأوىكم",
                                        # usul debt: the entry's تؤوي، تؤويه، فأووا in their muṣḥaf spellings (33:51, 70:13, 18:16)
                                        "وتـۡٔوي", "تـۡٔويه", "فأۡوۥا", "فأوۥا"]},
    # usul debt: al-Sūsī's نبئ «نبئ عبادي» (15:49), the imperative among the words he keeps hamzah in (wafi 100-101), spelt bare
    # (the twelve's audit: أرجئه had reached أَرۡجَآئِهَآ 69:17, a mutaḥarrik hamzah: the places are the entry's words, idah 101-106)
    ("ibdal_sakin", "هيء"): {"slots": ["2:33:3", "2:91:24", "3:112:28", "3:181:16", "4:155:8", "5:20:13", "12:36:22", "15:49:1",
                                       "15:51:1", "17:14:1", "18:10:12", "54:28:1", "96:1:1", "96:3:1"]},
    # wafi 147: «ونأى بجانبه فى الإسراء وفصلت … وشعبة فى الإسراء» (17:83, 41:51); the entry was placed nowhere
    ("imala", "ونأى"): {"slots": ["17:83:6", "41:51:6"]},
    ("ibdal_sakin", "تسؤ"): {"also": ["تسؤهم", "تسؤكم"]},
    # wafi 102: Shuʿbah's لؤلؤ wherever it comes; ٱللُّؤۡلُوِٕ 56:23 writes its second hamzah below a wāw, so the skeleton is لءلو (thaw
    # of 2026-12-07, usul_problems ibdal_sakin_luluu_56_23_unplaced)
    ("ibdal_sakin", "لؤلؤ"): {"also": ["اللؤلو"]},
    # yāʾāt al-zawāʾid (guard 4, 2026-12-02: the KFGQPC check now sees the small yāʾ). wafi 194: ahl samā's الداع is
    # «مهطعين إلى الداع بالقمر» (54:8), not al-Baqarah's, which is the دعان entry's (wafi 196: Warsh and Abū ʿAmr; «وليسا لقالون»);
    # wafi 195's verse «قد هدان» under Abū ʿAmr's code (6:80); wafi 196: «واخشون ولا تشتروا بالمائدة» (5:44), not 5:3 or 2:150
    ("ya_zaida", "الداع"): {"slots": ["54:8:3"]},
    # batch 2 (2026-12-02): two-hamzah words anchored to every form of their word. idah 89 «وفي ءالهتنا بالزخرف» and wafi 358 (al-Zukhruf's
    # chapter): the istifhām's آلهتنا is 43:58 alone (not 11:53 بتاركي آلهتنا, 21:59 …); wafi 87: Yūnus's ما جئتم
    # به السحر is 10:81 alone (not 10:2, 10:76, 2:102 …)
    ("hamzatayn", "ءالهتنا"): {"slots": ["43:58:2"]},
    ("hamzatayn", "السحر"): {"slots": ["10:81:8"]},
    ("hamzatayn", "آلآن"): {"slots": ["10:51:7", "10:91:1"]},  # wafi 87, 107: Yūnus's two places
    # wafi 186: the eight Nāfiʿ and Abū ʿAmr open (Yūsuf 36 twice and 80, Hūd «في ضيفي أليس», Ṭāhā, al-Kahf, Āl ʿImrān and Maryam's
    # «اجعل لي آية») and the four with al-Bazzī («ولكني أراكم» Hūd and al-Aḥqāf, «من تحتي أفلا», «إني أراكم بخير في هود»): flagged
    # for their counts, placed nowhere until batch 2
    ("ya_idafa", "قال أحدهما إني"): {"slots": ["12:36:7", "12:36:13", "12:80:29", "11:78:22", "20:26:2", "18:102:8", "3:41:4", "19:10:4"]},
    # wafi 137 (idah 131-132): أخذتم / اتخذتم «وما جاء منه», with a pronoun too (وَٱتَّخَذۡتُمُوهُ 11:92, KFGQPC's Warsh, Qālūn,
    # al-Dūrī, al-Sūsī, Shuʿbah print the idghām; batch 2)
    # the pronoun's tāʾ after a sākin dhāl only (wafi 137, idah 131-132): not the feminine أَخَذَتۡ / ٱتَّخَذَتۡ, whose dhāl is moving
    ("idgham_saghir", "أَخَذْتُ"): {"slots": ["2:51:7", "2:80:9", "2:92:6", "3:81:22", "8:68:8", "11:92:8", "13:16:9", "13:32:10",
                                              "18:77:22", "22:44:8", "22:48:9", "23:110:1", "25:27:8", "26:29:3", "29:25:3", "35:26:2",
                                              "40:5:18", "45:35:3"]},  # (22:48:9 أَخَذۡتُهَا: thaw of 2026-12-07, usul_problems
                                              # idgham_saghir_akhadhtuha_unpinned)
    # (2026-12-02, usul_problems: the pronoun's tāʾ after a sākin dhāl only, not the feminine أَخَذَتۡ / ٱتَّخَذَتۡ, whose dhāl
    # moves: its 17 places, the two with a pronoun included; pinned, as the word's letters can't tell the tāʾ apart)
    # batch 2 audit: listed entries the anchor could not place, so the engine applied them nowhere. wafi 83: Warsh's wāw in سوءات
    # «وما تصرف منها», qaṣr or tawassuṭ (the muḥaqqiqūn); wafi 190: Ibn ʿĀmir and Ḥamzah's sukūn in «آياتي الذين يتكبرون» (7:146)
    ("lin_hamz", "سوءات"): {"slots": ["7:20:10", "7:22:8", "7:26:8", "7:27:15", "20:121:5"]},
    ("ya_idafa", "آياتي الذين يتكبرون"): {"slots": ["7:146:3"]},
    ("ya_idafa", "ولكني أراكم"): {"slots": ["11:29:19", "46:23:10", "43:51:15", "11:84:18"]},
    ("ya_zaida", "هدان"): {"slots": ["6:80:8"]},
    ("ya_zaida", "واتقون"): {"slots": ["2:197:27", "2:197:28", "2:197:29", "3:175:8", "5:44:27", "5:44:28", "5:44:29"]},
    ("ibdal_sakin", "بئر"): {"also": ["لبئس", "فلبئس", "ولبئس", "بئسما", "فبئسما", "ولبئسما", "لبئسما"]},
    # idgham_kabir (2026-12-01): places the page names (or the phrase's only places) where the skeleton misses Ḥafṣ's rasm
    # wafi 56: آل لوط in al-Ḥijr, al-Naml and al-Qamar (ءَالَ: the skeleton drops the hamzah of آل)
    ("idgham_kabir", "آل لوط"): {"slots": ["15:59:2", "15:59:3", "15:61:3", "15:61:4", "27:56:9", "27:56:10", "54:34:6", "54:34:7"]},
    # wafi 58: واللائي يئسن in al-Ṭalāq (65:4, the first of its two وَٱلَّٰٓـِٔي)
    ("idgham_kabir", "واللائى ينسن"): {"slots": ["65:4:1", "65:4:2"]},
    # idah 63: جعل لكم, its eight places in al-Naḥl (72 twice, 78, 80 twice, 81 three times); not جُعِلَ ٱلسَّبۡتُ 16:124
    ("idgham_kabir", "جَعَلَ"): {"slots": ["16:72:2", "16:72:7", "16:78:9", "16:80:2", "16:80:7", "16:81:2", "16:81:7", "16:81:12"]},
    # wafi 62: the examples; آل داود شكرا is Sabaʾ 34:13 (the phrase's one place). The Hūd example is 11:10:4-6 only (a fatḥah
    # after a sākin); Fuṣṣilat 41:50:5-7 has a kasrah and is among wafi 62's merged examples, and budur 286 lists it
    # (thaw 2026-12-05, usul_problems idgham_kabir_list_misses)
    ("idgham_kabir", "لداود سليمان"): {"slots": ["4:163:24", "4:163:25", "11:10:4", "11:10:5", "11:10:6", "16:94:8", "16:94:9", "17:55:14", "17:55:15", "38:30:2", "38:30:3", "68:13:2", "68:13:3", "68:13:4", "34:13:13", "34:13:14", "34:13:15"]},
    # wafi 62: من بعد ما كاد تزيغ in al-Tawbah (9:117, Ḥafṣ يَزِيغُ), بعد توكيدها in al-Naḥl
    ("idgham_kabir", "من بعد ما كاد تزيغ"): {"slots": ["9:117:13", "9:117:14", "9:117:15", "9:117:16", "9:117:17", "16:91:9", "16:91:10"]},
    # wafi 63: in Hūd (11:114)
    ("idgham_kabir", "وأقم الصلاة طرفي النهار"): {"slots": ["11:114:1", "11:114:2", "11:114:3", "11:114:4"]},
    # wafi 63: al-Jumuʿah 62:5, al-Baqarah's وآتوا الزكاة ثم توليتم 2:83, al-Isrāʾ 17:26, al-Rūm 30:38, al-Nisāʾ 4:102, Maryam 19:27 (جئتِ, kasr)
    ("idgham_kabir", "حملوا التوراة"): {"slots": ["62:5:3", "62:5:4", "2:83:21", "2:83:22", "17:26:1", "17:26:2", "17:26:3", "17:26:4", "30:38:1", "30:38:2", "30:38:3", "30:38:4", "4:102:18", "4:102:19", "4:102:20", "19:27:7", "19:27:8", "19:27:9", "19:27:10"]},
    # wafi 64: the examples; إن الأبرار لفي is 82:13 and 83:22 (its two places)
    ("idgham_kabir", "وافعلوا الخير لعلكم"): {"slots": ["22:77:8", "22:77:9", "22:77:10", "63:10:11", "63:10:12", "63:10:13", "63:10:14", "69:10:1", "69:10:2", "69:10:3", "82:13:1", "82:13:2", "82:13:3", "83:22:1", "83:22:2", "83:22:3"]},
    # wafi 64: the examples; من بعد ما تبين لهم (the OCR joins ماتبين) at its four places
    ("idgham_kabir", "وإذ تأذن ربك"): {"slots": ["2:55:4", "2:55:5", "2:55:6", "7:167:1", "7:167:2", "7:167:3", "17:90:2", "17:90:3", "17:90:4", "17:100:5", "17:100:6", "38:9:3", "38:9:4", "2:109:16", "2:109:17", "2:109:18", "2:109:19", "2:109:20", "9:113:13", "9:113:14", "9:113:15", "9:113:16", "9:113:17", "47:25:6", "47:25:7", "47:25:8", "47:25:9", "47:25:10", "47:32:10", "47:32:11", "47:32:12", "47:32:13", "47:32:14"]},
    # wafi 64: the examples; إبراهيم بنيه is 2:132 (its one place; Ḥafṣ's small yāʾ)
    # usul debt (2026-12-02): wafi 146 «رمى صحبة أعمى في الإسراء ثانياً سوى وسدى في الوقف»: رمى in al-Anfāl (8:17) and the second
    # أعمى of al-Isrāʾ (17:72:9) for Shuʿbah with Ḥamzah and al-Kisāʾī; سوى 20:58 and سدى 75:36 are «في الوقف» only (tanwīn in waṣl,
    # which the engine and KFGQPC read): not placed
    ("imala", "رمى"): {"slots": ["8:17:12", "17:72:9"]},
    # wafi 197: «وجميع القراء اثبتوا الياء في لفظ يهديني في عسى ربي أن يهديني سواء السبيل» (al-Qaṣaṣ 28:22, the yāʾ written); the
    # entry had reached يَهۡدِيَنِ 18:24 and يَهۡدِينِ 26:78, whose yāʾ is a zāʾidah (their own entries)
    ("ya_zaida", "يهديني"): {"slots": ["28:22:9"]},
    # usul debt (2026-12-02): yāʾāt al-zawāʾid whose words the anchor matched beyond the places the page names (KFGQPC showed them).
    # wafi 194: بالواد «في الفجر» (89:9); الجوار «في الشورى» and المناد «في ق»; يهدين، يؤتين، تعلمن «ثلاثتها بالكهف» and أخرتن «بالإسراء»;
    # wafi 196: يتق «في إنه من يتق ويصبر بيوسف»; wafi 195: كيدون «في الأعراف» (Hūd's فَكِيدُونِي is written with its yāʾ);
    # wafi 197, Warsh's list: نذير «بالملك», لتردين «بالصافات», ترجمون and فاعتزلون «بالدخان», عذابي ونذر «في ستة مواضع في سورة القمر»,
    # وعيد «بإبراهيم … كلاهما في ق», ينقذون «في يس», يكذبون «في القصص», نكير «في الحج وسبأ وفاطر والملك»
    # usul debt: named yāʾāt al-iḍāfah outside 1-11 the anchor missed or over-reached (KFGQPC and wafi's per-sūrah lists showed them).
    # wafi 186 ليبلوني «في النمل» (27:40) with سبيلي أدعو (12:108); wafi 187 أتعدانني (46:17) with ليحزنني، حشرتني، تأمروني; مالي أدعوكم
    # (40:41, Hishām); wafi 191 «وبيتي بنوح» (71:28, Hishām and Ḥafṣ); wafi 192 Ibn Kathīr's «أين شركائى قالوا … في فصلت، … من ورائى
    # فى مريم» only (41:47, 19:5: the entry had reached every شركاء); Ḥafṣ alone «ولى نعجة … وماكان لى عليكم بإبراهيم، وما كان لى من
    # علم بص» and «مع معى ثمان» (al-Kahf ×3, al-Anbiyāʾ 24, al-Qaṣaṣ 34; 7:105, 9:83, 67:28 in their entries), «والظلة اثنان عن جلا»
    # (al-Shuʿarāʾ 62 and 118, Warsh and Ḥafṣ: 26:62 had been put with Ḥafṣ alone); wafi 189 يا عبادي الذين آمنوا (al-ʿAnkabūt 56)
    # wafi 188: «دعائى … في نوح، وفى آبائى … ملة آبائى إبراهيم فى يوسف» (the entry had reached every دعاء / آباء)
    ("ya_idafa", "دعائي"): {"slots": ["71:6:3", "12:38:3"]},
    # usul debt: the per-sūrah yāʾāt of 12-114 (wafi's lists at each sūrah's end) that no named entry holds: their case's rule
    ("ya_idafa", "ربي أحسن"): {"slots": ["12:43:3", "12:69:9", "12:96:14", "12:23:17", "12:36:8", "12:36:14", "12:80:30", "14:37:2", "15:49:2", "15:49:3", "15:89:2", "18:22:16", "18:38:7", "18:40:2", "18:42:18", "19:18:2", "19:45:2", "20:10:7", "20:12:1", "20:14:1", "26:12:3", "26:135:1", "26:188:2", "27:7:5", "28:29:15", "28:30:15", "28:34:11", "28:22:7", "28:37:3", "28:85:10", "36:25:1", "37:102:7", "37:102:11", "38:32:2", "39:13:2", "40:26:8", "40:30:5", "40:32:2", "44:19:6", "46:21:20", "59:16:13", "71:9:2", "72:25:10", "89:15:10", "89:16:9"]},
    ("ya_idafa", "ربي إني"): {"slots": ["12:37:15", "12:53:11", "12:98:5", "12:53:3", "12:100:21", "17:100:7", "19:47:6", "20:14:11", "20:39:22", "20:94:7", "21:29:4", "26:77:3", "26:86:2", "29:26:8", "34:50:13", "36:24:1", "38:35:12", "40:44:6"]},
    ("ya_idafa", "ءاتىني الكتب"): {"slots": ["19:30:5", "21:83:6", "21:105:11", "34:13:18", "38:41:8", "39:38:17", "67:28:4"]},
    ("ya_idafa", "ليبلوني أشكر"): {"slots": ["27:40:24", "12:108:3"]},
    ("ya_idafa", "ليحزنني أن"): {"slots": ["12:13:3", "20:125:4", "39:64:4", "46:17:6"]},
    ("ya_idafa", "مالي أدعوكم"): {"slots": ["40:41:3"]},
    # wafi 187: six places, named by sūrah (Yūsuf, Ṭāhā, al-Qaṣaṣ twice, al-Muʾminūn, Ghāfir); the skeleton folding had also
    # taken 21 other words with the same letters (usul_problems ya_idafa_lalli_wrong_places)
    ("ya_idafa", "لعلي"): {"slots": ["12:46:17", "20:10:10", "23:100:1", "28:29:18", "28:38:19", "40:36:7"]},
    ("ya_idafa", "بيتي (نوح)"): {"slots": ["71:28:7"]},
    ("ya_idafa", "شركائي"): {"slots": ["41:47:22", "19:5:5"]},
    # wafi 192: إن معي ربي سيهدين 26:62 is one of Ḥafṣ's eight, the first of al-Shuʿarāʾ; ونجني ومن معي 26:118 the second, opened by
    # Ḥafṣ and Warsh (thaw of 2026-12-07, usul_problems ya_idafa_maiya_shuara_misplaced)
    ("ya_idafa", "ولي نعجة"): {"slots": ["38:23:8", "14:22:15", "38:69:3", "18:67:5", "18:72:7", "18:75:8", "21:24:12", "28:34:8",
                                         "26:62:4"]},
    ("ya_idafa", "ومن معي من المؤمنين"): {"slots": ["26:118:7"]},
    ("ya_idafa", "يا عبادي الذين آمنوا"): {"slots": ["29:56:1", "39:53:2"]},
    # idah 162, wafi 356: Fuṣṣilat 50: the yāʾ is on 41:50:19, not on 41:50:18, which ya_idafa_places kept as the run's
    # first yāʾ-final word (usul_problems ya_idafa_fussilat_rabbi_on_ila)
    ("ya_idafa", "إلى ربي إن"): {"slots": ["41:50:19"]},
    # wafi 85: «كلمة أعجمي في سورة فصلت» (41:44:9 ءَا۬عۡجَمِيّٞ; the entry had reached al-Naḥl's أَعۡجَمِيّٞ 16:103, no istifhām);
    # wafi 101: al-Sūsī's تؤوي، تؤويه (33:51, 70:13; the entry was placed nowhere); wafi 153: the alif between two rāʾs «الثانية منهما
    # متطرفة مكسورة» (the entry had reached the marfūʿ and manṣūb القرار، الأبرار too)
    ("hamzatayn", "أعجمي"): {"slots": ["41:44:9"]},
    ("ibdal_sakin", "تؤوى"): {"slots": ["33:51:5", "70:13:3"]},
    ("imala", "الأبرار"): {"slots": ["3:193:20", "3:198:21", "38:62:10", "40:39:11", "83:18:4"]},
    # usul debt: listed entries outside 1-11 the anchor never placed (STATUS's list), at the places their pages name. wafi 146-147
    # تراءى «في شعرائه» (26:61); wafi 147 إناه «في الأحزاب» (33:53); wafi 154 Khallād's آتيك «فى موضعيه من سورة النمل» (27:39, 27:40) and
    # Hishām's آنية «في هل أتاك» (88:5); wafi 149 ذكراها «فى والنازعات» (79:43); wafi 195 «فما آتانى الله … فى النمل» (27:36); idah 90
    # أإنك لأنت يوسف (12:90); wafi 89 «أئنكم لتكفرون» فصلت (41:9); idah 157, 167 «قل يا عباد الذين آمنوا» الزمر 10 (39:10); wafi 136-137,
    # idah 133-134 «يس والقرآن» (36:1-2); idah 113-114 اللائي (al-Aḥzāb 4, al-Mujādilah 2, al-Ṭalāq 4 twice)
    ("imala", "تراءى"): {"slots": ["26:61:2"]},
    ("hamzatayn_kalimatayn_muttafiq", "جاء آل"): {"slots": ["15:61:2", "15:61:3", "54:41:2", "54:41:3"]},  # wafi 94
    ("imala", "سجى"): {"slots": ["93:2:3"]},  # wafi 144-145, budur 344
    ("imala", "تلاها"): {"slots": ["91:2:3", "91:6:3", "79:30:4"]},  # wafi 144-145, budur 336, 344
    ("imala", "من طغى"): {"slots": ["79:37:3"]},  # the ruʾūs count (budur 337, ghayth-1 182)
    ("imala", "زهرة الحياة الدنيا"): {"slots": ["20:131:12"]},
    ("imala", "إناه"): {"slots": ["33:53:16"]},
    ("imala", "آتيك"): {"slots": ["27:39:6", "27:40:8"]},
    ("imala", "آنية"): {"slots": ["88:5:4"]},
    ("imala", "ذكراها"): {"slots": ["79:43:4"]},
    ("ya_zaida", "فما آتاني الله"): {"slots": ["27:36:8"]},
    ("hamzatayn", "أعنك لأنت يوسف"): {"slots": ["12:90:2"]},
    ("hamzatayn", "أتنكم لتكفرون فصلت"): {"slots": ["41:9:2"]},
    ("waqf_rasm", "قل يا عباد الذين آمنوا"): {"slots": ["39:10:2"]},
    ("ya_zaida", "يا عباد الذين آمنوا (الزمر 10)"): {"slots": ["39:10:2"]},
    ("idgham_saghir", "يس والقرآن الحكيم"): {"slots": ["36:1:1", "36:2:1"]},
    ("hamz_mufrad", "التى"): {"slots": ["33:4:12", "58:2:12", "65:4:1", "65:4:12"]},
    ("hamz_waqf", "التى"): {"slots": ["33:4:12", "58:2:12", "65:4:1", "65:4:12"]},
    ("madd_hamz_mughayyar", "التى"): {"slots": ["33:4:12", "58:2:12", "65:4:1", "65:4:12"]},
    ("ya_zaida", "بالواد"): {"slots": ["89:9:5"]},
    ("ya_zaida", "الجوار"): {"slots": ["42:32:3", "50:41:4"]},
    ("ya_zaida", "يهدين"): {"slots": ["17:62:8", "18:24:12", "18:40:4", "18:66:8"]},
    ("ya_zaida", "إنه من يتق"): {"slots": ["12:90:16"]},
    ("ya_zaida", "كيدون"): {"slots": ["7:195:24"]},
    ("ya_zaida", "نذير"): {"slots": ["67:17:12", "37:56:5", "44:20:6", "44:21:5", "54:16:4", "54:18:6", "54:21:4", "54:30:4", "54:37:9",
                                      "54:39:3", "14:14:10", "50:14:9", "50:45:13", "36:23:15", "28:34:14", "22:44:11", "34:45:14",
                                      "35:26:7", "67:18:8"]},
    ("idgham_kabir", "إبراهيم بنيه"): {"slots": ["2:132:3", "2:132:4", "2:249:40", "2:249:41", "8:75:10", "8:75:11", "8:75:12", "33:6:8", "33:6:9", "33:6:10"]},
    # thaw of 2026-12-05 (third; usul_problems listed_sura3_unapplied): the imālah entries usul_tables now reads for any rāwī they
    # tilt, at the places their pages name. wafi 154: Ibn Dhakwān's khulf in حمارك (al-Baqarah), الحمار (al-Jumuʿah), «زكريا المحراب»
    # 3:37 and «تسوروا المحراب» 38:21 (the majrūr المحراب is the next entry's: imālah only, wafi 155); wafi 155: إكراههن (al-Nūr),
    # الإكرام (al-Raḥmān twice), عمران (3:33, 3:35, 66:12; not ٱلۡأَكۡرَمُ 96:3); wafi 154: al-Dūrī's أنصاري in Āl ʿImrān and al-Ṣaff,
    # the phrase's other words are its context (wafi 152: no imālah of the rāʾ's ʿāriḍ kasrah there); wafi 156: al-Sūsī's ترى before
    # المؤمنين / الملائكة (the rāʾ), not the next word; wafi 152-153, idah 140: Ḥamzah's taqlīl of القهار، البوار in the chapter of
    # the alif before a final majrūr rāʾ (idah 140 names 14:48 and 40:16; not the marfūʿ القهار nor ٱلۡقَاهِرُ 6:18, 6:61); wafi 154:
    # «سارعوا … الجوار» less two neighbours the skeleton took (بِإِذۡنِهِۦ مَا 42:51:17-18)
    ("imala", "حمارك"): {"slots": ["2:259:45", "62:5:9", "3:37:14", "38:21:7"]},
    ("imala", "إكراههن"): {"slots": ["24:33:46", "55:27:6", "55:78:6", "3:33:9", "3:35:4", "66:12:3"]},
    ("imala", "من أنصارى إلى الله"): {"slots": ["3:52:8", "61:14:14"]},
    ("imala", "ترى المؤمنين"): {"slots": ["39:75:1", "57:12:2"]},
    ("imala", "القهار"): {"jarr": True},
    ("imala", "سارعوا"): {"word_re": "(?!بإذنه$).*"},  # (آذانهم had matched بِإِذۡنِهِۦ مَا; it, آذاننا and البارى stay unplaced)
}
RESOLVING = {"prefix", "not_prefix", "jarr", "ayah_end", "slots", "nth", "surahs", "ayat", "word_re"}
# a second entry with the same first word (أحيا: with fāʾ, thumma or bare): the pin's other side
PINS_SECOND = {("imala", "أحيا"): {"not_prefix": "و",
                                   # (round 2: the forms with a pronoun, which the entry's bare word misses; wafi 144: al-Kisāʾī
                                   # alone where أحيا is not after a wāw)
                                   # (أَحۡيَاكُمۡ 22:66, written with its alif: thaw of 2026-12-07, usul_problems imala_ya_alif_spelling)
                                   "also": ["فأحيكم", "أحيهم", "أحياها", "فأحيا", "أحيكم"]},
                # wafi 145: al-Dūrī's «رؤياك، مثواى، محياى، مشكاة، هداى»: رؤياك 12:5, «أحسن مثواى» 12:23, ومحياي 6:162 of its places (the
                # bare مثوى is Ḥamzah's and al-Kisāʾī's, not this entry's; مشكاة 24:35 and هداى 2:38, 20:123 stay unplaced; thaw of 2026-12-05, third)
                ("imala", "رؤياك"): {"ayat": [[12, 5], [12, 23], [6, 162], [24, 35], [2, 38], [20, 123]]}}


# --- sūrah names -------------------------------------------------------------------------------

def _latin(s: str) -> str:
    s = unicodedata.normalize("NFKD", s)
    s = "".join(c for c in s if not unicodedata.combining(c)).lower()
    s = re.sub("[ʿʾ’‘'`]", "", s)
    s = re.sub(r"^(?:al|an|ash|at|ad|adh|ar|as|az)[- ]", "", s).replace("-", "").replace(" ", "")
    return s.replace("aw", "au").replace("ay", "ai").replace("dhdh", "dd")


@lru_cache(maxsize=1)
def _names() -> tuple[dict[str, int], dict[str, int]]:
    """({latin key: sūrah}, {Arabic skeleton: sūrah}) from KFGQPC's Ḥafṣ file (sora_name_en/_ar)."""
    import json

    from checks.kfgqpc import FILES, MIRROR
    lat, ar = {}, {}
    for a in json.loads((MIRROR / FILES["hafs"]).read_text(encoding="utf-8")):
        s = int(a["sora"])
        lat.setdefault(_latin(a["sora_name_en"]), s)
        k = skel(a["sora_name_ar"])
        ar.setdefault(k, s)
        if k.startswith("ل") and len(k) > 3:
            ar.setdefault(k[1:], s)  # (skel keeps the article's lām: النمل → لنمل)
    lat.update({"imran": 3, "alimran": 3, "yasin": 36, "taha": 20, "tauba": 9, "isra": 17, "nisa": 4})
    return lat, ar


NAME = re.compile(r"(?:(?:al|an|ash|at|ad|adh|ar|as|az)-)?[A-ZĀĪŪḤṢḌṬẒʿʾ][\wāīūḥṣḍṭẓʿʾ’-]*(?: ʿ?[A-Z][\wāīūḥṣḍṭẓʿʾ]*)?", re.U)


def surahs_named(note: str) -> dict[int, list[int]]:
    """{sūrah: [āyāt]} named in an English note: "al-Naml 27:43", "Ṣād 8 and al-Qamar 25", "al-Isrāʾ"."""
    lat, _ = _names()
    out: dict[int, list[int]] = {}
    for m in re.finditer(r"\b(\d{1,3}):(\d{1,3})\b", note):
        out.setdefault(int(m.group(1)), []).append(int(m.group(2)))
    for m in NAME.finditer(note):
        name = m.group(0)
        if name.lower().startswith(("al-", "an-", "ash-", "at-", "ad-", "ar-", "as-", "az-")) or name[:1] in "ĀṢṬẒḤ" or \
                _latin(name) in lat:
            k = _latin(name.split(" ")[0] if not name.startswith("Āl") else name)
            s = lat.get(k)
            if s is None:
                continue
            ay = re.match(r"\s*(\d{1,3})\b(?!:)", note[m.end():])
            out.setdefault(s, [])
            if ay:
                out[s].append(int(ay.group(1)))
    return out


def surah_in_brackets(text: str) -> tuple[set[int], str | None]:
    """(sūrahs named in brackets, the next word's skeleton for "(قبل X)")."""
    _, ar = _names()
    ss, nxt = set(), None
    for b in re.findall(r"\(([^)]*)\)", text):
        b = b.strip()
        if b.startswith("قبل"):
            nxt = skel(b[3:].split()[0]) if b[3:].split() else None
            continue
        for part in re.split("[،,و ]+(?=ال)|،|,", b):
            k = skel(part.strip())
            if k in ar:
                ss.add(ar[k])
            elif k.startswith("ل") and k[1:] in ar:
                ss.add(ar[k[1:]])
    return ss, nxt


# --- matching ----------------------------------------------------------------------------------

@lru_cache(maxsize=1)
def _index():
    h = words()
    order = list(h)
    sk = [skel(h[w]) for w in order]
    # a hamzah on a tatweel (شَيۡـًٔا، تَسۡـَٔلۡنِ): skel drops it, as it drops a hamzah on an alif (the book's مآرب، تسألن), but the
    # book writes it on a yāʾ or a wāw too (شيئا، مسئولا), which skel keeps: such a Ḥafṣ word has both skeletons
    alt = {i: ks for i, w in enumerate(order) if (ks := {k for k in hafs_skels(h[w]) if k != sk[i]})}
    by = defaultdict(list)
    for i, k in [*enumerate(sk), *((i, k) for i, ks in alt.items() for k in ks)]:
        by[k].append(i)
        if len(k) > 2 and k[0] in PREFIX:
            by[k[1:]].append(i)
            if len(k) > 3 and k[1] in PREFIX:
                by[k[2:]].append(i)
    by2 = defaultdict(list)  # first two letters, prefixes off: for joined/split phrases
    for i, k in enumerate(sk):
        for j in range(0, min(2, len(k) - 2) + 1):
            if j == 0 or all(c in PREFIX for c in k[:j]):
                by2[k[j:j + 2]].append((i, j))
    return order, sk, by, by2, alt


_TATWEEL_HAMZA = re.compile("\u0640[\u064b-\u0652\u0656-\u065e\u0670\u08f0-\u08f2]*\u0654")
def hafs_skels(w: str) -> set[str]:
    """The skeletons a book may write a Ḥafṣ word with, beside skel(w): a hamzah on a tatweel (شَيۡـًٔا، تَسۡـَٔلۡنِ) is dropped by
    skel, as a hamzah on an alif is (the book's مآرب، تسألن), but the book writes it on a yāʾ or a wāw too (شيئا، مسئولا), which skel
    keeps. (Other rasm differences, ٱلصَّلَوٰةَ against الصلاة or ءَالَ against آل, are not taken: as a skeleton they over-match,
    فَأَلۡقَىٰهَا = فألقه, وَوَقَىٰهُمۡ = وقهم; their entries are pinned from the page, PINS.)"""
    return {skel(_TATWEEL_HAMZA.sub("ء", w))}


def _same(book: str, hafs: str) -> bool:
    return book == hafs or (hafs[:1] in PREFIX and hafs[1:] == book) or (len(hafs) > 2 and all(c in PREFIX for c in hafs[:2]) and hafs[2:] == book)


def same(book: str, hafs: str, ya: bool = True) -> bool:
    """Equal skeletons, the Ḥafṣ word perhaps with a prefix; with `ya`, a final yāʾ in one and not
    the other is allowed (the Ḥafṣ text drops the yāʾāt al-zawāʾid the book writes: آتاني / ءَاتَىٰنِ)."""
    if not ya:
        return _same(book, hafs)
    return any(_same(b, f) for b in {book, book.rstrip("ي")} for f in {hafs, hafs.rstrip("ي")} if b and f)


def akey(w: str) -> str:
    """A key that keeps what a short skeleton loses: alifs (the dagger alif as one), the seat of an
    initial hamzah (إ ≠ أ), and ى ≠ ي. For words of three letters or fewer, where the skeleton alone
    matched hundreds of words (آلآن = لن, وال = ولا, أنى = أني, أنت in كنت)."""
    w = w.replace("\u0649\u0670", "\u0649").replace("\u0670", "ا").replace("ٱ", "ا").replace("آ", "ءا")
    w = re.sub("[\u064b-\u065f\u06d6-\u06ed\u0640]", "", w)
    m = re.match("([وف]?)(.*)", w)
    pre, rest = m.group(1), m.group(2)
    rest = re.sub("^[ءأ]", "أ", rest)
    rest = rest[:1] + re.sub("[أإؤئء]", "ء", rest[1:])
    return re.sub("[^\u0621-\u064a]", "", pre + rest)


def _short_same(book: str, hafs: str) -> bool:
    """Short words: the alif key equal, the Ḥafṣ word perhaps with a wāw or fāʾ (no other prefix)."""
    return book == hafs or (hafs[:1] in "وف" and hafs[1:] == book)


def _toks(phrase: str) -> list[str]:
    toks = [skel(t) for t in re.sub(r"\([^)]*\)", " ", phrase).split()]
    toks = [t for t in toks if t]
    while "ي" in toks[:-1]:  # the vocative يا is joined to its word in the Ḥafṣ text (يَٰعِبَادِ)
        i = toks.index("ي")
        toks[i: i + 2] = ["ي" + toks[i + 1]]
    return toks


def _key(w: str) -> tuple[int, ...]:
    return tuple(int(x) for x in w.split(":"))


def matches(phrase: str, ya: bool = True, strict: bool = False, joined: bool = False) -> list[list[str]]:
    """Every run of Ḥafṣ words the phrase matches, as word ids. With `strict`, a word of three
    letters or fewer must also match by its alif key (akey). With `joined`, failing a word-by-word
    match, the phrase's letters may run on over up to four Ḥafṣ words (وماكنت = وَمَا كُنتَ).
    The listed entries are anchored with both (resolve); `find` keeps neither, as before."""
    toks = _toks(phrase)
    if strict:  # the book's doubled yāʾ, Ḥafṣ's small yāʾ (النبيين / ٱلنَّبِيِّـۧنَ: skel drops U+06E7)
        toks = [t.replace("يي", "ي") if len(t) > 4 else t for t in toks]
    if not toks:
        return []
    order, sk, by, by2, alt = _index()
    out = []
    first = by.get(toks[0], []) + (by.get(toks[0].rstrip("ي"), []) + by.get(toks[0] + "ي", []) if ya else [])
    raw = [t for t in re.sub(r"\([^)]*\)", " ", phrase).split() if skel(t)]
    short = [strict and len(t) <= 3 and len(raw) == len(toks) for t in toks]  # (the vocative join changes the count)
    h = words()
    for i in sorted(set(first)):
        if all(i + j < len(sk) and any(same(t, k, ya) for k in {sk[i + j], *alt.get(i + j, ())}) for j, t in enumerate(toks)) and \
                all(not short[j] or any(_short_same(akey(raw[j]), hk) or (ya and _short_same(akey(raw[j]).rstrip("يى"), hk.rstrip("يى")))
                                        for hk in {akey(h[order[i + j]]), akey(_TATWEEL_HAMZA.sub("ء", h[order[i + j]]))})  # (شَيۡـًٔا = شيئا, مُتَّكَـٔٗا = متكا)
                    for j in range(len(toks))):
            out.append(order[i: i + len(toks)])
    if out or not joined:
        return out
    joined = "".join(toks)
    if len(joined) < 4:
        return []
    for i, j in by2.get(joined[:2], []):
        acc, n = sk[i][j:], 1
        while len(acc) < len(joined) and n < 4 and i + n < len(sk):
            acc += sk[i + n]
            n += 1
        if acc == joined or (ya and acc.rstrip("ي") == joined.rstrip("ي")):
            out.append(order[i: i + n])
    return out


def find(phrase: str, ya: bool = True) -> list[str]:
    """Word ids where the phrase starts. Brackets and the book's notes are left out. `ya=False`:
    no allowance for a final yāʾ (for words that aren't the yāʾāt)."""
    return sorted({m[0] for m in matches(phrase, ya)}, key=_key)


# --- one entry ---------------------------------------------------------------------------------

@lru_cache(maxsize=1)
def _ayah_ends() -> set[str]:
    last = {}
    for w in words():
        last[tuple(w.split(":")[:2])] = w
    return set(last.values())


def _count(note: str) -> int | None:
    n = {"both": 2, "two": 2, "three": 3, "four": 4, "five": 5, "six": 6, "seven": 7, "eight": 8, "nine": 9, "ten": 10}
    m = re.search(r"\b(both|two|three|four|five|six|seven|eight|nine|ten|\d+) places\b", note)
    return None if not m else int(m.group(1)) if m.group(1).isdigit() else n[m.group(1)]


def resolve(table: str, x: dict, second: bool = False) -> dict:
    """{places, anchor, unanchored, flag, candidates} for one listed entry."""
    ya = table in YA
    ws = [str(w) for w in x.get("words") or []]
    note = " ".join(str(x.get(k) or "") for k in ("note", "place"))
    pin = PINS.get((table, ws[0] if ws else ""), {})
    if second:
        pin = PINS_SECOND.get((table, ws[0] if ws else ""), pin)
    named = surahs_named(note) if not pin.get("ok") else {}
    if pin.get("surahs"):
        named = {s: [] for s in pin["surahs"]}
    if pin.get("ayat"):
        named = {}
        for s, a in pin["ayat"]:
            named.setdefault(s, []).append(a)
    hits: dict[str, list[list[str]]] = {}
    for w in ws + list(pin.get("also") or []):
        ms = matches(w, ya, strict=True, joined=True)
        br, nxt = surah_in_brackets(w)
        if br:
            ms = [m for m in ms if _key(m[0])[0] in br]
        if nxt:
            h, order = words(), list(words())
            pos = {k: i for i, k in enumerate(order)}
            ms = [m for m in ms if pos[m[-1]] + 1 < len(order) and same(nxt, skel(h[order[pos[m[-1]] + 1]]), False)]
        if named and not br:
            ms = [m for m in ms if _key(m[0])[0] in named and (not named[_key(m[0])[0]] or _key(m[0])[1] in named[_key(m[0])[0]])]
        h = words()
        if pin.get("prefix"):
            ms = [m for m in ms if skel(h[m[0]]).startswith(pin["prefix"])]
        if pin.get("not_prefix"):
            ms = [m for m in ms if not skel(h[m[0]]).startswith(pin["not_prefix"])]
        if pin.get("word_re"):  # the Ḥafṣ word without its marks (the skeleton drops a final alif: عليهما → عليهم)
            ms = [m for m in ms if re.fullmatch(pin["word_re"], re.sub("[\u064b-\u065f\u0670\u06d6-\u06ed]", "", h[m[0]]))]
        if pin.get("jarr"):
            ms = [m for m in ms if re.search("[\u0650\u064d][\u06d6-\u06ed]*$", h[m[-1]])]
        if pin.get("ayah_end"):
            ends = _ayah_ends()
            ms = [m for m in ms if m[-1] in ends]
        if pin.get("slots"):
            ms = [[p] for p in pin["slots"]]
        hits[w] = ms
    flags = []
    if pin.get("nth") or (re.search(r"\bthe first\b", note) and not pin.get("ok")):
        k = pin.get("nth", 1)
        for w in hits:
            hits[w] = sorted(hits[w], key=lambda m: _key(m[0]))[k - 1:k]
    also = set(pin.get("also") or [])
    found = [w for w, ms in hits.items() if ms and w not in also]
    hits_all = hits
    hits = {w: ms for w, ms in hits.items() if w not in also}
    # (also_slots: places of the entry's words in a spelling whose skeleton is another word's too, خَطَٰيَٰنَا = خَٰطِـِٔينَ)
    cands = sorted({p for ms in hits_all.values() for m in ms for p in m} | set(pin.get("also_slots") or []), key=_key)
    if pin.get("flag"):
        flags.append(pin["flag"])
    elif not pin.get("ok") and not RESOLVING & set(pin):
        if not found:
            flags.append("no Ḥafṣ words match (a description or a spelling the skeleton misses)")
        if CONDITION.search(note) and not (_count(note) and len(ws) == 1):
            flags.append(f"the note names a condition: {note.strip()[:120]}")
        n = _count(note)
        if n and len(ws) == 1 and len(hits[ws[0]]) != n:
            flags.append(f"the note counts {n} places, {len(hits[ws[0]])} match")
        bracketed = {"".join(_toks(w)) for w in ws if surah_in_brackets(w)[0]}
        both = [w for w in ws if not surah_in_brackets(w)[0] and "".join(_toks(w)) in bracketed]
        if both:
            flags.append(f"{both[0]}: listed with a sūrah in brackets and without")
        for w, ms in hits.items():
            if len(_toks(w)) == 1 and len(_toks(w)[0]) <= SHORT and len(ms) > MANY:
                flags.append(f"{w}: a short word matching {len(ms)} places")
    out = {"anchor": "all" if len(found) == len(hits) and hits else "some" if found else "none"}
    if out["anchor"] != "all":
        out["unanchored"] = [w for w, ms in hits.items() if not ms]
    if flags:
        out["flag"] = "; ".join(flags)
        out["candidates"] = cands
        out["places"] = []
    else:
        out["places"] = cands
    return out


def ya_idafa_places(places: list[str]) -> list[str]:
    """A yāʾ al-iḍāfah entry stores its places, not the words its quote names beside them: the first word of each run of anchored
    slots, ending in a yāʾ (what mushaf_data.usul_tables._ya_places reads). The neighbours (خلقنا for «خلقني», أنظر for «أرني
    أنظر», 213 stored in all) had been kept and ignored (usul_problems ya_idafa_misanchored_places_stored, 2026-12-02)."""
    from mushaf_data.spine import words
    w = words()
    order = list(w)
    prev = {s: order[i - 1] if i else None for i, s in enumerate(order)}
    pos = {s: i for i, s in enumerate(order)}
    end = re.compile("[\u064a\u0649][^\u0621-\u064a]*$")
    runs: list[list[str]] = []
    for p in sorted(set(places), key=lambda s: pos.get(s, 0)):
        if runs and prev.get(p) == runs[-1][-1]:
            runs[-1].append(p)
        else:
            runs.append([p])
    # the run's first word ending in a yāʾ: «قل لعبادي الذين آمنوا» anchors قُل first, and the yāʾ word had never been read (14:31,
    # 14:36, 20:41, 25:30, 61:6)
    out = [f for r in runs if (f := next((p for p in r if end.search(w.get(p, ""))), None))]
    # (an entry none of whose runs has such a word, «يا عبادي لا خوف» 43:68 whose yāʾ Ḥafṣ drops: each run's first word, the place the
    # engine cannot read yet; a lone run without the yāʾ beside others with it is a stray anchor, خَلَقۡنَآ for «خلقني»)
    return out or [r[0] for r in runs]


def anchor(table: dict, name: str | None = None) -> dict:
    """Adds `places`, `anchor` (and `unanchored`, `flag`, `candidates`) to each listed entry;
    returns counts. `name`: the table's name (the yāʾāt allow a final yāʾ)."""
    name = name or table.get("category", "")
    n = defaultdict(int)
    seen = set()
    for x in table.get("listed") or []:
        for k in ("places", "anchor", "unanchored", "flag", "candidates"):
            x.pop(k, None)
        first = str((x.get("words") or [""])[0])
        x.update(resolve(name, x, second=(name, first) in seen))
        if name == "ya_idafa" and x.get("places"):
            # a slot a pin names is a place as given, not a neighbour to prune: عِبَادِيٓ أَنِّيٓ 15:49:2-3, two yāʾāt side by side
            # (wafi 305), had lost the second (usul_problems ya_idafa_hijr_anni_unplaced, Eisa's thaw 2026-12-03)
            pin = (PINS_SECOND if (name, first) in seen else {}).get((name, first)) or PINS.get((name, first), {})
            kept = set(ya_idafa_places(x["places"])) | set(pin.get("slots") or [])
            x["places"] = [p for p in x["places"] if p in kept]
        seen.add((name, first))
        n[x["anchor"]] += 1
        n["flagged"] += bool(x.get("flag"))
    return dict(n)


def header(text: str) -> str:
    """A table file's leading comment lines (kept as they are when the file is rewritten)."""
    lines = text.splitlines(keepends=True)
    n = next((i for i, x in enumerate(lines) if not x.startswith("#")), len(lines))
    return "".join(lines[:n])


def dump(t: dict) -> str:
    """A table as data/usul writes it: block style, no aliases, keys in their order."""
    import yaml

    class NoAliases(yaml.SafeDumper):
        def ignore_aliases(self, data):
            return True
    return yaml.dump(t, Dumper=NoAliases, allow_unicode=True, sort_keys=False, width=140)


def write(usul_dir=None) -> list[str]:
    """Re-anchor every table with listed entries and rewrite it in place; returns the files whose text changed."""
    from mushaf_data import yamlio
    from mushaf_data.paths import DATA
    changed = []
    for f in sorted((usul_dir or DATA / "usul").glob("*.yaml")):
        text = f.read_text(encoding="utf-8")
        t = yamlio.safe_load(text)
        if not t.get("listed"):
            continue
        anchor(t, f.stem)
        new = header(text) + dump(t)
        if new != text:
            f.write_text(new, encoding="utf-8")
            changed.append(f.name)
    return changed


def main():
    from mushaf_data import yamlio

    from mushaf_data.paths import DATA
    ap = argparse.ArgumentParser()
    ap.add_argument("--show", action="store_true")
    ap.add_argument("--flags", action="store_true")
    ap.add_argument("--write", action="store_true", help="recompute the places in data/usul and rewrite the files")
    a = ap.parse_args()
    if a.write:
        changed = write()
        print("rewritten:", changed or "none (every table already anchored)")
        return
    tot = defaultdict(int)
    for f in sorted((DATA / "usul").glob("*.yaml")):
        t = yamlio.safe_load(f.read_text(encoding="utf-8"))
        if not t.get("listed"):
            continue
        c = anchor(t, f.stem)
        for k, v in c.items():
            tot[k] += v
        print(f.stem, c)
        for x in t["listed"]:
            if (a.show and x["anchor"] != "all") or (a.flags and x.get("flag")):
                print("   ", x["anchor"], x.get("words"), "|", x.get("flag", ""), "|", len(x.get("candidates") or x["places"]), x.get("cite"))
    print("all:", dict(tot))


if __name__ == "__main__":
    main()
