"""Optional read-only search tool selection. Model responses never grant consent."""

import os
import json
import httpx
from pydantic import BaseModel, ConfigDict, Field
from typing import Literal


class SearchPlan(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    cuisine: Literal[
        "North Indian",
        "South Indian",
        "Chinese",
        "Street Food",
        "Biryani",
        "Desserts",
        "Seafood",
        "Healthy",
        "",
    ] = ""
    query: str = Field("", max_length=60, pattern=r"^[a-zA-Z ]*$")
    max_price: int | None = Field(None, ge=1, le=100000)
    max_eta: int | None = Field(None, ge=1, le=240)
    min_spice: int = Field(1, ge=1, le=5)
    max_spice: int = Field(5, ge=1, le=5)


async def plan(text, transport=None):
    model = os.getenv("GENIE_MODEL")
    url = os.getenv("GENIE_CHAT_URL")
    if not model or not url:
        return {}
    headers = {}
    if key := os.getenv("GENIE_API_KEY"):
        headers["Authorization"] = "Bearer " + key
    request = {
        "model": model,
        "messages": [
            {
                "role": "system",
                "content": "Use search_restaurants once. Translate the user's food craving into conservative Indian menu filters. Use English dish keywords only, no quantities in query. Do not invent a budget. Return no fields for non-food or ambiguous requests.",
            },
            {"role": "user", "content": text},
        ],
        "tools": [
            {
                "type": "function",
                "function": {
                    "name": "search_restaurants",
                    "description": "Look up available food. Prices in INR, ETA in minutes, spice 1 mild to 5 hot.",
                    "parameters": SearchPlan.model_json_schema(),
                },
            }
        ],
        "tool_choice": "auto",
    }
    try:
        async with httpx.AsyncClient(
            timeout=8, transport=transport, trust_env=False
        ) as h:
            r = await h.post(url, json=request, headers=headers)
            calls = r.raise_for_status().json()["choices"][0]["message"]["tool_calls"]
            if len(calls) != 1 or calls[0]["function"]["name"] != "search_restaurants":
                return {}
            args = json.loads(calls[0]["function"]["arguments"])
            parsed = SearchPlan.model_validate(args)
            return parsed.model_dump(exclude_none=True, exclude_defaults=True)
    except (ValueError, IndexError, KeyError, TypeError, httpx.HTTPError):
        return {}
