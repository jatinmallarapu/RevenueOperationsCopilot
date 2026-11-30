"""A deliberately small baseline plus a provider-independent evidence guard."""

import re
from datetime import date

from gtm_copilot.models import FIELDS, Extraction, Fact

# Named patterns let an operator understand both supported and missed phrasing.
PATTERNS = {
    "metrics": r"(?:They spend|We spend|The team spends) (.+?)(?:\.|$)",
    "economic_buyer": r"(?:Budget owner is|Final budget approval sits with) (.+?)(?:\.|$)",
    "decision_criteria": r"(?:Must have|They require) (.+?)(?:\.|$)",
    "decision_process": r"(?:Decision process is|Procurement follows) (.+?)(?:\.|$)",
    "pain": r"(?:Main pain is|The blocker is) (.+?)(?:\.|$)",
    "champion": r"(?:Internal champion is|Our advocate is) (.+?)(?:\.|$)",
    "competition": r"(?:Also evaluating|Shortlist includes) (.+?)(?:\.|$)",
    "next_step": r"(?:Next step is|Agreed next action:) (.+?)(?:\.|$)",
    "close_date_change": r"(?:Target close moved to|Revised close date:) (\d{4}-\d{2}-\d{2})(?:\.|$)",
}


def rules(notes: str) -> Extraction:
    facts = {}
    for field, pattern in PATTERNS.items():
        matches = list(re.finditer(pattern, notes, re.I))
        if matches:
            match = matches[-1]
            facts[field] = Fact(value=match.group(1).strip(), quote=match.group(0).strip())
    return Extraction(facts=facts, confidence="medium" if facts else "low")


def guard(extraction: Extraction, notes: str) -> tuple[Extraction, list[dict]]:
    """Exact quotes ground the text; they cannot prove semantic entailment."""
    accepted, dropped = {}, []
    for key, fact in extraction.facts.items():
        reason = None
        if key not in FIELDS:
            reason = "unknown_field"
        elif fact.quote not in notes:
            reason = "quote_not_in_notes"
        elif fact.value.casefold() not in fact.quote.casefold():
            reason = "value_not_in_quote"
        elif re.search(r"\b(?:not|never|unknown|unconfirmed|maybe|hypothetical)\b", fact.quote, re.I):
            reason = "negated_or_uncertain"
        elif key == "close_date_change":
            try:
                date.fromisoformat(fact.value)
            except ValueError:
                reason = "invalid_date"
        if reason:
            dropped.append({"field": key, "reason": reason})
        else:
            accepted[key] = fact
    return Extraction(facts=accepted, confidence=extraction.confidence if accepted else "low"), dropped
