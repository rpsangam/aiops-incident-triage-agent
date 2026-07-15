"""Node implementations for the AIOps incident-triage graph.

Each node is a pure function: (state: dict) -> dict of state updates.
Kept framework-light (no direct LangGraph imports here) so nodes are
unit-testable in isolation from the graph wiring in graph.py.
"""
from __future__ import annotations

SEVERITY_ORDER = ["LOW", "MEDIUM", "HIGH", "CRITICAL"]

# Toy in-memory "runbook" corpus. In aiops-agent-orchestrator this is
# replaced by a real retrieval call into infra-runbook-rag.
_RUNBOOK_SNIPPETS = {
    "cpu": "High sustained CPU on a pod usually indicates a hot loop, a retry "
    "storm from a downstream dependency, or missing resource limits. "
    "Check recent deploys first, then HPA behavior.",
    "memory": "OOMKills point to a leak or an undersized memory limit relative "
    "to real workload. Compare current usage against the last known-good "
    "baseline before resizing limits.",
    "latency": "P99 latency regressions are most often caused by a noisy "
    "neighbor, a slow downstream call, or a recent config/deploy change. "
    "Correlate with the deploy timeline first.",
    "disk": "Disk pressure typically comes from log growth or an unbounded "
    "cache. Check log rotation and cache eviction policy before expanding "
    "volume size.",
}


def ingest_alert(state: dict) -> dict:
    alert = state["alert"]
    required = {"source", "metric", "value", "threshold", "resource"}
    missing = required - alert.keys()
    if missing:
        raise ValueError(f"alert missing required fields: {missing}")
    return {"alert": alert, "trace": [f"ingested alert from {alert['source']}"]}


def classify_severity(state: dict) -> dict:
    alert = state["alert"]
    ratio = alert["value"] / alert["threshold"] if alert["threshold"] else 0
    if ratio >= 2.0:
        severity = "CRITICAL"
    elif ratio >= 1.5:
        severity = "HIGH"
    elif ratio >= 1.1:
        severity = "MEDIUM"
    else:
        severity = "LOW"
    return {
        "severity": severity,
        "trace": state["trace"] + [f"classified severity={severity} (ratio={ratio:.2f})"],
    }


def retrieve_context(state: dict) -> dict:
    metric = state["alert"]["metric"].lower()
    matches = [v for k, v in _RUNBOOK_SNIPPETS.items() if k in metric]
    context = matches[0] if matches else "No matching runbook snippet found; escalate for manual triage."
    return {"context": context, "trace": state["trace"] + ["retrieved runbook context"]}


def propose_root_cause(state: dict) -> dict:
    alert = state["alert"]
    root_cause = (
        f"{alert['resource']} shows {alert['metric']}={alert['value']} "
        f"(threshold {alert['threshold']}). Likely cause per runbook: {state['context']}"
    )
    return {
        "root_cause": root_cause,
        "trace": state["trace"] + ["proposed root cause"],
    }


def needs_human_approval(state: dict) -> bool:
    return SEVERITY_ORDER.index(state["severity"]) >= SEVERITY_ORDER.index("HIGH")


def auto_resolve_suggestion(state: dict) -> dict:
    return {
        "recommendation": f"Severity {state['severity']}: safe to auto-note, no action required. "
        f"{state['root_cause']}",
        "trace": state["trace"] + ["routed to auto_resolve_suggestion (low severity)"],
    }


def remediation_plan(state: dict) -> dict:
    return {
        "recommendation": (
            f"APPROVED remediation for {state['alert']['resource']}: "
            f"restart/scale per runbook guidance, then monitor {state['alert']['metric']} "
            f"for 15 minutes. Root cause: {state['root_cause']}"
        ),
        "trace": state["trace"] + ["human approved -> remediation_plan generated"],
    }


def escalate_to_oncall(state: dict) -> dict:
    return {
        "recommendation": f"Escalated to on-call: human did not approve automated remediation "
        f"for {state['alert']['resource']}.",
        "trace": state["trace"] + ["human rejected -> escalated to on-call"],
    }
