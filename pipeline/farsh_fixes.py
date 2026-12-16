"""The hand fixes of the farsh table, each read on its page: data, not logic (pipeline/farsh_books.py reads them).

- FORMS: rows "wherever it occurs" whose word takes forms the row's words cannot list: (book, page, key[, sūrah]) → regex.
- UNPIN: places a row's words fit that its page excludes: (book, page, key) → slots removed.
- PINS: rows whose words fit more than one place: (book, page, the row's words as keys) → slots.
- EXTRA: farsh an uṣūl chapter states and the farsh chapters don't repeat: whole rows with their quotes, kept in the
  private rows repo (pipeline/out/farsh/extra.yaml) and loaded here.
- NOTES: a remark written above a place's entry in data/farsh_books (the built file is never edited by hand).

Add an entry with its page in a comment; rebuild with `python3 -m pipeline.farsh_edits apply SURAH` (docs/extraction.md §2).
"""
import re
from pathlib import Path

from mushaf_core import yamlio

# Rows "wherever it occurs" whose word the book gives in every form (checked by hand): (book, page,
# the row's word) → the Ḥafṣ words it covers. idah 191: Yaʿqūb's يرجع in any form — opening with the
# tāʾ or the yāʾ, with a noun or a pronoun after it — when it is the return to Allah in the
# hereafter; otherwise all read it active, as Ḥafṣ, so the places are Ḥafṣ's passive ones.
# wafi 227-228: the kasr of the sīn in يحسب when it is a muḍāriʿ, wherever and in whatever form it comes (idah
# 219-220 for the Durrah): the mudāriʿ in any person, with any prefix or pronoun (تَحۡسَبَنَّ 3:169,
# لِتَحۡسَبُوهُ 3:78, يَحۡسَبُهُمُ 2:273); the past حَسِبۡتُمۡ is not it.
YAHSAB = re.compile("^(?:[وفأ]َ?|لِ)?[يت]َحۡسَب")
# wafi 251 (idah 212 for the Durrah): رسل with the pronoun of majesty, of those addressed or of the absent:
# رُسُل with نا، كم، هم and any prefix (بِرُسُلِنَا، لِرُسُلِهِمۡ), not أَرۡسَلۡنَا (2:119,
# 2:151 had taken idah 212's row) nor رُسُلِهِۦ. The rāʾ may carry the shaddah of a nūn assimilated into it (مِن رُّسُلِنَا
# 17:77, 43:45; batch 5, 2026-12-04: KFGQPC's al-Dūrī and al-Sūsī print رُّسۡلِنَا at 17:77).
RUSUL = re.compile("^(?:[وفبل][َِ])?رّ?ُسُل[َُِ](?:نَا|كُم|هُم|هِم)")
# the noun أُكُل with or without the article or a pronoun, never the verb أَكَلَ (5:3:17) nor the feminine pronoun's
# أُكُلَهَا (its own rows, wafi 223 / idah 210): idah 209-210 and wafi 224, below
UKUL = re.compile("^(?:[وف]َ)?(?:ٱلۡ)?أُكُل(?!َهَا|ُهَا|ِهَا)")
# wafi 243: Ibn Kathīr's tashdīd in every word the page lists: the dual اللذين is ٱلَّذَيۡنِ (41:29), not ٱلَّذِينَ
FORMS = {("idah", 191, "يرجع"): re.compile("^[وف]?[تي]ُرۡجَعُ"),
         # batch 3: wafi 223 (أكل with the feminine pronoun, wherever it occurs; its example 13:35) and idah 210's أكلها: the noun with
         # the feminine pronoun in any case ending (the rows' quoted words had kept them to 2:265); keyed by sūrah, as below
         **{(b, p, k, 13): re.compile("^(?:[وف]َ)?أُكُل[َُِ]هَا") for b, p, k in (("wafi", 223, "فتتكله"), ("idah", 210, "كله"))},
         # wafi 221: every muḍāriʿ of المضاعفة, active or passive, naming Hūd's (11:20 يُضَٰعَفُ), with a
         # pronoun or without (batch 2: the row had reached the active forms only)
         ("wafi", 221, "يضعف"): re.compile("^(?:[وف]َ)?يُضَٰع[َِ]ف"),
         ("wafi", 227, "يحسب"): YAHSAB, ("wafi", 228, "يحسب"): YAHSAB,
         ("idah", 219, "يحسب"): YAHSAB, ("idah", 220, "يحسب"): YAHSAB,
         ("wafi", 243, "للذين"): re.compile("^\u0671\u0644\u0651\u064e\u0630\u064e\u064a\u06e1\u0646"),  # ٱلَّذَيۡنِ
         # wafi 257: رأيت with the hamzah of the question and the tāʾ of the one addressed, with or without the kāf of
         # address (and with the fāʾ of conjunction): أَرَءَيۡتَ، أَرَءَيۡتَكُمۡ، أَفَرَءَيۡتُم, not رَأَيۡتَ (4:61)
         ("wafi", 257, "ريت"): re.compile("^أَ(?:فَ)?رَءَيۡت"),
         # wafi 202: واعدنا in all its places is the word with the alif (2:51, 7:142, 20:80), not وَعَدَ / أَعَدَّ
         ("wafi", 202, "وعدن"): re.compile("وَٰعَدۡ"),
         # idah 209: الأكل with the article is the noun ٱلۡأُكُلِ (13:4), not the verb أَكَلَ (5:3); idah 210
         # gives the forms with a pronoun or tanwīn
         # idah 210: the word in general, its examples 6:141, 13:4 and 34:16: the noun with or
         # without the article or a pronoun, not the feminine pronoun's أُكُلَهَا (its own row) (full-coverage pass, round 2;
         # al-Budūr 111 the same at 6:141: only Nāfiʿ and Ibn Kathīr make the kāf sākin)
         ("idah", 209, "لكل"): UKUL,
         # wafi 224: its row on الأكل is the noun too (the page's three examples are 6:141, 13:4 and 34:16);
         # without this form a rebuild of sūrah 5 gave the row the verb أَكَلَ at 5:3:17 (found 2026-12-05)
         ("wafi", 224, "لكل"): UKUL,
         # wafi 245 al-Kisāʾī's kasr in the plural محصنات, with or without the article (its row's word has no
         # dagger alif, the muṣḥaf's has); the first place, وَٱلۡمُحۡصَنَٰتُ مِنَ ٱلنِّسَآءِ 4:24, is the page's own exception (its
         # "here" row); al-Budūr 78 (al-Nisāʾ) and 89 (both of al-Māʾidah 5:5) the same
         ("wafi", 245, "محصنتغيرمسفحت"): re.compile("مُحۡصَنَٰت"),

         # wafi 245: the imperative of السؤال after a wāw or a fāʾ: every such imperative (وَسۡـَٔلۡهُمۡ 7:163 too); round 2
         ("wafi", 245, "وسلوللهمنفضله"): re.compile("^[\u0648\u0641]\u064e\u0633\u06e1\u0640\u064e\u0654\u0644"),
         # idah 120-121 (the Durrah's naql chapter): Khalaf's naql in the same imperatives, wherever and however they come, after a wāw or a fāʾ,
         # Abū Jaʿfar and Yaʿqūb on their aṣl without it; the EXTRA rows (the farsh had given Khalaf his aṣl's hamz; batch 2 audit)
         ("idah", 121, "وسل"): re.compile("^[\u0648\u0641]\u064e\u0633\u06e1\u0640\u064e\u0654\u0644"),
         ("idah", 120, "وسل"): re.compile("^[\u0648\u0641]\u064e\u0633\u06e1\u0640\u064e\u0654\u0644"),
         # wafi 204: النبيء singular, sound masculine plural or broken plural (the page lists النبي، نبي، نبيا، النبيون،
         # النبيين، الأنبياء، أنبياء): every form of the word (it had missed 2:136, 2:247, 2:248, 3:39, 3:84,
         # 5:44, where KFGQPC's Qālūn and Warsh print the hamzah); round 2
         ("wafi", 204, 'لنبي'): re.compile("ن[\u064b-\u0652]*ب\u0650ي[\u064b-\u0650]*\u0651|أ[\u064b-\u0652\u06e2]*ن[\u064b-\u0652\u06e2]*ب[\u064b-\u0652]*ي[\u064b-\u0652]*ا\u0653?ء"),  # (بِيّ: not the verb نُبَيِّنُ)
         **{(b, pg, k): RUSUL for b, pg in (("wafi", 251), ("idah", 212)) for k in ("رسلن", "رسلكم", "رسلهم")},
         # wafi 207 ميكال wherever it comes: Ḥafṣ's وَمِيكَىٰلَ (2:98), whose key keeps the yāʾ the book's lacks
         ("wafi", 207, "ميكل"): re.compile("مِيكَىٰل"),
         # wafi 210 Hishām's إبراهيم in every place of al-Baqarah, Ibn Dhakwān's two wujūh in all of al-Baqarah's:
         # al-Baqarah writes إِبۡرَٰهِـۧمَ (its key has no yāʾ); keyed by sūrah, so the other sūrahs'
         # rows on the page keep their own anchoring (PINS for al-Nisāʾ and al-Anʿām)
         ("wafi", 210, "برهيم", 2): re.compile("إِبۡرَٰهِـۧم"),
         # wafi 201 the ishmām of قيل: in verbs only, never in nouns (the page's examples are 4:122 and وَقِيلِهِۦ):
         # the verb قِيلَ / وَقِيلَ, not the noun قِيلٗا (4:122) or وَقِيلِهِۦ; al-Īḍāḥ's rows (idah 189-190) the same
         **{(b, pg, "قيل"): re.compile("^(?:[وف]َ)?قِيلَ") for b, pg in (("wafi", 201), ("idah", 189), ("idah", 190))},
         # wafi 247 Ḥamzah's and al-Kisāʾī's ishmām of every sākin ṣād before a dāl (three examples on the page,
         # the row's words only ومن أصدق): every sākin ṣād directly before a dāl, in any word
         ("wafi", 247, "ومنصدق"): re.compile("صۡ[ۖ-ۭ]*د"),
         # 2026-12-02 (batch 1 had 38 more FORMS here: نعم, غيره, أذن / الأذن, يأمركم and its sisters, هو / هي, رضوان, تمسوهن,
         # أنا, لا خوف. The code reaches each word's own form since (`_form_ok`, `_pattern`, the article; tests
         # test_farsh_placement), and taking them out changes no place of 1-9: they are gone.) What is left names a class
         # of words the row's words can't spell:
         # idah 208 Abū Jaʿfar's ḍamm in العسر and اليسر, which idah 46 extends to the indefinite (2:280): in al-Tawbah
         # ٱلۡعُسۡرَةِ (9:117); keyed by sūrah, so al-Baqarah's table (2:280 عُسۡرَةٖ, a place it misses) is left as reviewed
         ("idah", 208, "لعسر", 9): re.compile("عُسۡر(?!َىٰ)"),
         # wafi 206: every muḍāriʿ of ينزل with ḍamm on its first letter, the passive too: in al-Tawbah also the passive تُنَزَّلَ
         # (9:64); keyed by sūrah, as above. Āl ʿImrān and al-Nisāʾ too (full-coverage pass, 2026-12-02): the page names
         # 3:93 and 4:153, the tāʾ forms the row's word missed;
         # their entries were spliced into data/farsh_books 003 / 004 alone (a rebuild of 1-6 brings the changes STATUS lists for review)
         **{("wafi", 206, "ينزل", s): re.compile("^(?:[\u0648\u0641]\u064e)?[\u064a\u062a\u0646]\u064f\u0646\u064e\u0632\u0651[\u064e\u0650]\u0644")
            for s in (3, 4, 9)},
         # wafi 342-343: the word ٱلَّٰٓـِٔي in the four places the page lists (33:4, 58:2, 65:4 twice); its key
         # (لي / ولي) had also found إِلَى، أَوۡلَىٰ، أَوۡلِيَآءَ in every sūrah (triage 18-114)
         **{("wafi", p, "للي"): re.compile("ٱلَّٰٓـِٔي") for p in (342, 343)},
         # triage 18-23: idah 196 names al-Ḥajj's singular among Abū Jaʿfar's places (22:52), which the plural's key misses;
         # keyed by sūrah, so the other sūrahs keep the row's own anchoring
         ("idah", 196, "لمني", 22): re.compile("^\u0623\u064f\u0645\u06e1\u0646\u0650"),
         # triage 68-114: wafi 217's Ibn Kathīr naql in قرآن in any form, with a pronoun too (the page's own example is
         # al-Qiyāmah's): both places 75:17-18, whose case endings differ from the forms the row's word can list
         ("wafi", 217, "قرن", 75): re.compile("^(?:[وف]َ)?قُرۡءَان"),
         # triage 24-33: wafi 206 names al-Shuʿarāʾ's nūn form (26:4) among its examples; the row's key reaches only the
         # yāʾ forms, so al-Shuʿarāʾ is keyed to the same pattern as above (its only match there is 26:4:3)
         # triage 24-33: wafi 251 Nāfiʿ's iskān in أذن in every form, the dual named (31:7, Ḥafṣ أُذُنَيۡهِ, whose key the row's misses)
         ("wafi", 251, "ولذنبلذن", 31): re.compile("أُذُن"),
         ("idah", 209, "لذن", 31): re.compile("أُذُن"),  # idah 209 the Durrah's ḍamm in the word wherever and however it comes
         ("wafi", 206, "ينزل", 26): re.compile("^(?:[وف]َ)?[يتن]ُنَزّ[َِ]ل"),
         # triage 34-46: the same wafi 217 row in Fuṣṣilat: its three places (41:3, 41:44 قُرۡءَانًا; 41:26 with the article),
         # whose case endings differ (the forms_differ note); and wafi 266's مكانتكم in all the Qurʾān, whose own example
         # is Yāsīn's مَكَانَتِهِمۡ (36:67), a pronoun the row's word cannot spell
         ("wafi", 217, "قرن", 41): re.compile("قُرۡءَان"),
         ("wafi", 266, "عليمكنتكم", 36): re.compile("مَكَانَت"),
         # triage 34-46: wafi 239 / idah 227's verb of death in al-Ṣāffāt is its two places 37:16 and 37:53 (the
         # forms_differ note counted 37:171's noun, which UNPIN removes)
         **{(b, p, "متن", 37): re.compile("مِتۡنَا") for b, p in (("wafi", 239), ("idah", 227))},
         # sūrahs 34-55 (2026-12-06): wafi 201 names وجيء بالنبيين (39:69) for Hishām's and al-Kisāʾī's ishmām; Ḥafṣ
         # writes وَجِاْيٓءَ, an alif the row's key جي lacks (al-Fajr's 89:23 is the same word)
         ("wafi", 201, "جي", 39): re.compile("جِاْيٓء"),
         # sūrahs 56-114 (2026-12-06): the same page names وجيء يومئذ بجهنم (89:23) too
         ("wafi", 201, "جي", 89): re.compile("جِاْيٓء"),
         # KFGQPC triage 18-25 (2026-12-06): wafi 233 زكريا «في جميع مواضعه»; Maryam's vocative يَٰزَكَرِيَّآ (19:7) has a
         # prefix the row's key misses (19:2 as before)
         ("wafi", 233, "زكري", 19): re.compile("زَكَرِيَّآ"),
         # finish 18-114 (2026-12-07): wafi 238 Ibn Kathīr's كائن «حيث أتى … واوا كما هنا أو فا», and idah 112 lists both
         # of al-Ḥajj's places (22:45, 22:48); the row's key وكين missed فَكَأَيِّن 22:45
         **{(b, p, "وكين", 22): re.compile("^[وف]َكَأَيِّن") for b, p in (("wafi", 238), ("idah", 112))},
         # wafi 239 / idah 227's متم «حيث وقعت»: al-Muʾminūn's مِتُّمۡ 23:35 was missed (its مِتۡنَا 23:82 is the متن row)
         **{(b, p, "متم", 23): re.compile("^مِتُّمۡ") for b, p in (("wafi", 239), ("idah", 227))}}

