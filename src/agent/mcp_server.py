"""Local FastMCP server: 2 narrowly typed tools. Run: python -m src.agent.mcp_server"""
import os, sqlite3
from fastmcp import FastMCP
from src.agent.policy import check_policy

mcp = FastMCP("refund-policy")
DB = os.getenv("DB_PATH", "data/orders.db")

@mcp.tool()
def verify_return_policy(status: str, category: str, amount: float, delivered_date: str | None,
                         prior_returns_90d: int, is_final_sale: int) -> dict:
    """Deterministic eligibility check for ONE order's fields (from the orders table).
    Returns {decision: 'approved'|'escalated', reason_code: str}."""
    decision, code = check_policy(status, category, amount, delivered_date, prior_returns_90d,
                                  is_final_sale, os.getenv("POLICY_AS_OF") or None)
    return {"decision": decision, "reason_code": code}


@mcp.tool()
def log_ticket_decision(order_id: int, decision: str, reason_code: str) -> dict:
    """Persist the final decision ('approved' or 'escalated') to the tickets table.
    When approved, also marks the order as 'refunded' so it cannot be refunded twice."""
    if decision not in ("approved", "escalated"):
        return {"error": "decision must be 'approved' or 'escalated'"}
    con = sqlite3.connect(DB)
    cur = con.execute("INSERT INTO tickets(order_id, decision, reason_code) VALUES (?,?,?)",
                      (order_id, decision, reason_code))
    if decision == "approved":
        con.execute("UPDATE orders SET status = 'refunded' WHERE order_id = ?", (order_id,))
    con.commit(); tid = cur.lastrowid; con.close()
    return {"ticket_id": tid, "order_id": order_id, "decision": decision, "reason_code": reason_code}
if __name__ == "__main__":
    mcp.run()  # stdio
