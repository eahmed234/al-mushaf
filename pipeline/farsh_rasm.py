"""The rasm is kept (ruled 2026-12-04): a farsh text changes the letters of Ḥafṣ's word only where the rāwī's muṣḥaf does.

A reading that changes only a vowel, a madd or a hamzah is written on Ḥafṣ's skeleton with the small marks the prints
use: a dagger alif on a dotless yāʾ (مُوَلَّىٰهَا 2:148, Ibn ʿĀmir's print p. 23), a dagger alif for an added alif
(سَٰحِرٞ, دَٰرَسۡتَ), a small yāʾ (أَفۡـِٔـۧدَةٗ), a small zero on a letter not read in waṣl (يَتَسَنَّه۠), the hamzah on
the rasm's own seat or on the line (رَؤُفٞ, هُزۡؤٗا, جَبۡرَءِيلَ), and the round zero on a letter of the rasm the
reading never reads (U+0652, KFGQPC's code point for it; ruled 2026-12-05, 9:19, 10:16). A full letter that is not in
Ḥafṣ's skeleton is allowed only where the rāwī's muṣḥaf has it (`RASM`, with the print or page that shows it) or while a ruling is pending
(`OPEN`).

`skeleton` is the rasm as compared here: the letters only (no marks, no small letters, no tatweel), the hamzah's seats
read as their letters (أ إ آ ٱ → ا, ؤ → و, ئ → ى), dots dropped (ب ت ث ن ي ى one tooth …) and the hamzah on the line
(ء) left out, since the rasm writes neither dots nor that hamzah. `problems` lists the groups whose skeleton differs
from Ḥafṣ's at a slot not in `RASM` or `OPEN`; `pipeline.farsh_text.check` refuses a writer's group with one and
`checks.farsh_written` scans data/farsh_text.
"""
from __future__ import annotations

import re

_FOLD = str.maketrans({"أ": "ا", "إ": "ا", "آ": "ا", "ٱ": "ا", "ؤ": "و", "ئ": "ى", "ي": "ى",
                       "ب": "ٮ", "ت": "ٮ", "ث": "ٮ", "ن": "ٮ", "ى": "ٮ", "ج": "ح", "خ": "ح", "ذ": "د", "ز": "ر",
                       "ش": "س", "ض": "ص", "ظ": "ط", "غ": "ع", "ق": "ف", "ة": "ه"})
_LETTERS = re.compile("[^ء-ؿف-يٱ]")  # the letters, tatweel (U+0640) left out


def skeleton(word: str) -> str:
    """The word's rasm: letters only, seats folded to their letters, no dots, no hamzah on the line."""
    w = _LETTERS.sub("", word or "").translate(_FOLD)
    w = w.translate(_FOLD)  # ئ → ى → ٮ (two steps)
    return w.replace("ء", "")


