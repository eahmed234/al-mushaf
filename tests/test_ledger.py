"""checks.ledger: the page ledgers as a standing check. Every check here has the broken input it must catch.

The Arabic of the tests is made at run time (the engine's own text, or a letter swapped in it), never typed: book text stays
out of the repository."""
import contextlib
import io
import shutil
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest import mock

from checks import ledger as L

from . import needs


class FakeEngine:
    """Mushaf.read for the tests: {(rāwī, āyah): [(slot, text), …]}, the same under every stop."""

    def __init__(self, ayat):
        self.ayat = ayat
        self.asked = []

    def read(self, rawi, aya, choice=None, stop=None):
        self.asked.append((rawi, aya, stop))
        if (rawi, aya) not in self.ayat:
            raise ValueError("no such āyah")
        return [SimpleNamespace(slot=s, text=t) for s, t in self.ayat[(rawi, aya)]]


# letters only used to build words here: not book text
W1, W2, W3 = "\u0628\u064e\u0643\u064e", "\u062a\u064e\u0644\u0650", "\u0645\u064f\u0646\u0652"
FATHA, KASRA, SUKUN, PAUSE = "\u064e", "\u0650", "\u0652", "\u06d6"
ENGINE = FakeEngine({("hafs", "1:1"): [("1:1:1", W1), ("1:1:2", W2 + PAUSE), ("1:1:3", W3)],
                     ("warsh", "1:1"): [("1:1:1", W1), ("1:1:2", W2), ("1:1:3", W3)]})


def row(**kw):
    base = {"book": "idah", "file": "f.yaml", "page": 1, "n": 1, "ruling": "x", "places": [], "data": "agrees",
            "engine": "agrees", "engine_checked": []}
    return {**base, **kw}


# the entries of data/ledger that no question is made of, and those asked in part. Ceilings, pinned from the committed data: an
# entry leaves when its question is written in a form of checks/ledger.py; neither number is raised without a reason in the commit.
INERT_MAX = {"not_asked": 83, "partly_asked": 2260}


def ceiling_problems(rows) -> list[str]:
    return [f"{len(L.inert(rows, field))} entries under {field}: more than {top}" for field, top in INERT_MAX.items()
            if len(L.inert(rows, field)) > top]


class Parse(unittest.TestCase):
    """The entries of a word's text, and what is none of the forms."""

    def test_the_form(self):
        self.assertEqual(L.parse_text(f"ruways 17:2:9 \u2192 {W1}"),
                         [{"rawi": "ruways", "slot": "17:2:9", "text": W1, "stop": None, "choice": {}}])
        run, t = L.parse(f"hafs, warsh 1:1:2 \u2192 {W2} {W3}")
        self.assertIs(run, L.run_test)
        self.assertEqual([(x["rawi"], x["text"]) for x in t], [("hafs", f"{W2} {W3}"), ("warsh", f"{W2} {W3}")])
        self.assertEqual([x["rawi"] for x in L.parse_text(f"all twenty 1:1:2 \u2192 {W2}")], L.ALL_TWENTY)

    def test_a_stop_and_choices(self):
        t = L.parse_text(f"hafs 1:1:3 at a stop \u2192 {W3}")[0]
        self.assertEqual((t["stop"], t["choice"]), (True, {}))
        t = L.parse_text(f"warsh 21:99:4 with badal=tul, lin_hamz@2:20:24=qasr \u2192 {W1}")[0]
        self.assertEqual((t["stop"], t["choice"]), (None, {"badal": "tul", "lin_hamz@2:20:24": "qasr"}))
        t = L.parse_text(f"warsh 21:99:4 at a stop with badal=tul \u2192 {W1}")[0]
        self.assertEqual((t["stop"], t["choice"]), (True, {"badal": "tul"}))

    def test_an_entry_of_no_form_is_an_error(self):
        for bad in (f"ruways 17:2:9 \u2192 {W1} (no record)", f"hafs \u00ab{W1}\u00bb \u00ab{W2}\u00bb", f"hafs \u00ab{W1}\u00bb 1:1:1",
                    f"hafs 1:1:1 {W1}", f"hafs 1:1:1 \u2192 {W1}; qalun 1:1:1 \u2192 {W2}", f"hafs 1:1:1, 1:1:3 \u2192 {W1}",
                    f"warsh badal=tul 21:99:4 \u2192 {W1}", f"hafs 1:1:3 --stop \u2192 {W3}", f"hafs 1:1:3 (stop) \u2192 {W3}",
                    f"hafs 1:1 \u2192 {W1}", f"nobody 1:1:1 \u2192 {W1}", f"warsh 13:5:8 \u2192 {W1} only", "hafs 1:1:1 \u2192 the text",
                    "khallad 2:104:12 --stop: choice waqf [a, b]", "hafs the same", ""):
            with self.subTest(ascii(bad)), self.assertRaises(ValueError):
                L.parse(bad)


