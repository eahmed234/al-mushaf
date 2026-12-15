"""Reading packs (render/pack.py): a client with no engine resolves any choice on a page to the engine's own page view.

Builds a few page packs here (not from build/pack) with the model (mushaf_model.api) and checks them against
render.page.page_view: the default, every single switch, random multi-key choices; the catalogue's invariants. The big
sampled proof is `python -m render.pack prove` (build/pack/proof.json)."""
import itertools
import random
import unittest

from mushaf_model import api
from render import page as P
from render import pack as K

from .needs import sources

# (rāwī, page): Warsh's badal taḥrīr (3, 19); a farsh khulf (Khallād p1: 1:6:2); waqf forms at the stop (since 2026-12-12
# only a sūrah's last word is read at its stop, so a page that ends one: Khallād p261: taḥqīq/naql, sakt_al × waqf_al;
# Hishām has no stop form on such a page; his p258 stays for the other checks); Qālūn p213 (munfaṣil changes a word only with ṣilah before a
# hamzah: found by pairs, missed by single switches); al-Sūsī, Ḥafṣ
# al-Sūsī p355: his verse 24:36 runs over from p354, and the idghām of 24:36:14 (on p354) colours 24:37:1, the page's
# first word (a rule `off_page` in the view; pack form refused it until 2026-12-07, so the page had no pack)
SAMPLE = [("warsh", 3), ("warsh", 19), ("khallad", 1), ("khallad", 261), ("hisham", 258), ("qalun", 213), ("susi", 19),
          ("hafs", 3), ("susi", 355)]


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
        ran = 0
        for (r, p), (pack, _) in self.built.items():
            with self.subTest(r=r, p=p):
                v = P.page_view(self.m, r, p)
                self.assertEqual(K.resolve(pack, {}), v)
                self.assertEqual(K.resolve(pack, None), v)
                ran += 1
        self.assertEqual(ran, len(SAMPLE))

    def test_every_single_switch(self):
        n = {}
        for (r, p), (pack, _) in self.built.items():
            for name, wujuh, _kind in pack["keys"]:
                if len(wujuh) < 2 or name in pack["tied"]:
                    continue
                for w in wujuh[1:]:
                    with self.subTest(r=r, p=p, key=name, wajh=w):
                        c = K.check(self.m, pack, {name: w})
                        self.assertTrue(c["ok"], c)
                        n[r, p] = n.get((r, p), 0) + 1
        # the pages the sample holds for a switch each have one at least (the others, whose keys offer a wajh each, have none)
        for page in (("warsh", 3), ("warsh", 19), ("khallad", 1), ("khallad", 261), ("qalun", 213)):
            self.assertGreater(n.get(page, 0), 0, page)

    def test_a_broken_pack_fails_the_single_switch_check(self):
        """A broken input: a pack whose page view is changed (a word's text) is not what the engine reads under a switch."""
        import copy
        pack = copy.deepcopy(self.built[("warsh", 3)][0])
        name, wujuh, _ = next(k for k in pack["keys"] if len(k[1]) > 1 and k[0] not in pack["tied"])
        self.assertTrue(K.check(self.m, pack, {name: wujuh[1]})["ok"])
        pack["var"] = {}   # the switch's words are no longer in the pack: the client would show the default
        self.assertFalse(K.check(self.m, pack, {name: wujuh[1]})["ok"])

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
            self.assertEqual(n, 8, (r, p, tries))   # eight choices the engine reads were checked on every page

    def test_a_switch_that_needs_another(self):
        pack, _ = self.built[("qalun", 213)]
        self.same(pack, {"munfasil": "tawassut", "silah_mim_hamza": "silah"})

    def test_waqf_forms(self):
        for r, p in (("khallad", 261),):
            pack, _ = self.built[(r, p)]
            labels = next(w for k, w, kind in pack["keys"] if kind == "w")
            self.assertEqual(labels, ["tahqiq", "naql"])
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

    def test_khallad_sakt_al_waqf_binds_at_the_stop(self):
        """Khallād without sakt on al- in waṣl stops on an al- word with naql only (wafi 106, budur 25): page 261's stop
        word (the last of its sūrah). With no stop form chosen the pack takes naql by itself, as the engine does (ruled 2026-12-05); the stop's
        taḥqīq chosen with it is refused by both; the default (sakt) passes."""
        pack, _ = self.built[("khallad", 261)]
        self.assertIn("khallad_sakt_al_waqf", [c["id"] for c in pack["constraints"]])
        w = next(i for i, k in enumerate(pack["keys"]) if k[2] == "w")
        first = pack["keys"][w][1][0]
        self.assertNotEqual(first, "naql")
        with self.assertRaises(K.Disallowed):
            K.resolve(pack, {"sakt_al": "none", "waqf": first})
        with self.assertRaisesRegex(ValueError, "taḥrīr"):
            P.page_view(self.m, "khallad", 261, choice={"sakt_al": "none", "waqf": first})
        self.assertEqual(pack["keys"][w][1][K.indices(pack, {"sakt_al": "none"})[w]], "naql")
        self.same(pack, {"sakt_al": "none"})
        self.same(pack, {"sakt_al": "none", "waqf": "naql"})
        self.same(pack, {"waqf": "naql"})
        self.assertEqual(K.indices(pack, {})[w], 0)

    def test_a_context_key_a_row_couples_to_a_page_key_is_kept(self):
        """Warsh p62 is read from 3:91, whose imala_ya site is not on the page. The engine judges a read in span scope, so
        `warsh_badal_dhawat_ya` (badal × imala_ya) binds there and refuses badal=tawassut with imala_ya at its default; the
        pack holds the key, so its row binds and refuses the same. Dropping every key with no site on the page (the first form
        of the filter) left the row unbound: the pack read the choice, the engine refused it."""
        from render import pack as PK
        pack = PK.build_page(self.m, "warsh", 62)[0]
        names = [k[0] for k in pack["keys"]]
        ref, stop = P.page_span("warsh", P.page_lines(62))
        on_page = {b for ln in P.text_words(P.page_lines(62)) for b in ln}
        occs = self.m.prepare("warsh", ref, stop)[5]
        self.assertFalse([o for o in occs if (o.key or o.cat) == "imala_ya" and (
            P.base(o.word) in on_page or (o.nxt and P.base(o.nxt) in on_page))])    # a context key
        self.assertIn("imala_ya", names)
        self.assertIn("warsh_badal_dhawat_ya", [c["id"] for c in pack["constraints"]])
        with self.assertRaises(K.Disallowed):
            K.resolve(pack, {"badal": "tawassut"})
        with self.assertRaisesRegex(ValueError, "taḥrīr"):
            P.page_view(self.m, "warsh", 62, choice={"badal": "tawassut"})
        # a context key no row couples to a page key is not the page's (the engine's span has them, the page does not)
        self.assertTrue({"naql", "naql_listed"} <= set(self.m.prepare("warsh", ref, stop)[6]))
        self.assertFalse({"naql", "naql_listed"} & set(names))

    def test_keys_are_the_engines(self):
        for (r, p), (pack, _) in self.built.items():
            with self.subTest(r=r, p=p):
                ref, stop = P.page_span(r, P.page_lines(p))   # as the page is read (a verse run over: no stop)
                ch = self.m.choices(r, ref, stop=stop)
                keys = {k: w for k, w, _ in pack["keys"]}
                on_page = {b for ln in P.text_words(P.page_lines(p)) for b in ln}
                occs = self.m.prepare(r, ref, stop)[5]
                for k, w in ch.items():   # every choice the API lists, with its wujūh in its order (default first)
                    if k in keys:
                        self.assertEqual(keys[k], list(w), k)
                    else:   # a key whose sites are all in the context āyah before or the word after (`PageReader`) is not the page's
                        self.assertFalse([o for o in occs if (o.key or o.cat) == k and (
                            P.base(o.word) in on_page or (o.nxt and P.base(o.nxt) in on_page))], k)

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

    def test_catalogue_bindings_resolve_like_their_pages(self):
        """Each constraint's `binds` read as a page (indices + violated) refuses a choice exactly when its pages do."""
        packs = {p: pk for (r, p), (pk, _) in self.built.items() if r == "warsh"}
        fxs = {p: fx for (r, p), (_, fx) in self.built.items() if r == "warsh"}
        cat = K.catalogue("warsh", packs, fxs)
        dhawat = next(c for c in cat["constraints"]["enforced"] if c["id"] == "warsh_badal_dhawat_ya")
        self.assertTrue(dhawat["binds"])
        for b in dhawat["binds"]:
            self.assertTrue(set(b["pages"]) <= set(packs))
            mini = {"rawi": "warsh", "page": b["pages"][0], "keys": [[k, w, "u"] for k, w in b["keys"]],
                    "tied": b["tied"], "as_base": b["as_base"], "constraints": [dhawat]}
            for bw, iw in itertools.product(["qasr", "tawassut", "tul"], ["fath", "taqlil"]):
                ch = {"badal": bw, "imala_ya": iw}
                for p in b["pages"]:
                    page = packs[p]
                    mine = bool(K.violated(mini, K.indices(mini, {k: v for k, v in ch.items() if k in dict(b["keys"])})))
                    theirs = "warsh_badal_dhawat_ya" in K.violated(page, K.indices(page, ch))
                    self.assertEqual(mine, theirs, (p, ch))

    def test_catalogue_labels(self):
        """Every uṣūl and waqf key has a `what` and every wajh a label, from data/labels.yaml (render.pack.LABELS is empty);
        the waqf forms carry the pages of the books, not a module's name."""
        self.assertEqual(K.LABELS, {})
        for (r, p), (pk, fx) in self.built.items():
            cat = K.catalogue(r, {p: pk}, {p: fx})
            for k in cat["keys"]:
                if k["kind"] == "farsh":
                    continue
                with self.subTest(r=r, p=p, key=k["key"]):
                    self.assertTrue(k.get("what"))
                    every = [w["wajh"] for w in k["wujuh"]] + [w for v in k.get("wujuh_vary", []) for w in v["wujuh"]]
                    self.assertEqual([w for w in every if w not in k["labels"]], [])
                    if k["kind"] == "waqf":
                        self.assertEqual(k["table"], "hamz_waqf")
                        for w in k["wujuh"]:
                            self.assertTrue(w["cites"], w)
                            self.assertNotIn("mushaf_core", " ".join(w["cites"]))

    def test_pack_form_round_trips(self):
        for (r, p), (pack, _) in self.built.items():
            v = P.page_view(self.m, r, p)
            self.assertEqual(K.pack_form(v), pack["view"])


