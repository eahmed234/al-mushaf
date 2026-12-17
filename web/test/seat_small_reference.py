"""Words for the small letter on a kept seat test (web/test/seat_small.test.ts): every stop form the waqf stratum writes
(mushaf_model/waqf.py; every combination, every option, both orders) of every word the model reads with a hamzah, alone
and after a word ending in each vowel and in a sākin, that has a small wāw or yāʾ over a kept seat (ى و ا with U+08F3
or U+06E7) or the tas-hīl dot below an alif (U+065C), written to web/test/seat_small_reference.json; and those with the tas-hīl
dot on a wāw seat (و۬, web/test/waw_dot.test.ts), written to web/test/waw_dot_reference.json; and every stop form
that sets a sign the word did not have (U+06EC, U+065C, U+08F3, U+06E7, U+0670, U+0652), with the indices of those
signs (web/test/stop_signs.test.ts), written to web/test/stop_signs_reference.json; the words with an imālah class are
taken also as Ḥamzah's ruwāt read them at a stop (an eased hamzah with its imālah). Run from the repo root:

    python3 web/test/seat_small_reference.py
"""
import collections
import json
import re
import sys
import unicodedata
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from mushaf_model import waqf as Q                     # noqa: E402
from mushaf_model.decode import decode                 # noqa: E402
from mushaf_model.sources import farsh_texts, words    # noqa: E402
from mushaf_model.validate import HAMZAHS              # noqa: E402
from mushaf_model.write import write                   # noqa: E402

SIGN = re.compile("[ىوا][ً-ْۡٓ]*[ࣳۧ]|اٜ")
texts = {t for t in words().values() if set(t) & HAMZAHS} | \
    {g["text"] for e in farsh_texts().values() for g in e.get("groups") or [] if g.get("text") and set(g["text"]) & HAMZAHS}
# and each word with an imālah class as Ḥamzah's ruwāt read it at a stop (strata a-e, their first values): an eased
# hamzah keeps its imālah (رٜـٜ۬ا, the imālah sign under the standing dot)
from mushaf_model.base import base                     # noqa: E402
from mushaf_model.rules import RULES, Passage, run     # noqa: E402
from mushaf_model.statements import Params             # noqa: E402
for slot, t in words().items():
    b = base(slot) if set(t) & HAMZAHS else None
    if not b or not any(x.startswith("imala") for s in b for x in s.tags):
        continue
    for rawi in ("khalaf_an_hamzah", "khallad"):
        w = list(b)
        run(Passage([w], {0}), Params(rawi, [slot], {}, words=[w]), [r for r in RULES if r.stratum != "f"])
        texts.add(write(w))
prevs = [None] + [decode(words()[x]) for x in ("2:283:15", "10:79:2", "18:96:15", "2:140:13")]
WAW_DOT = re.compile("\u0648[\u064b-\u0652\u06e1\u0653]*\u06ec")
SIGNS = set("\u06ec\u065c\u08f3\u06e7\u0670\u0652")
out, waw, new = set(), set(), {}


def clusters(x):
    """Each letter with its marks: (text, code-point indices)."""
    cs = []
    for i, c in enumerate(x):
        if cs and unicodedata.category(c) == "Mn":
            cs[-1][1].append(i)
        else:
            cs.append([c, [i]])
    return [("".join(x[k] for k in ix), ix) for _, ix in cs]


def added(t, f):
    """The indices in `f` of the signs a letter of `t` did not have (a letter with marks unchanged keeps its own)."""
    have, ix = collections.Counter(s for s, _ in clusters(t)), set()
    for s, k in clusters(f):
        if have[s] > 0:
            have[s] -= 1
        else:
            ix |= {j for j in k if f[j] in SIGNS}
    return ix



for t in sorted(texts):
    try:
        w = decode(t)
    except Exception:
        continue
    for sc in ("final", "all"):
        for pv in prevs:
            for o in Q.ORDERS:
                try:
                    cs = Q.combos(w, sc, prev=pv, order=o, **Q.ALL_OPTIONS)
                except Q.Unsupported:
                    continue
                for c in cs:
                    f = write(Q.apply(w, c))
                    if SIGN.search(f):
                        out.add(f)
                    if WAW_DOT.search(f):
                        waw.add(f)
                    if f != t and (ix := added(t, f)):
                        new.setdefault(f, set()).update(ix)
Path(__file__).with_name("seat_small_reference.json").write_text(json.dumps(sorted(out), ensure_ascii=False, indent=0) + "\n")
Path(__file__).with_name("waw_dot_reference.json").write_text(json.dumps(sorted(waw), ensure_ascii=False, indent=0) + "\n")
Path(__file__).with_name("stop_signs_reference.json").write_text(
    "[\n" + ",\n".join(json.dumps([f, sorted(v)], ensure_ascii=False) for f, v in sorted(new.items())) + "\n]\n")
print(len(out), "words,", len(waw), "with the dot on a wāw,", len(new), "with a sign added")