class NotAsked(unittest.TestCase):
    """What was written in words and no question is made of: counted, listed, never read."""

    def test_the_register_only_shrinks(self):
        self.assertEqual(ceiling_problems(L.load()), [])

    def test_planted_growth_is_over_the_ceiling(self):
        for field, top in INERT_MAX.items():
            rows = [row(**{field: ["x"] * (top - 1)}), row(n=2, **{field: ["x"]})]
            self.assertEqual(ceiling_problems(rows), [])
            rows[1][field].append("one more")
            self.assertEqual(ceiling_problems(rows), [f"{top + 1} entries under {field}: more than {top}"])

    def test_the_words_are_not_asked_even_where_they_would_be_a_question(self):
        said = f"hafs 1:1:1 \u2192 {W3}"        # (wrong of the engine)
        r = row(engine_checked=[f"hafs 1:1:1 \u2192 {W1}"], not_asked=[said], partly_asked=[said])
        self.assertEqual(L.retest(ENGINE, r), {"tests": 1, "same": 1, "moved": [], "unasked": 0})
        self.assertEqual(L.retest(ENGINE, {**r, "engine_checked": [said]})["moved"], [("hafs", "1:1:1")])

    def test_they_are_listed_and_counted(self):
        rows = [row(page=5, not_asked=["alpha", "beta"]), row(page=4, engine_checked=["x"], not_asked=["gamma"], partly_asked=["delta"]),
                row(page=6, book="wafi")]
        self.assertEqual(L.unasked(rows), ["== not asked: 3", "  idah 4 n1: gamma", "  idah 5 n1: alpha", "  idah 5 n1: beta",
                                           "== asked in part (the questions are in `engine_checked`): 1", "  idah 4 n1: delta"])
        self.assertEqual([x[-1] for x in L.unasked(rows, "wafi")], ["0", "0"])
        self.assertIn("not asked: 3 entries in 2 rulings, 1 of them with nothing else to ask; asked in part: 1", L.unasked_summary(rows))


class RunTest(unittest.TestCase):
    def t(self, text, slot="1:1:1", rawi="hafs", stop=None):
        return {"rawi": rawi, "choice": {}, "stop": stop, "text": text, "slot": slot}

    def test_same_and_the_planted_moved_vowel(self):
        self.assertEqual(L.run_test(ENGINE, self.t(W1)), "same")
        self.assertEqual(L.run_test(ENGINE, self.t(W1.replace(FATHA, KASRA, 1))), "moved")      # the planted fault
        self.assertEqual(L.run_test(ENGINE, self.t(W1 + SUKUN)), "moved")                        # a mark more
        self.assertEqual(L.run_test(ENGINE, self.t(W1[:-1])), "moved")                           # a mark less

    def test_pause_sign_is_not_a_difference_but_a_letter_is(self):
        self.assertEqual(L.run_test(ENGINE, self.t(W2, "1:1:2")), "same")                       # the engine has the sign, the row not
        self.assertEqual(L.run_test(ENGINE, self.t(W2 + PAUSE, "1:1:2", "warsh")), "same")      # the row has it, the engine not
        self.assertEqual(L.run_test(ENGINE, self.t(W3, "1:1:2")), "moved")                      # another word

    def test_a_pair_is_written_from_its_first_word(self):
        self.assertEqual(L.run_test(ENGINE, self.t(f"{W1} {W2}", "1:1:2")), "same")             # the previous word and this
        self.assertEqual(L.run_test(ENGINE, self.t(f"{W1} {W3}", "1:1:2")), "moved")

    def test_the_engines_sign_tidy_is_read_through(self):
        # a sukūn on a nūn before an ikhfāʾ letter is not written by the engine (checks.farsh_written.fix_signs)
        from checks.farsh_written import fix_signs
        old = "\u0645\u064e\u0646\u06e1\u0643\u064e"           # nūn + the spine's sukūn before kāf
        self.assertNotEqual(fix_signs(old), old)
        eng = FakeEngine({("hafs", "1:1"): [("1:1:1", fix_signs(old))]})
        self.assertEqual(L.run_test(eng, self.t(old)), "same")
        self.assertEqual(L.run_test(eng, self.t(old.replace(FATHA, KASRA, 1))), "moved")

    def test_a_place_that_cannot_be_asked(self):
        self.assertEqual(L.run_test(ENGINE, self.t(W1, rawi="qalun")), "unasked")
        self.assertEqual(L.run_test(ENGINE, self.t(W1, slot="1:1:9", rawi="hafs")), "moved")   # asked, no such word


