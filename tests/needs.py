"""Skip a test when an input it needs isn't set up here (README, Setup)."""
import unittest

from mushaf_data.paths import BOOKS, ROOT, SPINE, SOURCES


def _futuh() -> bool:
    from checks.futuh.rows import available
    return available()


sources = unittest.skipUnless(SPINE.exists() and (SOURCES / "kfgqpc").exists(),
                              "sources/ not set up: tools/fetch_sources.py, tools/build_spine.py")
books = unittest.skipUnless((BOOKS / "budur.txt").exists(), "books/ not set up: tools/fetch_books.py")
futuh = unittest.skipUnless(SPINE.exists() and _futuh(), "al-Futūḥ's rows need ../mushaf (optional)")
rows = unittest.skipUnless((ROOT / "pipeline/out/farsh/wafi").exists(),
                            "the readers' rows (pipeline/out, the private extractions repo) are not here")
