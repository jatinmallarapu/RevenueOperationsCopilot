"""ICP scores expose their arithmetic and never invent a signal from a missing page."""

WEIGHTS = {"real_estate": 35, "multi_office": 15, "transactions": 20, "hiring": 10}


def score(signals, judgement=0):
    valid = [s for s in signals if s["kind"] in WEIGHTS and s.get("quote") and s.get("url")]
    contributions = {s["kind"]: WEIGHTS[s["kind"]] for s in valid}
    adjustment = max(-20, min(20, int(judgement)))
    return {
        "score": max(0, min(100, sum(contributions.values()) + adjustment)),
        "rules": contributions,
        "llm_adjustment": adjustment,
        "signals": valid,
    }