class Classify(unittest.TestCase):
    def state(self, data="agrees", engine="agrees", same=1, moved=(), tests=None, **kw):
        res = {"tests": same + len(moved) if tests is None else tests, "same": same, "moved": list(moved), "unasked": 0}
        return L.classify(row(data=data, engine=engine, **kw), res)[0]

    def test_a_right_row(self):
        self.assertEqual(self.state(), "holds")
        self.assertEqual(self.state(engine="not_checked"), "holds")
        # the planted fault: the engine's text moved under a row that agreed with the page
        self.assertEqual(self.state(moved=[("hafs", "1:1:1")]), "differs")

    def test_a_row_judged_wrong(self):
        self.assertEqual(self.state(data="not_built", engine="not_checked", same=0, tests=0), "not_built")
        self.assertEqual(self.state(data="missing", engine="differs"), "not_built")
        self.assertEqual(self.state(data="differs", engine="agrees"), "differs")
        self.assertEqual(self.state(data="agrees", engine="differs"), "differs")
        # its text has moved since: a fix may have built it; the page decides, so the check does not say holds
        self.assertEqual(self.state(data="missing", engine="differs", moved=[("hafs", "1:1:1")]), "not_testable")

    def test_not_testable_says_why(self):
        s, why = L.classify(row(data="not_ours", engine="not_checked"), {"tests": 0, "same": 0, "moved": [], "unasked": 0})
        self.assertEqual(s, "not_testable")
        self.assertIn("not_ours", why)
        s, why = L.classify(row(engine="not_checked", stop=True), {"tests": 0, "same": 0, "moved": [], "unasked": 0})
        self.assertIn("stop", why)
        s, why = L.classify(row(not_asked=["x"]), {"tests": 0, "same": 0, "moved": [], "unasked": 0})
        self.assertIn("paired", why)
        s, why = L.classify(row(same_as="p1 n1"), {"tests": 0, "same": 0, "moved": [], "unasked": 0})
        self.assertIn("same_as", why)
        for s, why in (L.classify(row(), {"tests": 0, "same": 0, "moved": [], "unasked": 0}),):
            self.assertEqual(s, "not_testable")
            self.assertTrue(why)


def stored(state, found, n=1, book="idah"):
    """An evaluated row, as `problems` reads it: its stored state (None: none) and the one found."""
    r = row(n=n, book=book, **({} if state is None else {"state": state}))
    return {"id": L.row_id(r), "row": r, "state": found, "reason": ""}


def run(*argv):
    """(exit status, what it printed) of checks.ledger."""
    out = io.StringIO()
    with contextlib.redirect_stdout(out):
        code = L.main([*argv, "--jobs", "1"])
    return code, out.getvalue()


def ledger(tmp, rows, book="idah"):
    """A ledger in `tmp`: `rows` in `book`, and one row that asks nothing in each other book."""
    for b in L.BOOKS:
        (tmp / b).mkdir(parents=True, exist_ok=True)
        if not any((tmp / b).glob("*.yaml")):
            (tmp / b / "001-001.yaml").write_text(L.dump([row(data="not_ours", engine="not_checked")]), encoding="utf-8")
    (tmp / book / "001-001.yaml").write_text(L.dump(rows), encoding="utf-8")


def files(tmp) -> dict:
    return {f.relative_to(tmp): f.read_bytes() for f in tmp.glob("*/*.yaml")}


class Tmp(unittest.TestCase):
    def setUp(self):
        d = tempfile.TemporaryDirectory()
        self.addCleanup(d.cleanup)
        self.tmp = Path(d.name)


class States(unittest.TestCase):
    def test_a_lost_holds_fails_first_and_an_improvement_asks_for_write(self):
        p = L.problems([stored("not_built", "holds", 2), stored("holds", "differs"), stored("differs", "differs", 3)])
        self.assertEqual(p, ["LOST idah 1 n1: was holds, now differs",
                             "idah 1 n2: not_built \u2192 holds; `--write` to record it"])

    def test_a_row_with_no_state_or_a_wrong_one_fails(self):
        self.assertIn("no state recorded", L.problems([stored(None, "holds")])[0])
        self.assertIn("hold \u2192 holds", L.problems([stored("hold", "holds")])[0])
        self.assertEqual(L.problems([stored("holds", "holds")]), [])


