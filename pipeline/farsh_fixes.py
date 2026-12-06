"""The hand fixes of the farsh table, each read on its page: data, not logic (pipeline/farsh_books.py reads them).

- FORMS: rows "wherever it occurs" whose word takes forms the row's words cannot list: (book, page, key[, sūrah]) → regex.
- UNPIN: places a row's words fit that its page excludes: (book, page, key) → slots removed.
- PINS: rows whose words fit more than one place: (book, page, the row's words as keys) → slots.
- EXTRA: farsh an uṣūl chapter states and the farsh chapters don't repeat: whole rows with their quotes, kept in the
  private rows repo (pipeline/out/farsh/extra.yaml) and loaded here.
- NOTES: a remark written above a place's entry in data/farsh_books (the built file is never edited by hand).

Add an entry with its page in a comment; rerun `python3 -m pipeline.batch --surah …` (docs/extraction.md §2).
"""
import re
from pathlib import Path

from mushaf_data import yamlio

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
         # their entries were spliced into data/farsh_books 003 / 004 alone (a rebuild of 1-6 brings the changes STATUS lists for Eisa)
         **{("wafi", 206, "ينزل", s): re.compile("^(?:[\u0648\u0641]\u064e)?[\u064a\u062a\u0646]\u064f\u0646\u064e\u0632\u0651[\u064e\u0650]\u0644")
            for s in (3, 4, 9)}}

