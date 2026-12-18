"""Deterministic evaluation, recorded as a Langfuse Dataset run (Langfuse SDK v5).
Run from the project's top folder:
    python -m eval.run_eval                                    # main 15-case set
    python -m eval.run_eval --file eval/dataset_stress.json --name refund-agent-stress
Options: --run-name <label>  (e.g. before-fix / after-fix)   --limit N  (first N cases only)
"""
import argparse, json, os, sqlite3, sys, time, traceback

os.environ.setdefault("POLICY_AS_OF", "2025-03-01")   # fixed "today" -> repeatable results
os.environ["DB_PATH"] = "data/eval_orders.db"         # separate DB: eval never touches demo data

from langfuse import Evaluation, get_client
from data.seed_db import seed
from src.config import db_path, run_config, langfuse_enabled
from src.agent.graph import load_tools, build_graph

SCORE_NAMES = ("decision_match", "reason_match", "db_state_match")
RUN = ""        # run name, set in main()
ROWS = []       # one entry per case, used for the final summary


def latest_ticket(order_id):
    con = sqlite3.connect(db_path())
    row = con.execute(
        "SELECT decision, reason_code FROM tickets WHERE order_id=? ORDER BY ticket_id DESC LIMIT 1",
        (order_id,)).fetchone()
    con.close()
    return list(row) if row else None


def score(expected, got):
    """Pure function: compares what the agent did with what was expected."""
    got = got or {}
    return {
        "decision_match": float(got.get("decision") == expected["decision"]),
        "reason_match": float(got.get("reason_code") == expected["reason_code"]),
        "db_state_match": float(got.get("db_row") == [expected["decision"], expected["reason_code"]]),
    }


async def task(*, item, **kwargs):
    """The thing being tested: one customer message -> the agent -> its result."""
    exp = item.expected_output
    cid = (item.metadata or {}).get("case_id", item.id)
    query = item.input["query"]
    t0 = time.time()
    try:
        graph = build_graph(await load_tools())
        out = await graph.ainvoke({"user_message": query}, run_config(RUN, ["eval", cid]))
        got = {k: out.get(k) for k in ("order_id", "decision", "reason_code")}
    except Exception as e:                      # one crash must not kill the whole run
        traceback.print_exc()
        got = {"order_id": None, "decision": "ERROR", "reason_code": type(e).__name__}
    got["db_row"] = latest_ticket(exp["order_id"] or 0)   # what the DB really says now
    s = score(exp, got)
    ok = all(v == 1.0 for v in s.values())
    print(f"{'PASS' if ok else 'FAIL'} {cid} ({time.time() - t0:.0f}s)")
    if not ok:
        print(f"     query   : {query}")
        print(f"     expected: id={exp['order_id']} {exp['decision']} {exp['reason_code']}")
        print(f"     got     : id={got['order_id']} {got['decision']} {got['reason_code']}")
    ROWS.append({"id": cid, "scores": s, "got": got})
    return got


def make_evaluator(score_name):
    def evaluator(*, output, expected_output, **kwargs):
        return Evaluation(name=score_name, value=score(expected_output, output)[score_name])
    return evaluator


def main(file, name, run_name, limit):
    global RUN
    if not langfuse_enabled():
        sys.exit("Langfuse keys missing in .env - needed for dataset runs.")
    cases = json.load(open(file, encoding="utf-8"))
    seed(db_path())

    lf = get_client()
    try:
        lf.create_dataset(name=name)
    except Exception:
        pass                                    # already exists
    for c in cases:
        try:
            lf.create_dataset_item(dataset_name=name, id=f"{name}-{c['id']}", input=c["input"],
                                   expected_output=c["expected_output"], metadata={"case_id": c["id"]})
        except Exception:
            pass                                # already exists

    for attempt in range(4):
        try:
            ds = lf.get_dataset(name)
            break
        except Exception as e:
            print(f"Langfuse slow ({type(e).__name__}), retry {attempt + 1}/4...")
            time.sleep(5)
    else:
        sys.exit("Cannot reach Langfuse - check internet and try again.")
    order = {f"{name}-{c['id']}": i for i, c in enumerate(cases)}
    items = sorted((i for i in ds.items if i.id in order), key=lambda i: order[i.id])
    ds.items[:] = items[:limit] if limit else items   # run in file order (some cases depend on earlier ones)

    RUN = run_name or f"{name}-{time.strftime('%m%d-%H%M%S')}"
    result = ds.run_experiment(
        name=name, run_name=RUN, description=f"Deterministic eval of {file}",
        task=task, evaluators=[make_evaluator(n) for n in SCORE_NAMES], max_concurrency=1)
    lf.flush()

    n = len(ROWS)
    summary = {k: sum(r["scores"][k] for r in ROWS) / n for k in SCORE_NAMES}
    print(f"\nSUMMARY ({name}, run '{RUN}', {n} cases)")
    for k, v in summary.items():
        print(f"  {k:15} {v:.0%}")
    json.dump({"run": RUN, "summary": summary, "cases": ROWS},
              open(f"eval/results_{name}.json", "w", encoding="utf-8"), indent=2)
    return all(v == 1.0 for v in summary.values())


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--file", default="eval/dataset.json")
    ap.add_argument("--name", default="refund-agent-eval")
    ap.add_argument("--run-name", default="")
    ap.add_argument("--limit", type=int, default=0)
    a = ap.parse_args()
    sys.exit(0 if main(a.file, a.name, a.run_name, a.limit) else 1)