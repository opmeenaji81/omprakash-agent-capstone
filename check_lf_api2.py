from dotenv import load_dotenv
load_dotenv()
import inspect
from langfuse import get_client, Evaluation

lf = get_client()
ds = lf.get_dataset("refund-agent-eval")
print("run_experiment signature:")
print(inspect.signature(ds.run_experiment))
print("\nEvaluation signature:")
print(inspect.signature(Evaluation))
print("\nrun_experiment doc (start):")
print((ds.run_experiment.__doc__ or "")[:1200])