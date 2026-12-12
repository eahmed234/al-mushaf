"""pipeline/farsh_fixes.py: no fix table (PINS, FORMS, UNPIN, NOTES) repeats a key. A dict literal keeps only the last
entry of a repeated key, so an earlier fix is dropped without a word (wafi 210's PINS key was twice in batch 18-114's
triage). The checker reads the source with ast, keys of `**{… for …}` comprehensions included."""
import ast
import unittest

from mushaf_core.paths import ROOT

TABLES = ("PINS", "FORMS", "UNPIN", "NOTES")


def _keys(node: ast.Dict):
    """(key, line) of every entry of a dict literal, a `**{k: v for …}` comprehension's keys evaluated."""
    for k, v in zip(node.keys, node.values):
        if k is not None:
            yield ast.literal_eval(k), k.lineno
        elif isinstance(v, ast.Dict):
            yield from _keys(v)
        elif isinstance(v, ast.DictComp):
            comp = ast.DictComp(key=v.key, value=ast.Constant(None), generators=v.generators)
            for key in eval(compile(ast.Expression(ast.fix_missing_locations(comp)), "<keys>", "eval"), {}):
                yield key, v.lineno
        else:
            raise ValueError(f"line {v.lineno}: ** of something not a dict literal; its keys cannot be read")


def repeated_keys(source: str, tables=TABLES) -> list[tuple[str, object, int, int]]:
    """(table, key, first line, repeating line) for each key a table's dict literal holds twice."""
    out = []
    for node in ast.walk(ast.parse(source)):
        targets = node.targets if isinstance(node, ast.Assign) else [node.target] if isinstance(node, ast.AnnAssign) else []
        for t in targets:
            if isinstance(t, ast.Name) and t.id in tables and isinstance(node.value, ast.Dict):
                seen = {}
                for key, line in _keys(node.value):
                    if key in seen:
                        out.append((t.id, key, seen[key], line))
                    else:
                        seen[key] = line
    return out


class FixTableKeys(unittest.TestCase):
    def test_no_repeated_key(self):
        source = (ROOT / "pipeline/farsh_fixes.py").read_text(encoding="utf-8")
        tree = ast.parse(source)
        found = {t.id for n in ast.walk(tree) if isinstance(n, ast.Assign) for t in n.targets if isinstance(t, ast.Name)}
        self.assertTrue(set(TABLES) <= found, f"tables missing from farsh_fixes.py: {set(TABLES) - found}")
        self.assertEqual(repeated_keys(source), [])

    def test_catches_a_repeated_key(self):
        broken = ('PINS = {("wafi", 210, ("x",)): ["4:125:12"],\n'
                  '        **{("idah", p, ("y",)): ["18:86:10"] for p in (301, 302)},\n'
                  '        ("wafi", 210, ("x",)): ["19:41:4"]}\n'
                  'UNPIN = {("idah", 301, ("y",)): set(), **{("idah", p, ("y",)): set() for p in (301,)}}\n'
                  'NOTES = {"1:1:1": ["a"], "1:1:2": ["b"]}\n')
        self.assertEqual(repeated_keys(broken), [("PINS", ("wafi", 210, ("x",)), 1, 3),
                                                 ("UNPIN", ("idah", 301, ("y",)), 4, 4)])


if __name__ == "__main__":
    unittest.main()
