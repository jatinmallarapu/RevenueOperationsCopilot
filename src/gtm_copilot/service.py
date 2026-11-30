"""Coordinate extraction and review while leaving the model unable to authorize writes."""

import time

from gtm_copilot.llm.client import structured
from gtm_copilot.models import Extraction
from gtm_copilot.notes_to_crm.extract import guard
from gtm_copilot.privacy import redact
from gtm_copilot.store import Store


def propose(store: Store, deal_id: str, notes: str, provider="rules"):
    cleaned = redact(notes)
    started = time.perf_counter()
    raw, metadata = structured(cleaned, provider)
    verified, dropped = guard(raw, cleaned)
    metadata.update(
        {
            "dropped": dropped,
            "prompt_version": "meddicc-v1",
            "total_latency_ms": (time.perf_counter() - started) * 1000,
        }
    )
    return store.propose(deal_id, cleaned, verified, metadata)


def edit(store: Store, pid: str, version: int, facts: dict, actor: str):
    p = store.proposal(pid)
    raw = Extraction(facts=facts, confidence="medium")
    verified, dropped = guard(raw, p["notes"])
    if dropped:
        raise ValueError("Edited fields need valid supporting quotes: " + str(dropped))
    return store.edit(pid, version, verified.model_dump()["facts"], actor)
