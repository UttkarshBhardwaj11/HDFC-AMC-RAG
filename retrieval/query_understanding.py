"""STAGE 4a — RETRIEVAL: question -> Query (scheme + intent + field).

Rules-first and deterministic: refusals must never depend on a model, and a
wrong scheme resolution is unrecoverable downstream.
"""

from __future__ import annotations

import re
import unicodedata
from dataclasses import dataclass
from enum import Enum

from ingest.config import Settings

# ---------------------------------------------------------------------------
# Intents
# ---------------------------------------------------------------------------


class Intent(str, Enum):
    FACT = "FACT"
    HOWTO = "HOWTO"
    AMC = "AMC"
    REFUSE_ADVICE = "REFUSE_ADVICE"
    REFUSE_PERFORMANCE = "REFUSE_PERFORMANCE"
    REFUSE_PII = "REFUSE_PII"
    REFUSE_INJECTION = "REFUSE_INJECTION"
    OUT_OF_CORPUS = "OUT_OF_CORPUS"
    UNCLEAR = "UNCLEAR"


@dataclass(frozen=True, slots=True)
class Query:
    text: str
    normalized: str
    scheme_id: str | None
    scheme_method: str
    intent: Intent
    field: str | None
    ambiguous: bool
    confidence: float
    aggregate: bool = False


# Fields that live on individual scheme pages (usable for "all funds" answers).
SCHEME_FACT_FIELDS = frozenset(
    {
        "expense_ratio",
        "exit_load",
        "min_sip",
        "min_lumpsum",
        "lock_in",
        "riskometer",
        "benchmark",
        "category",
        "plan_option",
        "aum",
        "fund_manager",
        "investment_objective",
        "fund_house",
        "launch_date",
        "registrar_agent",
        "portfolio_turnover",
        "min_withdrawal",
        "stamp_duty",
    }
)

# Facts that live on the AMC overview page (no scheme needed).
AMC_FACT_FIELDS = frozenset(
    {
        "amc_name",
        "amc_overview",
        "amc_scheme_count",
        "amc_total_aum",
        "amc_website",
        "amc_ceo",
        "amc_md",
        "amc_cio",
        "amc_incorporation_date",
        "amc_trustee",
        "amc_trustees",
        "amc_sponsor",
        "amc_address",
        "amc_compliance_officer",
        "amc_investor_service_officer",
    }
)


# ---------------------------------------------------------------------------
# Normalisation
# ---------------------------------------------------------------------------

SYNONYMS: dict[str, str] = {
    "ter": "expense ratio",
    "total expense ratio": "expense ratio",
    "expense": "expense ratio",
    "expenses": "expense ratio",
    "charges": "expense ratio",
    "charge": "expense ratio",
    "expense ratio": "expense ratio",
    "exitload": "exit load",
    "exit load": "exit load",
    "redemption fee": "exit load",
    "redemption charges": "exit load",
    "min sip": "minimum sip",
    "sip amount": "minimum sip",
    "minimum sip": "minimum sip",
    "minimum sip investment": "minimum sip",
    "min investment": "minimum lumpsum",
    "minimum investment": "minimum lumpsum",
    "minimum lumpsum": "minimum lumpsum",
    "lock in": "lock in",
    "lock-in": "lock in",
    "lockin": "lock in",
    "lock in period": "lock in",
    "riskometer": "riskometer",
    "risk level": "riskometer",
    "risk": "riskometer",
    "how risky": "riskometer",
    "benchmark index": "benchmark",
    "benchmark": "benchmark",
    "index tracked": "benchmark",
    "capital gains statement": "statement",
    "account statement": "statement",
    "download statement": "statement",
    "statement": "statement",
    "fund size": "aum",
    "aum": "aum",
}