def _surahs_on(p):
    from render import lines as L
    out = set()
    for r in L.page_rows(p):
        if r["type"] == "text":
            out |= {int(r["first"].split(":")[0]), int(r["last"].split(":")[0])}
    return out


class Scope(unittest.TestCase):
    """The packed pages follow the built farsh: every page with a word of sūrahs 1..last_surah(), and no other."""

    def covers(self, pages, last):
        want = [p for p in range(1, 605) if min(_surahs_on(p)) <= last]
        self.assertEqual(pages, want, last)

    def test_scope_is_every_page_of_the_built_surahs(self):
        last = K.last_surah()
        self.assertEqual(last, 114)   # farsh of 1-114 built (data/farsh_books)
        self.assertEqual(K.pages_in_scope(), list(range(1, 605)))
        self.covers(K.pages_in_scope(), last)

    def test_a_scope_one_surah_short_is_caught(self):
        # broken input: a scope that stops short of the built sūrahs. With all 114 built, 112-114 share page 604, so a
        # scope two sūrahs short packs the same pages; the scope that stops at the last sūrah ending on an earlier page is
        # one page short (with 1-17 built it was the 1-15 scope)
        last = K.last_surah()
        short = next(s for s in range(last - 1, 0, -1) if max(K.pages_in_scope(s)) < max(K.pages_in_scope(last)))
        with self.assertRaises(AssertionError):
            self.covers(K.pages_in_scope(short), last)
        with self.assertRaises(AssertionError):   # and the 1-15 scope against the 1-17 data, as the test began
            self.covers(K.pages_in_scope(15), 17)