# Slots where the rāwī's muṣḥaf has letters Ḥafṣ's has not (or lacks his): class (a), left as written. Read 2026-12-04;
# the print pages are of the twelve muṣḥaf PDFs in books/ (muṣḥaf page; PDF page = page + 4), KFGQPC = sources/kfgqpc.
RASM = {
    # a wāw, bāʾ, lām, dāl, yāʾ or word added or dropped (the readings' «بحذف الواو», «بزيادة …», «بفك الإدغام»)
    "2:116:1": "وقالوا without wāw (wafi 208)", "3:133:1": "سارعوا without wāw (wafi 238; KFGQPC Qālūn)",
    "5:53:1": "يقول without wāw (wafi 252; KFGQPC Qālūn, Bazzī)", "7:43:17": "ما without wāw (wafi 271)",
    "9:107:1": "الذين without wāw (wafi 283; KFGQPC Qālūn)", "7:75:1": "وقال (wafi 273)",
    "3:184:10": "وبالزبر (wafi 241)", "6:32:7": "ولدار (wafi 256)", "5:54:5": "يرتدد (wafi 252; KFGQPC Qālūn, Warsh)",
    "7:3:14": "يتذكرون (wafi 269)", "10:22:3": "ينشركم (wafi 287)", "6:63:12": "أنجيتنا (wafi 259; KFGQPC)",
    "7:141:2": "أنجاكم (wafi 274)", "2:132:1": "وأوصى (wafi 211; KFGQPC Qālūn, Warsh print the alif)",
    "6:137:8": "شركائهم on a yāʾ (wafi 267; Ibn ʿĀmir's print p. 145)",
    "4:66:15": "قليلا with alif (wafi 246; Ibn ʿĀmir's print p. 89)",
    "17:93:19": "قال with a full alif in the muṣḥafs of Makkah and al-Shām (al-Muqniʿ, ed. Qamḥāwī p. 108; wafi 310; Ibn Kathīr's and Ibn ʿĀmir's prints p. 291 line 10)",
    # Hishām's إبراهام: no yāʾ tooth, the joint after the hāʾ stretched under a dagger alif, written with a tatweel under
    # it as at his places in al-Baqarah. Ibn ʿĀmir's print p. 98 (4:125) read 2026-12-04; all 18 places outside
    # al-Baqarah looked at 2026-12-17, each on its own page (build/audit-2026-12-17/hisham_ibrahim_print_lines_*.png)
    **{s: f"Hishām's إبراهام with no yāʾ (wafi 210; al-Nashr 2/221, the Shāmī muṣḥafs; Ibn ʿĀmir's print p. {p})" for s, p in (
        ("4:125:12", 98), ("4:125:16", 98), ("4:163:13", 104), ("6:161:11", 150), ("9:114:4", 205),
        ("9:114:20", 205), ("14:35:3", 260), ("16:120:2", 281), ("16:123:7", 281), ("19:41:4", 308),
        ("19:46:6", 308), ("19:58:17", 309), ("29:31:4", 400), ("42:13:15", 484), ("51:24:5", 521),
        ("53:37:1", 527), ("57:26:4", 541), ("60:4:7", 549))},
    # Abū ʿAmr's خطاياكم, one tooth (Abū ʿAmr's print p171 L9; KFGQPC's Dūrī and Sūsī write two; ruled 2026-12-05)
    "7:161:18": "Abū ʿAmr's خطاياكم with one tooth (wafi 276; Abū ʿAmr's print p. 171)",
    # sūrahs 56-114 (2026-12-06)
    "61:14:5": "أنصارا with the tanwīn's alif (wafi 370, idah 375; KFGQPC Qālūn, Warsh, Bazzī, Qunbul, Dūrī, Sūsī)",
    "61:14:6": "لله without the alif (wafi 370, idah 375; KFGQPC Qālūn, Warsh, Bazzī, Qunbul, Dūrī, Sūsī)",
    "71:25:2": "Abū ʿAmr's خطاياهم with one tooth (wafi 276; Abū ʿAmr's print p. 571), as 7:161:18",
    "81:24:5": "بظنين: KFGQPC writes ضظ, the prints a ḍād with a small ẓāʾ (wafi 378; Abū ʿAmr's print p. 586)",
    "91:15:1": "فلا with fāʾ (wafi 380; KFGQPC Qālūn, Warsh)",
    # sūrahs 34-55 (2026-12-06)
    "36:35:5": "عملت without the hāʾ (wafi 348; KFGQPC Shuʿbah)",
    "39:64:4": "Ibn ʿĀmir's تأمرونني with two nūns (wafi 354)",
    "40:21:16": "Ibn ʿĀmir's منكم, kāf for hāʾ (wafi 354)",
    "40:26:13": "وأن, the wāw without the alif before it (wafi 354; KFGQPC Qālūn, Warsh, Bazzī, Qunbul, Dūrī, Sūsī)",
    # (their 40:26:13 is empty, data/spine/slots.yaml: the wāw is read on 40:26:14, data/farsh_edits/040.yaml, thaw of 2026-12-07)
    "40:26:14": "وأن, the wāw joined to أن (wafi 354; KFGQPC Qālūn, Warsh, Bazzī, Qunbul, Dūrī, Sūsī print one word)",
    "42:30:5": "بما without the fāʾ (wafi 356; KFGQPC Qālūn, Warsh)",
    "43:71:9": "تشتهي without the second hāʾ (wafi 358; KFGQPC Shuʿbah, Bazzī, Qunbul, Dūrī, Sūsī)",
    "46:15:4": "حسنا without the hamzah's alif (wafi 360; KFGQPC Qālūn, Warsh, Bazzī, Qunbul, Dūrī, Sūsī)",
    "55:12:2": "Ibn ʿĀmir's ذا, the naṣb with an alif (wafi 365)",
    "55:78:4": "Ibn ʿĀmir's ذو, with a wāw in the Shāmī muṣḥaf (wafi 366)",
    # sūrahs 18-33 (2026-12-06)
    "18:36:11": "منهما with the mīm (wafi 312; KFGQPC Qālūn, Warsh, Bazzī, Qunbul)",
    "18:95:3": "Ibn Kathīr's مكنني with two nūns (wafi 315; KFGQPC Bazzī, Qunbul)",
    "23:87:2": "الله with the alif, no lām (wafi 327; KFGQPC Dūrī, Sūsī)",
    "23:89:2": "الله with the alif, no lām (wafi 327; KFGQPC Dūrī, Sūsī)",
    "25:25:5": "Ibn Kathīr's وننزل with two nūns (wafi 330; KFGQPC Bazzī, Qunbul)",
    "26:217:1": "فتوكل with fāʾ (wafi 333; KFGQPC Qālūn, Warsh)",
    "27:21:7": "Ibn Kathīr's ليأتينني with two nūns (wafi 333; KFGQPC Bazzī, Qunbul)",
    "28:37:1": "Ibn Kathīr's قال without wāw (wafi 338; KFGQPC Bazzī, Qunbul)",
    # sūrahs 18-25, KFGQPC triage (2026-12-06): the letter dropped in the rāwī's own print, not kept with the round zero
    "20:112:8": "Ibn Kathīr's يخف without the alif (wafi 322; Ibn Kathīr's print p. 319; KFGQPC Bazzī, Qunbul)",
    "21:4:1": "قل without the alif (wafi 322; Qālūn's print p. 322; KFGQPC Qālūn, Warsh, Bazzī, Qunbul, Dūrī, Sūsī, Shuʿbah)",
    "21:30:1": "Ibn Kathīr's ألم without the wāw (wafi 322; Ibn Kathīr's print p. 324; KFGQPC Bazzī, Qunbul)",
}

