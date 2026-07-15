# aiops-incident-triage-agent

A **LangGraph** state-machine agent that triages infrastructure alerts: classifies severity, retrieves relevant runbook context, proposes a root cause, and drafts a remediation plan — pausing for **human approval** before anything destructive happens.

This is the flagship project in the portfolio: it applies 20+ years of on-call / SRE / cloud-architecture judgment to an agentic workflow, instead of being a generic LLM demo.

> Part of a portfolio of agentic AI / AIOps projects. See the [index](https://github.com/rpsangam/rpsangam) for the full set.

## Why LangGraph (not a plain chain)

Incident response is not a single LLM call — it's a stateful process with branches (is this a known pattern? does it need a human?), retries, and an explicit approval gate before any remediation action fires. LangGraph models this as a graph with typed state, checkpoints, and interrupt points, which maps cleanly onto how real on-call runbooks work.

## Graph

```mermaid
flowchart TD
    A[ingest_alert] --> B[classify_severity]
    B --> C[retrieve_context]
    C --> D[propose_root_cause]
    D --> E{severity >= HIGH?}
    E -->|yes| F[human_approval_gate]
    E -->|no| G[auto_resolve_suggestion]
    F -->|approved| H[remediation_plan]
    F -->|rejected| I[escalate_to_oncall]
    G --> J[END]
    H --> J
    I --> J
```

## Quickstart

```bash
pip install -r requirements.txt
export ANTHROPIC_API_KEY=sk-ant-...
python graph.py sample_alerts/high_cpu.json
```

Output is a JSON trace of every node's state transition plus the final recommendation — useful for showing reviewers *why* the agent concluded what it did, not just the answer.

## Human-in-the-loop by design

Any alert classified `HIGH` or `CRITICAL` stops at `human_approval_gate` and will not proceed to `remediation_plan` without an explicit `approved=True` passed back into the graph. This mirrors how you'd actually want an AIOps agent to behave in production: assist and recommend, don't auto-execute high-blast-radius actions.

## Project layout

```
aiops-incident-triage-agent/
├── graph.py             # LangGraph definition + CLI entrypoint
├── nodes.py             # individual node implementations
├── sample_alerts/
│   └── high_cpu.json
├── tests/
│   └── test_graph.py
├── requirements.txt
└── Dockerfile
```

## Extending this

- Swap `retrieve_context` to call the [`infra-runbook-rag`](https://github.com/rpsangam/infra-runbook-rag) service instead of the in-memory stub.
- Swap the remediation stub for real calls into the [`devops-mcp-server`](https://github.com/rpsangam/devops-mcp-server) MCP tools.
- That composition is exactly what [`aiops-agent-orchestrator`](https://github.com/rpsangam/aiops-agent-orchestrator) does.

## Testing

```bash
pytest -q
```

## License

MIT
