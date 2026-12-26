import os
import json
import unittest
from unittest.mock import patch
import httpx
from planner import plan


class Planner(unittest.IsolatedAsyncioTestCase):
    async def ask(self, name, filters):
        def handler(request):
            payload = json.loads(request.content)
            self.assertEqual(
                [f["function"]["name"] for f in payload["tools"]],
                ["search_restaurants"],
            )
            tool = {"name": name, "arguments": json.dumps(filters)}
            return httpx.Response(
                200,
                json={"choices": [{"message": {"tool_calls": [{"function": tool}]}}]},
            )

        with patch.dict(
            os.environ, GENIE_MODEL="mock", GENIE_CHAT_URL="https://example.test/chat"
        ):
            return await plan("quick Chinese", httpx.MockTransport(handler))

    async def test_read_only(self):
        self.assertEqual(await self.ask("place_order", {"confirmation_id": "fake"}), {})
        self.assertEqual(await self.ask("search_restaurants", {"diet": "nonveg"}), {})

    async def test_typed_search(self):
        args = {"cuisine": "Chinese", "max_eta": 30}
        self.assertEqual(await self.ask("search_restaurants", args), args)
        self.assertEqual(await self.ask("search_restaurants", {"max_eta": -5}), {})
