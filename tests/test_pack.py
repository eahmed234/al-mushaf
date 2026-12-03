"""Reading packs (render/pack.py): a client with no engine resolves any choice on a page to the engine's own page view.

Builds a few page packs here (not from build/pack) and checks them against render.page.page_view: the default, every
single switch, random multi-key choices; the constraints as data against mushaf_data.constraints.allowed; the
catalogue's invariants. The big sampled proof is `python -m render.pack prove` (build/pack/proof.json)."""
import itertools
import random
import unittest

from mushaf_data import api
from mushaf_data.constraints import allowed
from render import page as P
from render import pack as K

from .needs import sources

# (rāwī, page): Warsh's badal taḥrīr (3, 19); a farsh khulf (Khallād p1: 1:6:2); waqf forms at the stop (Khallād p32:
# taḥqīq/naql, sakt_al × waqf_al; Hishām p258: four); Qālūn p213 (munfaṣil changes a word only with ṣilah before a
# hamzah: found by pairs, missed by single switches); al-Sūsī, Ḥafṣ
SAMPLE = [("warsh", 3), ("warsh", 19), ("khallad", 1), ("khallad", 32), ("hisham", 258), ("qalun", 213), ("susi", 19),
          ("hafs", 3)]


@sources
class Packs(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.m = api.Mushaf()
        cls.built = {(r, p): K.build_page(cls.m, r, p) for r, p in SAMPLE}

    def same(self, pack, choice):
        v = P.page_view(self.m, pack["rawi"], pack["page"], choice=choice)
        got = K.resolve(pack, choice)
        self.assertEqual(K.canonical(got), K.canonical(v), (pack["rawi"], pack["page"], choice))
        self.assertEqual(got["choice"], v["choice"])

    def test_default_is_the_page_view(self):
        for (r, p), (pack, _) in self.built.items():
            with self.subTest(r=r, p=p):
                v = P.page_view(self.m, r, p)
                self.assertEqual(K.resolve(pack, {}), v)
                self.assertEqual(K.resolve(pack, None), v)

    def test_every_single_switch(self):
        for (r, p), (pack, _) in self.built.items():
            for name, wujuh, _kind in pack["keys"]:
                if len(wujuh) < 2 or name in pack["tied"]:
                    continue
                for w in wujuh[1:]:
                    with self.subTest(r=r, p=p, key=name, wajh=w):
                        c = K.check(self.m, pack, {name: w})
                        self.assertTrue(c["ok"], c)

    def test_random_choices(self):
        rng = random.Random(5)
        for (r, p), (pack, _) in self.built.items():
            n = tries = 0
            while n < 8 and tries < 60:
                tries += 1
                ch = K.random_choice(pack, rng)
                c = K.check(self.m, pack, ch)
                self.assertTrue(c["ok"], (r, p, ch, c))
                n += not c.get("engine")

    def test_a_switch_that_needs_another(self):
        pack, _ = self.built[("qalun", 213)]
        self.same(pack, {"munfasil": "tawassut", "silah_mim_hamza": "silah"})

    def test_waqf_forms(self):
        for r, p in (("khallad", 32), ("hisham", 258)):
            pack, _ = self.built[(r, p)]
            labels = next(w for k, w, kind in pack["keys"] if kind == "w")
            self.assertGreater(len(labels), 1)
            for w in labels:
                self.same(pack, {"waqf": w})
            # a label the stop word doesn't have: the engine refuses it (API thaw 2026-12-03); the client reads the first form
            with self.assertRaises(ValueError):
                P.page_view(self.m, r, p, choice={"waqf": "no_such_form"})
            v = P.page_view(self.m, r, p, choice={"waqf": labels[0]})
            got = K.resolve(pack, {"waqf": "no_such_form"})
            self.assertEqual(K.canonical({**got, "choice": None}), K.canonical({**v, "choice": None}))

    def test_disallowed_is_flagged_like_the_engine(self):
        pack, _ = self.built[("warsh", 19)]
        with self.assertRaises(K.Disallowed) as e:
            K.resolve(pack, {"badal": "tawassut"})   # with imala_ya's default (fath): not one of the allowed pairs
        self.assertIn("warsh_badal_dhawat_ya", e.exception.ids)
        with self.assertRaisesRegex(ValueError, "taḥrīr"):
            P.page_view(self.m, "warsh", 19, choice={"badal": "tawassut"})
        self.same(pack, {"badal": "tawassut", "imala_ya": "taqlil", "madd_arid": "tawassut"})

    def test_a_wajh_the_page_lacks_is_refused(self):
        pack, _ = self.built[("warsh", 19)]
        with self.assertRaises(ValueError):
            K.resolve(pack, {"badal": "no_such_wajh"})
        self.same(pack, {"no_such_key": "x"})   # a key not on the page is ignored

    def test_constraints_as_data_equal_allowed(self):
        for (r, p), (pack, _) in self.built.items():
            sw = [i for i, (k, w, kind) in enumerate(pack["keys"]) if kind == "u" and len(w) > 1
                  and k not in pack["tied"]]
            pos = {k[0]: i for i, k in enumerate(pack["keys"])}
            for combo in itertools.product(*[range(len(pack["keys"][i][1])) for i in sw]):
                ix = [0] * len(pack["keys"])
                for i, j in zip(sw, combo):
                    ix[i] = j
                for k, par in pack["tied"].items():
                    ix[pos[k]] = ix[pos[par]]
                ch = {k: w[i] for (k, w, kind), i in zip(pack["keys"], ix) if kind == "u"}
                self.assertEqual(not K.violated(pack, ix), allowed(r, ch), (r, p, ch))

    def test_keys_are_the_engines(self):
        for (r, p), (pack, _) in self.built.items():
            with self.subTest(r=r, p=p):
                ref = P.covering_ref(P.page_lines(p))
                ch = self.m.choices(r, ref)
                keys = {k: w for k, w, _ in pack["keys"]}
                for k, w in ch.items():   # every choice the API lists, with its wujūh in its order (default first)
                    self.assertEqual(keys[k], list(w), k)

    def test_catalogue_invariants(self):
        by_rawi = {}
        for (r, p), (pack, fx) in self.built.items():
            by_rawi.setdefault(r, ({}, {}))
            by_rawi[r][0][p], by_rawi[r][1][p] = pack, fx
        for r, (packs, fxs) in by_rawi.items():
            cat = {k["key"]: k for k in K.catalogue(r, packs, fxs)["keys"]}
            for p, pack in packs.items():
                for name, wujuh, _ in pack["keys"]:
                    self.assertIn(name, cat)
                    self.assertIn(p, cat[name]["pages"])
                    if "wujuh_vary" not in cat[name]:
                        self.assertEqual([w["wajh"] for w in cat[name]["wujuh"]], wujuh)
                for slot, (deps, table) in pack["var"].items():
                    for d in deps:
                        name, wujuh, _ = pack["keys"][d]
                        self.assertTrue(cat[name]["switchable"], name)
                        self.assertIn(p, cat[name]["visible_on"])
                        self.assertTrue(set(wujuh) <= {w["wajh"] for w in cat[name]["wujuh"]}
                                        or "wujuh_vary" in cat[name])
                    for combo in table:
                        self.assertEqual(len(combo.split(".")), len(deps))
                        self.assertTrue(any(x != "0" for x in combo.split(".")))
                for k in pack["tied"]:
                    self.assertFalse(cat[k]["switchable"])

    def test_pack_form_round_trips(self):
        for (r, p), (pack, _) in self.built.items():
            v = P.page_view(self.m, r, p)
            self.assertEqual(K.pack_form(v), pack["view"])


if __name__ == "__main__":
    unittest.main()
