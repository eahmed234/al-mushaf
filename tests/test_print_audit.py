"""tools/print_audit.py: the stop on a word read from a span cut after it must be the facade's where the cut is an
āyah's end, a no-op there, and silent on a word the stop says nothing on. Words come from the engine by slot id."""
import unittest

from mushaf_model import span as SP
from mushaf_model.api import Mushaf
from render import numbering
from tools import print_audit as PA

RAWI = "khalaf_an_hamzah"
# āyahs whose last word has a hamzah the stop changes: mid-word (2:14 three forms, 2:6 one, 3:7 two) and final (3:5, 3:38,
# four forms each)
AYAHS = ["2:14", "2:6", "3:5", "3:38", "3:7"]
FIELDS = ("slots", "context", "stop", "texts", "farsh", "sub", "chosen", "keys")


def mismatches(got: list, want: list) -> list:
    """The positions where the (label, text) lists differ, a missing or extra form included."""
    out = [i for i, (a, b) in enumerate(zip(got, want)) if a != b]
    return out + list(range(min(len(got), len(want)), max(len(got), len(want))))


class StopAtAyahEnd(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.m = Mushaf()

    def tool_forms(self, ref):
        P0 = PA.read_span(RAWI, ref)
        return PA.forms_at(RAWI, P0, len(P0.slots) - 1, 0, ref, None)

    def test_forms_are_the_facades(self):
        for ref in AYAHS:
            with self.subTest(ref=ref):
                got = self.tool_forms(ref)
                ch = self.m.choices(RAWI, ref)
                if "waqf" in ch:
                    self.assertEqual([lab for lab, _ in got], list(ch["waqf"]))
                    for lab, text in got:
                        last = self.m.read(RAWI, ref, choice={"waqf": lab})[-1]
                        self.assertEqual((last.waqf, last.text), (lab, text))
                else:   # one form: the facade offers no choice, the word as read is the form
                    last = self.m.read(RAWI, ref)[-1]
                    self.assertEqual(got, [(last.waqf, last.text)])
        self.assertGreaterEqual(len(self.tool_forms("3:5")), 4)

    def test_the_comparison_catches_a_wrong_label_and_a_wrong_text(self):
        got = self.tool_forms("2:14")
        self.assertEqual(mismatches(got, list(got)), [])
        wrong_label = [("xtashil", got[0][1])] + got[1:]
        wrong_text = [got[0], (got[1][0], got[1][1] + "ا")] + got[2:]
        self.assertEqual(mismatches(got, wrong_label), [0])
        self.assertEqual(mismatches(got, wrong_text), [1])
        self.assertEqual(mismatches(got, got[:-1]), [len(got) - 1])   # a form missing

    def test_the_cut_at_the_last_word_is_a_no_op(self):
        for ref in AYAHS:
            with self.subTest(ref=ref):
                whole = SP.read(RAWI, ref)                 # the facade's span: stopped on the āyah's last slot
                cut = PA.cut(PA.read_span(RAWI, ref), len(whole.slots) - 1)
                for f in FIELDS:
                    self.assertEqual(getattr(cut, f), getattr(whole, f), f)

    def test_a_cut_inside_the_ayah(self):
        ref = "2:14"
        P0 = PA.read_span(RAWI, ref)
        k = len(P0.slots) // 2
        c = PA.cut(P0, k)
        self.assertEqual((c.slots, c.stop), (P0.slots[:k + 1], P0.slots[k]))
        self.assertEqual(c.context, PA._spine_next(P0.slots[k]))
        self.assertEqual(c.texts, P0.texts[:k + 1])
        self.assertNotEqual(c.slots, SP.read(RAWI, ref).slots)
        for bad in (-1, len(P0.slots)):      # broken input: a cut outside the span
            with self.assertRaises(ValueError):
                PA.cut(P0, bad)

    def test_the_verse_start_is_after_the_rawis_verse_end(self):
        P0 = PA.read_span(RAWI, "2:84-2:88")
        ends = numbering.ends(RAWI)
        k = P0.slots.index("2:85:3")
        j = PA.verse_start(P0, k, ends)
        self.assertEqual(P0.slots[j], "2:85:1")
        self.assertEqual(PA.verse_start(P0, 0, ends), 0)


class ContextAcrossAVerseEnd(unittest.TestCase):
    ref = "3:4-3:5"      # 3:5:1 opens with a hamzah after the previous verse's last word

    @classmethod
    def setUpClass(cls):
        cls.P0 = PA.read_span(RAWI, cls.ref)
        cls.k = cls.P0.slots.index("3:5:1")
        cls.ends = numbering.ends(RAWI)

    def forms(self, start):
        return PA.forms_at(RAWI, self.P0, self.k, start, self.ref, None)

    def test_the_context_word_is_the_one_before_the_verse(self):
        cs = PA.context_start(self.P0, self.k, self.ends)
        self.assertEqual(cs, self.k - 1)
        self.assertEqual(self.P0.slots[cs], "3:4:18")
        # the first word of a sūrah has no previous word: its cut starts on it
        P = PA.read_span(RAWI, "1:7-2:1")
        k = P.slots.index("2:1:1")
        self.assertEqual(PA.context_start(P, k, self.ends), k)

    def test_the_forms_are_those_of_a_span_that_starts_a_verse_earlier(self):
        with_ctx = self.forms(PA.context_start(self.P0, self.k, self.ends))
        self.assertEqual(with_ctx, self.forms(0))      # 0: the verse before 3:5's start, the whole span
        self.assertIn("naql", [lab.split("+")[0] for lab, _ in with_ctx])   # the initial form is there

    def test_without_the_context_the_list_differs(self):
        with_ctx = self.forms(self.k - 1)
        without = self.forms(self.k)
        self.assertNotEqual(with_ctx, without)
        self.assertEqual(mismatches(without, with_ctx), [1])


class ThePageLastWord(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        from render import page as RP
        cls.m = Mushaf()
        lines = RP.page_lines(13)
        cls.ref, _ = RP.page_span(RAWI, lines)
        cls.last = lines[-1]["words"][-1]

    def test_its_row_text_is_read_on_into_the_next_verse(self):
        self.assertEqual(PA.forward_ref(RAWI, "2:88"), "2:88-2:89")
        words, hwords = PA.page_reads(self.m, RAWI, self.ref)
        joined = {w.slot: w for w in self.m.read(RAWI, "2:88-2:89", stop=False)}
        self.assertEqual(words[self.last].text, joined[self.last].text)
        self.assertEqual(words[self.last].rules and [(r.cat, r.chosen) for r in words[self.last].rules],
                         [(r.cat, r.chosen) for r in joined[self.last].rules])
        # broken input: the reading that stops on the word (what the page view reads) gives the stop form, not this text
        stopped = {w.slot: w for w in self.m.read(RAWI, self.ref)}[self.last]
        self.assertTrue(stopped.stop)
        self.assertNotEqual(words[self.last].text, stopped.text)
        self.assertFalse(words[self.last].stop)


class WhatAStopSays(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.ref = "2:84-2:88"
        cls.P0, cls.H0 = PA.read_span(RAWI, cls.ref), PA.read_span("hafs", cls.ref)
        cls.ends = numbering.ends(RAWI)

    def at(self, slot, wasl=()):
        return PA.stop_at(RAWI, self.P0, self.H0, slot, self.ref, None, set(wasl), self.ends)

    def test_a_word_with_no_hamzah_and_no_stop_rule_says_nothing(self):
        self.assertIsNone(self.at("2:84:4"))   # لا: no hamzah, no rule at its stop

    def test_a_word_with_a_mid_ayah_hamzah_has_forms_and_a_count(self):
        info = self.at("2:84:2")               # opens with a hamzah after the sākin of the word before
        self.assertGreater(len(info["forms"]), 1)
        self.assertEqual(len({lab for lab, _ in info["forms"]}), len(info["forms"]))
        self.assertGreaterEqual(info["n"], len(info["forms"]))
        self.assertIn("n=", PA.fmt_stop(info))

    def test_the_engine_derives_a_result_it_gives_no_label(self):
        ref = "2:6"
        P0, H0 = PA.read_span(RAWI, ref), PA.read_span("hafs", ref)
        info = PA.stop_at(RAWI, P0, H0, "2:6:6", ref, None, set(), self.ends)
        self.assertEqual(len(info["forms"]), 1)
        self.assertEqual((len(info["unlabelled"]), info["distinct"], info["n"]), (1, 2, 2))
        self.assertNotIn(info["unlabelled"][0], [t for _, t in info["forms"]])
        text = PA.fmt_stop(info)
        self.assertIn("(unlabelled) «", text)
        self.assertIn("forms=2 n=2", text)
        # broken input: a word whose results are all labelled shows none
        other = self.at("2:84:2")
        self.assertEqual(other["unlabelled"], [])
        self.assertNotIn("(unlabelled)", PA.fmt_stop(other))

    def test_a_rule_only_the_stop_has(self):
        info = self.at("2:87:3")                # an imālah that holds at the stop only (the alif drops in waṣl)
        self.assertEqual([r[0] for r in info["rules"]], ["imala_alif_tanith"])
        self.assertEqual(info["forms"], [])
        self.assertIn("rules imala_alif_tanith=", PA.fmt_stop(info))
        # broken input: the same rule among the rāwī's own waṣl rules on the word is not a stop-only rule
        self.assertIsNone(self.at("2:87:3", wasl={("imala_alif_tanith", info["rules"][0][1])}))


if __name__ == "__main__":
    unittest.main()
