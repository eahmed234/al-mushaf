"""tools/print_audit.py: the stop forms of a word read as a run of words must be the engine's for the āyah where the run
ends it, begin a verse back to see the word before, and the dump is silent on a word the stop says nothing on. Words
come from the engine by slot id."""
import unittest

from mushaf_model.api import Mushaf
from render import numbering
from render.lines import page_lines, text_words
from tools import print_audit as PA

RAWI = "khalaf_an_hamzah"
# āyahs whose last word has a hamzah the stop changes: mid-word (2:14 three forms, 2:6 one, 3:7 two) and final (3:5, 3:38,
# four forms each)
AYAHS = ["2:14", "2:6", "3:5", "3:38", "3:7"]


def mismatches(got: list, want: list) -> list:
    """The positions where the (label, text) lists differ, a missing or extra form included."""
    out = [i for i, (a, b) in enumerate(zip(got, want)) if a != b]
    return out + list(range(min(len(got), len(want)), max(len(got), len(want))))


class StopAtAyahEnd(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.m = Mushaf()

    def tool_forms(self, ref):
        slots = self.m.span(RAWI, ref)
        return PA.forms_at(self.m, RAWI, f"{slots[0]}-{slots[-1]}")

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

    def test_the_verse_start_is_after_the_rawis_verse_end(self):
        slots = self.m.span(RAWI, "2:84-2:88")
        ends = numbering.ends(RAWI)
        j = PA.verse_start(slots, slots.index("2:85:3"), ends)
        self.assertEqual(slots[j], "2:85:1")
        self.assertEqual(PA.verse_start(slots, 0, ends), 0)


class ContextAcrossAVerseEnd(unittest.TestCase):
    ref = "3:4-3:5"      # 3:5:1 opens with a hamzah after the previous verse's last word

    @classmethod
    def setUpClass(cls):
        cls.m = Mushaf()
        cls.slots = cls.m.span(RAWI, cls.ref)
        cls.k = cls.slots.index("3:5:1")
        cls.ends = numbering.ends(RAWI)

    def forms(self, start):
        return PA.forms_at(self.m, RAWI, f"{self.slots[start]}-3:5:1")

    def test_the_context_word_is_the_one_before_the_verse(self):
        cs = PA.context_start(self.slots, self.k, self.ends)
        self.assertEqual(cs, self.k - 1)
        self.assertEqual(self.slots[cs], "3:4:18")
        # the first word of a sūrah has no previous word: the stop on it is read from it
        slots = self.m.span(RAWI, "1:7-2:1")
        k = slots.index("2:1:1")
        self.assertEqual(PA.context_start(slots, k, self.ends), k)

    def test_the_forms_are_those_of_a_run_that_starts_a_verse_earlier(self):
        with_ctx = self.forms(PA.context_start(self.slots, self.k, self.ends))
        self.assertEqual(with_ctx, self.forms(0))      # 0: the verse before 3:5, whole
        self.assertIn("naql", [lab.split("+")[0] for lab, _ in with_ctx])   # the initial form is there

    def test_without_the_context_the_list_differs(self):
        with_ctx = self.forms(self.k - 1)
        without = self.forms(self.k)
        self.assertNotEqual(with_ctx, without)
        self.assertEqual(mismatches(without, with_ctx), [1])


class ThePage(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.m = Mushaf()

    def test_it_is_begun_a_verse_earlier_and_stopped_only_where_it_ends_a_sura(self):
        ref, stop = PA.page_ref(34)     # (page 34 is 2:216-2:219)
        self.assertEqual(([x.rpartition(":")[0] for x in ref.split("-")], stop), (["2:215", "2:219"], False))
        self.assertIs(PA.page_ref(49)[1], True)     # page 49 ends al-Baqarah
        self.assertTrue(PA.page_ref(50)[0].startswith("3:1:1-"))     # a sūrah's first page is begun at its first word

    def test_its_last_words_row_is_read_on_into_the_next_verse(self):
        ref, _ = PA.page_ref(13)
        last = text_words(page_lines(13))[-1][-1]
        words, hwords = PA.page_reads(self.m, RAWI, ref)
        joined = {w.slot: w for w in self.m.read(RAWI, "2:88-2:89", stop=False)}
        self.assertEqual(words[last].text, joined[last].text)
        self.assertEqual(words[last].rules and [(r.cat, r.chosen) for r in words[last].rules],
                         [(r.cat, r.chosen) for r in joined[last].rules])
        # broken input: the reading that stops on the word gives the stop form, not this text
        stopped = {w.slot: w for w in self.m.read(RAWI, ref)}[last]
        self.assertTrue(stopped.stop)
        self.assertNotEqual(words[last].text, stopped.text)
        self.assertFalse(words[last].stop)


class WhatAStopSays(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.m = Mushaf()
        cls.slots = cls.m.span(RAWI, "2:84-2:88")
        cls.ends = numbering.ends(RAWI)

    def at(self, slot, wasl=()):
        return PA.stop_at(self.m, RAWI, self.slots, slot, set(wasl), self.ends)

    def test_a_word_with_no_hamzah_and_no_stop_rule_says_nothing(self):
        self.assertIsNone(self.at("2:84:4"))   # لا: no hamzah, no rule at its stop

    def test_a_word_with_a_mid_ayah_hamzah_has_forms_and_a_count(self):
        info = self.at("2:84:2")               # opens with a hamzah after the sākin of the word before
        self.assertGreater(len(info["forms"]), 1)
        self.assertEqual(len({lab for lab, _ in info["forms"]}), len(info["forms"]))
        self.assertGreaterEqual(info["n"], len(info["forms"]))
        self.assertIn("n=", PA.fmt_stop(info))

    def test_the_engine_derives_a_result_it_gives_no_label(self):
        info = PA.stop_at(self.m, RAWI, self.m.span(RAWI, "2:31"), "2:31:12", set(), self.ends)
        self.assertGreater(len(info["unlabelled"]), 0)
        self.assertEqual(len(info["forms"]) + len(info["unlabelled"]), info["distinct"])
        self.assertTrue(set(info["unlabelled"]) - {t for _, t in info["forms"]})
        text = PA.fmt_stop(info)
        self.assertIn("(unlabelled) «", text)
        self.assertIn(f"forms={info['distinct']} n={info['n']}", text)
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
