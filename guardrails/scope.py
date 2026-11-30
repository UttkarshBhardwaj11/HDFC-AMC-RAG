"""Entity scope detector: anything outside the allowlist is out of corpus."""

from __future__ import annotations

import re

from ingest.config import Settings
from guardrails.lexicons import out_of_scope_entities


def is_out_of_scope(text: str, settings: Settings) -> bool:
    lowered = text.lower()
    in_scope = [
        alias.lower()
        for doc in settings.docs
        for alias in (*doc.aliases, doc.scheme or "", doc.name)
        if alias
    ]
    if any(re.search(rf"\b{re.escape(alias)}\b", lowered) for alias in in_scope):
        return False
    return any(
        re.search(rf"\b{re.escape(entity)}\b", lowered)
        for entity in out_of_scope_entities()
    )