@sources
class SameBytes(unittest.TestCase):
    """A page pack's bytes do not depend on the process: the published sha256 of a bundle (docs/packs.md) changes only
    when its content does. Broken input: two processes with different string hash seeds, under which a dict made from
    a set comes out in different orders (abul_harith p35's `as_base`, made from a set until 2026-12-07: seed 1 gave
    ibdal_sakin_lam first, seed 3 imala_alif_tanith)."""

    def test_two_hash_seeds_give_the_same_pack(self):
        import os
        import subprocess
        import sys
        from pathlib import Path
        root = Path(K.__file__).resolve().parents[1]
        code = ("from mushaf_model.api import Mushaf; from render import pack as K; "
                "pk, fx = K.build_page(Mushaf(), 'abul_harith', 35); print(K._dump(pk) + K._dump(fx))")
        # the two processes side by side (each builds the page from a cold start: about 15 s of CPU apiece)
        procs = [subprocess.Popen([sys.executable, "-c", code], cwd=root, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True,
                                  env={**os.environ, "PYTHONHASHSEED": seed, "PYTHONPATH": str(root)}) for seed in ("1", "3")]
        out = []
        for p in procs:
            o, e = p.communicate()
            self.assertEqual(p.returncode, 0, e)
            out.append(o)
        import re
        as_base = [re.search(r'"as_base":\{[^}]*\}', o).group(0) for o in out]
        self.assertEqual(as_base[0], '"as_base":{"imala_alif_tanith":"imala_ya","ibdal_sakin_lam":"ibdal_sakin"}')
        self.assertEqual(as_base[1], as_base[0])   # in the page's keys order, whatever the seed
        self.assertTrue(out[0] == out[1], "the two processes built different bytes")


