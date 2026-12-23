"""Skip a test when an input it needs isn't set up here (README, Setup)."""
import unittest

from mushaf_core.paths import BOOKS, SPINE, SOURCES


sources = unittest.skipUnless(SPINE.exists() and (SOURCES / "kfgqpc").exists(),
                              "sources/ not set up: tools/fetch_sources.py, tools/build_spine.py")
books = unittest.skipUnless((BOOKS / "budur.txt").exists(), "books/ not set up: tools/fetch_books.py")
