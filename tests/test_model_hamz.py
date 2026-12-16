"""The hamz stratum of the model (mushaf_model/hamz.py; docs/usul-model.md §5.3 (b), §8 "Hamz stratum"): its code names no rāwī and
no place (checked on the source, with a broken input). The hamz rules' behaviour is read by tools/recorded.py (the
model's own recorded output) and by the readings tested through `read` in the other modules; no test here reads a place."""
import unittest


def offences(src: str) -> list[str]:
    """A rāwī id, a slot, or an āyah in a string, in a module's code (comments and docstrings left out)."""
    import re
    from mushaf_core.ruwat import RUWAT
    code = re.sub(r"#.*|\"\"\"[\s\S]*?\"\"\"", "", src)
    return [r for r in RUWAT if re.search(rf"\b{r}\b", code)] + re.findall(r"\b\d+:\d+:\d+\b", code) + \
        re.findall(r"[\"']\d+:\d+", code)


class Source(unittest.TestCase):
    def test_hamz_rules_name_no_rawi_and_no_place(self):
        import inspect
        from mushaf_model import hamz
        self.assertEqual(offences(inspect.getsource(hamz)), [])

    def test_the_check_catches(self):
        """A broken input: a rule that names a rāwī, a slot and an āyah."""
        bad = 'if ctx.rawi == "warsh" and slot == "2:6:6" or ref == "7:123":\n    pass\n'
        found = offences(bad)
        self.assertIn("warsh", found)
        self.assertIn("2:6:6", found)
        self.assertIn("\"7:123", found)


if __name__ == "__main__":
    unittest.main()
