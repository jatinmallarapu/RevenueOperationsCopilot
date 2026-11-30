"""LangGraph stages keep source collection, evidence extraction and CRM staging distinct."""

import re
from typing import TypedDict

from langgraph.graph import END, START, StateGraph

from gtm_copilot.research.scoring import score

KEYWORDS = {
    "real_estate": r"real estate",
    "multi_office": r"offices in",
    "transactions": r"transactions|acquisitions",
    "hiring": r"hiring|recruiting",
}


class ResearchState(TypedDict, total=False):
    account: dict
    pages: list[dict]
    signals: list[dict]
    result: dict
    trace: list[str]
    adjustment: int
    model_metadata: dict


def research(account: dict, pages: list[dict], store=None, provider="rules"):
    def fetch(state):
        # Pages are supplied by the bounded CLI fetcher or explicitly labeled demo fixtures.
        return {"trace": ["fetch_site"], "pages": pages}

    def extract(state):
        if provider != "rules":
            from gtm_copilot.llm.research import judge

            signals, adjustment, metadata = judge(state["pages"], provider)
            return {
                "signals": signals,
                "adjustment": adjustment,
                "model_metadata": metadata,
                "trace": [*state["trace"], "extract_signals"],
            }
        signals = []
        for page in state["pages"]:
            for kind, pattern in KEYWORDS.items():
                match = re.search(r"[^.!?]*\b(?:" + pattern + r")\b[^.!?]*[.!?]?", page["text"], re.I)
                if match and not re.search(r"\b(?:no|not|never)\b", match.group(0), re.I):
                    signals.append({"kind": kind, "quote": match.group(0).strip(), "url": page["url"]})
        return {"signals": signals, "trace": [*state["trace"], "extract_signals"]}

    def grade(state):
        return {
            "result": {
                **score(state["signals"], state.get("adjustment", 0)),
                "model_metadata": state.get("model_metadata", {"provider": "rules"}),
            },
            "trace": [*state["trace"], "score"],
        }

    def stage(state):
        payload = {
            **state["account"],
            **state["result"],
            "source_mode": state["account"].get("source_mode", "public"),
        }
        if store:
            store.upsert_company(state["account"]["domain"], payload)
        return {"result": payload, "trace": [*state["trace"], "stage_local_crm"]}

    graph: StateGraph[ResearchState, None, ResearchState, ResearchState] = StateGraph(
        ResearchState, input_schema=ResearchState, output_schema=ResearchState
    )
    for name, fn in (
        ("fetch_site", fetch),
        ("extract_signals", extract),
        ("score", grade),
        ("stage_local_crm", stage),
    ):
        graph.add_node(name, fn)
    graph.add_edge(START, "fetch_site")
    graph.add_edge("fetch_site", "extract_signals")
    graph.add_edge("extract_signals", "score")
    graph.add_edge("score", "stage_local_crm")
    graph.add_edge("stage_local_crm", END)
    initial: ResearchState = {"account": account}
    return graph.compile().invoke(initial)
