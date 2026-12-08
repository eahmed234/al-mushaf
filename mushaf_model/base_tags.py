"""The base words' tags that come from a place list or a table (docs/usul-model.md §8 step 3; base.TAGS, kind b): written
once by the statements build (mushaf_model/statements_build.py) as data/statements/tags.yaml, tag → spine slots, and
read here by base.py instead of the old engine's place functions.

    generate()     tag → slots, from today's tables (the old engine's place functions; the build's only use of them)
    places(tag)    the slots of a tag, from data/statements/tags.yaml (no old-engine import)

The tags (each the place function it is generated from, and the table behind it):

  silah_listed        usul_tables._silah_listed_places    data/usul/silah_ha.yaml listed (the hāʾ between two mutaḥarriks)
  ya_idafa            usul_tables._ya_places              data/usul/ya_idafa.yaml listed
  badal_listed        usul_tables._badal_listed_places    data/usul/badal.yaml listed (الآن، آلآن)
  hamz_mufrad_listed  usul_tables._hamz_mufrad_places     data/usul/hamz_mufrad.yaml listed
  hamzatayn_listed    usul_tables._hamzatayn_listed_places data/usul/hamzatayn.yaml listed
  naql_listed         usul_tables._naql_listed_places     data/usul/naql.yaml listed
  hadhf_listed        usul_tables._hadhf_damm_places      data/usul/hadhf_damm.yaml listed
  kabir_listed        usul._mutaq_places                  data/usul/idgham_kabir.yaml listed (al-Sūsī's idghām)
  saghir_listed       usul_tables._saghir_word_places     data/usul/idgham_saghir.yaml listed (inside one word)
  ha_dropped          usul_tables._ha_dropped_places      data/usul/ha_mim_jam.yaml listed (Ruways' fifteen)
  ya_zaida            usul_tables._ya_zaida_places        data/usul/ya_zaida.yaml listed
  imala_listed        usul_tables._imala_listed_places    data/usul/imala.yaml listed
  verb_yahya          cases.VERB_YAHYA                    a place list in the old engine's code (the verb يحيى)
  ras_ay:<count>      cases.ras_ay                        data/counts.yaml (an āyah's last word in the eleven sūrahs)

A slot list is the place function's result as it is (its filters included); the test that the generated files are
current (tests/test_model_statements.py) is what keeps this file and the functions the same.
"""
from __future__ import annotations

from functools import lru_cache
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
TAGS_FILE = ROOT / "data" / "statements" / "tags.yaml"

PLACE_TAGS = ("silah_listed", "ya_idafa", "badal_listed", "hamz_mufrad_listed", "hamzatayn_listed", "naql_listed",
              "hadhf_listed", "kabir_listed", "saghir_listed", "ha_dropped", "ya_zaida", "imala_listed", "verb_yahya")


def generate() -> dict[str, list[str]]:
    """tag → slots in the spine's order, from the old engine's place functions over today's tables."""
    from mushaf_data import usul_tables as T
    from mushaf_data.cases import VERB_YAHYA, ras_ay
    from mushaf_data.counts import COUNTS
    from mushaf_data.spine import words
    from mushaf_data.usul import _mutaq_places
    fns = {"silah_listed": T._silah_listed_places, "ya_idafa": lambda: T._ya_places().keys(),
           "badal_listed": T._badal_listed_places, "hamz_mufrad_listed": T._hamz_mufrad_places,
           "hamzatayn_listed": T._hamzatayn_listed_places, "naql_listed": T._naql_listed_places,
           "hadhf_listed": T._hadhf_damm_places, "kabir_listed": _mutaq_places,
           "saghir_listed": T._saghir_word_places, "ha_dropped": T._ha_dropped_places,
           "ya_zaida": T._ya_zaida_places, "imala_listed": T._imala_listed_places, "verb_yahya": lambda: VERB_YAHYA}
    order = list(words())
    out = {}
    for tag in PLACE_TAGS:
        got = set(fns[tag]())
        out[tag] = [s for s in order if s in got] + sorted(got - set(order))
    for c in COUNTS:
        out[f"ras_ay:{c}"] = [s for s in order if ras_ay(s, c)]
    return out


@lru_cache(maxsize=1)
def _all() -> dict[str, frozenset]:
    import yaml
    loader = getattr(yaml, "CSafeLoader", yaml.SafeLoader)
    doc = yaml.load(TAGS_FILE.read_text(encoding="utf-8"), Loader=loader) or {}
    return {t: frozenset(v or ()) for t, v in doc.items()}


def places(tag: str) -> frozenset:
    """The slots that carry `tag` (data/statements/tags.yaml); KeyError for a tag the file does not have."""
    return _all()[tag]


def ras_ay_tags() -> list[str]:
    return [t for t in _all() if t.startswith("ras_ay:")]
