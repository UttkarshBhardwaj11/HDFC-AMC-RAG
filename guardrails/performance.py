"""Performance / returns / comparison detector."""


from __future__ import annotations

import re

from guardrails.lexicons import data, patterns


def is_performance(text: str) -> bool:
    lowered = text.lower()
    if "portfolio turnover" in lowered:
        return False
    exempt_words = data()["performance"].get("exemptions", ())
    if any(word in lowered for word in exempt_words) and re.search(
        r"download|capital gain|tax|report", lowered
    ):
        return False
    return any(pattern.search(text) for pattern in patterns("performance"))


def claim_in_output(text: str) -> bool:
    """Post-generation check for performance / portfolio claims."""
    return bool(
        re.search(
            r"\b(returns?|cagr|xirr|outperform\w*|guaranteed (?:returns?|income|gains?)|nav history|"
            r"past performance|annuali[sz]ed returns?|compounded annual|"
            r"top holdings|portfolio holdings?|sector allocation|sharpe ratio)\b",
            text,
            re.I,
        )
    )
