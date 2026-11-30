"""Load guardrail patterns and refusal copy from lexicons.yaml."""

from __future__ import annotations

import re
from functools import lru_cache
from pathlib import Path
from typing import Any

LEXICONS = Path(__file__).with_name("lexicons.yaml")


@lru_cache(maxsize=1)
def data() -> dict[str, Any]:
    import yaml

    return yaml.safe_load(LEXICONS.read_text(encoding="utf-8"))


def patterns(name: str) -> tuple[re.Pattern[str], ...]:
    return tuple(re.compile(p, re.IGNORECASE) for p in data()[name]["patterns"])


def reply(name: str) -> str:
    return " ".join(str(data()[name]["reply"]).split())


def out_of_scope_entities() -> tuple[str, ...]:
    return tuple(data()["scope"]["out_of_scope_entities"])
