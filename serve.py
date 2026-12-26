"""Single-process HTTP entry point for a container or Python web service."""
import os
import uvicorn

if __name__ == "__main__":
    port = int(os.getenv("PORT", "8000"))
    os.environ["MCP_URL"] = f"http://127.0.0.1:{port}/mcp"
    uvicorn.run("app:app", host="0.0.0.0", port=port, workers=1)
