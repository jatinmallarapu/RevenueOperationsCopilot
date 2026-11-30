"""Redact routine identifiers before provider calls, persisted notes and diagnostics."""

import re


def redact(text: str) -> str:
    text = re.sub(r"[\w.+-]+@[\w.-]+\.[A-Za-z]{2,}", "[EMAIL]", text)

    def mask_number(match):
        value = match.group(0)
        # A close date is business evidence, not a phone or account identifier.
        return value if re.fullmatch(r"\d{4}-\d{2}-\d{2}", value) else "[NUMBER]"

    text = re.sub(r"(?<!\w)(?:\+?\d[\d ()-]{8,}\d)(?!\w)", mask_number, text)
    return text