# Places a row's words fit that its page excludes, removed by hand (book, page, the row's key) → slots:
# wafi 204's النبيء (with its plural and النبوة) is not نَبَإِي (6:34, the noun نبأ: KFGQPC's Qālūn and Warsh print it
# as Ḥafṣ's letters); the bare key نبي matched it.
UNPIN = {("wafi", 204, "لنبي"): {"6:34:21"},
         # wafi 245 excepts the first المحصنات (وَٱلۡمُحۡصَنَٰتُ مِنَ ٱلنِّسَآءِ 4:24) from al-Kisāʾī's kasr; its own "here" row places it
         ("wafi", 245, "محصنتغيرمسفحت"): {"4:24:1"},
         # batch 3 (2026-12-02): wafi 239 / idah 227's مِتُّم، مِتۡنَا، مِتُّ (the verb of death, wherever it occurs) reached لُمۡتُنَّنِي 12:32:4 (the
         # verb of blame, لام يلوم), whose mīm no page names; KFGQPC's eight print it as Ḥafṣ
         **{(b, p, k): {"12:32:4"} for b, p in (("wafi", 239), ("idah", 227)) for k in ("مت", "متن", "متم")},
         # batch 3: wafi 224's أكله (Abū ʿAmr ḍamm) is the word without the feminine pronoun; أُكُلُهَا 13:35 is wafi 223's أكلها
         # (ahl samā iskān), which KFGQPC's Dūrī and Sūsī and al-Budūr 171 confirm
         ("wafi", 224, "مختلفكله"): {"13:35:10"},
         # batch 4 (2026-12-03): the الميت / ميت rows (wafi 232, wherever it occurs; idah 204 Yaʿqūb, idah 205 Abū Jaʿfar and Yaʿqūb)
         # reached وَمَا هُوَ بِمَيِّتٖ 14:17:12; wafi 232 excepts it by name (one who has not died: all read the shaddah)
         **{(b, p, k): {"14:17:12"} for b, p, k in (("wafi", 232, "لميت"), ("idah", 204, "لميت"), ("idah", 205, "ميت"))},
        # batch 5 (2026-12-04): wafi 272's مسخرات in al-Naḥl (the four nouns, here and in al-Naḥl) is 16:12,
        # not مُسَخَّرَٰتٖ فِي جَوِّ ٱلسَّمَآءِ 16:79 (the writer's note, k957)
        ("wafi", 272, "مسخرت"): {"16:79:5"},
        # batch 5: wafi 286 عما يشركون, two places in al-Naḥl: 16:1 and 16:3,
        # not بِرَبِّهِمۡ يُشۡرِكُونَ 16:54 (al-Budūr's reader found no sentence for it, budur 178 names the two)
        ("wafi", 286, "عميشركون"): {"16:54:10"}}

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
        ("idah", 282, ("عم", "تعملون")): ["11:123:16"],
        # wafi 264's كلمت, both in Yūnus (10:33 and 10:96, whose words are حَقَّتۡ عَلَيۡهِمۡ كَلِمَتُ; its Ghāfir site
        # waits for sūrah 40)
        ("wafi", 264, ("حقت", "كلمت", "ربك")): ["10:33:3", "10:96:5"],
        # wafi 274's سحار, here and in Yūnus, is 7:112 and 10:79 (Ḥafṣ بِكُلِّ سَٰحِرٍ عَلِيمٖ), not 10:2 لَسَٰحِرٞ, which is wafi 285's
        # own row (10:2; 10:76 is لَسِحۡرٞ, another word)
        ("wafi", 274, ("بكل", "سحر", "عليم")): ["7:112:3", "10:79:5"],
        ("wafi", 285, ("لسحر", "مبين")): ["10:2:25"],
        # idah 282 لما in its four places (Khalaf; Yaʿqūb the same four): Hūd 11:111, al-Ṭāriq, Yāsīn, al-Zukhruf; in Hūd the one
        # لَّمَّا of 11:111 (it had taken every لما and كلما of the sūrah); the other three wait for their sūrahs
        ("idah", 282, ("لم",)): ["11:111:3"],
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
        # wafi 210 the last place of al-Anʿām: مِّلَّةَ إِبۡرَٰهِيمَ 6:161
        # wafi 210 the last three places of al-Nisāʾ (4:125 ×2, 4:163; not 4:54) and the last
        # of al-Anʿām (6:161)
        ("wafi", 210, ("برهيم",)): ["4:125:12", "4:125:16", "4:163:13", "6:161:11"],
        # wafi 256 وللدار الآخرة (one lām dropped from وللدار, the tāʾ of الآخرة in the genitive)
        ("wafi", 256, ("ولدر", "لخرة")): {"ولدار": ["6:32:7"], "الآخرة": ["6:32:8"]},
        ("wafi", 258, ("يقض", "لحق")): ["6:57:18"],  # يقض الحق, which becomes يقص
        ("wafi", 263, ("فمستقر",)): ["6:98:7"],  # فمستقر ومستودع (6:67 مستقر has no fāʾ)
        ("wafi", 264, ("وقد", "فصل")): ["6:119:11"],  # وقد فصل لكم (6:98 has فصلنا)
        # idah 205 Yaʿqūb's tashdīd of ميتا in al-Anʿām's place (and Ruways's in al-Ḥujurāt's)
        ("idah", 205, ("ميت",)): ["6:122:3", "49:12:24"],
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
        # idah 195 Yaʿqūb's full vowel on the hamzah of بارئكم, both places of āyah 54 (OCR بَارِيكُمْ, whose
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
        ("wafi", 299, ("ن",)): ["17:49:6", "17:98:11"],
        # idah 295 Yaʿqūb's أف wherever it occurs (here, āyah 23; al-Anbiyāʾ 67; al-Aḥqāf): the three places
        ("idah", 295, ("ف",)): ["17:23:19", "21:67:1", "46:17:4"],
        }

# A remark written above a place's entry in data/farsh_books/SSS.yaml: first slot of the place → lines.
NOTES = {"4:34:21": ["Yaʿqūb's and Khalaf's ruwāt read rafʿ (Eisa 2026-12-05: budur 79; their prints' p84); idah 232 fn 3's",
                     "row for them was taken out of pipeline/out/farsh/idah/p232.json"]}

# EXTRA: farsh an uṣūl chapter states and the farsh chapters don't repeat (65 rows). They are whole rows like a reader's,
# each with its page's quote, so they live with the readers' rows in the private repo: pipeline/out/farsh/extra.yaml, a
# comment above each row saying why it is there (moved from this file on 2026-12-05). Without pipeline/out there are
# none, and no rows to combine either.
_EXTRA = Path(__file__).resolve().parent / "out" / "farsh" / "extra.yaml"
EXTRA: list[dict] = yamlio.safe_load(_EXTRA.read_text(encoding="utf-8")) if _EXTRA.exists() else []
