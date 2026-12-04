"""The farsh written text (data/farsh_text) against what its readings say, two checks:

    python3 -m checks.farsh_written            # exit 1 on any problem

1. The named letter (pipeline.farsh_marks): a reading that names a mark on a letter («بإسكان العين», «بفتح اللام»)
   has that mark on that letter in the group's text. Found by عشر 9:36:7 and 12:4:9 (2026-12-04): the sukūn was on
   the shīn.
2. The rasm (pipeline.farsh_rasm): a group keeps Ḥafṣ's skeleton unless the slot is listed as a rasm difference of
   the rāwī's muṣḥaf (RASM) or waits on Eisa (OPEN). Eisa's ruling of 2026-12-04 (docs/decisions.md).
"""
from __future__ import annotations

import sys

from pipeline.farsh_marks import scan as marks_scan
from pipeline.farsh_rasm import OPEN, scan as rasm_scan


def run(out=print) -> int:
    marks = marks_scan()
    rasm = rasm_scan()
    out(f"named letter: {len(marks)} groups lack a mark their reading names")
    for m in marks:
        out(f"  {m['slot']} {m['text']} ({' '.join(m['readers'])}) {m['option']}: {'; '.join(m['misses'])}")
    out(f"rasm: {len(rasm)} groups change Ḥafṣ's skeleton outside the listed slots; {len(OPEN)} slots wait on Eisa")
    for p in rasm:
        out("  " + p)
    return len(marks) + len(rasm)


if __name__ == "__main__":
    sys.exit(1 if run() else 0)