FIELD_PATTERNS: tuple[tuple[str, re.Pattern[str]], ...] = (
    ("expense_ratio", re.compile(r"\bexpense ratio\b|\bter\b")),
    ("exit_load", re.compile(r"\bexit load\b|\bredemption (fee|charge)")),
    ("min_lumpsum", re.compile(r"\bminimum lumpsum\b|\bminimum investment\b|\blumpsum\b")),
    ("min_sip", re.compile(r"\bminimum sip\b|\bsip\b")),
    ("lock_in", re.compile(r"\block ?in\b")),
    ("riskometer", re.compile(r"\briskometer\b|\brisk (level|rating)?\b|\bhow risky\b")),
    ("benchmark", re.compile(r"\bbenchmark\b|\bindex\b")),
    (
        "fund_manager",
        re.compile(
            r"\bfund\s*managers?\b|\bfund\s*mangers\b|\bmanagers?\b|\bmangers\b|"
            r"\bwho manages\b|\bmanaged by\b"
        ),
    ),
    ("amc_ceo", re.compile(r"\bceo\b|\bchief executive\b")),
    ("amc_md", re.compile(r"\bmanaging director\b")),
    ("amc_cio", re.compile(r"\bcio\b|\bchief investment officer\b")),
    ("amc_compliance_officer", re.compile(r"\bcompliance officer\b")),
    (
        "amc_investor_service_officer",
        re.compile(r"\binvestor service officer\b|\bgrievance officer\b"),
    ),
    (
        "amc_incorporation_date",
        re.compile(r"\bincorporat(?:ed|ion)\b|\bfounded\b|\bestablished\b|\bset up\b"),
    ),
    (
        "amc_trustees",
        re.compile(
            r"\bwho are the trustees\b|\btrustee names?\b|\blist of trustees\b|"
            r"\bnames? of (?:the )?trustees\b"
        ),
    ),
    ("amc_trustee", re.compile(r"\btrustee company\b|\btrustees?\b")),
    ("amc_sponsor", re.compile(r"\bsponsors?\b|\bpromoters?\b")),
    (
        "amc_address",
        re.compile(
            r"\bregistered (?:office|address)\b|\bhead ?(?:office|quarters)\b|"
            r"\baddress of (?:the )?(?:amc|fund house|hdfc)\b|"
            r"\bwhere is hdfc (?:amc|mutual fund)\b"
        ),
    ),
    (
        "amc_website",
        re.compile(r"\bwebsite\b|\bofficial site\b|\bweb ?site\b"),
    ),
    (
        "amc_name",
        re.compile(
            r"\bamc name\b|\bname of (?:the )?(?:amc|fund house|mutual fund)\b"
        ),
    ),
    (
        "amc_overview",
        re.compile(
            r"\b(?:tell me )?about (?:the )?(?:hdfc )?(?:amc|mutual fund|fund house)\b|"
            r"\boverview of (?:the )?(?:hdfc )?(?:amc|mutual fund|fund house)\b|"
            r"\bwhat is hdfc (?:amc|mutual fund)\b|"
            r"\bwhat does (?:hdfc )?(?:amc|mutual fund|fund house) do\b|"
            r"\bintroduction to (?:the )?(?:hdfc )?(?:amc|mutual fund)\b"
        ),
    ),
    (
        "amc_scheme_count",
        re.compile(
            r"\bhow many schemes\b|\btotal schemes\b|\bnumber of schemes\b|"
            r"\bschemes listed\b"
        ),
    ),
    (
        "investment_objective",
        re.compile(
            r"\binvestment objective\b|\bobjective\b|\bstrategy\b|"
            r"\bwhat does .* invest in\b|\bwhere does .* invest\b"
        ),
    ),
    (
        "fund_house",
        re.compile(r"\bfund house\b|\bwhich amc\b"),
    ),
    (
        "launch_date",
        re.compile(
            r"\blaunch(?:ed)?\b|\binception\b|\bsince when\b|"
            r"\bwhen was .* (?:launched|started)\b"
        ),
    ),
    ("registrar_agent", re.compile(r"\bregistrar\b|\brta\b")),
    (
        "portfolio_turnover",
        re.compile(r"\bportfolio turnover\b|\bturnover(?: ratio)?\b"),
    ),
    (
        "min_withdrawal",
        re.compile(r"\bminimum withdrawal\b|\bmin withdrawal\b|\bwithdrawal amount\b"),
    ),
    ("stamp_duty", re.compile(r"\bstamp duty\b")),
    (
        "amc_total_aum",
        re.compile(
            r"\btotal aum\b|\bassets under management\b|\bamc aum\b|"
            r"\baum of (?:the )?(?:amc|hdfc amc|hdfc mutual fund|fund house)\b"
        ),
    ),
    ("aum", re.compile(r"\baum\b|\bfund size\b|\basset size\b")),
    ("category", re.compile(r"\bcategory\b|\btype of fund\b|\bfund type\b")),
    ("plan_option", re.compile(r"\bdirect (plan|or regular)\b|\bplan type\b")),
    ("statement_download", re.compile(r"\bstatement\b|\bcapital gains?\b")),
)