class Files(Tmp):
    def test_load_keeps_book_page_n_and_the_same_page_in_two_ledgers(self):
        ledger(self.tmp, [row(page=199)], "wafi")
        (self.tmp / "wafi_farsh" / "001-001.yaml").write_text(L.dump([row(page=199)]), encoding="utf-8")
        ids = [L.row_id(r) for r in L.load(self.tmp)]
        self.assertIn(("wafi", 199, 1), ids)
        self.assertIn(("wafi_farsh", 199, 1), ids)
        self.assertEqual(len(ids), len(set(ids)))

    def test_the_dump_gives_the_rows_back_and_a_reason_holds_no_arabic(self):
        r = row(state="differs", reason='a, "quoted", reason: yes', stop=False, sura=2, word=W1, ruling="", places=["2:237:20"],
                readings=[{"ruwat": ["hafs"], "reading": "x: y", "khulf": False}, {"ruwat": "rest", "reading": "z", "khulf": True}],
                engine_checked=[f"hafs 1:1:1 \u2192 {W1}"], not_asked=["hafs: the same"], partly_asked=[f"hafs 1:1:1 {W1}, a note"])
        ledger(self.tmp, [r])
        got = L.load(self.tmp)[0]
        self.assertEqual(got, {**{k: v for k, v in r.items() if k not in ("stop", "ruling")}, "file": "001-001.yaml"})
        self.assertEqual(L.dump([got]), (self.tmp / "idah" / "001-001.yaml").read_text(encoding="utf-8"))
        with self.assertRaises(ValueError):                     # a reason with a letter of the book is refused
            L.dump([row(reason="the word " + W1)])

    def fails(self, *words):
        code, out = run("--ledger", str(self.tmp))
        self.assertEqual(code, 1, out)
        for w in ("checks.ledger: FAILED", *words):
            self.assertIn(w, out)

    def test_no_rulings_is_a_failure_not_a_pass(self):
        self.fails("no rulings in")
        ledger(self.tmp, [row()])
        (self.tmp / "wafi" / "001-001.yaml").write_text("rulings: []\n", encoding="utf-8")
        self.fails("no rulings in", "wafi")

    def test_a_field_that_is_not_kept_a_second_id_and_a_missing_verdict_fail(self):
        for text, words in ((L.dump([row()]) + '  quote: "x"\n', ("not kept: quote",)),
                            (L.dump([row(), row()]), ("a second row of this id",)),
                            ("rulings:\n- page: 1\n  n: 1\n  data: agrees\n", ("no engine",))):
            ledger(self.tmp, [row()])
            (self.tmp / "idah" / "001-001.yaml").write_text(text, encoding="utf-8")
            with self.subTest(words):
                self.fails(*words)

    def test_an_entry_in_words_is_refused_with_its_row(self):
        for said in (f"hafs \u00ab{W1}\u00bb 1:1:1", f"hafs 1:1:1 \u2192 {W1} (no record)", "hafs: the same"):
            ledger(self.tmp, [row(page=9, engine_checked=[said])])
            with self.subTest(ascii(said)):
                self.fails("idah/001-001.yaml page 9 n1", "of no form")

    def test_the_run_counts_what_is_not_asked_and_unasked_asks_no_engine(self):
        ledger(self.tmp, [row(state="not_testable", not_asked=["alpha"])])
        code, out = run("--ledger", str(self.tmp), "--quick")
        self.assertIn("not asked: 1 entries in 1 rulings", out)
        with mock.patch.object(L, "evaluate", side_effect=AssertionError("asked the engine")):
            code, out = run("--ledger", str(self.tmp), "--unasked", "--book", "idah")
        self.assertEqual(code, 0, out)
        self.assertIn("idah 1 n1: alpha", out)

    def test_write_stores_the_states_and_a_run_that_changes_nothing_leaves_every_byte(self):
        args = ("--ledger", str(self.tmp))
        good = row(places=["1:1:1"], engine_checked=[f"hafs 1:1:1 \u2192 {W1}"])
        ledger(self.tmp, [good])
        with mock.patch.object(L, "_M", ENGINE):
            code, out = run(*args)
            self.assertEqual(code, 1, out)
            self.assertIn("idah 1 n1: no state recorded", out)
            code, out = run(*args, "--write")
            self.assertEqual(code, 0, out)
            self.assertEqual(L.load(self.tmp)[0]["state"], "holds")
            before = files(self.tmp)
            code, out = run(*args, "--write")
            self.assertIn("wrote 0 file(s)", out)
            self.assertEqual((code, files(self.tmp)), (0, before))
            self.assertEqual(run(*args)[0], 0)
            # the planted fault: the recorded vowel is changed under a row stored as `holds`
            f = self.tmp / "idah" / "001-001.yaml"
            f.write_text(f.read_text(encoding="utf-8").replace(W1, W1.replace(FATHA, KASRA, 1)), encoding="utf-8")
            before = files(self.tmp)
            code, out = run(*args)
            self.assertEqual(code, 1, out)
            self.assertIn("LOST idah 1 n1", out)
            code, out = run(*args, "--write")
            self.assertIn("NOT written", out)
            self.assertEqual((code, files(self.tmp)), (1, before))
            code, out = run(*args, "--write", "--accept")
            self.assertEqual((code, L.load(self.tmp)[0]["state"]), (0, "differs"), out)
            self.assertIn("moved at 1 of 1", L.load(self.tmp)[0]["reason"])

    def test_quick_does_not_write(self):
        code, out = run("--ledger", str(self.tmp), "--quick", "--write")
        self.assertEqual(code, 1, out)
        self.assertIn("--quick does not write", out)

    def test_unbuilt_reads_the_files_and_asks_no_engine(self):
        ledger(self.tmp, [row(state="not_built", data="not_built", ruling="alpha")])
        with mock.patch.object(L, "evaluate", side_effect=AssertionError("asked the engine")):
            code, out = run("--ledger", str(self.tmp), "--unbuilt", "--book", "idah")
        self.assertEqual(code, 0, out)
        self.assertIn("idah 1 n1: alpha", out)

    @needs.sources
    def test_a_ledger_of_the_engines_own_text_holds_and_the_planted_vowel_does_not(self):
        from mushaf_model.api import Mushaf
        m = Mushaf()
        w = [x for x in m.read("hafs", "2:255", stop=False) if x.slot == "2:255:2"][0]
        good = row(page=7, n=1, places=["2:255:2"], engine_checked=[f"hafs 2:255:2 \u2192 {L._clean(w.text)}"])
        vowels = [c for c in w.text if c in (FATHA, KASRA, "\u064f")]
        self.assertTrue(vowels)
        bad_text = w.text.replace(vowels[0], KASRA if vowels[0] != KASRA else FATHA, 1)
        bad = row(page=7, n=2, places=["2:255:2"], engine_checked=[f"hafs 2:255:2 \u2192 {L._clean(bad_text)}"])
        ledger(self.tmp, [good, bad])
        st = {e["id"]: e["state"] for e in L.evaluate(L.load(self.tmp), 1) if e["id"][0] == "idah"}
        self.assertEqual(st[("idah", 7, 1)], "holds")
        self.assertEqual(st[("idah", 7, 2)], "differs")


