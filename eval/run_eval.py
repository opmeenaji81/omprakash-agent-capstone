"""Deterministic evaluation. Run from the project's top folder:
    python -m eval.run_eval                                   # main 15-case set
    python -m eval.run_eval --file eval/dataset_stress.json --name refund-agent-stress
"""
import argparse, asyncio, json, os, sqlite3, sys, time, traceback

os.environ.setdefault("POLICY_AS_OF", "2025-03-01")   # fixed "today" -> repeatable results
os.environ["DB_PATH"] = "data/eval_orders.db"         # separate DB: eval never touches demo data

from data.seed_db import seed
from src.config import db_path, run_config, langfuse_enabled
from src.agent.graph import load_tools, build_graph

SCORE_NAMES = ("decision_match", "reason_match", "db_state_match")


def latest_ticket(order_id):
    con = sqlite3.connect(db_path())
    row = con.execute(
        "SELECT decision, reason_code FROM tickets WHERE order_id=? ORDER BY ticket_id DESC LIMIT 1",
        (order_id,)).fetchone()
    con.close()
    return row


def score(expected, out):
    oid = expected["order_id"] or 0          # the agent logs 0 when no order id was found
    return {
        "decision_match": float(out.get("decision") == expected["decision"]),
        "reason_match": float(out.get("reason_code") == expected["reason_code"]),
        "db_state_match": float(latest_ticket(oid) == (expected["decision"], expected["reason_code"])),
    }

async def main(file, name, limit=0):
    cases = json.load(open(file, encoding="utf-8"))
    if limit:
        cases = cases[:limit]
    seed(db_path())
    graph = build_graph(await load_tools())
    run_name = f"{name}-{time.strftime('%m%d-%H%M%S')}"

    lf, items = None, {}
    if langfuse_enabled():
        from langfuse import get_client
        lf = get_client()
        try:
            lf.create_dataset(name=name)
        except Exception:
            pass                                # already exists
        for c in cases:
            try:
                lf.create_dataset_item(dataset_name=name, id=f"{name}-{c['id']}",
                                       input=c["input"], expected_output=c["expected_output"])
            except Exception:
                pass                            # already exists
        items = {i.id: i for i in lf.get_dataset(name).items}

    rows = []
    for c in cases:
        exp, query = c["expected_output"], c["input"]["query"]
        t0 = time.time()
        try:
            item = items.get(f"{name}-{c['id']}")
            if item is not None and hasattr(item, "run"):
                with item.run(run_name=run_name):
                    from langfuse.langchain import CallbackHandler
                    cfg = run_config(run_name, ["eval", c["id"]])
                    cfg["callbacks"] = [CallbackHandler()]
                    out = await graph.ainvoke({"user_message": query}, cfg)
                    s = score(exp, out)
                    for k, v in s.items():
                        lf.score_current_trace(name=k, value=v)
            else:
                out = await graph.ainvoke({"user_message": query}, run_config(run_name, ["eval", c["id"]]))
                s = score(exp, out)
        except Exception as e:                  # one crash must not kill the whole run
            traceback.print_exc()
            out = {"decision": "ERROR", "reason_code": type(e).__name__, "order_id": None}
            s = {k: 0.0 for k in SCORE_NAMES}
        ok = all(v == 1.0 for v in s.values())
        print(f"{'PASS' if ok else 'FAIL'} {c['id']} ({time.time() - t0:.0f}s)")
        if not ok:
            print(f"     query   : {query}")
            print(f"     expected: id={exp['order_id']} {exp['decision']} {exp['reason_code']}")
            print(f"     got     : id={out.get('order_id')} {out.get('decision')} {out.get('reason_code')}")
        rows.append({"id": c["id"], "scores": s, "got": {k: out.get(k) for k in ("order_id", "decision", "reason_code")}})

    n = len(rows)
    summary = {k: sum(r["scores"][k] for r in rows) / n for k in SCORE_NAMES}
    print(f"\nSUMMARY ({name}, {n} cases)")
    for k, v in summary.items():
        print(f"  {k:15} {v:.0%}")
    json.dump({"run": run_name, "summary": summary, "cases": rows},
              open(f"eval/results_{name}.json", "w", encoding="utf-8"), indent=2)
    if lf:
        lf.flush()
    return all(v == 1.0 for v in summary.values())


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--file", default="eval/dataset.json")
    ap.add_argument("--name", default="refund-agent-eval")
    ap.add_argument("--limit", type=int, default=0)
    a = ap.parse_args()
    sys.exit(0 if asyncio.run(main(a.file, a.name, a.limit)) else 1)