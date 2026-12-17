"""Ollama model setup (num_ctx=8192), MCP client config, shared Langfuse handler."""
import os, sys
from pathlib import Path
from dotenv import load_dotenv
from langchain_ollama import ChatOllama

load_dotenv()
ROOT = Path(__file__).resolve().parent.parent
ALLOWED_TOOLS = {"read_query", "verify_return_policy", "log_ticket_decision"}  # <= 4 tools
RECURSION_LIMIT = 6

def db_path() -> str:
    p = Path(os.getenv("DB_PATH", "data/orders.db"))
    return str(p if p.is_absolute() else ROOT / p)

def get_llm() -> ChatOllama:
    return ChatOllama(model=os.getenv("OLLAMA_MODEL", "qwen3:4b"),
                      base_url=os.getenv("OLLAMA_BASE_URL", "http://localhost:11434"),
                      num_ctx=8192, temperature=0,
                      reasoning = False)

def mcp_servers() -> dict:
    env = {**os.environ, "PYTHONPATH": str(ROOT), "DB_PATH": db_path()}
    return {
        "sqlite": {"transport": "stdio", "command": sys.executable,
                   "args": ["-c", "import mcp_server_sqlite; mcp_server_sqlite.main()",
                            "--db-path", db_path()]},  # official SQLite MCP      # official SQLite MCP
        "policy": {"transport": "stdio", "command": sys.executable,
                   "args": ["-m", "src.agent.mcp_server"], "env": env},          # local FastMCP
    }

def langfuse_enabled() -> bool:
    return bool(os.getenv("LANGFUSE_PUBLIC_KEY") and os.getenv("LANGFUSE_SECRET_KEY"))

def run_config(session_id: str, tags: list[str] | None = None) -> dict:
    """LangChain config with Langfuse handler (v3: session/tags via metadata keys)."""
    cfg = {"recursion_limit": RECURSION_LIMIT,
           "metadata": {"langfuse_session_id": session_id,
                        "langfuse_tags": ["refund-agent", *(tags or [])]}}
    if langfuse_enabled():
        from langfuse.langchain import CallbackHandler
        cfg["callbacks"] = [CallbackHandler()]
    return cfg
