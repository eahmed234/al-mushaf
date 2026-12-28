"""The twenty ruwāt of the Shāṭibiyyah and the Durrah, in the order of the qurrāʾ."""

RUWAT = [
    "qalun", "warsh", "bazzi", "qunbul", "duri_abuamr", "susi", "hisham", "ibn_dhakwan",
    "shuba", "hafs", "khalaf_an_hamzah", "khallad", "abul_harith", "duri_kisai",
    "ibn_wardan", "ibn_jammaz", "ruways", "rawh", "ishaq", "idris",
]
SEVEN = RUWAT[:14]  # the Shāṭibiyyah's fourteen

QARI = {
    "nafi": ["qalun", "warsh"], "ibn_kathir": ["bazzi", "qunbul"], "abu_amr": ["duri_abuamr", "susi"],
    "ibn_amir": ["hisham", "ibn_dhakwan"], "asim": ["shuba", "hafs"], "hamzah": ["khalaf_an_hamzah", "khallad"],
    "kisai": ["abul_harith", "duri_kisai"], "abu_jafar": ["ibn_wardan", "ibn_jammaz"], "yaqub": ["ruways", "rawh"],
    "khalaf_ashir": ["ishaq", "idris"],
}


def parent(reading: str) -> str | None:
    """The rāwī of a reading beside the twenty (`hafs-tayyibah`: Ḥafṣ by other ways, docs/packs.md); None for another id. Such
    a reading is its parent's wherever the data does not name it. The engine has the list of them (engine/src/rawi.rs)."""
    rawi, _, ways = reading.partition("-")
    return rawi if ways and rawi in RUWAT else None


def in_order(readings) -> list[str]:
    """The readings of a set, each once: the twenty in their order, then those beside them."""
    return [r for r in RUWAT if r in readings] + sorted(r for r in set(readings) - set(RUWAT) if parent(r))
