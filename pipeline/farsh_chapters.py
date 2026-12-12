"""Where each sūrah's farsh chapter is in al-Wāfī and al-Īḍāḥ (PDF pages), and how a yāʾ word ends: what
`pipeline.farsh_books` reads to place a row by the order of the book's chapter and to match a table's listed places."""
from __future__ import annotations

# the surah's farsh chapter in each book (PDF pages)
CHAPTERS = {"001": {"wafi": range(50, 53), "idah": range(52, 56)},  # سورة أم القرآن
            "002": {"wafi": range(199, 232), "idah": range(187, 223)},
            "003": {"wafi": range(231, 243), "idah": range(223, 231)},
            # each chapter's heading page is shared with the one before it (wafi 250 المائدة, 255
            # الأنعام; idah 239 المائدة, 243 الأنعام)
            "004": {"wafi": range(243, 251), "idah": range(231, 240)},
            "005": {"wafi": range(250, 256), "idah": range(239, 244)},
            "006": {"wafi": range(255, 270), "idah": range(243, 257)},  # wafi 269: قيما, then الأعراف
            # 2026-12-02: wafi 278 الأنفال, 281 التوبة, 284 يونس; idah 264 الأنفال, 269 التوبة, 274 يونس
            "007": {"wafi": range(269, 279), "idah": range(257, 265)},
            "008": {"wafi": range(278, 282), "idah": range(264, 270)},
            "009": {"wafi": range(281, 285), "idah": range(269, 275)},
            # 2026-12-02 (batch 2): wafi 289 هود, 293 يوسف; idah 278 هود, 283 يوسف
            "010": {"wafi": range(284, 290), "idah": range(274, 279)},
            "011": {"wafi": range(289, 294), "idah": range(278, 284)},
            # 2026-12-02 (batch 3): wafi 293 يوسف, 298 الرعد, 301 إبراهيم; idah 283 «سورة يوسف والرعد» (one chapter, al-Raʿd's
            # rows from idah 285), 287 إبراهيم
            "012": {"wafi": range(293, 299), "idah": range(283, 287)},
            "013": {"wafi": range(298, 302), "idah": range(285, 288)},
            # 2026-12-03 (batch 4): wafi 301 إبراهيم, 303 الحجر, 305 النحل; idah 287 (one heading for
            # Ibrāhīm to al-Kahf, one
            # chapter; its sub-headings: al-Ḥijr on 289, al-Naḥl on 290)
            "014": {"wafi": range(301, 304), "idah": range(287, 290)},
            "015": {"wafi": range(303, 306), "idah": range(289, 291)},
            # 2026-12-04 (batch 5): wafi 305 النحل, 307 الإسراء (heading at the top: al-Naḥl ends on 306), 310 الكهف;
            # idah 290 al-Naḥl's sub-heading, 293 «فرش حروف سورة الإسراء», 299 «سورة الكهف» (298 is a blank page)
            "016": {"wafi": range(305, 307), "idah": range(290, 294)},
            "017": {"wafi": range(307, 311), "idah": range(293, 298)},
            # 2026-12-06 (sūrahs 18-114, one run). A chapter's heading page is shared with the chapter before it unless
            # the heading is at the top of the page. al-Wāfī: one chapter per sūrah to Fuṣṣilat, then chapters of several
            # sūrahs (shared ranges). Headings: 310 al-Kahf, 316 Maryam, 319 Ṭāhā (top), 322 al-Anbiyāʾ, 324 al-Ḥajj
            # (top), 326 al-Muʾminūn (top), 328 al-Nūr, 330 al-Furqān, 332 al-Shuʿarāʾ, 333 al-Naml, 337 al-Qaṣaṣ,
            # 339 al-ʿAnkabūt (top), 340 al-Rūm to Sabaʾ, 345 Sabaʾ and Fāṭir, 348 Yā-Sīn, 350 al-Ṣāffāt, 352 Ṣād,
            # 353 al-Zumar, 354 Ghāfir, 355 Fuṣṣilat, 356 al-Shūrā, al-Zukhruf and al-Dukhān, 359 al-Jāthiyah and
            # al-Aḥqāf, 361 Muḥammad to al-Raḥmān, 364 al-Raḥmān, 367 al-Wāqiʿah and al-Ḥadīd (top), 368 al-Mujādalah
            # to Nūn, 372 Nūn to al-Qiyāmah (top), 375 al-Qiyāmah to al-Nabaʾ (top), 377 al-Nabaʾ to al-ʿAlaq (top),
            # 380 al-ʿAlaq to the end, 382 al-takbīr.
            # al-Īḍāḥ: chapters of several sūrahs, split where the editor's sub-headings allow. Chapters: 299 al-Kahf,
            # 305 Maryam to al-Furqān, 323 al-Furqān to al-Rūm, 331 al-Rūm, Luqmān and al-Sajdah, 335 al-Aḥzāb, Sabaʾ
            # and Fāṭir, 343 Yā-Sīn and al-Ṣāffāt, 351 Ṣād to al-Aḥqāf, 363 al-Aḥqāf to al-Raḥmān, 369 al-Raḥmān to
            # al-Mumtaḥanah, 375 al-Mumtaḥanah to al-Jinn, 379 al-Jinn to al-Mursalāt, 385 al-Mursalāt to al-Ghāshiyah,
            # 391 al-Ghāshiyah to the end, 395 the khātimah; every one at the top of its page. Sub-headings: 309 Ṭāhā
            # (top), 314 al-Anbiyāʾ, 315 al-Ḥajj, 317 al-Muʾminūn, 319 al-Nūr (top), 324 al-Shuʿarāʾ, 325 al-Naml,
            # 328 al-Qaṣaṣ, 329 al-ʿAnkabūt, 333 Luqmān, 334 al-Sajdah, 337 Sabaʾ (top), 340 Fāṭir, 348 al-Ṣāffāt (top),
            # 353 al-Zumar, 354 Ghāfir (top), 355 Fuṣṣilat, 356 al-Shūrā, 357 al-Zukhruf, 360 al-Dukhān (top) and
            # al-Jāthiyah, 363 al-Aḥqāf, 364 al-Qitāl (top), 365 al-Fatḥ and al-Ḥujurāt, 370 al-Ḥadīd, 371 al-Mujādalah
            # and al-Ḥashr, 379 al-Jinn. Blank sheets: 298, 342, 362, 374, 378, 384, 390.
            "018": {"wafi": range(310, 317), "idah": range(299, 305)},
            "019": {"wafi": range(316, 319), "idah": range(305, 309)},
            "020": {"wafi": range(319, 323), "idah": range(309, 315)},
            "021": {"wafi": range(322, 324), "idah": range(314, 316)},
            "022": {"wafi": range(324, 326), "idah": range(315, 318)},
            "023": {"wafi": range(326, 329), "idah": range(317, 319)},
            "024": {"wafi": range(328, 331), "idah": range(319, 323)},
            "025": {"wafi": range(330, 333), "idah": range(323, 325)},
            "026": {"wafi": range(332, 334), "idah": range(324, 326)},
            "027": {"wafi": range(333, 338), "idah": range(325, 329)},
            "028": {"wafi": range(337, 339), "idah": range(328, 330)},
            "029": {"wafi": range(339, 341), "idah": range(329, 331)},
            "030": {"wafi": range(340, 346), "idah": range(331, 334)},
            "031": {"wafi": range(340, 346), "idah": range(333, 335)},
            "032": {"wafi": range(340, 346), "idah": range(334, 335)},
            "033": {"wafi": range(340, 346), "idah": range(335, 337)},
            "034": {"wafi": range(345, 349), "idah": range(337, 341)},
            "035": {"wafi": range(345, 349), "idah": range(340, 342)},
            "036": {"wafi": range(348, 351), "idah": range(343, 348)},
            "037": {"wafi": range(350, 353), "idah": range(348, 351)},
            "038": {"wafi": range(352, 354), "idah": range(351, 354)},
            "039": {"wafi": range(353, 355), "idah": range(353, 354)},
            "040": {"wafi": range(354, 356), "idah": range(354, 356)},
            "041": {"wafi": range(355, 357), "idah": range(355, 357)},
            "042": {"wafi": range(356, 360), "idah": range(356, 358)},
            "043": {"wafi": range(356, 360), "idah": range(357, 360)},
            "044": {"wafi": range(356, 360), "idah": range(360, 361)},
            "045": {"wafi": range(359, 362), "idah": range(360, 362)},
            "046": {"wafi": range(359, 362), "idah": range(363, 364)},
            "047": {"wafi": range(361, 365), "idah": range(364, 366)},
            "048": {"wafi": range(361, 365), "idah": range(365, 366)},
            **{f"{s:03d}": {"wafi": range(361, 365), "idah": range(365, 369)} for s in range(49, 55)},
            "055": {"wafi": range(364, 367), "idah": range(369, 371)},
            "056": {"wafi": range(367, 369), "idah": range(369, 371)},
            "057": {"wafi": range(367, 369), "idah": range(370, 372)},
            **{f"{s:03d}": {"wafi": range(368, 372), "idah": range(371, 374)} for s in (58, 59)},
            **{f"{s:03d}": {"wafi": range(368, 372), "idah": range(375, 378)} for s in range(60, 68)},
            **{f"{s:03d}": {"wafi": range(372, 375), "idah": range(375, 378)} for s in range(68, 72)},
            **{f"{s:03d}": {"wafi": range(372, 375), "idah": range(379, 384)} for s in range(72, 75)},
            **{f"{s:03d}": {"wafi": range(375, 377), "idah": range(379, 384)} for s in (75, 76)},
            "077": {"wafi": range(375, 377), "idah": range(385, 390)},
            **{f"{s:03d}": {"wafi": range(377, 381), "idah": range(385, 390)} for s in range(78, 88)},
            **{f"{s:03d}": {"wafi": range(377, 381), "idah": range(391, 396)} for s in range(88, 96)},
            **{f"{s:03d}": {"wafi": range(380, 383), "idah": range(391, 396)} for s in range(96, 115)}}

# how the Ḥafṣ word ends: a yāʾ al-iḍāfah, or the kasrah left where a yāʾ zāʾidah is dropped
END = {"ya_idafa": "\u064a[\u064e\u06e1\u0653\u0670]*[\u06d6-\u06dc]*$",
       "ya_zaida": "\u0650[\u06e5\u06e6]?[\u06d6-\u06dc]*$"}
