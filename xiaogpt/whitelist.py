"""Native-whitelist routing for xiaogpt.

In ``whitelist`` routing mode the default answerer is the user's own LLM;
only queries matching one of the ``native_whitelist`` patterns are left to
XiaoAI's native handling (device control, playback, alarms, ...).
"""

from __future__ import annotations

import functools
import re
from typing import Iterable


@functools.lru_cache(maxsize=64)
def _compile(patterns: tuple[str, ...]) -> tuple[re.Pattern, ...]:
    return tuple(re.compile(p, re.IGNORECASE) for p in patterns if p)


def matches_native_whitelist(query: str, patterns: Iterable[str]) -> bool:
    """Return True when *query* should be handled natively by XiaoAI.

    Each pattern is a regular expression matched with ``re.search``
    (case-insensitive), so it may appear anywhere in the ASR text.
    An empty query never matches.
    """
    query = (query or "").strip()
    if not query:
        return False
    return any(p.search(query) for p in _compile(tuple(patterns)))