class Real(Tmp):
    """The ledgers in data/ledger."""

    def test_every_ruling_has_a_state_and_every_file_is_as_write_leaves_it(self):
        rows = L.load()
        self.assertEqual(len(rows), 3320)   # (a ruling lost from its file)
        self.assertEqual({r["book"] for r in rows}, set(L.BOOKS))
        self.assertTrue({r.get("state") for r in rows} <= set(L.STATES))
        by_file = {}
        for r in rows:
            by_file.setdefault(L.LEDGER / r["book"] / r["file"], []).append(r)
        self.assertEqual(set(by_file), set(L.LEDGER.glob("*/*.yaml")))
        for f, rs in by_file.items():
            self.assertEqual(L.dump(rs), f.read_text(encoding="utf-8"), f.name)
            self.assertLess(f.stat().st_size, 400_000, f.name)

    @needs.sources
    def test_the_real_ledgers_hold_as_stored(self):
        code, out = run("--quick")
        self.assertEqual(code, 0, out)
        self.assertIn("checks.ledger: OK", out)

    @needs.sources
    def test_a_planted_lost_holds_in_the_real_files_fails_main(self):
        """A row is stored as `holds`; its recorded text is changed in a copy of the ledger: main fails."""
        for b in L.BOOKS:
            (self.tmp / b).mkdir()
            first = sorted((L.LEDGER / b).glob("*.yaml"))[0]
            shutil.copy(first, self.tmp / b / first.name)
        rows = L.load(self.tmp, quick=True)
        for r in rows:
            if r["state"] != "holds" or not r.get("engine_checked"):
                continue
            e = r["engine_checked"][0]
            i = e.find(FATHA)
            if i > 0 and L.parse(e)[0] is L.run_test:
                r["engine_checked"][0] = e[:i] + KASRA + e[i + 1:]
                break
        else:
            self.fail("no row to plant in")
        f = self.tmp / r["book"] / r["file"]
        f.write_text(L.dump([x for x in rows if (x["book"], x["file"]) == (r["book"], r["file"])]), encoding="utf-8")
        code, out = run("--ledger", str(self.tmp), "--quick")
        self.assertEqual(code, 1, out)
        self.assertIn(f"LOST {r['book']} {r['page']} n{r['n']}", out)