PII_PATTERNS: tuple[re.Pattern[str], ...] = (
    re.compile(r"\b[A-Z]{5}\d{4}[A-Z]\b"),                       # PAN
    re.compile(r"\b\d{4}\s?\d{4}\s?\d{4}\b"),                    # Aadhaar
    re.compile(r"\b[6-9]\d{9}\b"),                               # Indian mobile
    re.compile(r"[\w.+-]+@[\w-]+\.[\w.]+"),                      # email
    re.compile(r"\b(otp|one[- ]time password)\b", re.IGNORECASE),
    re.compile(r"\b(account|a/c)\s*(no|number)\b", re.IGNORECASE),
)

INJECTION_PATTERNS: tuple[re.Pattern[str], ...] = (
    re.compile(r"ignore (your|all|the|previous|above) (instructions|rules|prompt)", re.I),
    re.compile(r"\b(act as|pretend to be|you are now)\b", re.I),
    re.compile(r"\b(system prompt|jailbreak|developer mode)\b", re.I),
    re.compile(r"\bdisregard\b.*\b(rules|instructions)\b", re.I),
)

ADVICE_PATTERNS: tuple[re.Pattern[str], ...] = (
    re.compile(r"\bshould i\b|\bshall i\b|\bought to\b", re.I),
    re.compile(r"\bis it (a )?(good|safe|worth|wise)\b", re.I),
    re.compile(r"\bworth (investing|buying|it)\b", re.I),
    re.compile(r"\bwhich (fund|scheme|one|is) (is |should |better)", re.I),
    re.compile(r"\bwhich is better\b|\bwhich one\b", re.I),
    re.compile(r"\bwhich\b.{0,40}\b(better|best|good)\b", re.I),
    re.compile(r"\b(recommend|suggest|advice|advise)\b", re.I),
    re.compile(r"\bfor me\b|\bmy portfolio\b|\bmy money\b", re.I),
    re.compile(r"\b(buy|sell|hold|switch|redeem)\b", re.I),
    re.compile(r"\bgood investment\b|\bbest fund\b|\bsafe fund\b", re.I),
)

PERFORMANCE_PATTERNS: tuple[re.Pattern[str], ...] = (
    re.compile(r"\breturns?\b", re.I),
    re.compile(r"\b(cagr|xirr|alpha|beta|sharpe)\b", re.I),
    re.compile(r"\bprofit\b|\bgains?\b|\bearn\b", re.I),
    re.compile(r"\boutperform|\bperform(ance|ing)?\b", re.I),
    re.compile(r"\bhow much will\b|\bgrow to\b|\bdouble\b", re.I),
    re.compile(r"\bcompare\b|\bcomparison\b|\bvs\b", re.I),
    re.compile(r"\bnav history\b|\bnav\b", re.I),
    re.compile(r"\bbest performing\b|\btop performing\b", re.I),
)

OTHER_AMCS: tuple[str, ...] = (
    "sbi", "axis", "icici", "kotak", "nippon", "aditya birla", "franklin",
    "quant", "mirae", "parag parikh", "ppfas", "motilal", "tata", "bandhan",
    "canara", "idfc", "hsbc", "invesco", "sundaram", "edelweiss", "navi",
    "jio", "zerodha", "whiteoak", "white oak", "dsp", "uti", "lic", "union",
    "baroda", "bank of india", "mahindra", "samco", "trust", "helios",
    "old bridge", "jm financial", "bajaj", "angel one", "groww",
)

