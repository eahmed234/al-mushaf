"""The rasm is kept (Eisa, 2026-12-04): a farsh text changes the letters of Ḥafṣ's word only where the rāwī's muṣḥaf does.

A reading that changes only a vowel, a madd or a hamzah is written on Ḥafṣ's skeleton with the small marks the prints
use: a dagger alif on a dotless yāʾ (مُوَلَّىٰهَا 2:148, Ibn ʿĀmir's print p. 23), a dagger alif for an added alif
(سَٰحِرٞ, دَٰرَسۡتَ), a small yāʾ (أَفۡـِٔـۧدَةٗ), a small zero on a letter not read in waṣl (يَتَسَنَّه۠), the hamzah on
the rasm's own seat or on the line (رَؤُفٞ, هُزۡؤٗا, جَبۡرَءِيلَ). A full letter that is not in Ḥafṣ's skeleton is
allowed only where the rāwī's muṣḥaf has it (`RASM`, with the print or page that shows it) or while Eisa decides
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
    # Hishām's إبراهام: no yāʾ tooth (Ibn ʿĀmir's print p. 98, 4:125)
    **{s: "Hishām's إبراهام with no yāʾ (wafi 210; Ibn ʿĀmir's print p. 98)" for s in
       ("4:125:12", "4:125:16", "4:163:13", "6:161:11", "9:114:4", "9:114:20", "14:35:3", "16:120:2",
        "16:123:7")},
}

# Slots waiting on Eisa: the text stays as written until he rules (STATUS, Waits on Eisa). Slot → question.
OPEN = {
    **{s: "Qunbul's and Ruways' سراط: KFGQPC's Qunbul writes صِۜرَٰطَ (ṣād with a small sīn); the data writes سِرَٰطَ" for s in
       ("1:6:2", "1:7:1", "2:142:20", "2:213:48", "3:51:7", "3:101:16", "4:68:2", "4:175:14", "5:16:17", "6:39:16",
        "6:87:8", "6:126:2", "6:153:3", "6:161:6", "7:16:6", "7:86:4", "10:25:10", "11:56:17", "14:1:14", "15:41:3",
        "16:76:28", "16:121:6")},
    "5:89:10": "Ibn Dhakwān's عاقدتم: no print of his riwāyah (the Ibn ʿĀmir print, p. 122, is Hishām's); عَٰقَدتُّمُ?",
    "9:19:2": "Ibn Wardān's سقاة (his second wajh): the print p. 189 keeps سِقَايَةَ in the line, سُقَاةَ in the margin",
    "9:19:4": "Ibn Wardān's عمرة (his second wajh): the print p. 189 keeps وَعِمَارَةَ in the line, وَعَمَرَةَ in the margin",
    "10:16:8": "Qunbul's ولأدراكم: KFGQPC's Qunbul prints وَلَا; the Ibn Kathīr print p. 210 marks the alif",
    "7:161:18": "Abū ʿAmr's خطاياكم: the data خَطَٰيَٰكُمۡ, KFGQPC's Dūrī and Sūsī خَطَٰيَىٰكُمۡ",
    "8:42:29": "حيي: KFGQPC's Warsh writes حَيِيَ, its Qālūn, Bazzī, Shuʿbah حَـِۧيَ (the first yāʾ small)",
}


def problems(slot: str, hafs: str, text: str) -> list[str]:
    """[] when the text keeps Ḥafṣ's skeleton, or the slot is in RASM or OPEN."""
    if slot in RASM or slot in OPEN or skeleton(text) == skeleton(hafs):
        return []
    return [f"{slot}: {text} changes the rasm of {hafs} ({skeleton(hafs)} → {skeleton(text)}): keep Ḥafṣ's letters and "
            "write the reading with the small marks (ىٰ, ٰ, ۧ, ۠, the hamzah's seat), or list the slot in "
            "pipeline.farsh_rasm.RASM with the print that shows the letter"]


def scan(per: dict | None = None) -> list[str]:
    """Every group of data/farsh_text (or `per`: sūrah → slot → entry) that changes the rasm outside RASM and OPEN."""
    if per is None:
        from mushaf_data import yamlio
        from mushaf_data.paths import DATA
        per = {int(f.stem): yamlio.safe_load(f.read_text(encoding="utf-8")) or {}
               for f in sorted((DATA / "farsh_text").glob("*.yaml"))}
    return [p for _, d in sorted(per.items()) for s, e in d.items() for g in e["groups"]
            for p in problems(s, e["hafs"], g["text"])]