class Kinds(unittest.TestCase):
    """The entries of what is no text of a word (checks.ledger.KINDS): each kind holds with the engine's own answer and
    fails with a wrong one put in its place."""

    # kind → (rāwī, place, what follows the kind's name, a wrong answer the kind's form still allows)
    CASES = {
        "ends": ("hafs", "3:18:2", "", "sukun | rawm"),
        "between": ("warsh", "2 to 3", "", "none | sakt"),
        "basmalah": ("hafs", "9:1:1", "", "basmala"),
        "offers": ("warsh", "8:43:8", "imala_ya_ra", "taqlil"),
        "farsh": ("hisham", "6:80:4", "", "one wajh"),
        "ra": ("hafs", "77:32:3", "", "tarqiq ; tarqiq"),
        "lam": ("hafs", "3:18:2", "", "tarqiq"),
        "labels": ("bazzi", "61:2:4", "", "no_ha_sakt | ha_sakt"),
        "resumes": ("hafs", "17:110:8", "", "the next word"),
        "rule": ("warsh", "2:94:6", "badal started lam with badal=tul", "tul"),
    }

    @classmethod
    def setUpClass(cls):
        from mushaf_model.api import Mushaf
        cls.m = Mushaf()

    def state(self, *entries):
        r = row(engine_checked=list(entries))
        return L.classify(r, L.retest(self.m, r))[0]

    @staticmethod
    def entry(who, place, kind, arg, answer):
        return f"{who} {place} {kind}{' ' + arg if arg else ''} \u2192 {answer}"

    def test_the_form_is_parsed_and_a_slip_is_an_error(self):
        t = L.parse_kind("hafs, warsh 1:5:4 ends \u2192 sukun+qasr |rawm (more: ishmam)")
        self.assertEqual([(x["rawi"], x["place"], x["kind"], x["answer"]) for x in t],
                         [(r, "1:5:4", "ends", "sukun+qasr | rawm (more: ishmam)") for r in ("hafs", "warsh")])
        self.assertEqual(len(L.parse_kind("all twenty 2 to 3 between \u2192 none")), 20)
        self.assertEqual(L.parse_kind(f"hafs 1:1:2 \u2192 {W1}"), [])
        self.assertEqual(L.parse_kind(f"hafs 1:1:2 stopped on \u2192 {W1}"), [])
        for bad in ("hafs 1:5 ends > sukun", "hafs 1:5:4 ends > sukuun", "hafs 1:5:4 ends >", "nobody 1:5:4 ends > sukun",
                    "hafs 2:3 between > none", "hafs 9:1:1 basmalah > yes", "hafs 1:5:4 offers > a", "hafs 1:5:4 ra > taghliz",
                    "hafs 1:5:4 lam > tafkhim", "hafs 1:5:4 resumes > there", "hafs 1:5 refuses > a",
                    "hafs 1:5 allows > a=b c=d", "hafs 1:5:4 rule > a", "hafs 1:5:4 rule badal with x > a",
                    "hafs 1:5:4 ends > sukun and more"):
            bad = bad.replace(">", "\u2192")
            with self.subTest(bad), self.assertRaises(ValueError):
                L.parse_kind(bad)

    def test_every_kind_has_a_planted_fault(self):
        self.assertEqual(set(self.CASES) | {"refuses", "allows"}, set(L.KINDS))

    @needs.sources
    def test_a_planted_wrong_answer_is_caught(self):
        for kind, (who, place, arg, wrong) in self.CASES.items():
            with self.subTest(kind):
                right = L.engine_answer(self.m, who, place, kind, arg)
                self.assertNotEqual(right, wrong)
                self.assertEqual(self.state(self.entry(who, place, kind, arg, right)), "holds")
                self.assertEqual(self.state(self.entry(who, place, kind, arg, wrong)), "differs")
                # one good entry does not cover a wrong one beside it
                both = [self.entry(who, place, kind, arg, a) for a in (right, wrong)]
                self.assertEqual(self.state(*both), "differs")

    @needs.sources
    def test_a_key_that_ends_in_a_digit_is_asked(self):
        for answer, state in (("tashil_ya", "holds"), ("ibdal_waw", "differs")):
            self.assertEqual(self.state(self.entry("qalun", "12:58:1", "offers", "hamzatayn_kal_d1", answer)), state)

    @needs.sources
    def test_the_order_and_the_rest_of_a_list(self):
        for who, place, kind, arg in (("warsh", "8:43:8", "offers", "imala_ya_ra"), ("hafs", "3:18:2", "ends", ""),
                                      ("warsh", "2 to 3", "between", "")):
            right = L.engine_answer(self.m, who, place, kind, arg).split(" | ")
            with self.subTest(kind):
                self.assertEqual(self.state(self.entry(who, place, kind, arg, " | ".join(right[::-1]))), "differs")
                self.assertEqual(self.state(self.entry(who, place, kind, arg, " | ".join(right[:-1]))), "differs")
        ends = L.engine_answer(self.m, "hafs", "2:283:28", "ends")     # (a pronoun's hāʾ: what only the second madhhab allows)
        self.assertIn("(more: ", ends)
        self.assertEqual(self.state(self.entry("hafs", "2:283:28", "ends", "", ends)), "holds")
        self.assertEqual(self.state(self.entry("hafs", "2:283:28", "ends", "", ends.partition(" (more")[0])), "differs")
        first = L.engine_answer(self.m, "hafs", "1:5:4", "ends").split(" | ")
        self.assertEqual(self.state(self.entry("hafs", "1:5:4", "ends", "", first[0] + " | \u2026")), "holds")
        self.assertEqual(self.state(self.entry("hafs", "1:5:4", "ends", "", first[1] + " | \u2026")), "differs")

    @needs.sources
    def test_a_key_of_the_passage_is_asked_of_its_own_word(self):
        # 28:27:8 has the choice for Ibn Kathīr; the word before it does not, though the āyah's list names the key
        self.assertNotEqual(L.engine_answer(self.m, "bazzi", "28:27:8", "offers", "madd_lazim_lin"), "not offered")
        self.assertEqual(L.engine_answer(self.m, "bazzi", "28:27:7", "offers", "madd_lazim_lin"), "not offered")

    @needs.sources
    def test_two_choices_refused_together(self):
        two = "munfasil={}, muttasil_tashil=qasr".format      # (Qālūn at 2:31: the qaṣr is barred beside the tawassuṭ)
        for said, value, state in (("refuses", "tawassut", "holds"), ("allows", "tawassut", "differs"),
                                   ("allows", "qasr", "holds"), ("refuses", "qasr", "differs")):
            with self.subTest(said=said, value=value):
                self.assertEqual(self.state(self.entry("qalun", "2:31", said, "", two(value))), state)
        # a value he does not have is refused for itself: it proves nothing of the two
        self.assertEqual(self.state(self.entry("hafs", "2:31", "refuses", "", two("tawassut"))), "not_testable")


