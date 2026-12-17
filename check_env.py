import shutil, sys, importlib.util

print("python  :", sys.executable)
print("uvx     :", shutil.which("uvx"))
print("sqlite server installed as python module:",
      importlib.util.find_spec("mcp_server_sqlite") is not None)