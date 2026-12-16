# Failure-to-Fix Post-Mortem  (fill in with YOUR real trace)

## Failure caught
- Test case: `case_0X` — query: "..."
- Expected: `...`  Got: `...`
- Langfuse trace: <link / docs/langfuse_traces/before.png>
- Root cause (which node/span): e.g. the 4B model returned `order_id` = 100 instead of 1003 in `extract`.

## Fix
- Change: regex now overrides LLM-extracted order id (`src/agent/graph.py::extract`); LLM only supplies `reason`.
- Prompt version bump: `EXTRACT_PROMPT_VERSION` v1 -> v2 (mirror in Langfuse Prompt Management).

## After
- Re-run `python -m eval.run_eval`: decision_match X% -> 100%
- Trace: docs/langfuse_traces/after.png