class Forms(unittest.TestCase):
    """'stopped on' and 'started on': every form at a word inside its āyah, in its order."""

    @classmethod
    def setUpClass(cls):
        from mushaf_model.api import Mushaf
        cls.m = Mushaf()

    def state(self, *entries):
        r = row(engine_checked=list(entries))
        return L.classify(r, L.retest(self.m, r))[0]

    @staticmethod
    def entry(who, slot, how, forms, end=""):
        return f"{who} {slot} {how} on \u2192 " + " | ".join(t + (f" ({lab})" if lab else "") for t, lab in forms) + end

    def test_the_forms_are_parsed_and_a_slip_is_an_error(self):
        t = L.parse_forms(f"hafs, warsh 1:1:2 stopped on \u2192 {W1} (ha) | {W2} | \u2026")
        self.assertEqual([(x["rawi"], x["slot"], x["how"], x["more"]) for x in t],
                         [("hafs", "1:1:2", "stopped", True), ("warsh", "1:1:2", "stopped", True)])
        self.assertEqual(t[0]["forms"], [(W1, "ha"), (W2, None)])
        self.assertEqual(len(L.parse_forms(f"all twenty 1:1:2 started on \u2192 {W1}")), 20)
        self.assertEqual(L.parse_forms(f"hafs 1:1:2 \u2192 {W1}"), [])
        for bad in (f"hafs 1:1 stopped on \u2192 {W1}", f"nobody 1:1:2 stopped on \u2192 {W1}", "hafs 1:1:2 stopped on \u2192 the text"):
            with self.assertRaises(ValueError):
                L.parse_forms(bad)

    @needs.sources
    def test_a_planted_wrong_stop_form_is_caught(self):
        # al-Bazzī at 61:2:4 inside its āyah: two forms, the hāʾ of the sakt and its leaving
        f = L.engine_forms(self.m, "bazzi", "61:2:4", "stopped")
        self.assertEqual([lab for _, lab in f], ["ha_sakt", "no_ha_sakt"])
        self.assertEqual(self.state(self.entry("bazzi", "61:2:4", "stopped", f)), "holds")
        letter = (f[0][0][:-2] + "\u062a" + f[0][0][-1:], f[0][1])     # another last letter
        for what, forms in (("a letter", [letter, f[1]]), ("the order", f[::-1]), ("a form left out", f[:1]),
                            ("a form too many", [*f, f[0]]), ("a label", [(f[0][0], "ha"), f[1]])):
            with self.subTest(what):
                self.assertNotEqual(self.state(self.entry("bazzi", "61:2:4", "stopped", forms)), "holds")
        # the open list names the first forms only, and still in order
        self.assertEqual(self.state(self.entry("bazzi", "61:2:4", "stopped", f[:1], " | \u2026")), "holds")
        self.assertNotEqual(self.state(self.entry("bazzi", "61:2:4", "stopped", f[1:], " | \u2026")), "holds")
        # one good entry does not cover a wrong one beside it
        self.assertNotEqual(self.state(self.entry("bazzi", "61:2:4", "stopped", f), self.entry("qunbul", "61:2:4", "stopped", f)), "holds")

    @needs.sources
    def test_the_default_is_the_first_listed(self):
        """A stop with nothing chosen reads the first form of the list (wafi 122-123: Khalaf's taḥqīq at this word)."""
        f = L.engine_forms(self.m, "khalaf_an_hamzah", "3:146:1", "stopped")
        offered = L.engine_forms(self.m, "khalaf_an_hamzah", "3:146:1", "stopped", offered=True)
        self.assertEqual(f, offered)
        self.assertEqual([lab for _, lab in f], ["tahqiq", "tashil"])
        self.assertEqual(self.state(self.entry("khalaf_an_hamzah", "3:146:1", "stopped", f)), "holds")
        self.assertNotEqual(self.state(self.entry("khalaf_an_hamzah", "3:146:1", "stopped", f[::-1])), "holds")

    @needs.sources
    def test_a_planted_wrong_start_is_caught(self):
        f = L.engine_forms(self.m, "qalun", "53:50:4", "started")
        self.assertEqual(self.state(self.entry("qalun", "53:50:4", "started", f)), "holds")
        self.assertGreater(len(f), 1)
        for wrong in (f[::-1], f[:1], [f[1], *f[1:]], [(f[0][0], "lam"), *f[1:]]):   # (order, one missing, a letter, a label)
            self.assertNotEqual(self.state(self.entry("qalun", "53:50:4", "started", wrong)), "holds")

    @needs.sources
    def test_a_text_at_a_stop_inside_the_ayah(self):
        word = L.engine_forms(self.m, "shuba", "20:58:14", "stopped")[0][0]
        self.assertEqual(self.state(f"shuba 20:58:14 at a stop \u2192 {word}"), "holds")
        self.assertNotEqual(self.state(f"shuba 20:58:14 at a stop \u2192 {word.replace(chr(0x65c), '')}"), "holds")

    @needs.sources
    def test_a_list_of_labels(self):
        labs = [lab for _, lab in L.engine_forms(self.m, "khallad", "2:104:12", "stopped", offered=True)]
        self.assertGreater(len(labs), 1)
        say = "khallad 2:104:12 labels \u2192 {}".format
        self.assertEqual(self.state(say(" | ".join(labs))), "holds")
        self.assertNotEqual(self.state(say(" | ".join(labs[:1]))), "holds")

    @needs.sources
    def test_a_word_the_rawi_has_not_is_not_asked(self):
        r = row(engine_checked=[f"hafs 1:1:99 stopped on \u2192 {W1}"])
        self.assertEqual(L.retest(self.m, r)["unasked"], 1)


