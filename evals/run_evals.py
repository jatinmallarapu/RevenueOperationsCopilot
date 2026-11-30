"""Score predictions independently from extraction and retain every miss for inspection."""

import argparse
import hashlib
import json
import statistics
import time
from pathlib import Path

import yaml

from gtm_copilot.config import ROOT
from gtm_copilot.llm.client import structured
from gtm_copilot.notes_to_crm.extract import guard
from gtm_copilot.privacy import redact
from gtm_copilot.research.agent import research


def metrics(rows):
    tp = sum(r["tp"] for r in rows)
    fp = sum(r["fp"] for r in rows)
    fn = sum(r["fn"] for r in rows)
    emitted = tp + fp
    return {
        "precision": tp / emitted if emitted else 1,
        "recall": tp / (tp + fn) if tp + fn else 1,
        "hallucination_rate": fp / emitted if emitted else 0,
        "evidence_validity": sum(r["valid_quotes"] for r in rows) / emitted if emitted else 1,
        "tp": tp,
        "fp": fp,
        "fn": fn,
    }


def run(provider="rules", out=None):
    path = ROOT / "evals/datasets/notes.jsonl"
    cases = [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines()]
    rows = []
    for case in cases:
        text = redact(case["notes"])
        started = time.perf_counter()
        raw, usage = structured(text, provider)
        predicted, dropped = guard(raw, text)
        values = {k: v.value for k, v in predicted.facts.items()}
        gold = case["gold"]
        correct = [k for k, v in values.items() if gold.get(k) == v]
        rows.append(
            {
                "id": case["id"],
                "split": case["split"],
                "gold": gold,
                "predicted": values,
                "facts": predicted.model_dump()["facts"],
                "dropped": dropped,
                "tp": len(correct),
                "fp": len(values) - len(correct),
                "fn": len(gold) - len(correct),
                "valid_quotes": sum(f.quote in text for f in predicted.facts.values()),
                "latency_ms": (time.perf_counter() - started) * 1000,
                "usage": usage,
            }
        )
    accounts = [
        json.loads(line)
        for line in (ROOT / "evals/datasets/accounts.jsonl").read_text(encoding="utf-8").splitlines()
    ]
    source_rows = []
    for a in accounts:
        r = research(a, a["pages"])
        signals = r["signals"]
        valid = sum(
            any(s["url"] == p["url"] and s["quote"] in p["text"] for p in a["pages"]) for s in signals
        )
        source_rows.append(
            {
                "id": a["id"],
                "signal_match": set(s["kind"] for s in signals) == set(a["gold_signal_kinds"]),
                "valid": valid,
                "claims": len(signals),
                "trace": r["trace"],
            }
        )
    latency = sorted(r["latency_ms"] for r in rows)
    report = {
        "schema_version": 1,
        "provider": provider,
        "cases": len(cases),
        "origin": "compositional_synthetic_not_human_verified",
        "overall": metrics(rows),
        "splits": {
            split: metrics([r for r in rows if r["split"] == split])
            for split in ("supported_patterns", "challenge")
        },
        "p50_latency_ms": statistics.median(latency),
        "p95_latency_ms": latency[int(0.95 * (len(latency) - 1))],
        "provider_calls": 0 if provider == "rules" else len(rows),
        "cost_usd": 0 if provider == "rules" else None,
        "research": {
            "cases": len(accounts),
            "signal_set_accuracy": sum(r["signal_match"] for r in source_rows) / len(source_rows),
            "citation_validity": sum(r["valid"] for r in source_rows) / sum(r["claims"] for r in source_rows),
        },
        "dataset_sha256": hashlib.sha256(path.read_text(encoding="utf-8").encode()).hexdigest(),
        "fingerprint_format": "UTF-8 text with LF line endings",
        "human_time_saved": None,
        "pipeline_created": None,
        "code_sha256": {
            p.relative_to(ROOT).as_posix(): hashlib.sha256(
                p.read_text(encoding="utf-8").replace("\r\n", "\n").encode()
            ).hexdigest()
            for p in sorted((ROOT / "src/gtm_copilot").rglob("*.py"))
        },
        "accounts_sha256": hashlib.sha256(
            (ROOT / "evals/datasets/accounts.jsonl").read_text(encoding="utf-8").encode()
        ).hexdigest(),
    }
    dest = out or ROOT / "evals/results"
    dest.mkdir(parents=True, exist_ok=True)
    (dest / "report.json").write_text(json.dumps(report, indent=2), encoding="utf-8")
    (dest / "predictions.jsonl").write_text("".join(json.dumps(r) + "\n" for r in rows), encoding="utf-8")
    (dest / "research.json").write_text(json.dumps(source_rows, indent=2), encoding="utf-8")
    return report


def gate(report, baseline):
    thresholds = yaml.safe_load((ROOT / "evals/thresholds.yaml").read_text(encoding="utf-8"))
    if report["dataset_sha256"] != baseline["dataset_sha256"]:
        raise ValueError("Dataset changed: independently review and rebaseline before comparing")
    if report["overall"]["recall"] < baseline["overall"]["recall"] - thresholds["maximum_recall_drop"]:
        raise ValueError("Recall regression exceeds 3 percentage points")
    if report["overall"]["hallucination_rate"] > thresholds["maximum_hallucination_rate"]:
        raise ValueError("Unsupported field rate exceeds threshold")
    if report["overall"]["evidence_validity"] < 1:
        raise ValueError("Invalid evidence quotes")


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--provider", choices=["rules", "openai", "ollama"], default="rules")
    p.add_argument("--gate", action="store_true")
    p.add_argument("--output", type=Path, default=None)
    args = p.parse_args()
    result = run(args.provider, args.output)
    print(json.dumps(result, indent=2))
    if args.gate:
        gate(result, json.loads((ROOT / "evals/baseline.json").read_text(encoding="utf-8")))
