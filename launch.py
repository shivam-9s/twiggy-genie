"""Launch the bundled app on loopback, even when an older copy is still running."""

import argparse
import asyncio
import os
from pathlib import Path
import socket
import webbrowser

import uvicorn


ROOT = Path(__file__).resolve().parent
HOST = "127.0.0.1"


async def launch(open_tab=True):
    os.chdir(ROOT)
    for name in ("index.html", "app.js", "market.js", "showcase.js", "motion.js",
                 "style.css", "market.css", "showcase.css", "food.webp", "pantry.webp"):
        if not (ROOT / "web" / name).is_file():
            raise SystemExit(f"Missing web/{name}. Extract the complete ZIP before starting.")
    if "showcase.js?v=41" not in (ROOT / "web/index.html").read_text(encoding="utf-8"):
        raise SystemExit("The homepage is from a different release. Extract into a fresh folder.")

    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as listener:
        if hasattr(socket, "SO_EXCLUSIVEADDRUSE"):
            listener.setsockopt(socket.SOL_SOCKET, socket.SO_EXCLUSIVEADDRUSE, 1)
        try:
            listener.bind((HOST, 8010))
        except OSError:
            listener.bind((HOST, 0))
        port = listener.getsockname()[1]
        url = f"http://{HOST}:{port}"
        os.environ["MCP_URL"] = url + "/mcp"
        server = uvicorn.Server(uvicorn.Config("app:app", host=HOST, port=port))
        task = asyncio.create_task(server.serve(sockets=[listener]))
        while not server.started and not task.done():
            await asyncio.sleep(0.05)
        if server.started:
            print(f"\nTwiggy Genie | Animated Home\n{url}/\nPress Ctrl+C to stop.\n", flush=True)
            if open_tab:
                await asyncio.to_thread(webbrowser.open_new_tab, url + "/")
        await task


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--no-browser", action="store_true")
    try:
        asyncio.run(launch(not parser.parse_args().no_browser))
    except KeyboardInterrupt:
        pass
