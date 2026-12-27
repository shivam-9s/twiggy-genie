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
            os.environ,
            GEMINI_API_KEY="",
            GENIE_MODEL="mock",
            GENIE_CHAT_URL="https://example.test/chat",
        ):
            return await plan("quick Chinese", httpx.MockTransport(handler))

    async def test_read_only(self):
        self.assertEqual(await self.ask("place_order", {"confirmation_id": "fake"}), {})
        self.assertEqual(await self.ask("search_restaurants", {"diet": "nonveg"}), {})

    async def test_typed_search(self):
        args = {"cuisine": "Chinese", "max_eta": 30}
        self.assertEqual(await self.ask("search_restaurants", args), args)
        self.assertEqual(await self.ask("search_restaurants", {"max_eta": -5}), {})


class Gemini(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        import planner

        planner.recent.clear()
        self.addCleanup(planner.recent.clear)
        env = patch.dict(os.environ, GEMINI_API_KEY="mock-secret")
        env.start()
        self.addCleanup(env.stop)

    async def request(self, calls, status=200):
        def respond(req):
            self.assertEqual(req.url.host, "generativelanguage.googleapis.com")
            self.assertEqual(req.headers["x-goog-api-key"], "mock-secret")
            self.assertNotIn("mock-secret", str(req.url))
            body = json.loads(req.content)
            self.assertEqual(
                body["contents"],
                [{"role": "user", "parts": [{"text": "kuch chatpata"}]}],
            )
            functions = body["tools"][0]["functionDeclarations"]
            self.assertEqual([f["name"] for f in functions], ["search_restaurants"])
            return httpx.Response(
                status,
                json={
                    "candidates": [
                        {
                            "finishReason": "STOP",
                            "content": {
                                "parts": [{"functionCall": call} for call in calls]
                            },
                        }
                    ]
                },
            )

        return await plan("kuch chatpata", httpx.MockTransport(respond))

    async def test_hinglish_search(self):
        args = {
            "min_spice": 4,
            "max_price": 300,
            "max_eta": 25,
            "exclude_terms": ["paneer"],
        }
        self.assertEqual(
            await self.request([{"name": "search_restaurants", "args": args}]), args
        )

    async def test_reject_unsafe_calls(self):
        safe = {"name": "search_restaurants", "args": {"query": "dosa"}}
        for batch in [
            [safe, safe],
            [{"name": "place_order", "args": {}}],
            [dict(safe, args={"confirmation_id": "123"})],
            [dict(safe, args={"min_spice": 5, "max_spice": 2})],
        ]:
            self.assertEqual(await self.request(batch), {})
        self.assertEqual(await self.request([safe], 429), {})

    async def test_skip_private_input(self):
        def unexpected(req):
            self.fail("private message left server")

        self.assertEqual(
            await plan("dosa for me@example.com", httpx.MockTransport(unexpected)), {}
        )
