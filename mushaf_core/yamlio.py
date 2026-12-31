"""One place that parses YAML: libyaml's C loader when PyYAML has it (about ten times faster), the
pure-Python SafeLoader otherwise. The result is the same either way."""
from __future__ import annotations

from functools import lru_cache
from pathlib import Path

import yaml

_Loader = getattr(yaml, "CSafeLoader", yaml.SafeLoader)


def safe_load(stream):
    """yaml.safe_load, on the C loader where there is one."""
    return yaml.load(stream, Loader=_Loader)


def load(path: Path):
    """A file, parsed (read each time)."""
    return safe_load(path.read_text(encoding="utf-8"))


@lru_cache(maxsize=None)
def load_cached(path: str | Path):
    """A file parsed once per process. The result is shared: callers must not change it."""
    return safe_load(Path(path).read_text(encoding="utf-8"))
