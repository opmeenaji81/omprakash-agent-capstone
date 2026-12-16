import json, sqlite3
from src.agent.policy import check_policy

con = sqlite3.connect("data/orders.db")
con.row_factory = sqlite3.Row

passed = 0
cases = json.load(open("eval/dataset.json"))
for c in cases:
    exp = c["expected_output"]
    o = con.execute("SELECT * FROM orders WHERE order_id=?", (exp["order_id"],)).fetchone()
    got = check_policy(o["status"], o["category"], o["amount"], o["delivered_date"],
                       o["prior_returns_90d"], o["is_final_sale"], "2025-03-01")
    ok = got == (exp["decision"], exp["reason_code"])
    passed += ok
    print(c["id"], got, "OK" if ok else "MISMATCH")

print(f"\n{passed}/{len(cases)} passed")