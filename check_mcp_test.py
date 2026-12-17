import asyncio, os
os.environ["POLICY_AS_OF"] = "2025-03-01"

from src.agent.graph import load_tools

async def main():
    tools = await load_tools()
    print("Tools loaded:", list(tools))

    rows = await tools["read_query"].ainvoke(
        {"query": "SELECT order_id, product, status FROM orders WHERE order_id = 1001"}
    )
    print("read_query ->", rows)

    verdict = await tools["verify_return_policy"].ainvoke({
        "status": "delivered", "category": "electronics", "amount": 2499,
        "delivered_date": "2025-02-20", "prior_returns_90d": 0, "is_final_sale": 0,
    })
    print("verify_return_policy ->", verdict)

asyncio.run(main())