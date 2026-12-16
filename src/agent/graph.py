"""Gatekeeper / Policy-Routing graph.
extract -> fetch_and_verify -> {auto_approve | human_escalate} -> END   (4 supersteps < recursion_limit=6)
The LLM only extracts fields; the approve/escalate decision is 100% deterministic."""
import ast, json, re
from typing import TypedDict
from pydantic import BaseModel
from langchain_core.messages import SystemMessage, HumanMessage
from langgraph.graph import StateGraph, END
from langchain_mcp_adapters.client import MultiServerMCPClient
from src import prompts
from src.config import get_llm, mcp_servers, ALLOWED_TOOLS

class Extracted(BaseModel):
    order_id: int | None = None
    reason: str = ""

class State(TypedDict, total=False):
    user_message: str
    order_id: int | None
    reason: str
    order: dict | None
    decision: str
    reason_code: str
    ticket_id: int
    final_message: str

def _text(res):
    """Normalise MCP tool output (str | list of blocks | (content, artifact))."""
    if isinstance(res, tuple): res = res[0]
    if isinstance(res, list):
        res = "".join(b.get("text", "") if isinstance(b, dict) else str(b) for b in res)
    return res

def _json(res):
    t = _text(res)
    try: return json.loads(t)
    except Exception: return ast.literal_eval(t)

async def load_tools():
    client = MultiServerMCPClient(mcp_servers())
    tools = await client.get_tools()
    return {t.name: t for t in tools if t.name in ALLOWED_TOOLS}

def build_graph(tools: dict):
    llm = get_llm().with_structured_output(Extracted)

    async def extract(state: State):
        order_id, reason = None, ""
        try:
            out = await llm.ainvoke([SystemMessage(content=prompts.EXTRACT_SYSTEM),
                                     HumanMessage(content=state["user_message"])])
            order_id, reason = out.order_id, out.reason
        except Exception:
            pass
        m = re.search(r"(?:order|ord)[\s#:\-]*(\d{3,})|#(\d{3,})", state["user_message"], re.I)
        if m:  # regex wins: a 4B model must never be trusted with an identifier
            order_id = int(m.group(1) or m.group(2))
        return {"order_id": order_id, "reason": reason}

    async def fetch_and_verify(state: State):
        oid = state.get("order_id")
        if oid is None:
            return {"order": None, "decision": "escalated", "reason_code": "NO_ORDER_ID"}
        rows = _json(await tools["read_query"].ainvoke(
            {"query": f"SELECT * FROM orders WHERE order_id = {int(oid)}"}))
        if not rows:
            return {"order": None, "decision": "escalated", "reason_code": "ORDER_NOT_FOUND"}
        o = rows[0]
        v = _json(await tools["verify_return_policy"].ainvoke({
            "status": o["status"], "category": o["category"], "amount": o["amount"],
            "delivered_date": o["delivered_date"], "prior_returns_90d": o["prior_returns_90d"],
            "is_final_sale": o["is_final_sale"]}))
        return {"order": o, "decision": v["decision"], "reason_code": v["reason_code"]}

    def route(state: State) -> str:
        return "auto_approve" if state["decision"] == "approved" else "human_escalate"

    async def _log(state: State, decision: str):
        t = _json(await tools["log_ticket_decision"].ainvoke({
            "order_id": state.get("order_id") or 0, "decision": decision,
            "reason_code": state["reason_code"]}))
        return t["ticket_id"]

    async def auto_approve(state: State):
        tid = await _log(state, "approved")
        return {"ticket_id": tid, "final_message": prompts.MSG_APPROVED.format(
            order_id=state["order_id"], ticket_id=tid)}

    async def human_escalate(state: State):
        tid = await _log(state, "escalated")
        return {"ticket_id": tid, "final_message": prompts.MSG_ESCALATED.format(
            order_id=state.get("order_id"), ticket_id=tid, reason_code=state["reason_code"])}

    g = StateGraph(State)
    g.add_node("extract", extract); g.add_node("fetch_and_verify", fetch_and_verify)
    g.add_node("auto_approve", auto_approve); g.add_node("human_escalate", human_escalate)
    g.set_entry_point("extract"); g.add_edge("extract", "fetch_and_verify")
    g.add_conditional_edges("fetch_and_verify", route,
                            {"auto_approve": "auto_approve", "human_escalate": "human_escalate"})
    g.add_edge("auto_approve", END); g.add_edge("human_escalate", END)
    return g.compile()
