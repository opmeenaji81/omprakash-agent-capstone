"""Deterministic eval. Run: python -m eval.run_eval
Scores per case: decision_match, reason_match, db_state_match. Aggregate: accuracy.
Logs to a Langfuse Dataset run when keys are set; always prints a local report."""
import asyncio, json, os, sqlite3, sys, time
from pathlib import Path
os.environ.setdefault("POLICY_AS_OF", "2025-03-01")
os.environ["DB_PATH"] = "data/eval_orders.db"           # isolated DB so eval never touches demo data
from data.seed_db import seed
from src.config import db_path, run_config, langfuse_enabled
from src.agent.graph import load_tools, build_graph

DATASET = "refund-agent-eval"
cases = json.load(open(Path(__file__).parent / "dataset.json"))

def db_decision(order_id):
    con = sqlite3.connect(db_path())
    row = con.execute("SELECT decision, reason_code FROM tickets WHERE order_id=? ORDER BY ticket_id DESC LIMIT 1",
                      (order_id,)).fetchone()
    con.close(); return row

def score(case, out):
    exp = case["expected_output"]; row = db_decision(exp["order_id"])
    return {"decision_match": float(out["decision"] == exp["decision"]),
            "reason_match": float(out["reason_code"] == exp["reason_code"]),
            "db_state_match": float(row == (exp["decision"], exp["reason_code"]))}

async def main():
    seed(db_path())
    graph = build_graph(await load_tools())
    run_name = f"eval-{int(time.time())}"
    lf = None
    if langfuse_enabled():
        from langfuse import get_client
        lf = get_client()
        try: lf.create_dataset(name=DATASET)
        except Exception: pass
        for c in cases:
            try: lf.create_dataset_item(dataset_name=DATASET, id=c["id"], input=c["input"],
                                        expected_output=c["expected_output"])
            except Exception: pass
    results = []
    for c in cases:
        cfg = run_config(f"{run_name}", ["eval", c["id"]])
        if lf:
            item = next(i for i in lf.get_dataset(DATASET).items if i.id == c["id"])
            with item.run(run_name=run_name) as span:
                from langfuse.langchain import CallbackHandler
                cfg["callbacks"] = [CallbackHandler()]
                out = await graph.ainvoke({"user_message": c["input"]["query"]}, cfg)
                s = score(c, out)
                for k, v in s.items(): lf.score_current_trace(name=k, value=v)
        else:
            out = await graph.ainvoke({"user_message": c["input"]["query"]}, cfg)
            s = score(c, out)
        results.append((c["id"], s, out["decision"], out["reason_code"]))
        print(f"{c['id']}: {out['decision']:9} {out['reason_code']:20} {s}")
    n = len(results)
    summary = {k: sum(r[1][k] for r in results) / n for k in results[0][1]}
    print("\nSUMMARY", json.dumps(summary, indent=2))
    if lf: lf.flush()
    sys.exit(0 if all(v == 1.0 for v in summary.values()) else 1)

if __name__ == "__main__":
    asyncio.run(main())