# Places a row's words fit that its page excludes, removed by hand (book, page, the row's key) → slots:
# wafi 204's النبيء (with its plural and النبوة) is not نَبَإِي (6:34, the noun نبأ: KFGQPC's Qālūn and Warsh print it
# as Ḥafṣ's letters); the bare key نبي matched it.
UNPIN = {("wafi", 204, "لنبي"): {"6:34:21"},
         # wafi 245 excepts the first المحصنات (وَٱلۡمُحۡصَنَٰتُ مِنَ ٱلنِّسَآءِ 4:24) from al-Kisāʾī's kasr; its own "here" row places it
         ("wafi", 245, "محصنتغيرمسفحت"): {"4:24:1"},
         # batch 3 (2026-12-02): wafi 239 / idah 227's مِتُّم، مِتۡنَا، مِتُّ (the verb of death, wherever it occurs) reached لُمۡتُنَّنِي 12:32:4 (the
         # verb of blame, لام يلوم), whose mīm no page names; KFGQPC's eight print it as Ḥafṣ
         **{(b, p, k): {"12:32:4"} for b, p in (("wafi", 239), ("idah", 227)) for k in ("مت", "متم")},
         # (the key متن's set, with 12:32:4, is triage 34-46's entry below)
         # batch 3: wafi 224's أكله (Abū ʿAmr ḍamm) is the word without the feminine pronoun; أُكُلُهَا 13:35 is wafi 223's أكلها
         # (ahl samā iskān), which KFGQPC's Dūrī and Sūsī and al-Budūr 171 confirm
         ("wafi", 224, "مختلفكله"): {"13:35:10"},
         # batch 4 (2026-12-03): the الميت / ميت rows (wafi 232, wherever it occurs; idah 204 Yaʿqūb, idah 205 Abū Jaʿfar and Yaʿqūb)
         # reached وَمَا هُوَ بِمَيِّتٖ 14:17:12; wafi 232 excepts it by name (one who has not died: all read the shaddah).
         # One entry per key: the three sets, with 14:17:12, are the entries below (idah 205 ميت; wafi 232 and idah 204 لميت)
         # triage 47-67: idah 204 says Yaʿqūb's shaddah is in الميت with the article and his ميت without it is بلد ميت
         # (7:57, 35:9); the rows "wherever it occurs" (idah 204, 205) had reached مَيۡتٗا of al-Ḥujurāt and Qāf (49:12, 50:11),
         # which idah 203-205 list by name (Abū Jaʿfar at both, Ruways at al-Ḥujurāt, Yaʿqūb's takhfīf at Qāf); the
         # لميت keys' two slots are in the entries below (triage 34-46's)
         # idah 205's summary of Abū Jaʿfar's ميتا (OCR مينا, corrected in triage 24-33) names al-Anʿām's place (6:122:3)
         # again; idah 203 gives his tashdīd there by its own row, so the summary row is not placed there a second time
         ("idah", 205, "ميت"): {"6:122:3", "14:17:12", "49:12:24", "50:11:6", "39:30:2"},  # 39:30: idah 205, all agree on what has not died (34-55)
        # batch 5 (2026-12-04): wafi 272's مسخرات in al-Naḥl (the four nouns, here and in al-Naḥl) is 16:12,
        # not مُسَخَّرَٰتٖ فِي جَوِّ ٱلسَّمَآءِ 16:79 (the writer's note, k957)
        ("wafi", 272, "مسخرت"): {"16:79:5"},
        # batch 5: wafi 286 عما يشركون, two places in al-Naḥl: 16:1 and 16:3,
        # not بِرَبِّهِمۡ يُشۡرِكُونَ 16:54 (al-Budūr's reader found no sentence for it, budur 178 names the two)
        ("wafi", 286, "عميشركون"): {"16:54:10"},
        # triage 18-23 (2026-12-06): wafi 318's ولدا in Maryam is the four places it names (19:77, 88, 91, 92; idah 308
        # the same, with 43:81 the fifth, its own row); its words also reach وُلِدَ 19:15 and وَلَدٖ 19:35, which it does not name
        ("wafi", 318, "ولد"): {"19:15:4", "19:35:7"},
        # triage 18-23: wafi 240 excepts al-Anbiyāʾ's place (21:103) from Nāfiʿ's ḍamm of يحزن: he reads it as the
        # others (Ḥafṣ), so neither general row of the page speaks there
        ("wafi", 240, "يحزن"): {"21:103:2"},
        # triage 34-46 (2026-12-06): wafi 239 / idah 227's متنا (the verb of death) also reached كَلِمَتُنَا 37:171 and
        # أَمَتَّنَا 40:11 (form IV, the verb of causing death), neither of which the pages name; the set keeps 12:32:4 above
        **{(b, p, "متن"): {"12:32:4", "37:171:3", "40:11:3"} for b, p in (("wafi", 239), ("idah", 227))},
        # triage 34-46: the rows on الميت with the article (wafi 232; idah 204 Yaʿqūb; idah 205 Abū Jaʿfar and Yaʿqūb, its key
        # لميت) reached the indefinite ميت: Fāṭir's 35:9 and al-Zukhruf's 43:11, which the same pages give by their own rows
        # (wafi 232's listed row; idah 204-205: Yaʿqūb's takhfīf, Abū Jaʿfar's tashdīd), and 39:30, which wafi 232 names
        # among what has not died (every reader of the seven: tashdīd); the sets keep 14:17:12 above
        ("wafi", 232, "لميت"): {"14:17:12", "35:9:10", "39:30:2"},
        ("idah", 204, "لميت"): {"14:17:12", "35:9:10", "43:11:10", "49:12:24", "50:11:6", "39:30:2", "25:49:4"},  # 49:12, 50:11: triage 47-67; 39:30 (34-55); 25:49 (budur fix 18-36: idah 205 Yaʿqūb's takhfīf in ميتا of al-Furqān)
        ("idah", 205, "لميت"): {"35:9:10", "43:11:10", "49:12:24", "50:11:6", "39:30:2", "25:49:4"},  # 39:30 (34-55); 25:49 (budur fix 18-36)
        # sūrahs 34-55 (2026-12-06): wafi 301's four words هاد واق وال باق (Ibn Kathīr's waqf yāʾ) are not فَوَاقٖ 38:15
        # (wafi 352, its own ḍamm row); idah 280's قال سلام (Khalaf) is the second word of 51:25 (51:25:7), not the
        # first سَلَٰمٗا; idah 337's من رجز أليم is 34:5 and 45:11, not بِعَذَابٍ أَلِيمٖ 45:8
        ("wafi", 301, "منللهمنوق"): {"38:15:10"},
        ("idah", 280, "قلسلم"): {"51:25:5"},
        ("idah", 337, "منرجزليم"): {"45:8:14"}}

