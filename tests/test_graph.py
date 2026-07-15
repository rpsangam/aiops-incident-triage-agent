import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import nodes  # noqa: E402


def make_state(**overrides):
    base = {
        "alert": {
            "source": "prometheus",
            "metric": "cpu_utilization",
            "value": 92,
            "threshold": 40,
            "resource": "test-pod",
        },
        "trace": [],
    }
    base.update(overrides)
    return base


def test_ingest_alert_requires_fields():
    try:
        nodes.ingest_alert({"alert": {"source": "x"}})
        assert False, "expected ValueError"
    except ValueError:
        pass


def test_classify_severity_critical():
    state = make_state()
    out = nodes.classify_severity(state)
    assert out["severity"] == "CRITICAL"


def test_classify_severity_low():
    state = make_state(alert={**make_state()["alert"], "value": 41, "threshold": 40})
    out = nodes.classify_severity(state)
    assert out["severity"] == "LOW"


def test_needs_human_approval_threshold():
    assert nodes.needs_human_approval({"severity": "HIGH"}) is True
    assert nodes.needs_human_approval({"severity": "CRITICAL"}) is True
    assert nodes.needs_human_approval({"severity": "MEDIUM"}) is False
    assert nodes.needs_human_approval({"severity": "LOW"}) is False


def test_retrieve_context_matches_cpu():
    state = make_state()
    out = nodes.retrieve_context(state)
    assert "hot loop" in out["context"] or "retry storm" in out["context"]


def test_remediation_plan_mentions_resource():
    state = make_state(root_cause="root cause text")
    out = nodes.remediation_plan(state)
    assert "test-pod" in out["recommendation"]


def test_escalate_to_oncall_mentions_resource():
    state = make_state()
    out = nodes.escalate_to_oncall(state)
    assert "test-pod" in out["recommendation"]
