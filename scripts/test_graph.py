import asyncio
from src.agent.graph import load_tools, build_graph
from src.config import run_config

QUERIES = [
    "Hi, I'd like to return my headphones from order 1001, the left ear is dead.",
    "I want my money back for order 1004, the jacket is the wrong colour.",
]

async def main():
    graph = build_graph(await load_tools())
    for msg in QUERIES:
        out = await graph.ainvoke({"user_message": msg}, run_config("test-session", ["step4"]))
        print("\nCUSTOMER:", msg)
        print("  extracted order_id:", out["order_id"], "| reason:", out["reason"])
        print("  decision:", out["decision"], "|", out["reason_code"])
        print("  reply:", out["final_message"])

asyncio.run(main())

from langfuse import get_client
get_client().flush()