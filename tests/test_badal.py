"""The badal after a changed hamzah (the third thaw of 2026-12-05; each test fails on 27360a5).

JaaAl: at جاء آل the badal's lengths are the tas-hīl's; the ibdāl fixes the length (wafi 94; usul_problems
jaa_al_badal_free_of_ibdal).
Alan: the lām of آلآن is its own badal choice, bound by budur 146-147's combinations (alan_badal_one_choice)."""
import itertools
import unittest

from mushaf_data import usul_tables
from mushaf_data.api import Mushaf


M = None


def m() -> Mushaf:
    global M
    if M is None:
        M = Mushaf()
    return M


def word(rawi, slot, choice=None, stop=None):
    su, ay = slot.split(":")[:2]
    return next(w for w in m().read(rawi, f"{su}:{ay}", choice=choice, stop=stop) if w.slot == slot)


def rule(w, cat):
    return next((r for r in w.rules if r.cat == cat), None)


class JaaAl(unittest.TestCase):
    def test_badal_only_on_the_tashil(self):
        k = "hamzatayn_kal_fath@15:61:2"
        self.assertIsNotNone(rule(word("warsh", "15:61:3", {k: "tashil_thaniya"}), "badal"))
        for w in ("ibdal_thaniya", "ibdal_thaniya_ishba"):
            x = word("warsh", "15:61:3", {k: w, "badal": "tul", "madd_arid": "ishba"})
            self.assertIsNone(rule(x, "badal"), w)
        self.assertEqual(word("warsh", "15:61:3", {k: "ibdal_thaniya"}).text, "الَ")


class Alan(unittest.TestCase):
    def combos(self, ref, slot):
        c = m().choices("warsh", ref)
        h, lam = f"hamzatayn_wasl@{slot}", f"badal@{slot}"
        ok = set()
        for b, x, y in itertools.product(c.get("badal", [None]), c[h], c[lam]):
            ch = {h: x, lam: y, "madd_arid": "ishba"}
            if b:
                ch["badal"] = b
            try:
                m().read("warsh", ref, choice=ch)
                ok.add((b, x, y))
            except ValueError:
                pass
        return ok

    def test_with_amantum_before(self):
        ok = self.combos("10:51", "10:51:7")
        self.assertEqual(len(ok), 13)  # budur 147, the third state
        self.assertIn(("tul", "wasl_ibdal_alif", "qasr"), ok)  # ṭūl in ءَامَنتُم, qaṣr in the lām
        self.assertNotIn(("qasr", "wasl_ibdal_alif", "tul"), ok)
        self.assertNotIn(("tul", "wasl_ibdal_qasr", "tul"), ok)

    def test_alone_and_with_aya_after(self):
        self.assertEqual(len(self.combos("10:91", "10:91:1")), 7)  # the first state
        ok = self.combos("10:91-92", "10:91:1")
        self.assertEqual(len(ok), 13)  # the fifth state
        self.assertIn(("tawassut", "wasl_tashil", "qasr"), ok)
        self.assertNotIn(("qasr", "wasl_tashil", "tawassut"), ok)


    def test_every_alan_place_is_bound(self):
        # a lām with its own key and no constraint would be free of the hamzat al-waṣl (broken input: a third place in alan_places)
        from mushaf_data.constraints import CONSTRAINTS
        named = {k for c in CONSTRAINTS for k in c.get("cats", [])}
        self.assertEqual(usul_tables.alan_places(), {"10:51:7", "10:91:1"})
        for s in usul_tables.alan_places():
            self.assertIn(f"badal@{s}", named)


if __name__ == "__main__":
    unittest.main()
