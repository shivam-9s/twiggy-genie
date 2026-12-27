"""Check one deployment with a new throwaway profile, stopping before placement."""

import asyncio
import json
import sys

import httpx
from mcp import ClientSession
from mcp.client.streamable_http import streamable_http_client


async def verify(base, integrations=False):
    base = base.rstrip("/")
    timeout = httpx.Timeout(120, connect=20)
    async with httpx.AsyncClient(base_url=base, timeout=timeout, trust_env=False) as h:
        health = (await h.get("/healthz")).raise_for_status().json()
        assert health == {"status": "ok", "restaurants": 120, "dishes": 3000}
        home = (await h.get("/")).raise_for_status().text
        assert "Animated Home" in home and "showcase.js" in home
        assert (await h.post("/mcp", json={})).status_code == 401
        profile = dict(city="Bengaluru", diet="veg", allergens=["peanuts"], budget=500)
        token = (
            (await h.post("/api/eval/token", json=profile)).raise_for_status().json()
        )
        h.headers["Authorization"] = "Bearer " + token["token"]
        features = (await h.get("/api/features")).raise_for_status().json()
        if integrations:
            assert features["storage"] == "postgresql", "Postgres is not active"
            assert features["provider"] == "Gemini", "Gemini is not configured"
            prompt = {
                "text": "Show me South Indian vegetarian food under ₹500",
                "smart": True,
            }
            r = (await h.post("/api/chat", json=prompt)).raise_for_status()
            events = [json.loads(line) for line in r.text.splitlines()]
            assert any(e.get("planner", "").startswith("Gemini ") for e in events), (
                "Model fell back to local search"
            )
            assert any(e.get("choices") for e in events), "Expected suggestions"
            assert not any(
                e.get("tool") in {"place_order", "add_to_cart"} for e in events
            )
            assert (
                not (await h.post("/api/view_cart", json={}))
                .raise_for_status()
                .json()["items"]
            )
            print(
                "Passed: PostgreSQL enabled, Gemini returned filters, cart untouched."
            )
        async with streamable_http_client(base + "/mcp", http_client=h) as (r, w, _):
            async with ClientSession(r, w) as session:
                await session.initialize()
                tools = (await session.list_tools()).tools
                assert {t.name for t in tools} == {
                    "search_restaurants",
                    "get_menu",
                    "view_cart",
                    "add_to_cart",
                    "preview_order",
                    "place_order",
                    "cancel_order",
                    "track_order",
                }
                assert all(t.inputSchema and t.outputSchema for t in tools)
                result = await session.call_tool("get_menu", {"restaurant_id": "R001"})
                assert not result.isError and "D0001" in str(result.structuredContent)
        response = await h.post("/api/chat", json={"text": "one masala dosa"})
        events = [
            json.loads(line) for line in response.raise_for_status().text.splitlines()
        ]
        assert any("review" in event for event in events), "No chat preview"
        assert (await h.get("/api/orders")).raise_for_status().json() == []
        (await h.post("/api/logout", json={})).raise_for_status()
    print(
        "Passed: animated UI, health, authentication, 8 MCP tools, menu, chat preview, no order."
    )


if __name__ == "__main__":
    if len(sys.argv) != 2 and not (
        len(sys.argv) == 3 and sys.argv[2] == "--integrations"
    ):
        raise SystemExit(
            "Run python verify_live.py https://your-service.onrender.com [--integrations]"
        )
    asyncio.run(verify(sys.argv[1], len(sys.argv) == 3))
