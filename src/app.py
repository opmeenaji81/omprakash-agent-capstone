"""CLI demo. Run: python -m src.app"""
import asyncio, uuid
from src.agent.graph import load_tools, build_graph
from src.config import run_config

async def main():
    graph = build_graph(await load_tools())
    session = f"demo-{uuid.uuid4().hex[:8]}"
    print(f"Refund agent ready (session {session}). Type 'quit' to exit.")
    while True:
        msg = input("\nCustomer> ").strip()
        if msg.lower() in {"quit", "exit"}: break
        out = await graph.ainvoke({"user_message": msg}, run_config(session, ["interactive"]))
        tag = out["decision"]
        print(f"[{tag.upper()} | {out['reason_code']}] {out['final_message']}")

if __name__ == "__main__":
    asyncio.run(main())
