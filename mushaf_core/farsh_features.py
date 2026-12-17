"""A farsh reading the letters can't show: its text plus a feature on one letter (ruled 2026-12-01).

data/farsh_text keeps, per farsh place, the twenty grouped by the text each reads. Every group has
letters. A reading whose difference the letters can't carry (Khalaf's ishmām of the ṣād, Hishām's
ishmām of قِيلَ, al-Dūrī's ikhtilās in بَارِئِكُمۡ) is the letters he pronounces it on plus a feature:

    feature: {name: ishmam, at: 2, of: ص, into: ز}     # ٱلصِّرَٰطَ, Khalaf (wafi 50)
    feature: {name: ishmam, at: 0, of: "ِ", into: "ُ"}   # قِيلَ, Hishām (wafi 201)
    feature: {name: ikhtilas, at: 3}                  # بَارِئِكُمۡ, al-Dūrī (wafi 203)

- `name`: one of FARSH_FEATURES, a closed set: ishmām and ikhtilās (the farsh of sūrahs 1-6), imala and taqlil (below;
  tas-hīl is not one: the letters carry it, U+06EC on the hamzah's seat, as KFGQPC and the engine write it).
- `at`: the letter, an index into `text.clusters(text)`, the same indexing as `Rule.at` (mushaf_model.records),
  so a renderer marks farsh features and uṣūl features alike.
- `of` / `into` (ishmām only): what is mixed with what, as the page states it. The same name covers a
  letter mixed with a letter's sound (the ṣād with the zāy: wafi 50, 247) and a vowel mixed with a vowel
  (the kasrah with the ḍammah: wafi 201, idah 189); a mark needs to know which. `of` is in the letter
  at `at` (its base letter, or one of its marks), which the validator checks.
- ikhtilās needs nothing more: it shortens the vowel the letter at `at` already carries (wafi 203:
  "الإتيان بثلثى حركة الحرف").

    feature: {name: taqlil, at: 3}                    # يَٰبُشۡرٰ۪يَ, Warsh (wafi 295)
    feature: {name: imala, at: 3}                     # the same letters, Abū ʿAmr's imālah (wafi 295, budur 162)

- imala / taqlil: the degree of the imālah the sign on the letter at `at` stands for (U+065C or U+06EA: one sign in
  the letters for both, docs/render.md "Three signs"); added 2026-12-17 for a farsh text that writes the sign itself,
  which no uṣūl rule reaches. Each needs nothing more; the letter must carry the sign. Two groups of a place with the
  same letters and the two degrees stay two by their keys; a choice named by the bare text (saved before the split)
  reads the first of them (mushaf_model.span `pick`).

A group's key (`group_key`) is its text plus its feature, so two groups with the same letters that
differ by a feature (Khallād's ٱلصِّرَٰطَ, plain and with ishmām) stay two; the API's farsh choice
(`farsh:<slot>`) takes these keys.
"""
from __future__ import annotations

from .text import clusters

FATHA, DAMMA, KASRA = "َ", "ُ", "ِ"

# name → the fields it needs besides `name` and `at`
FARSH_FEATURES = {
    "ishmam": ("of", "into"),
    "ikhtilas": (),
    "imala": (),
    "taqlil": (),
}
IMALA_SIGNS = ("\u065c", "\u06ea")   # the imālah sign: the low dot and KFGQPC's lozenge


def group_key(g: dict) -> str:
    """The text, and the feature where there is one: what tells one group's reading from another's."""
    f = g.get("feature")
    return g["text"] if not f else f"{g['text']} +{f['name']}@{f['at']}"


def check_feature(text: str | None, f) -> list[str]:
    """What is wrong with a group's feature on its text ([] if nothing)."""
    if f is None:
        return []
    if not isinstance(f, dict) or f.get("name") not in FARSH_FEATURES:
        return [f"feature {f!r} is not one of {sorted(FARSH_FEATURES)}"]
    need = FARSH_FEATURES[f["name"]]
    errs = []
    extra = set(f) - {"name", "at", *need}
    if extra:
        errs.append(f"feature {f['name']}: fields it doesn't take: {sorted(extra)}")
    missing = [k for k in need if not f.get(k)]
    if missing:
        errs.append(f"feature {f['name']}: missing {missing}")
    cl = clusters(text or "")
    at = f.get("at")
    if not isinstance(at, int) or isinstance(at, bool) or not 0 <= at < len(cl):
        return errs + [f"feature {f['name']}: letter {at!r} is not in the text (it has {len(cl)})"]
    c = cl[at]
    if f["name"] == "ishmam" and f.get("of") and f["of"] not in c:
        errs.append(f"feature ishmam: {f['of']!r} is not in letter {at} ({c!r})")
    if f["name"] == "ikhtilas" and not {FATHA, DAMMA, KASRA} & set(c[1:]):
        errs.append(f"feature ikhtilas: letter {at} ({c!r}) has no vowel to shorten")
    if f["name"] in ("imala", "taqlil") and not set(IMALA_SIGNS) & set(c):
        errs.append(f"feature {f['name']}: letter {at} ({c!r}) has no imālah sign")
    return errs