# Slots needing a ruling: the text stays as written until it is ruled (STATUS, Needs a ruling). Slot → question.
OPEN: dict[str, str] = {}
# Settled 2026-12-12 (approved): 19:19:6 ليهب (wafi 317, idah 306) on the rasm لأهب, the alif kept with a small yāʾ
# above it carrying the fatḥah (U+0627 U+06E7 U+064E), as Warsh's, Abū ʿAmr's and Yaʿqūb's prints p. 306 draw it (KFGQPC
# Warsh لِاَهَبَ, Dūrī and Sūsī لِاَ۬هَبَ keep the alif too); data/farsh_edits/019.yaml.
# Settled 2026-12-05 (ruled: each slot takes the rāwī's own print's spelling; sheets build/eisa_questions/13a-13f): Qunbul's
# and Ruways' سراط (22 slots) a ṣād with a small sīn (U+06DC, as KFGQPC's Qunbul; Ibn Kathīr and Yaʿqūb prints p1);
# Ibn Dhakwān's 5:89:10 a dagger alif (Ibn ʿĀmir print p122, margin); Qunbul's 10:16:8 the alif kept with the
# never-read mark (U+0652, KFGQPC's own for a letter not read: 27:21:5; Ibn Kathīr print p210); 8:42:29 the small yāʾ
# (KFGQPC Qālūn's encoding; the prints p182). These keep Ḥafṣ's skeleton and left OPEN; 7:161:18 went to RASM.
# Settled 2026-12-05 (ruled, "the rasm's marks": a wajh on the ʿUthmānī rasm, a letter never read with the round zero, an
# alif the rasm lacks a dagger alif): Ibn Wardān's 9:19:2 سقاة and 9:19:4 عمرة (idah 269, budur 134; the khulf's order
# as the data has it) on Ḥafṣ's letters, the yāʾ and the alif after the mīm with the round zero. The round zero is
# U+0652 in this repo's text, as in KFGQPC's (the wāw of 2:5:1, the alif of 27:21:5: 3,988 letters of Ḥafṣ's text;
# the oval zero is U+06E0, 66 letters, 2:258:21), not U+06DF (KFGQPC's Qunbul and al-Bazzī use U+06DF for another
# sign, 13:5). hb-madina draws U+0652 as the sukūn and U+06DF as the round zero: the font map's business, not the data's.


def problems(slot: str, hafs: str, text: str) -> list[str]:
    """[] when the text keeps Ḥafṣ's skeleton, or the slot is in RASM or OPEN."""
    if slot in RASM or slot in OPEN or skeleton(text) == skeleton(hafs):
        return []
    return [f"{slot}: {text} changes the rasm of {hafs} ({skeleton(hafs)} → {skeleton(text)}): keep Ḥafṣ's letters and "
            "write the reading with the small marks (ىٰ, ٰ, ۧ, the round zero U+0652 on a letter never read, ۠, the "
            "hamzah's seat), or list the slot in "
            "pipeline.farsh_rasm.RASM with the print that shows the letter"]


def scan(per: dict | None = None) -> list[str]:
    """Every group of data/farsh_text (or `per`: sūrah → slot → entry) that changes the rasm outside RASM and OPEN."""
    if per is None:
        from mushaf_core import yamlio
        from mushaf_core.paths import DATA
        per = {int(f.stem): yamlio.safe_load(f.read_text(encoding="utf-8")) or {}
               for f in sorted((DATA / "farsh_text").glob("*.yaml"))}
    return [p for _, d in sorted(per.items()) for s, e in d.items() for g in e["groups"]
            for p in problems(s, e["hafs"], g["text"])]