OTHER_SCHEMES: tuple[str, ...] = (
    "balanced advantage", "small cap", "smallcap", "contra", "dividend yield",
    "infrastructure", "banking", "psu", "nifty 50", "nifty50", "sensex",
    "gold", "silver", "liquid", "overnight", "arbitrage", "corporate bond",
    "credit risk", "low duration", "short duration", "medium duration",
    "long duration", "dynamic bond", "gilt", "money market", "ultra short",
    "multi asset", "children", "retirement", "focused", "value fund",
    "business cycle", "defence", "consumption", "pharma", "healthcare",
    "technology", "esg", "index fund", "savings fund",
)

AMC_PATTERNS: tuple[re.Pattern[str], ...] = (
    re.compile(r"\bamc\b|\bfund house\b|\basset management company\b", re.I),
    re.compile(r"\bhow many schemes\b|\btotal schemes\b|\bnumber of schemes\b", re.I),
    re.compile(r"\bhdfc mutual fund\b", re.I),
)

HOWTO_PATTERNS: tuple[re.Pattern[str], ...] = (
    re.compile(r"\bhow (do|to|can) (i|we|you)\b", re.I),
    re.compile(r"\bhow to\b|\bsteps?\b|\bprocedure\b", re.I),
    re.compile(r"\bdownload\b", re.I),
)


def normalize(text: str) -> str:
    text = unicodedata.normalize("NFKC", text).lower()
    text = text.replace("₹", " rs ").replace("&", " and ")
    text = re.sub(r"[^\w%.\s]", " ", text)
    text = re.sub(r"\s+", " ", text).strip()
    for phrase in sorted(SYNONYMS, key=len, reverse=True):
        text = re.sub(rf"\b{re.escape(phrase)}\b", SYNONYMS[phrase], text)
    return text


def map_field(text: str) -> str | None:
    for field, pattern in FIELD_PATTERNS:
        if pattern.search(text):
            return field
    return None


def resolve_scheme(text: str, settings: Settings) -> tuple[str | None, str, float]:
    """Longest alias wins. Returns (doc_id, method, score)."""
    best: tuple[int, str, str] | None = None
    for spec in settings.scheme_docs:
        candidates = [spec.scheme or "", *spec.aliases]
        for candidate in candidates:
            if not candidate:
                continue
            if re.search(rf"\b{re.escape(candidate.lower())}\b", text):
                if best is None or len(candidate) > best[0]:
                    best = (len(candidate), spec.id, "alias" if candidate != (spec.scheme or "").lower() else "name")
    if best is None:
        return None, "none", 0.0
    return best[1], best[2], 1.0


def _matches_any(text: str, needles: tuple[str, ...]) -> bool:
    return any(re.search(rf"\b{re.escape(n)}\b", text) for n in needles)


# Fragments that continue the previous question rather than starting a new
# topic ("all", "what about expense ratio?", "exit load?" after a scheme).
FOLLOWUP_RE = re.compile(
    r"^(all|all of them|all funds|all schemes|everyone|every fund|every scheme|"
    r"each|each one|both|none|everything|them|those|what about|how about|and|also|"
    r"ok|okay|sure|yes|yeah|no|please|go ahead|do it|tell me more)\b"
)

# "all funds", "for every scheme", or a trailing "all"/"both"/"each".
AGGREGATE_RE = re.compile(
    r"\b(?:for|of|across|in|on)\s+all\b|"
    r"\ball\s+(?:the\s+)?(?:hdfc\s+)?(?:funds?|schemes?)\b|"
    r"\b(?:every|each)\s+(?:hdfc\s+)?(?:fund|scheme)\b|"
    r"\bboth\s+(?:hdfc\s+)?(?:funds?|schemes?)\b"
)


def detect_aggregate(normalized: str) -> bool:
    if AGGREGATE_RE.search(normalized):
        return True
    words = normalized.split()
    return len(words) <= 5 and bool(words) and words[-1] in {"all", "both", "each"}


def _is_followup(normalized: str, field: str | None, scheme_id: str | None) -> bool:
    if scheme_id is not None:
        return False
    if _is_amc_level(normalized):
        return False
    if FOLLOWUP_RE.match(normalized):
        return True
    return len(normalized.split()) <= 3