class ProvePages(unittest.TestCase):
    """`prove` samples the pages that are built, not the scope: with the farsh of 18-114 the scope became 604 pages
    while packs existed to 293, and `prove` asked for bundles never built (FileNotFoundError at p393-400)."""

    def test_only_built_pages_are_proved(self):
        import json
        import tempfile
        from pathlib import Path
        from unittest import mock
        with tempfile.TemporaryDirectory() as d:
            out = Path(d)
            # broken input: a build of pages 1-16 only, against a scope (data/farsh_books) of the whole muṣḥaf
            idx = {"schema": K.PACK_SCHEMA, "bundles": {f"hafs/{K.bundle_of(a)}": {"pages": list(range(a, a + 8)),
                                                                                 "hash": "x", "widen": 0, "bytes": 1}
                                                        for a in (1, 9)}}
            (out / K.LAYOUT / "hafs").mkdir(parents=True)
            (out / "facts" / "hafs").mkdir(parents=True)
            (out / K.LAYOUT / "index.json").write_text(json.dumps(idx))
            for a in (1, 9):
                b = K.bundle_of(a)
                (out / K.LAYOUT / "hafs" / f"{b}.json").write_text(json.dumps({"pages": {str(p): {} for p in range(a, a + 8)}}))
                (out / "facts" / "hafs" / f"{b}.json").write_text(json.dumps(
                    {str(p): {"largest": 3 if p == 12 else 1} for p in range(a, a + 8)}))
            with mock.patch.object(K, "OUT", out):
                self.assertEqual(len(K.pages_in_scope()), 604)
                got = K.prove_pages(["hafs", "warsh"])
            self.assertEqual(got["hafs"], list(range(1, 17)))   # 42 spread over 16 built pages: all of them
            self.assertEqual(got["warsh"], [])                    # nothing built for him: nothing to prove


if __name__ == "__main__":
    unittest.main()
