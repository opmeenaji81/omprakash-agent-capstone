# E-Commerce Return & Refund Decision Agent

**Track:** Agent **Pattern:** Gatekeeper / Policy-Routing Graph (LangGraph) **Model:** `qwen3:4b` (Ollama, `num_ctx=8192`)
**Demo video (10 min):** <paste Drive link — "anyone with link">

## Problem

Support teams manually check return windows, order status and abuse patterns. This agent reads a customer
message, looks the order up in SQLite, applies **deterministic** policy rules, and routes to
`auto_approve` or `human_escalate`, logging a ticket either way. The 4B LLM is used only to extract the
order id / reason — never to decide.

## Architecture

```
user msg -> extract (LLM + regex) -> fetch_and_verify -> route --> auto_approve  -> log ticket -> END
                                       |  read_query (SQLite MCP)  \-> human_escalate -> log ticket -> END
                                       |  verify_return_policy (FastMCP)
```

Tools (3 ≤ 4): `read_query` (official `mcp-server-sqlite`), `verify_return_policy`, `log_ticket_decision` (local FastMCP).
`recursion_limit=6`; graph uses 4 supersteps.

Policy (src/agent/policy.py): delivered only · not final-sale/innerwear/perishables · ≤30 days · ≤ ₹10,000 · < 3 returns in 90d.

## One-command run

```bash
ollama pull qwen3:4b && pip install -r requirements.txt && cp .env.example .env \
## Quick checks
python -m scripts.test_policy      # deterministic rules, no LLM
python -m scripts.test_mcp_tools   # MCP servers + tools load
python -m scripts.test_graph       # end-to-end smoke test
 && python -m data.seed_db && python -m src.app
```

(Needs `uv` for `uvx mcp-server-sqlite`: `pip install uv`.)

## Evaluation

`python -m eval.run_eval` → 15 seeded edge cases (`eval/dataset.json`): decision accuracy, reason-code match,
and DB-state verification (`tickets` table). Results logged to Langfuse Dataset `refund-agent-eval`.

## Langfuse proof

| Metric         | Result           |
| -------------- | ---------------- |
| decision_match | _fill after run_ |
| db_state_match | _fill after run_ |

Screenshots: `docs/langfuse_traces/`. Failure-to-fix: `eval/failure_case.md`.
