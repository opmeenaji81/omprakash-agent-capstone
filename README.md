# E-Commerce Return & Refund Decision Agent

**Track:** Agent | **Pattern:** Gatekeeper / Policy-Routing Graph (LangGraph) | **Model:** `gemma3:4b` (Ollama, `num_ctx=8192`)

**Demo video (10 min):** <https://drive.google.com/file/d/1ekjSZGss6tzlJIR19-Ci0zLbKpbCBorh/view?usp=sharing>

**Companion project:** <https://github.com/opmeenaji81/omprakash-rag-capstone>

## Problem statement

Support teams check return windows, order status and abuse patterns by hand. This agent reads a customer
message, looks the order up in SQLite, applies **deterministic** policy rules, and routes to `auto_approve`
or `human_escalate`, logging a ticket either way. The 4B LLM only extracts the order id and reason; it never
makes the decision, so a small model cannot approve a refund by mistake.

## Architecture

```mermaid
flowchart TD
    A["Customer message"] --> B["extract<br/>LLM + regex for order id"]
    B --> C["fetch_and_verify<br/>read_query, verify_return_policy"]
    C --> D{"route on<br/>policy decision"}
    D -->|approved| E["auto_approve<br/>log_ticket_decision"]
    D -->|escalated| F["human_escalate<br/>log_ticket_decision"]
    E --> G(["END"])
    F --> G
```

| Tool                   | Source                     | Purpose                                            |
| ---------------------- | -------------------------- | -------------------------------------------------- |
| `read_query`           | official SQLite MCP server | read the order row                                 |
| `verify_return_policy` | local FastMCP server       | deterministic eligibility check                    |
| `log_ticket_decision`  | local FastMCP server       | write the ticket and mark approved orders refunded |

3 tools (limit is 4), `recursion_limit=6`, and the graph uses 4 supersteps.

**Policy** (`src/agent/policy.py`): order delivered, not already refunded, not final-sale / innerwear /
perishables, within 30 days of delivery, amount at most Rs 10,000, fewer than 3 returns in 90 days.
Anything else is escalated with a reason code.

## Run it

```powershell
ollama pull gemma3:4b
pip install -r requirements.txt
copy .env.example .env          # then add your Langfuse keys
python -m data.seed_db
python -m src.app
```

Quick checks: `python -m scripts.test_policy`, `python -m scripts.test_mcp_tools`, `python -m scripts.test_graph`

## Evaluation (`eval/run_eval.py`, deterministic, logged as Langfuse Dataset runs)

Scores per case: `decision_match`, `reason_match`, `db_state_match` (the `tickets` table holds the right row).

| Dataset                                                                                            | Cases | Result                        |
| -------------------------------------------------------------------------------------------------- | ----- | ----------------------------- |
| `refund-agent-eval` (main, regression)                                                             | 15    | 100% on all three scores      |
| `refund-agent-stress` (messy phrasing, prompt injection, missing or fake order, duplicate request) | 11    | 100% after fix (10/11 before) |
| `refund-agent-duplicate`, run `before-fix`                                                         | 2     | 50% (d01 failed)              |
| `refund-agent-duplicate`, run `after-fix`                                                          | 2     | 100%                          |

```powershell
python -m eval.run_eval
python -m eval.run_eval --file eval/dataset_stress.json --name refund-agent-stress
```

## Langfuse trace and eval proof

**Trace tree** (node spans, model call, MCP tool inputs and outputs, latency, tokens):

![Trace tree](docs/langfuse_traces/trace_tree.png)

**Dataset run scores** (`final-regression`, 15 cases):

![Eval dashboard](docs/langfuse_traces/eval_dashboard.png)

## Failure caught and fixed (`eval/failure_case.md`)

A repeat refund request for an already-refunded order was approved a second time. Root cause: approving
only wrote to `tickets` and never set `orders.status = 'refunded'`. Fix: update the status in the same
transaction as the ticket insert.

**Before fix** (`before-fix` run, 50%):

![d01 before](docs/langfuse_traces/d01_before.png)

**After fix** (`after-fix` run, 100%):

![d01 after](docs/langfuse_traces/d01_after.png)

**Runs compared:**

![Runs comparison](docs/langfuse_traces/Runs_comparisons.png)

## Lessons learned

- `qwen3:4b` generated hundreds of "thinking" tokens per call, about 100 s per request on CPU. Switching to
  `gemma3:4b` brought a full request to roughly 20-35 s on a CPU-only laptop.
- Never trust a 4B model with identifiers: a regex overrides its order id, and the decision is plain code.
- A clean test set hid a state bug; stateful test cases found it.
- Windows: the SQLite MCP server is launched through Python instead of `uvx`.