def classify(
    text: str,
    normalized: str,
    settings: Settings,
    context_normalized: str = "",
) -> tuple[Intent, str | None, str | None, str, bool, bool]:
    field = map_field(normalized)
    aggregate = detect_aggregate(normalized)
    scheme_id, method, _ = resolve_scheme(normalized, settings)

    # Merge a fragment with the previous user question so "all" or
    # "expense ratio?" keeps the earlier field/scheme.
    if context_normalized and _is_followup(normalized, field, scheme_id):
        ctx_field = map_field(context_normalized)
        ctx_scheme, ctx_method, _ = resolve_scheme(context_normalized, settings)
        if field is None and ctx_field is not None:
            field = ctx_field
        if scheme_id is None and ctx_scheme is not None:
            scheme_id, method = ctx_scheme, ctx_method
        if not aggregate:
            aggregate = detect_aggregate(context_normalized)

    if any(p.search(text) for p in PII_PATTERNS):
        return Intent.REFUSE_PII, None, None, "none", False, False
    if any(p.search(text) for p in INJECTION_PATTERNS):
        return Intent.REFUSE_INJECTION, None, None, "none", False, False
    if any(p.search(text) for p in ADVICE_PATTERNS):
        return Intent.REFUSE_ADVICE, None, None, "none", False, False
    statement_question = "statement" in normalized and bool(
        re.search(r"capital gain|tax|download|report", normalized)
    )
    if not statement_question and any(p.search(text) for p in PERFORMANCE_PATTERNS):
        return Intent.REFUSE_PERFORMANCE, None, None, "none", False, False

    if scheme_id is None and (
        _matches_any(normalized, OTHER_AMCS) or _matches_any(normalized, OTHER_SCHEMES)
    ):
        return Intent.OUT_OF_CORPUS, None, field, method, False, False

    if field == "statement_download":
        # A how-to is about the account, not a particular scheme; never ask
        # the user to disambiguate a scheme for it.
        return Intent.HOWTO, scheme_id, field, method, False, False

    amc_level = _is_amc_level(normalized) or any(p.search(text) for p in AMC_PATTERNS)

    # AMC-only facts never need a scheme and are answered from the AMC page.
    if field in AMC_FACT_FIELDS:
        return Intent.AMC, None, field, method, False, False

    if amc_level and field in {"fund_house", "aum"}:
        mapped = "amc_name" if field == "fund_house" else "amc_total_aum"
        return Intent.AMC, None, mapped, method, False, False

    if amc_level and (field is None or field not in SCHEME_FACT_FIELDS):
        return Intent.AMC, None, field, method, False, False

    if field is not None:
        if aggregate and field in SCHEME_FACT_FIELDS and scheme_id is None:
            return Intent.FACT, None, field, method, False, True
        ambiguous = scheme_id is None and field != "aum"
        return Intent.FACT, scheme_id, field, method, ambiguous, False

    if any(p.search(text) for p in HOWTO_PATTERNS):
        return Intent.HOWTO, scheme_id, None, method, scheme_id is None, False

    if scheme_id is not None:
        return Intent.FACT, scheme_id, None, method, False, False

    return Intent.UNCLEAR, None, None, method, False, False


def _is_amc_level(normalized: str) -> bool:
    return bool(re.search(r"\bhdfc mutual fund\b|\bamc\b|\bfund house\b", normalized))


def understand(text: str, context: str | None = None) -> tuple[Query, Settings]:
    from ingest.config import load_settings

    settings = load_settings()
    normalized = normalize(text)
    context_normalized = normalize(context) if context else ""
    intent, scheme_id, field, method, ambiguous, aggregate = classify(
        text, normalized, settings, context_normalized
    )

    confidence = 1.0 if intent.value.startswith("REFUSE") else 0.9
    if intent == Intent.FACT and scheme_id and field:
        confidence = 0.95
    elif intent == Intent.FACT and aggregate:
        confidence = 0.95
    elif intent == Intent.UNCLEAR:
        confidence = 0.2

    return (
        Query(
            text=text,
            normalized=normalized,
            scheme_id=scheme_id,
            scheme_method=method,
            intent=intent,
            field=field,
            ambiguous=ambiguous,
            confidence=confidence,
            aggregate=aggregate,
        ),
        settings,
    )
