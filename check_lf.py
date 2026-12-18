from dotenv import load_dotenv
load_dotenv()
import importlib.metadata as md
from langfuse import get_client

print("langfuse version:", md.version("langfuse"))
lf = get_client()
words = ("dataset", "experiment", "score", "run")
print("client methods:", sorted(m for m in dir(lf)
      if any(w in m.lower() for w in words) and not m.startswith("_")))

ds = lf.get_dataset("refund-agent-eval")
print("dataset type:", type(ds).__name__)
print("dataset attrs:", sorted(a for a in dir(ds) if not a.startswith("_")))
print("item type:", type(ds.items[0]).__name__ if ds.items else None)