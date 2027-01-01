//! The signs a letter has in some readings alone, with the pages they rest on: what [`super::signs_known`] lets through.

/// Signs that no reading of [`super::HELD`] writes and that are right, being proper to the readings that have them.
pub struct Proper {
    /// As [`super::said_signs`] names them.
    pub signs: &'static [&'static str],
    pub who: &'static str,
    /// The only words that have them; where a rule writes them, one such word and `more`.
    pub at: &'static [&'static str],
    pub more: bool,
    /// They have them at a stop alone.
    pub stop: bool,
    pub why: &'static str,
}
pub const PROPER: &[Proper] = &[
    Proper {
        signs: &[
            "U+0627 U+06DC", "U+064A U+06DC", "letter U+06DC", "letter U+06DC end", "letter U+0653 U+06DC",
            "letter U+0653 U+06DC end",
        ],
        who: "abu_jafar",
        at: &["19:1:1"],
        more: true,
        stop: false,
        why: "his sakt on each of the opening letters (idah 188)",
    },
    Proper {
        signs: &["U+0640 U+0650 U+06EC"],
        who: "abu_jafar",
        at: &["2:40:2"],
        more: true,
        stop: false,
        why: "an eased hamzah inside the word that has no seat: the dot on its kashida, with its kasrah (idah 112-113)",
    },
    Proper {
        signs: &["U+0640 U+08F3"],
        who: "abu_jafar",
        at: &["33:51:5", "70:13:3"],
        more: false,
        stop: false,
        why: "a sākin hamzah changed to a wāw (idah 102) before the wāw of the rasm: a small wāw on the hamzah's kashida",
    },
    Proper {
        signs: &["U+064A U+064E U+0651 U+0653 U+0670"],
        who: "khalaf_an_hamzah",
        at: &["2:21:1"],
        more: true,
        stop: false,
        why: "his idghām without ghunnah doubles the yāʾ (wafi 138), here the vocative's, which has a madd",
    },
    Proper {
        signs: &["letter U+06E0 end"],
        who: "hamzah kisai yaqub khalaf_ashir",
        at: &["2:259:42", "6:90:6", "69:19:9", "69:20:5", "69:25:10", "69:26:4", "69:28:4", "69:29:3", "101:10:4"],
        more: false,
        stop: false,
        why: "a hāʾ al-sakt read at a stop only (wafi 223, 372; idah 152)",
    },
    Proper {
        signs: &["letter U+0651 U+065E"],
        who: "ibn_amir",
        at: &["57:10:30"],
        more: false,
        stop: false,
        why: "the rafʿ (wafi 367) of a word whose rasm has the naṣb's alif after it",
    },
    Proper {
        signs: &["letter U+0657 end"],
        who: "yaqub",
        at: &["4:90:11"],
        more: false,
        stop: false,
        why: "the naṣb with tanwīn of a tāʾ al-taʾnīth written open, so with no alif after it (idah 233)",
    },
    Proper {
        signs: &["U+0648 U+064E U+0651 U+06E2"],
        who: "yaqub",
        at: &["6:108:10"],
        more: false,
        stop: false,
        why: "a doubled wāw with a fatḥ tanwīn (idah 250) before a bāʾ",
    },
    Proper {
        signs: &["letter U+0653 U+065C U+0670"],
        who: "hamzah khalaf_ashir",
        at: &["26:61:2"],
        more: false,
        stop: false,
        why: "a tilted rāʾ whose small alif has a madd (budur 232)",
    },
    // of a stop: decisions.md, "Stop forms keep the rasm"
    Proper {
        signs: &[
            "U+0627 U+065C", "U+0627 U+065C end", "U+0627 U+06EC end", "U+0648 U+06EC end", "U+064A U+06EC end",
            "U+0648 U+0651", "U+0648 U+0651 end", "U+064A U+0651 end",
        ],
        who: "hamzah hisham",
        at: &["5:29:4"],
        more: true,
        stop: true,
        why: "a hamzah stopped on: eased, its seat with the dot, below an alif for a kasrah; or merged into the wāw or \
              yāʾ before it",
    },
    Proper {
        signs: &[
            "U+0627 U+064F U+06E7", "U+0640 U+064E U+06E7", "U+0640 U+064F U+06E7", "U+0640 U+08F3", "U+0648 U+06E7",
            "U+0649 U+0650 U+08F3", "U+0649 U+08F3", "U+0671 U+0670", "U+06E6 U+064F",
        ],
        who: "hamzah",
        at: &["2:283:16"],
        more: true,
        stop: true,
        why: "a hamzah changed at a stop to another letter than its seat's: that letter small, over the seat, a \
              kashida or the hamzat al-waṣl, or in its place",
    },
    Proper {
        signs: &["U+0627 U+065C U+06EC", "U+0640 U+065C U+06EC"],
        who: "hamzah",
        at: &["53:11:5"],
        more: true,
        stop: true,
        why: "a hamzah eased at a stop that keeps its imālah (budur 232)",
    },
    Proper {
        signs: &["U+0640 U+0653 U+0670"],
        who: "hamzah",
        at: &["60:4:14"],
        more: false,
        stop: true,
        why: "the small alif after a hamzah eased on a kashida has a kashida of its own, and its madd",
    },
    Proper {
        signs: &["letter U+0657 U+065C", "letter U+0651 U+0657 U+065C"],
        who: "warsh abu_amr hamzah kisai khalaf_ashir",
        at: &["20:129:9"],
        more: true,
        stop: true,
        why: "the alif under a fatḥ tanwīn, tilted at a stop alone (wafi 156-157), where the word keeps its tanwīn as written on",
    },
    Proper {
        signs: &["U+0648 U+0657 U+065C", "letter U+064B U+065C"],
        who: "warsh abu_amr shuba hamzah kisai khalaf_ashir",
        at: &["20:58:14", "75:36:5"],
        more: true,
        stop: true,
        why: "the same",
    },
    Proper {
        signs: &["U+0648 U+064B U+065C"],
        who: "hamzah kisai khalaf_ashir",
        at: &["79:16:6"],
        more: false,
        stop: true,
        why: "the same",
    },
    Proper {
        signs: &["U+0626 U+065C", "U+064A U+0651 U+065C"],
        who: "kisai",
        at: &["98:6:16"],
        more: true,
        stop: true,
        why: "the letter before a hāʾ al-taʾnīth, tilted at a stop (wafi 158)",
    },
    Proper {
        signs: &["U+0649 U+0653 U+0670"],
        who: "ruways",
        at: &["5:31:13", "11:72:2", "12:84:4", "25:28:1", "39:56:4"],
        more: false,
        stop: true,
        why: "the hāʾ al-sakt of the lament at a stop, the alif before it with its full madd (idah 151)",
    },
];
