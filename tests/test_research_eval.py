"""Use separate scoring expectations and mutation tests so a green gate has a defined meaning."""

import json

import pytest

from evals.run_evals import gate, run
from gtm_copilot.config import ROOT
from gtm_copilot.research.agent import research
from gtm_copilot.research.scoring import score


def test_research_trace_dedup_and_citations(tmp_path):
    from gtm_copilot.store import Store

    store = Store(tmp_path / "crm.sqlite")
    a = {"name": "Alder", "domain": "alder.example", "source_mode": "synthetic"}
    p = [
        {
            "url": "https://alder.example",
            "text": "We advise on real estate. Our offices in London serve clients.",
        }
    ]
    r = research(a, p, store)
    research(a, p, store)
    assert r["result"]["score"] == 50
    assert r["trace"] == ["fetch_site", "extract_signals", "score", "stage_local_crm"]
    assert all(s["quote"] in p[0]["text"] for s in r["signals"])
    with store.connect() as c:
        assert c.execute("SELECT count(*) FROM companies").fetchone()[0] == 1
    assert score([], 100)["llm_adjustment"] == 20


def test_live_eval_and_gate_regression(tmp_path):
    report = run(out=tmp_path)
    baseline = json.loads((ROOT / "evals/baseline.json").read_text(encoding="utf-8"))
    gate(report, baseline)
    report["overall"]["recall"] -= 0.04
    with pytest.raises(ValueError, match="Recall"):
        gate(report, baseline)


def test_tasks_idempotent(tmp_path):
    from gtm_copilot.store import Store

    s = Store(tmp_path / "crm.sqlite")
    s.task("a", "churn_risk")
    s.task("a", "churn_risk")
    with s.connect() as c:
        assert c.execute("SELECT count(*) FROM tasks").fetchone()[0] == 1