# Rows whose words fit more than one place, placed by hand from the quote (book, page, the row's
# words as keys) → slots: wafi 211's أم يقولون is 2:140 (not أَمۡ تَقُولُونَ عَلَى 2:80);
# wafi 216's ليس البر is 2:177 (2:189's وَلَيۡسَ ٱلۡبِرُّ بِأَن has no ikhtilāf); wafi 240 names
# both ولا يحسبن, 3:178 and 3:180 (the row names the first only).
PINS = {("wafi", 211, ("م", "يقولون")): ["2:140:2"],
        # batch 3 (2026-12-02): حاش لله, both places in the sūrah (wafi 295; idah 284: āyāt 31 and 51); al-Raʿd's
        # repeated istifhām for the Durrah (EXTRA, idah 94), the pair's first and second word
        ("wafi", 295, ("حش", "لله")): ["12:31:23", "12:51:10"],
        ("idah", 284, ("حش", "لله")): ["12:31:23", "12:51:10"],
        ("idah", 94, ("ذ",)): ["13:5:5", "17:49:2", "17:98:7", "23:82:2", "27:67:4", "32:10:2", "37:16:1", "37:53:1", "56:47:3", "79:11:1"],
        ("idah", 94, ("ن",)): ["13:5:8", "17:49:6", "17:98:11", "23:82:7", "27:67:8", "32:10:6", "37:16:6", "37:53:6", "56:47:8", "79:10:2"],
        ("idah", 94, ("نكم",)): ["29:28:5", "29:29:1"],
        ("idah", 90, ("نك",)): ["12:90:2"],
        # batch 2 (2026-12-02), rows whose word Ḥafṣ spells otherwise: wafi 265's ليضلون with its site in Yūnus
        # (رَبَّنَا لِيُضِلُّواْ 10:88); wafi 287's تتلو (Ḥafṣ تَبۡلُواْ 10:30); wafi 291's تسألن
        # (تَسۡـَٔلۡنِ 11:46); idah 282's عما تعملون at the sūrah's end (11:123; its al-Naml site waits for sūrah 27)
        ("wafi", 265, ("ون", "كثير", "ليضلون")): ["6:119:22", "10:88:14"],
        ("wafi", 287, ("هنلك", "تتلو", "كل", "نفس")): ["10:30:2"],
        ("wafi", 291, ("فل", "تسلن", "مليس", "لك", "به", "علم")): ["11:46:12"],
        ("idah", 282, ("عم", "تعملون")): ["11:123:16", "27:93:11"],  # al-Naml's end (settle 18-33: it had taken 27:84, 27:90)
        # wafi 264's كلمت, both in Yūnus (10:33 and 10:96, whose words are حَقَّتۡ عَلَيۡهِمۡ كَلِمَتُ; its Ghāfir site
        # waits for sūrah 40)
        ("wafi", 264, ("حقت", "كلمت", "ربك")): ["10:33:3", "10:96:5"],
        # wafi 274's سحار, here and in Yūnus, is 7:112 and 10:79 (Ḥafṣ بِكُلِّ سَٰحِرٍ عَلِيمٖ), not 10:2 لَسَٰحِرٞ, which is wafi 285's
        # own row (10:2; 10:76 is لَسِحۡرٞ, another word)
        ("wafi", 274, ("بكل", "سحر", "عليم")): ["7:112:3", "10:79:5"],
        ("wafi", 285, ("لسحر", "مبين")): ["10:2:25"],
        # idah 282 لما in its four places (Khalaf; Yaʿqūb the same four): Hūd 11:111, al-Ṭāriq, Yāsīn, al-Zukhruf; in Hūd the one
        # لَّمَّا of 11:111 (it had taken every لما and كلما of the sūrah); the other three wait for their sūrahs
        ("idah", 282, ("لم",)): ["11:111:3", "36:32:3", "43:35:5", "86:4:4"],  # budur fix 37-114: it had taken every لما of al-Zukhruf
        # idah 276 يهدي of āyah 35 (the readings of the hāʾ and the dāl): أَمَّن لَّا يَهِدِّيٓ 10:35:22, not the āyah's other يهدي
        ("idah", 276, ("يهدي",)): ["10:35:22"],
        # wafi 271 (a shaddah on the nūn and naṣb on لعنة): the reading is of both words, أَن and لَعۡنَةُ (7:44); round 2 (the text had
        # been flagged `wanted`: the shaddah on أن)
        ("wafi", 271, ('ن', 'لعنة', 'لله', 'علي', 'لظلمين')): ["7:44:24", "7:44:25"],
        ("idah", 259, ("ن", "لعنة")): ["7:44:24", "7:44:25"],  # al-Īḍāḥ's rows of the same reading (idah 259)
        ("wafi", 216, ("ليس", "لبر")): ["2:177:2"],
        ("wafi", 240, ("ول", "يحسبن", "لذين", "كفرو")): ["3:178:2", "3:180:2"],
        # 2026-11-28, each from its quote, read on the page:
        # wafi 202 ولا يقبل منها شفاعة, the first (the page excludes the second, whose words go on to عدل) → 2:48, not 2:123
        ("wafi", 202, ("يقبل", "منه")): ["2:48:10"],
        # wafi 211 Ibn ʿĀmir's فأمتعه without the shaddah: 2:126 فَأُمَتِّعُهُۥ
        ("wafi", 211, ("فمتعه",)): ["2:126:22"],
        # wafi 208 كن فيكون, each place named by its neighbours: al-Baqarah 2:117; Āl ʿImrān
        # the sūrah's first (3:47, not 3:59); Maryam 19:35;
        # Ghāfir 40:68. Each row keeps its own sūrah's place.
        ("wafi", 208, ("كن", "فيكون")): ["2:117:11", "3:47:23", "19:35:16", "40:68:12"],
        # wafi 232 وضعت (no pronoun): 3:36 بِمَا وَضَعَتۡ, not وَضَعَتۡهَا / وَضَعۡتُهَآ
        ("wafi", 232, ("وضعت",)): ["3:36:11"],
        # wafi 233 أن الله, the one after فنادته → 3:39 (3:45 is إن in Ḥafṣ)
        ("wafi", 233, ("ن", "لله", "يبشرك")): ["3:39:8"],
        # Sūrahs 4-6 (2026-11-28), each from its quote, read on the page. A dict pins by the row's own
        # word (two rows with the same words, each about one of them). The book's words in the
        # variant (فتثبتوا، توتيه) or OCR'd (شنتان، الطعون) don't find Ḥafṣ's:
        # wafi 247-248: the word twice in 4:94 (the book writes the other reading), and al-Ḥujurāt's
        ("wafi", 247, ("ذ", "ضربتم", "في", "سبيل", "لله", "فتثبتو")): ["4:94:9"],
        ("wafi", 248, ("ذ", "ضربتم", "في", "سبيل", "لله", "فتثبتو")): ["4:94:9"],
        ("wafi", 247, ("فمن", "لله", "عليكم", "فتثبتو")): ["4:94:33"],
        ("wafi", 248, ("فمن", "لله", "عليكم", "فتثبتو")): ["4:94:33"],
        ("wafi", 247, ("فسق", "بنب", "فتثبتو")): ["49:6:8"],
        ("wafi", 248, ("فسق", "بنب", "فتثبتو")): ["49:6:8"],
        ("wafi", 248, ("فسوف", "توتيه", "جر", "عظيم")): ["4:114:24"],  # فسوف نؤتيه أجرا عظيما
        # wafi 250: Ḥafṣ's yāʾ in 4:152 and Ḥamzah's in 4:162
        ("wafi", 250, ("ولك", "سوف", "يتيهم", "جورهم")): ["4:152:12"],
        ("wafi", 250, ("ولك", "سيتيهم", "جر", "عظيم")): ["4:162:24"],
        # idah 231 فلأمه, both in āyah 11: both of 4:11
        ("idah", 231, ("فلمه",)): ["4:11:41", "4:11:47"],
        # idah 236 والكتاب الذي أنزل (āyah 136): the second (4:136:9 is نَزَّلَ, its own row)
        ("idah", 236, ("ولكتب", "لذي", "نزل")): {"أَنزَلَ": ["4:136:14"], "نَزَّلَ": ["4:136:9"]},
        # wafi 243 فلأمه in this sūrah, with the third and the sixth: both of 4:11
        ("wafi", 243, ("فلمه", "لثلث", "فلمه", "لسدس")): ["4:11:41", "4:11:47"],
        # wafi 263 ثمره, two places here and Yāsīn's: ثَمَرِهِۦ, not the أَثۡمَرَ after it
        ("wafi", 263, ("ثمره",)): ["6:99:35", "6:141:19", "36:35:3"],
        # wafi 252 the lām of وليحكم and idah 240's (āyah 47): وَلۡيَحۡكُمۡ أَهۡلُ ٱلۡإِنجِيلِ (5:47:1, not يحكم)
        ("wafi", 252, ("وليحكم",)): ["5:47:1"], ("idah", 240, ("وليحكم",)): ["5:47:1"],
        # wafi 253 والكفار after the people given the Book before you: 5:57
        ("wafi", 253, ("ولكفر",)): ["5:57:17"],
        # wafi 254 الأوليان: ٱلۡأَوۡلَيَٰنِ 5:107 (the key had found أولياء)
        ("wafi", 254, ("لولين",)): ["5:107:14"],
        # idah 239 شنآن, both places (āyāt 2 and 8; OCR شنتان); the āyah picks each row's
        ("idah", 239, ("شنتن",)): ["5:2:29", "5:8:11"],
        # idah 240 وعبد الطاغوت (āyah 60; OCR الطعون)
        ("idah", 240, ("وعبد", "لطعون")): {"عبد": ["5:60:19"], "الطعون": ["5:60:20"]},
        # wafi 256 وللدار الآخرة (one lām dropped from وللدار, the tāʾ of الآخرة in the genitive)
        ("wafi", 256, ("ولدر", "لخرة")): {"ولدار": ["6:32:7"], "الآخرة": ["6:32:8"]},
        ("wafi", 258, ("يقض", "لحق")): ["6:57:18"],  # يقض الحق, which becomes يقص
        ("wafi", 263, ("فمستقر",)): ["6:98:7"],  # فمستقر ومستودع (6:67 مستقر has no fāʾ)
        ("wafi", 264, ("وقد", "فصل")): ["6:119:11"],  # وقد فصل لكم (6:98 has فصلنا)
        # idah 205 Yaʿqūb's tashdīd of ميتا in al-Anʿām's place (and Ruways's in al-Ḥujurāt's)
        # (triage 47-67: by the row's word, so the summary's ميتا, listed in al-Ḥujurāt and Qāf, takes 49:12 and 50:11, and
        # its ميت المنكر, which idah 204 says is بلد ميت (7:57, 35:9), takes neither; al-Anʿām's place as before)
        # (Abū Jaʿfar's summary row of ميتا, idah 205, is pinned outside al-Anʿām only: his tashdīd there is idah 203's
        # row, and UNPIN (idah 205, ميت) keeps the summary from giving it a second time there)
        ("idah", 205, ("ميت",)): {"ميت": ["6:122:3"], "ميتا": ["49:12:24", "50:11:6"],
                                  "مَيّتا": ["6:122:3", "49:12:24"]},
        # wafi 247 the فتيلا after متاع الدنيا قليل: 4:77 تُظۡلَمُونَ (4:49's يُظۡلَمُونَ فَتِيلًا is all yāʾ)
        ("wafi", 247, ("ول", "يظلمون", "فتيل")): ["4:77:47"],
        # wafi 251's rows for every place quoting one place: السحت (5:42, and 5:62, 5:63), الأذن
        # (both words of 5:45); their other sūrahs' places come by `recurs` as before
        ("wafi", 251, ("كلون", "للسحت")): ["5:42:4", "5:62:9", "5:63:9"],
        ("wafi", 251, ("ولذن", "بلذن")): ["5:45:11", "5:45:12"],
        # wafi 266 Ḥafṣ's yāʾ in the four verbs: the places where Ḥafṣ reads yāʾ (6:22 is نَحۡشُرُهُمۡ)
        ("wafi", 266, ("ويوم", "نحشرهم", "جميع", "ي", "معشر", "لجن")): ["6:128:2"],
        ("wafi", 266, ("ويوم", "نحشرهم", "كن", "لم", "يلبثو")): ["10:45:2"],
        ("wafi", 266, ("ويوم", "نحشرهم", "جميع", "ثم", "نقول")): ["34:40:2"],
        # wafi 266 من تكون له عاقبة الدار "here and in al-Qaṣaṣ": 6:135 and 28:37 only (the sites had taken every
        # تكون of al-Qaṣaṣ; settle 18-33)
        ("wafi", 266, ("ومن", "تكون", "له", "عقبة", "لدر")): ["6:135:11", "28:37:11"],        # idah 195 Yaʿqūb's full vowel on the hamzah of بارئكم, both places of āyah 54 (OCR بَارِيكُمْ, whose
        # key keeps a yāʾ Ḥafṣ's بَارِئِكُمۡ lacks; 2026-12-01, the footnote pilot)
        ("idah", 195, ("بريكم",)): ["2:54:13", "2:54:20"],
        # wafi 235 Nāfiʿ's طائرا in both places (Āl ʿImrān 49 and al-ʿUqūd): al-Māʾidah's row (added by hand from
        # the page, 2026-12-01) is the second word, طَيۡرَۢا 5:110:37, not ٱلطَّيۡرِ before it
        ("wafi", 235, ("طير",)): ["5:110:37"],
        # Sūrahs 7-9 (2026-12-02), each from its quote, read on the page:
        # wafi 273 أو أمن (Ḥafṣ's one word أَوَأَمِنَ), wafi 274 أنجاكم (Ibn ʿĀmir's word for أَنجَيۡنَٰكُم)
        ("wafi", 273, ("و", "من", "هل", "لقري")): ["7:98:1"],
        ("wafi", 274, ("وذ", "نجكم")): ["7:141:2"],
        # idah 217 (al-Baqarah's chapter) names بصطة of al-Aʿrāf 69: the OCR's بضطة
        ("idah", 217, ("في", "لخلق", "بضطة")): ["7:69:22"],
        # idah 264 Abū Jaʿfar's أنا before a hamzah maksūrah, in إن أنا إلا: the three places of the phrase
        ("idah", 264, ("ن", "ل")): ["7:188:23", "26:115:2", "46:9:21"],
        # idah 266 حَيِيَ with fn 2, al-Anfāl's one place
        ("idah", 266, ("حيي",)): ["8:42:29"],
        # (2026-12-02: batch 1's pins for wafi 257 لفتحنا, wafi 269 تذكرون, wafi 275 وتغفر لنا, wafi 279's two listed rows,
        # wafi 283 من تحتها and idah 272 والأنصار are gone: the code places each the same way since, by the row's ending, the
        # page's order, the quote's other rows and every site of a listed row; the pins above are words a row can't name)
        # Sūrahs 16-17 (batch 5, 2026-12-04), each from its quote, read on the page:
        # wafi 306 ظعنكم (the OCR has a ṭāʾ) and فتنوا after من بعد ما (the OCR joins ما فتنوا)
        ("wafi", 306, ("يوم", "طعنكم")): ["16:80:15"],
        ("wafi", 306, ("من", "بعد", "مفتنو")): ["16:110:9"],
        # wafi 308 the verse's سيئة (Ḥafṣ سَيِّئُهُۥ 17:38)
        ("wafi", 308, ("سية",)): ["17:38:4"],
        # wafi 309 and idah 296: the word of 17:83 and its twin in Fuṣṣilat (Ḥafṣ وَنَـَٔا, whose key has no yāʾ)
        ("wafi", 309, ("وني", "بجنبه")): ["17:83:6", "41:51:6"],
        ("idah", 296, ("وني", "بجنبه")): ["17:83:6", "41:51:6"],
        # wafi 234 يبشر, with its places in al-Kahf and al-Isrāʾ (17:9, 18:2; the
        # row's word is Āl ʿImrān's يبشرك); Āl ʿImrān's places stay with the row's own anchoring (the pin names no slot there)
        ("wafi", 234, ("يبشرك",)): ["17:9:8", "18:2:7"],
        # wafi 299 أإنا at al-Isrāʾ's first and second place (wafi 298 names al-Isrāʾ's second and third pair):
        # 17:49 and 17:98; the row's one-letter key finds nothing alone
        # (triage 34-46: al-Ṣāffāt's first and second, the same page's rows: 37:16 and 37:53)
        ("wafi", 299, ("ن",)): ["17:49:6", "17:98:11", "37:16:6", "37:53:6", "23:82:7",  # 23:82 (triage 18-23)
                                "56:47:8"],  # triage 47-67: al-Wāqiʿah's place (wafi 299's row for sūrah 56)
        # idah 295 Yaʿqūb's أف wherever it occurs (here, āyah 23; al-Anbiyāʾ 67; al-Aḥqāf): the three places
        ("idah", 295, ("ف",)): ["17:23:19", "21:67:1", "46:17:4"],
        # triage 68-114: sūrat al-Jinn's hamzah of أنّ after the wāw, the twelve places wafi 373 lists (72:3-14; the
        # row's word is the particle, which a key cannot find) and idah 379's Khalaf / Yaʿqūb rows over the same
        # twelve (Khalaf's thirteenth, 72:19, and Yaʿqūb's exception there are rows "here")
        **{(b, p, ("ونه",)): [f"72:{a}:1" for a in range(3, 15)] for b, p in (("wafi", 373), ("idah", 379))},
        # triage 68-114: wafi 276 (al-Aʿrāf's chapter) gives Abū ʿAmr's form of Nūḥ's word, which Ḥafṣ's key lacks: 71:25
        ("wafi", 276, ("خطيهم",)): ["71:25:2"],
        # triage 18-23: wafi 274's Kufan reading in al-Kahf (18:98); Ḥafṣ's word there is the Kufan form, which the
        # row's (the others') spelling does not reach; al-Aʿrāf's place keeps its own anchoring (no slot pinned there)
        ("wafi", 274, ("جعله", "دك")): ["18:98:11"],
        # triage 18-23: wafi 315 Ibn Kathīr's two nūns, 18:95 (Ḥafṣ's word has one, so the key misses it)
        ("wafi", 315, ("قل", "م", "مكنني")): ["18:95:3"],
        # triage 18-23: idah 301-302's word of 18:86 (āyah given), written in Abū Jaʿfar's form, which Ḥafṣ's key lacks
        **{("idah", p, ("حمية",)): ["18:86:10"] for p in (301, 302)},
        # wafi 210 the last three places of al-Nisāʾ (4:125 ×2, 4:163; not 4:54) and the last
        # of al-Anʿām (6:161)
        # triage 18-23: wafi 210 Hishām's three in Maryam (19:41, 46, 58); the second has the vocative joined (يَٰٓإِبۡرَٰهِيمُ)
        # triage 47-67: one entry for the key (it holds al-Nisāʾ's and al-Anʿām's places too); and al-Mumtaḥanah's first (60:4:7), the second (60:4:35) excepted by name (wafi 210)
        ("wafi", 210, ("برهيم",)): ["4:125:12", "4:125:16", "4:163:13", "6:161:11", "19:41:4", "19:46:6", "19:58:17",
                                    "60:4:7"],
        # triage 18-23: wafi 275's site in Ṭāhā, 20:94 (Ḥafṣ writes the vocative, ابن and أم as one word); al-Aʿrāf's
        # place keeps its own anchoring
        ("wafi", 275, ("قل", "بن", "م")): ["20:94:2"],
        # triage 18-23: wafi 321's second and third verbs, 20:80 and 20:81 (the book writes Ḥamzah's tāʾ, Ḥafṣ the nūn
        # and alif, so the keys miss)
        ("wafi", 321, ("ووعدتكم",)): ["20:80:7"],
        ("wafi", 321, ("مرزقتكم",)): ["20:81:5"],  # رَزَقۡنَٰكُمۡ (20:81:6 is وَلَا; settle 18-33)
        # wafi 310 Ḥafṣ's sakt is on the nūn of من in من راق and the lām of بل in بل ران (the word before the row's
        # word; the spine marks the sakt on 75:27:2 and 83:14:2), not on راق and ران
        ("wafi", 310, ("من", "رق")): ["75:27:2"],
        ("wafi", 310, ("بل", "رن")): ["83:14:2"],
        # triage 18-23: wafi 290's site in al-Muʾminūn, 23:27 (Hūd's place keeps its own anchoring)
        ("wafi", 290, ("من", "كل", "زوجين")): ["23:27:16"],
        # triage 18-23: wafi 326 the singular of 23:9 (Ḥafṣ's plural has a wāw the key lacks)
        ("wafi", 326, ("علي", "صلتهم", "يحفظون")): ["23:9:4"],
        # triage 18-23: idah 317 Abū Jaʿfar's kasr "in both" (23:36, the word twice; fn 5 the others' fatḥ in both)
        ("idah", 317, ("هيهت", "هيهت")): ["23:36:1", "23:36:2"],
        # triage 24-33: wafi 323 (al-Anbiyāʾ's chapter) names al-Naml's and al-Rūm's place of the verb (27:80, 30:52), where Ḥafṣ
        # has the tāʾ the row's yāʾ spelling misses
        # (settle 18-33: by word, the rafʿ / naṣb of الصم on the noun after it, as 21:45's rows place both)
        ("wafi", 323, ("ول", "يسمع", "لصم", "لدع")): {"يسمع": ["27:80:6", "30:52:6"], "الصم": ["27:80:7", "30:52:7"]},
        # triage 24-33: wafi 336-337 the word and the noun after it, here (27:81) and in al-Rūm (30:53), whose Ḥafṣ word has
        # no yāʾ in its spelling, so the row's key misses it there
        ("wafi", 336, ("وم", "نت", "بهدي", "لعمي")): ["27:81:3", "30:53:3"],
        ("wafi", 337, ("وم", "نت", "بهدي", "لعمي")): ["30:53:3"],
        ("wafi", 336, ("بهدي", "لعمي")): ["27:81:4", "30:53:4"],
        ("idah", 327, ("وم", "نت", "بهدي", "لعمي")): ["27:81:3", "30:53:3"],  # idah 327, the same two places
        ("idah", 327, ("بهدي", "لعمي")): ["27:81:4", "30:53:4"],
        # triage 24-33: wafi 340 the verb after ثم إليه in al-Rūm: 30:11 (Ḥafṣ's tāʾ), not 30:41's يَرۡجِعُونَ
        ("wafi", 340, ("ثم", "ليه", "يرجعون")): ["30:11:8"],
        # triage 24-33: wafi 339 the plural after لولا أنزل عليه (29:50, Ḥafṣ ءَايَٰتٞ); the row's singular had found 29:15
        ("wafi", 339, ("نزل", "عليه", "ية", "من", "ربه")): ["29:50:5"],
        # wafi 339 the verb of أولم يروا كيف (29:19), not 29:67's (أولم يروا أنا)
        ("wafi", 339, ("و", "لم", "يرو", "كيف")): ["29:19:2"],
        # triage 24-33: wafi 299 the second of al-Naml's pair (27:67 أَئِنَّا; Ibn ʿĀmir's and al-Kisāʾī's form adds a nūn,
        # which the row's key keeps and Ḥafṣ's lacks)
        ("wafi", 299, ("نن",)): ["27:67:8"],
        # triage 68-114: wafi 376's word of 76:21 (its key is that of every عَلَيۡهِمۡ / عَلَى in the sūrah), and wafi 380's
        # conjunction of 91:15, written in Nāfiʿ's and Ibn ʿĀmir's form, which Ḥafṣ's key lacks
        ("wafi", 376, ("عليهم",)): ["76:21:1"],
        ("wafi", 380, ("فل",)): ["91:15:1"],
        # triage 68-114: wafi 372 (al-Ḥāqqah's chapter) names al-Qāriʿah's word, written as one word; Ḥafṣ writes it as two (101:10)
        ("wafi", 372, ("مهيه",)): ["101:10:4"],
        # budur fix 37-114 (2026-12-07): idah 392's فك رقبة «كقراءة حفص» is both words (wafi 380 reads them together), so the
        # Durrah is named at رقبة too (Yaʿqūb had taken Abū ʿAmr's fatḥ by the aṣl fill; budur 343 gives him the khafḍ)
        ("idah", 392, ("فك", "رقبة")): ["90:13:1", "90:13:2"],
        # triage 68-114: wafi 286 (Yūnus's chapter) names al-Qiyāmah's first لا (75:1, not the second, 75:2, nor al-Balad's); the
        # alif it drops is the particle's, written with a wāw before it on the page, which Ḥafṣ's 75:1 lacks
        ("wafi", 286, ("ول", "قسم")): ["75:1:1"],
        # triage 68-114: idah 345's Abū Jaʿfar (and Yaʿqūb's and Khalaf's madd) at the four places it lists, 36:55, al-Dukhān,
        # al-Ṭūr and al-Muṭaffifīn (āyāt 27, 18, 31 given); the others' form of the word (with the yāʾ) the row's key lacks
        ("idah", 345, ("فكهون",)): ["36:55:7", "44:27:4", "52:18:1", "83:31:6"],
        # triage 47-67: wafi 362 the first of al-Fatḥ's four verbs, written with the yāʾ (Ḥafṣ لِّتُؤۡمِنُواْ 48:9)
        ("wafi", 362, ("ليمنو",)): ["48:9:1"],
        # triage 47-67: wafi 364 يصعقون is al-Ṭūr's one place (52:45); the page comments out of the muṣḥaf's order
        ("wafi", 364, ("يصعقون",)): ["52:45:7"],
        # triage 47-67: wafi 365-366 the second يطمثهن, after the verse it names (55:72), is 55:74; the quote spans two āyāt
        **{("wafi", p, ("حور", "مقصورت", "في", "لخيم", "لم", "يطمثهن")): ["55:74:2"] for p in (365, 366)},
        ("wafi", 366, ("فيهن", "قصرت", "لطرف", "لم", "يطمثهن")): ["55:56:5"],  # the first, summed up on 366 out of order
        # triage 47-67: wafi 366 the last āyah of al-Raḥmān (55:78, Ḥafṣ ذِي); the row writes Ibn ʿĀmir's ذو, which found 55:27
        ("wafi", 366, ("تبرك", "سم", "ربك", "ذو", "لجلل", "ولكرم")): ["55:78:4"],
        # triage 47-67: wafi 368 the OCR joins وما نزل (57:16); آتاكم of 57:23 (Ḥafṣ ءَاتَىٰكُمۡ)
        ("wafi", 368, ("ومنزل", "من", "لحق")): ["57:16:11"],
        ("wafi", 368, ("ول", "تفرحو", "بم", "تكم")): ["57:23:9"],
        ("idah", 371, ("بم", "تكم")): ["57:23:9"],  # idah 371's rows (āyah 23) had found فَاتَكُمۡ 57:23:5
        # triage 47-67: wafi 370 the last āyah of al-Munāfiqūn, 63:11 (the page says so; the row's word order is not Ḥafṣ's)
        ("wafi", 370, ("ولله", "بم", "تعملون", "خبير")): ["63:11:11"],
        # triage 47-67: idah 371-372 يظاهرون معا, āyāt 2 and 3 of al-Mujādalah
        **{("idah", p, ("يظهرون",)): ["58:2:2", "58:3:2"] for p in (371, 372)},
        # triage 47-67: idah 375 Abū Jaʿfar's form at كونوا أنصار الله, the first of 61:14's two (the footnote's words)
        ("idah", 375, ("نصر", "لله")): ["61:14:5"],
        # triage 47-67: wafi 276 the second place in al-Ṭūr (52:21:8); al-Aʿrāf's place (7:172) as it was anchored
        ("wafi", 276, ("من", "ظهورهم", "ذريتهم")): ["7:172:9", "52:21:8"],
        # triage 47-67: wafi 283 al-Fatḥ's second السوء (48:6:12, دائرة السوء); al-Tawbah's (9:98) as it was anchored
        ("wafi", 283, ("عليهم", "درة", "لسو")): ["9:98:13", "48:6:12"],
        # triage 47-67: wafi 351 and idah 348 the conjunction of أو آباؤنا, al-Ṣāffāt's and al-Wāqiʿah's (Ḥafṣ أَوَءَابَآؤُنَا)
        **{(b, p, ("و", "بن")): ["37:17:1", "56:48:1"] for b, p in (("wafi", 351), ("idah", 348))},
        # triage 34-46 (2026-12-06), each from its quote, read on the page:
        # wafi 347 أكل خمط is 34:16 (the verse takes 34:17 first: the order note only)
        ("wafi", 347, ("كل", "خمط")): ["34:16:10"],
        # wafi 348 Fāṭir's word in the singular as the book writes it (Ḥafṣ بَيِّنَتٖ 35:40), and the genitive السيء the page
        # names (35:43:5; it excludes the nominative 35:43:9, where the key had put it)
        ("wafi", 348, ("فهم", "علي", "بينة", "منه")): ["35:40:24"],
        ("wafi", 348, ("ومكر", "لسي")): ["35:43:5"],
        # wafi 352 إلياسين: the reading (the hamzah, the alif, the lām) is of إِلۡ 37:130:3 (KFGQPC's Qālūn and Warsh), not يَاسِينَ
        ("wafi", 352, ("ليسين",)): ["37:130:3"],
        # wafi 354: Ghāfir's يدعون من دونه is 40:20 (the book writes Nāfiʿ's تدعون; 40:66 تَدۡعُونَ is another verse);
        # منكم is Ḥafṣ's مِنۡهُمۡ of 40:21; وأن يظهر is the conjunction of 40:26 (Ḥafṣ أَوۡ), not وَإِن 40:12
        ("wafi", 354, ("ولذين", "تدعون", "من", "دونه")): ["40:20:5"],
        ("wafi", 354, ("كنو", "هم", "شد", "منكم", "قوة")): ["40:21:16"],
        ("wafi", 354, ("ون", "يظهر")): ["40:26:13"],
        # wafi 357 كبير الإثم here and in al-Najm (Ḥafṣ كَبَٰٓئِرَ ٱلۡإِثۡمِ 42:37, 53:32)
        ("wafi", 357, ("كبير", "لثم")): ["42:37:3", "53:32:3"],
        # wafi 359 al-Dukhān's يغلي (44:45) and رب السموات (44:7), in the verse's order (the order note only)
        ("wafi", 359, ("كلمهل", "يغلي")): ["44:45:2"],
        ("wafi", 359, ("رب", "لسموت", "ولرض")): ["44:7:1"],
        # wafi 360 أحسن ما عملوا 46:16 (not إِحۡسَٰنًا 46:15); wafi 361 أتعدانني 46:17 (the order note only)
        ("wafi", 360, ("حسن",)): ["46:16:5"],
        ("wafi", 361, ("تعدنني",)): ["46:17:6"],
        # idah 303 (al-Kahf's page) Yāsīn's two سدا of 36:9 (the page: both places); idah 341 the genitive السيئ 35:43:5, as
        # wafi 348; idah 349 إلياسين on إِلۡ 37:130:3, as wafi 352
        ("idah", 303, ("سد", "ومن", "خلفهم", "سد")): ["36:9:5", "36:9:8"],
        ("idah", 341, ("ومكر", "لسي")): ["35:43:5"],
        ("idah", 349, ("ليسين",)): ["37:130:3"],
        # KFGQPC triage 18-25 (2026-12-06): wafi 251-252 نكرا names al-Kahf's 18:74; idah 211 gives the word in al-Kahf at
        # āyāt 74 and 87 with Abū Jaʿfar «من الوفاق» and Khalaf «بالإسكان من الوفاق» (fn 5): the Shāṭibiyyah's split at both
        **{("wafi", p, ("لقد", "جت", "شي", "نكر")): ["18:74:16", "18:87:13"] for p in (251, 252)},
        }

# A remark written above a place's entry in data/farsh_books/SSS.yaml: first slot of the place → lines.
NOTES = {"4:34:21": ["Yaʿqūb's and Khalaf's ruwāt read rafʿ (ruled 2026-12-05: budur 79; their prints' p84); idah 232 fn 3's",
                     "row for them was taken out of pipeline/out/farsh/idah/p232.json"]}

# EXTRA: farsh an uṣūl chapter states and the farsh chapters don't repeat (65 rows). They are whole rows like a reader's,
# each with its page's quote, so they live with the readers' rows in the private repo: pipeline/out/farsh/extra.yaml, a
# comment above each row saying why it is there (moved from this file on 2026-12-05). Without pipeline/out there are
# none, and no rows to combine either.
_EXTRA = Path(__file__).resolve().parent / "out" / "farsh" / "extra.yaml"
EXTRA: list[dict] = yamlio.safe_load(_EXTRA.read_text(encoding="utf-8")) if _EXTRA.exists() else []
