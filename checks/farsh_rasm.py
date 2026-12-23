"""The rasm is kept: a farsh text changes the letters of Ḥafṣ's word only where the rāwī's muṣḥaf does (docs/decisions.md).

A reading that changes only a vowel, a madd or a hamzah is written on Ḥafṣ's skeleton with the small marks the prints
use: a dagger alif on a dotless yāʾ (مُوَلَّىٰهَا 2:148, Ibn ʿĀmir's print p. 23), a dagger alif for an added alif
(سَٰحِرٞ, دَٰرَسۡتَ), a small yāʾ (أَفۡـِٔـۧدَةٗ), a small zero on a letter not read in waṣl (يَتَسَنَّه۠), the hamzah on
the rasm's own seat or on the line (رَؤُفٞ, هُزۡؤٗا, جَبۡرَءِيلَ), a ṣād with a small sīn for a sīn (سراط, Ibn Kathīr's and
Yaʿqūb's prints p. 1), and the round zero on a letter of the rasm the reading never reads (9:19, 10:16). The round zero is
U+0652 here as in KFGQPC's text (the alif of 27:21:5), where U+06DF is another sign (13:5). A full letter that is not in
Ḥafṣ's skeleton is allowed only where the rāwī's muṣḥaf has it (`RASM`, with the print or page that shows it).

`skeleton` is the rasm as compared here: the letters only (no marks, no small letters, no tatweel), the hamzah's seats
read as their letters (أ إ آ ٱ → ا, ؤ → و, ئ → ى), dots dropped (ب ت ث ن ي ى one tooth …) and the hamzah on the line
(ء) left out, since the rasm writes neither dots nor that hamzah. `problems` says where a text's skeleton differs from
Ḥafṣ's at a slot not in `RASM`; checks/farsh_written.py asks it of every text.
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


# Slots where the rāwī's muṣḥaf has letters Ḥafṣ's has not (or lacks his).
# The print pages are of the twelve muṣḥaf PDFs in books/ (muṣḥaf page; PDF page = page + 4), KFGQPC = sources/kfgqpc.
# The rasm books (the rasm decides over a print): al-Muqniʿ = al-Dānī, ed.
# Qamḥāwī; al-Tabyīn = Abū Dāwūd's Mukhtaṣar al-Tabyīn, ed. Sharshāl.
RASM = {
    # a wāw, bāʾ, lām, dāl, yāʾ or word added or dropped (the readings' «بحذف الواو», «بزيادة …», «بفك الإدغام»)
    "2:116:1": "وقالوا without wāw (wafi 208; al-Muqniʿ 106, 114; al-Tabyīn 202)",
    "3:133:1": "سارعوا without wāw (wafi 238; KFGQPC Qālūn; al-Muqniʿ 106, 113, 114; al-Tabyīn 366)",
    "5:53:1": "يقول without wāw (wafi 252; KFGQPC Qālūn, Bazzī; al-Muqniʿ 107, 113, 115; al-Tabyīn 448)",
    "7:43:17": "ما without wāw (wafi 271; al-Muqniʿ 107, 115; al-Tabyīn 541)",
    "9:107:1": "الذين without wāw (wafi 283; KFGQPC Qālūn; al-Muqniʿ 108, 113, 115; al-Tabyīn 639)",
    "7:75:1": "وقال (wafi 273; al-Muqniʿ 107, 108, 115; al-Tabyīn 549)",
    "3:184:10": "وبالزبر (wafi 241; al-Muqniʿ 106, 115; al-Tabyīn 385, 386)",
    "3:184:11": "وبالكتاب, Hishām alone (wafi 241; the Shāmī muṣḥafs reported with this bāʾ, the report al-Dānī calls higher in isnād, and without it: al-Muqniʿ 106, 115; al-Tabyīn 385, 386)",
    "6:32:7": "ولدار (wafi 256; al-Muqniʿ 107, 115; al-Tabyīn 478)",
    "5:54:5": "يرتدد (wafi 252; KFGQPC Qālūn, Warsh; al-Muqniʿ 107, 113, 115; al-Tabyīn 449)",
    "7:3:14": "يتذكرون (wafi 269; al-Muqniʿ 107, 115; al-Tabyīn 530)",
    "10:22:3": "ينشركم (wafi 287; the Shāmī muṣḥafs, al-Muqniʿ 108, 115; the Madinan ones have the sīn and yāʾ, so Abū Jaʿfar's two are written against theirs)",
    "6:63:12": "أنجيتنا (wafi 259; KFGQPC; al-Muqniʿ 97, 107, 116; al-Tabyīn 489, 490)",
    "7:141:2": "أنجاكم with an alif for the yāʾ and nūn (wafi 274; al-Muqniʿ 107, 108, 115)",
    "2:132:1": "وأوصى (wafi 211; KFGQPC Qālūn, Warsh print the alif; al-Muqniʿ 106, 112; al-Tabyīn 210)",
    "6:137:8": "شركائهم on a yāʾ (wafi 267; Ibn ʿĀmir's print p. 145; al-Muqniʿ 107, 115; al-Tabyīn 518)",
    "4:66:15": "قليلا with alif (wafi 246; Ibn ʿĀmir's print p. 89; al-Muqniʿ 107, 115; al-Tabyīn 404)",
    "17:93:19": "قال with a full alif in the muṣḥafs of Makkah and al-Shām (al-Muqniʿ, ed. Qamḥāwī p. 108; wafi 310; Ibn Kathīr's and Ibn ʿĀmir's prints p. 291 line 10)",
    # Hishām's إبراهام: no yāʾ tooth, the joint after the hāʾ stretched under a dagger alif, written with a tatweel under
    # it as at his places in al-Baqarah. Ibn ʿĀmir's print p. 98 (4:125); each of the 18
    # places outside al-Baqarah is on its own page
    **{s: f"Hishām's إبراهام with no yāʾ (wafi 210; al-Nashr 2/221, the Shāmī muṣḥafs; Ibn ʿĀmir's print p. {p})" for s, p in (
        ("4:125:12", 98), ("4:125:16", 98), ("4:163:13", 104), ("6:161:11", 150), ("9:114:4", 205),
        ("9:114:20", 205), ("14:35:3", 260), ("16:120:2", 281), ("16:123:7", 281), ("19:41:4", 308),
        ("19:46:6", 308), ("19:58:17", 309), ("29:31:4", 400), ("42:13:15", 484), ("51:24:5", 521),
        ("53:37:1", 527), ("57:26:4", 541), ("60:4:7", 549))},
    # Abū ʿAmr's خطاياكم, one tooth (Abū ʿAmr's print p171 L9; KFGQPC's Dūrī and Sūsī write two). His
    # خطاياهم 71:25:2 has the two teeth of the muṣḥafs (al-Muqniʿ 24, al-Tabyīn 1232), Ḥafṣ's letters, so it is not listed.
    "7:161:18": "Abū ʿAmr's خطاياكم with one tooth (wafi 276; Abū ʿAmr's print p. 171; two teeth in every muṣḥaf, al-Muqniʿ 24; al-Tabyīn 579, 580, and in KFGQPC's two: the one tooth is still to be ruled on)",
    "61:14:5": "أنصارا with the tanwīn's alif (wafi 370, idah 375; KFGQPC Qālūn, Warsh, Bazzī, Qunbul, Dūrī, Sūsī; no difference named in the rasm books read)",
    "61:14:6": "لله without the alif (wafi 370, idah 375; KFGQPC Qālūn, Warsh, Bazzī, Qunbul, Dūrī, Sūsī; no difference named in the rasm books read)",
    "81:24:5": "بظنين: KFGQPC writes ضظ, the prints a ḍād with a small ẓāʾ (wafi 378; Abū ʿAmr's print p. 586; one ḍād in every muṣḥaf, al-Muqniʿ 95, 96; al-Tabyīn 1274: the ẓāʾ is a mark of the prints, no letter of the rasm)",
    "91:15:1": "فلا with fāʾ (wafi 380; KFGQPC Qālūn, Warsh; al-Muqniʿ 112, 114, 115, 116; al-Tabyīn 1301)",
    "36:35:5": "عملت without the hāʾ (wafi 348; KFGQPC Shuʿbah; al-Muqniʿ 101, 110; al-Tabyīn 1025)",
    "39:64:4": "Ibn ʿĀmir's تأمرونني with two nūns (wafi 354; al-Muqniʿ 110; al-Tabyīn 1063)",
    "40:21:16": "Ibn ʿĀmir's منكم, kāf for hāʾ (wafi 354; al-Muqniʿ 110, 115; al-Tabyīn 1069, 1070)",
    "40:26:13": "وأن, the wāw without the alif before it (wafi 354; KFGQPC Qālūn, Warsh, Bazzī, Qunbul, Dūrī, Sūsī; al-Muqniʿ 110, 113, 115; al-Tabyīn 1070, 1071)",
    # (their 40:26:13 is empty, data/spine/slots.yaml: the wāw is read on 40:26:14)
    "40:26:14": "وأن, the wāw joined to أن (wafi 354; KFGQPC Qālūn, Warsh, Bazzī, Qunbul, Dūrī, Sūsī print one word; al-Muqniʿ 110, 113, 115; al-Tabyīn 1070, 1071)",
    "42:30:5": "بما without the fāʾ (wafi 356; KFGQPC Qālūn, Warsh; al-Muqniʿ 110, 113, 115, 116; al-Tabyīn 1092)",
    "43:71:9": "تشتهي without the second hāʾ (wafi 358; KFGQPC Shuʿbah, Bazzī, Qunbul, Dūrī, Sūsī; al-Muqniʿ 110, 111, 113, 116; al-Tabyīn 1106)",
    "46:15:4": "حسنا without the hamzah's alif (wafi 360; KFGQPC Qālūn, Warsh, Bazzī, Qunbul, Dūrī, Sūsī; al-Muqniʿ 101, 111, 116; al-Tabyīn 1118)",
    "46:17:6": "Hishām's أتعداني with one nūn (wafi 361; Ibn ʿĀmir's print p. 504; no difference named in the rasm books read, al-Muqniʿ 111, al-Tabyīn 1119)",
    "55:12:2": "Ibn ʿĀmir's ذا, the naṣb with an alif (wafi 365; al-Muqniʿ 112, 115; al-Tabyīn 1165)",
    "55:78:4": "Ibn ʿĀmir's ذو, with a wāw in the Shāmī muṣḥaf (wafi 366; al-Muqniʿ 112, 115; al-Tabyīn 1173)",
    "18:36:11": "منهما with the mīm (wafi 312; KFGQPC Qālūn, Warsh, Bazzī, Qunbul; al-Muqniʿ 108, 113, 115; al-Tabyīn 807)",
    "18:95:3": "Ibn Kathīr's مكنني with two nūns (wafi 315; KFGQPC Bazzī, Qunbul; al-Muqniʿ 108, 114; al-Tabyīn 821)",
    "23:87:2": "الله with the alif, no lām (wafi 327; KFGQPC Dūrī, Sūsī; al-Muqniʿ 24, 99, 108, 109, 115; al-Tabyīn 895, 896)",
    "23:89:2": "الله with the alif, no lām (wafi 327; KFGQPC Dūrī, Sūsī; al-Muqniʿ 24, 99, 108, 109, 115; al-Tabyīn 895, 896)",
    "25:25:5": "Ibn Kathīr's وننزل with two nūns (wafi 330; KFGQPC Bazzī, Qunbul; al-Muqniʿ 109, 114; al-Tabyīn 912)",
    "26:217:1": "فتوكل with fāʾ (wafi 333; KFGQPC Qālūn, Warsh; al-Muqniʿ 110, 113, 115; al-Tabyīn 940)",
    "27:21:7": "Ibn Kathīr's ليأتينني with two nūns (wafi 333; KFGQPC Bazzī, Qunbul; al-Muqniʿ 110, 114; al-Tabyīn 944, 945)",
    "28:37:1": "Ibn Kathīr's قال without wāw (wafi 338; KFGQPC Bazzī, Qunbul; al-Muqniʿ 110, 114; al-Tabyīn 967)",
    # the letter dropped in the rāwī's own print, not kept with the round zero
    "20:112:8": "Ibn Kathīr's يخف without the alif (wafi 322; Ibn Kathīr's print p. 319; KFGQPC Bazzī, Qunbul; no report of the muṣḥafs, by analogy only: al-Tabyīn 853)",
    "21:4:1": "قل without the alif (wafi 322; Qālūn's print p. 322; KFGQPC Qālūn, Warsh, Bazzī, Qunbul, Dūrī, Sūsī, Shuʿbah; without it in every muṣḥaf but the Kūfan, al-Muqniʿ 99, 108, 116; al-Tabyīn 857, 858, so Shuʿbah alone reads against his)",
    "21:30:1": "Ibn Kathīr's ألم without the wāw (wafi 322; Ibn Kathīr's print p. 324; KFGQPC Bazzī, Qunbul; al-Muqniʿ 108, 114)",
}

def problems(slot: str, hafs: str, text: str) -> list[str]:
    """[] when the text keeps Ḥafṣ's skeleton, or the slot is in RASM."""
    if slot in RASM or skeleton(text) == skeleton(hafs):
        return []
    return [f"changes the rasm of {hafs} ({skeleton(hafs)} → {skeleton(text)}): keep Ḥafṣ's letters and "
            "write the reading with the small marks (ىٰ, ٰ, ۧ, the round zero U+0652 on a letter never read, ۠, the "
            "hamzah's seat), or list the slot in "
            "checks/farsh_rasm.py RASM with the print that shows the letter"]