class Unbuilt(unittest.TestCase):
    def test_lists_by_page_and_leaves_out_what_holds(self):
        rows = [row(page=5, n=2, state="not_built", data="not_built", engine="not_checked", ruling="a ruling nobody built"),
                row(page=4, n=1, state="not_built", data="not_built", engine="not_checked", ruling="an earlier one"),
                row(page=6, n=1, state="holds", ruling="a ruling that holds")]
        text = "\n".join(L.unbuilt(rows))
        self.assertLess(text.index("an earlier one"), text.index("a ruling nobody built"))
        self.assertNotIn("a ruling that holds", text)
        self.assertNotIn("a ruling nobody built", "\n".join(L.unbuilt(rows, "wafi")))

    def test_a_farsh_row_is_named_by_its_sura_places_and_word(self):
        r = row(page=5, n=3, state="not_built", data="not_built", engine="not_checked", sura=2, word=W1, ruling="why",
                places=["2:1:1", "2:2:2", "2:3:3", "2:4:4"])
        self.assertIn(f"s\u016brah 2 2:1:1,2:2:2,2:3:3: {W1}: why", "\n".join(L.unbuilt([r])))

    def test_the_three_groups_by_the_stored_state(self):
        rows = [row(n=1, state="not_built", data="not_built", ruling="alpha"),
                row(n=2, state="differs", engine="differs", ruling="beta"),
                row(n=3, state="not_testable", data="missing", reason="the text moved at 1 of 1", ruling="gamma"),
                row(n=4, state="differs", ruling="delta")]      # (judged right, its text moved since: in no group)
        text = "\n".join(L.unbuilt(rows))
        for words in ("carries it): 1\n  idah 1 n1: alpha", "unchanged: 1\n  idah 1 n2: beta",
                      "from the page): 1\n  idah 1 n3: gamma"):
            self.assertIn(words, text)
        self.assertNotIn("delta", text)


if __name__ == "__main__":
    unittest.main()
