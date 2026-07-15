"""LangGraph wiring for the AIOps incident-triage agent.

Run:
    python graph.py sample_alerts/high_cpu.json
    python graph.py sample_alerts/high_cpu.json --approve   # simulate human approval
"""
from __future__ import annotations

import argparse
import json
from typing import TypedDict

from langgraph.graph import END, StateGraph

import nodes


class TriageState(TypedDict, total=False):
    alert: dict
    severity: str
    context: str
    root_cause: str
    recommendation: str
    approved: bool
    trace: list


def _route_after_root_cause(state: TriageState) -> str:
    return "human_approval_gate" if nodes.needs_human_approval(state) else "auto_resolve_suggestion"


def _route_after_approval(state: TriageState) -> str:
    return "remediation_plan" if state.get("approved") else "escalate_to_oncall"


def build_graph():
    graph = StateGraph(TriageState)

    graph.add_node("ingest_alert", nodes.ingest_alert)
    graph.add_node("classify_severity", nodes.classify_severity)
    graph.add_node("retrieve_context", nodes.retrieve_context)
    graph.add_node("propose_root_cause", nodes.propose_root_cause)
    graph.add_node("auto_resolve_suggestion", nodes.auto_resolve_suggestion)
    # human_approval_gate is a no-op pass-through node; the real interrupt
    # happens via LangGraph's interrupt_before in production use.
    graph.add_node("human_approval_gate", lambda state: {})
    graph.add_node("remediation_plan", nodes.remediation_plan)
    graph.add_node("escalate_to_oncall", nodes.escalate_to_oncall)

    graph.set_entry_point("ingest_alert")
    graph.add_edge("ingest_alert", "classify_severity")
    graph.add_edge("classify_severity", "retrieve_context")
    graph.add_edge("retrieve_context", "propose_root_cause")
    graph.add_conditional_edges(
        "propose_root_cause",
        _route_after_root_cause,
        {"human_approval_gate": "human_approval_gate", "auto_resolve_suggestion": "auto_resolve_suggestion"},
    )
    graph.add_conditional_edges(
        "human_approval_gate",
        _route_after_approval,
        {"remediation_plan": "remediation_plan", "escalate_to_oncall": "escalate_to_oncall"},
    )
    graph.add_edge("auto_resolve_suggestion", END)
    graph.add_edge("remediation_plan", END)
    graph.add_edge("escalate_to_oncall", END)

    # In production: compile(interrupt_before=["human_approval_gate"]) so the
    # graph actually pauses and waits for an external approval signal.
    return graph.compile()


def main() -> None:
    parser = argparse.ArgumentParser(description="Run the AIOps triage graph on an alert file.")
    parser.add_argument("alert_file", help="Path to a JSON alert file")
    parser.add_argument("--approve", action="store_true", help="Simulate a human approving remediation")
    args = parser.parse_args()

    with open(args.alert_file) as f:
        alert = json.load(f)

    app = build_graph()
    result = app.invoke({"alert": alert, "approved": args.approve})
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
