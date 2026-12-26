"""Check one deployment with a new throwaway profile, stopping before placement."""

import asyncio
import json
import sys

import httpx
from mcp import ClientSession
from mcp.client.streamable_http import streamable_http_client


async def verify(base):
    base = base.rstrip("/")
    timeout = httpx.Timeout(120, connect=20)
    async with httpx.AsyncClient(base_url=base, timeout=timeout, trust_env=False) as h:
        health = (await h.get("/healthz")).raise_for_status().json()
        assert health == {"status": "ok", "restaurants": 120, "dishes": 3000}
        home = (await h.get("/")).raise_for_status().text
        assert "Animated Home" in home and "showcase.js" in home
        assert (await h.post("/mcp", json={})).status_code == 401
        profile = dict(city="Bengaluru", diet="veg", allergens=["peanuts"], budget=500)
        token = (await h.post("/api/eval/token", json=profile)).raise_for_status().json()
        h.headers["Authorization"] = "Bearer " + token["token"]
        async with streamable_http_client(base + "/mcp", http_client=h) as (r, w, _):
            async with ClientSession(r, w) as session:
                await session.initialize()
                tools = (await session.list_tools()).tools
                assert {t.name for t in tools} == {
                    "search_restaurants","get_menu","view_cart","add_to_cart",
                    "preview_order","place_order","cancel_order","track_order"
                }
                assert all(t.inputSchema and t.outputSchema for t in tools)
                result = await session.call_tool("get_menu", {"restaurant_id": "R001"})
                assert not result.isError and "D0001" in str(result.structuredContent)
        response = await h.post("/api/chat", json={"text": "one masala dosa"})
        events = [json.loads(line) for line in response.raise_for_status().text.splitlines()]
        assert any("review" in event for event in events), "No chat preview"
        assert (await h.get("/api/orders")).raise_for_status().json() == []
        (await h.post("/api/logout", json={})).raise_for_status()
    print("Passed: animated UI, health, authentication, 8 MCP tools, menu, chat preview, no order.")


if __name__ == "__main__":
    if len(sys.argv) != 2:
        raise SystemExit("Run python verify_live.py https://your-service.onrender.com")
    asyncio.run(verify(sys.argv[1]))
