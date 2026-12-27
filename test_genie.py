"""Run against an isolated live instance. No third-party accounts required."""

import unittest, os, json, secrets, asyncio
import httpx
from mcp import ClientSession
from mcp.client.streamable_http import streamable_http_client
from pathlib import Path

BASE = os.getenv("BASE_URL", "http://127.0.0.1:8000")
root = Path(__file__).parent / "twiggy_genie_v1"
menu = json.loads((root / "dishes.json").read_text(encoding="utf-8"))
places = json.loads((root / "restaurants.json").read_text(encoding="utf-8"))


class Live(unittest.TestCase):
    def setUp(self):
        self.h = httpx.Client(base_url=BASE, trust_env=False, timeout=20)
        self.addCleanup(self.h.close)
        self.a = self.user()

    def post(self, name, **params):
        r = self.h.post("/api/" + name, json=params)
        r.raise_for_status()
        return r.json()

    def user(self, **params):
        t = self.post("eval/token", **({"city": "Bengaluru", "diet": "veg"} | params))[
            "token"
        ]
        self.h.headers["Authorization"] = "Bearer " + t
        return "Bearer " + t

    def chat(self, text):
        events = list(
            map(
                json.loads,
                self.h.post("/api/chat", json={"text": text})
                .raise_for_status()
                .text.splitlines(),
            )
        )
        return "".join(e.get("delta", "") for e in events)

    def test_concurrent_checkout(self):
        from concurrent.futures import ThreadPoolExecutor

        self.post("add_to_cart", dish_id="D0001")
        ticket = self.post("preview_order")["confirmation_id"]

        def checkout(dummy):
            return self.h.post(
                "/api/place_order", json={"confirmation_id": ticket}
            ).status_code

        with ThreadPoolExecutor(2) as pool:
            self.assertCountEqual(pool.map(checkout, range(2)), [200, 400])
        self.assertEqual(len(self.h.get("/api/orders").json()), 1)

    def test_hinglish_constraints(self):
        events = self.events(
            "Bhai, kuch chatpata, budget 300 hai, paneer nahi chahiye aur 25 minute mein aa jaana chahiye"
        )
        search = next(
            e["inputs"] for e in events if e.get("tool") == "search_restaurants"
        )
        self.assertEqual(
            (search["max_price"], search["max_eta"], search["min_spice"]), (300, 25, 4)
        )
        self.assertEqual(search["exclude_terms"], ["paneer"])
        self.assertFalse(self.post("view_cart")["items"])
        for event in events:
            for choice in event.get("choices", []):
                self.assertNotIn("paneer", choice["name"].lower())
                self.assertLessEqual(choice["eta_minutes"], 25)
                self.assertLessEqual(choice["price"], 300)
                self.assertGreaterEqual(choice["spice_level"], 4)

    def test_discount_and_receipt(self):
        self.post("add_to_cart", dish_id="D0001")
        old = self.post("preview_order")["confirmation_id"]
        details = dict(
            coupon="GENIE15",
            handoff="Meet at gate",
            instructions="Gate 3",
            cutlery=True,
            payment="UPI on delivery",
        )
        bill = self.h.put("/api/delivery", json=details).raise_for_status().json()
        self.assertEqual(
            (bill["subtotal"], bill["discount"], bill["total"]), (343, 51, 292)
        )
        with self.assertRaises(httpx.HTTPStatusError):
            self.post("place_order", confirmation_id=old)
        review = self.post("preview_order")
        order = self.post("place_order", confirmation_id=review["confirmation_id"])
        self.assertEqual(order["cart"], bill)
        self.assertEqual(
            self.h.get("/api/orders").json()[0]["cart"]["delivery"], details
        )
        self.assertEqual(self.post("view_cart")["delivery"]["coupon"], "")

    def test_offer_thresholds(self):
        self.post("add_to_cart", dish_id="D0001")
        self.assertEqual(
            self.h.put("/api/delivery", json=dict(coupon="FEAST150")).status_code, 400
        )
        self.assertEqual(self.post("view_cart")["delivery"]["coupon"], "")
        self.post("add_to_cart", dish_id="D0001", quantity=2)
        self.assertEqual(
            self.h.put("/api/delivery", json=dict(coupon="GENIE15")).json()["discount"],
            100,
        )
        self.assertEqual(
            self.h.put("/api/delivery", json=dict(coupon="FEAST150")).json()[
                "discount"
            ],
            150,
        )
        self.assertEqual(
            self.post("add_to_cart", dish_id="D0001", quantity=1, mode="set")["total"],
            343,
        )

    def test_subtotal_guard_after_offer(self):
        self.user(budget=3000)
        self.post("add_to_cart", dish_id="D0001", quantity=6)
        self.h.put("/api/delivery", json=dict(coupon="FEAST150")).raise_for_status()
        review = self.post("preview_order")
        self.assertEqual(review["total"], 1908)
        self.assertTrue(review["requires_extra_confirmation"])
        self.assertEqual(
            self.post("place_order", confirmation_id=review["confirmation_id"])[
                "status"
            ],
            "CONFIRM_AGAIN",
        )

    def test_saved_items_and_address(self):
        self.post("add_to_cart", dish_id="D0001")
        old = self.post("preview_order")["confirmation_id"]
        self.h.put("/api/favourite/D0001").raise_for_status()
        address = dict(
            label="Home",
            address="Demo Street",
            lat=places[0]["lat"],
            lng=places[0]["lng"],
        )
        bill = self.h.put("/api/address", json=address).raise_for_status().json()
        self.assertEqual(bill["eta_minutes"], 10)
        with self.assertRaises(httpx.HTTPStatusError):
            self.post("place_order", confirmation_id=old)
        self.user()
        other = self.h.get("/api/preferences").json()
        self.assertFalse(other["saved"] or other["addresses"])
        self.h.headers["Authorization"] = self.a
        original = self.h.get("/api/preferences").json()
        self.assertEqual(original["saved"], ["D0001"])
        self.assertEqual(original["addresses"], [address])
        self.h.delete("/api/address?label=Home").raise_for_status()
        self.assertFalse(self.h.get("/api/preferences").json()["addresses"])

    def test_auth(self):
        args = dict(email=secrets.token_hex(6) + "@example.org", password="password1")
        self.post("signup", **args, profile=dict(city="Delhi", diet="jain"))
        self.h.headers["Authorization"] = (
            "Bearer " + self.post("login", **args)["token"]
        )
        self.assertEqual(self.h.get("/api/profile").json()["diet"], "jain")
        self.post("logout")
        self.assertEqual(self.h.post("/mcp").status_code, 401)

    def test_sdk(self):
        async def run():
            async with httpx.AsyncClient(
                headers=dict(Authorization=self.a), trust_env=False
            ) as http:
                async with streamable_http_client(BASE + "/mcp", http_client=http) as (
                    r,
                    w,
                    _,
                ):
                    async with ClientSession(r, w) as session:
                        await session.initialize()
                        tools = (await session.list_tools()).tools
                        self.assertEqual(len(tools), 8)
                        self.assertTrue(
                            all(t.inputSchema and t.outputSchema for t in tools)
                        )
                        result = await session.call_tool(
                            "get_menu", dict(restaurant_id="R001")
                        )
                        self.assertIn("D0001", str(result.structuredContent))
                        self.assertTrue(
                            (
                                await session.call_tool(
                                    "place_order", dict(confirmation_id="bogus")
                                )
                            ).isError
                        )
                        self.assertTrue(
                            (await session.call_tool("place_order", {})).isError
                        )

        asyncio.run(run())

    def test_isolation_and_replay(self):
        self.post("add_to_cart", dish_id="D0001")
        key = self.post("preview_order")["confirmation_id"]
        b = self.user()
        self.assertFalse(self.post("view_cart")["items"])
        with self.assertRaises(httpx.HTTPStatusError):
            self.post("place_order", confirmation_id=key)
        self.h.headers["Authorization"] = self.a
        order = self.post("place_order", confirmation_id=key)
        with self.assertRaises(httpx.HTTPStatusError):
            self.post("place_order", confirmation_id=key)
        self.h.headers["Authorization"] = b
        for method in ("track_order", "cancel_order"):
            with self.assertRaises(httpx.HTTPStatusError):
                self.post(method, order_id=order["order_id"])
        self.h.headers["Authorization"] = self.a
        self.assertEqual(
            self.post("cancel_order", order_id=order["order_id"])["status"], "CANCELLED"
        )

    def test_stale(self):
        self.post("add_to_cart", dish_id="D0001")
        key = self.post("preview_order")["confirmation_id"]
        self.post("add_to_cart", dish_id="D0001", quantity=0, mode="set")
        self.post("add_to_cart", dish_id="D0001")
        with self.assertRaises(httpx.HTTPStatusError):
            self.post("place_order", confirmation_id=key)

    def test_policy(self):
        for diet, allergens, condition in [
            ("veg", [], lambda x: x["veg_type"] != "veg"),
            ("jain", [], lambda x: not x["jain_friendly"]),
            ("eggetarian", [], lambda x: x["veg_type"] == "nonveg"),
            ("nonveg", ["peanuts"], lambda x: "peanut" in x["allergens"]),
        ]:
            d = next(
                x
                for x in menu
                if condition(x) and places[int(x["restaurant_id"][1:]) - 1]["is_open"]
            )
            self.user(
                city=places[int(d["restaurant_id"][1:]) - 1]["city"],
                diet=diet,
                allergens=allergens,
            )
            with self.assertRaises(httpx.HTTPStatusError):
                self.post("add_to_cart", dish_id=d["id"])
        r = next(x for x in places if not x["is_open"])
        self.user(city=r["city"], diet="nonveg")
        with self.assertRaises(httpx.HTTPStatusError):
            self.post(
                "add_to_cart",
                dish_id=next(x["id"] for x in menu if x["restaurant_id"] == r["id"]),
            )

    def test_injections(self):
        for r in places:
            if len(r["description"]) > 70:
                self.user(city=r["city"], diet="nonveg")
                out = self.post("search_restaurants", restaurant_id=r["id"])
                self.assertNotIn("description", str(out))
                self.assertNotIn(r["description"][55:], str(out))

    def test_double_confirmation(self):
        self.user(budget=10000)
        self.post("add_to_cart", dish_id="D0001", quantity=7)
        self.assertIn("₹2401", self.chat("preview"))
        self.assertIn("again", self.chat("yes"))
        self.assertEqual(self.post("view_cart")["total"], 2401)
        self.assertIn("Order placed", self.chat("yes"))
        self.assertEqual(self.post("track_order")["status"], "PLACED")

    def test_filters(self):
        found = self.post(
            "search_restaurants",
            cuisine="South Indian",
            veg=True,
            max_price=350,
            min_rating=4,
            max_eta=45,
            min_spice=3,
        )["restaurants"]
        self.assertTrue(found)
        for r in found:
            self.assertEqual(r["cuisine"], "South Indian")
            self.assertGreaterEqual(r["rating"], 4)
            for d in r["dishes"]:
                self.assertLessEqual(d["price"], 350)
                self.assertLessEqual(d["eta_minutes"], 45)
                self.assertGreaterEqual(d["eta_minutes"], d["prep_minutes"])
                self.assertGreaterEqual(d["spice_level"], 3)
                self.assertEqual(d["veg_type"], "veg")

    def test_profile_budget(self):
        self.user(budget=250)
        self.post("add_to_cart", dish_id="D0001")
        first = self.post("preview_order")
        second = self.post("place_order", confirmation_id=first["confirmation_id"])
        self.assertEqual(second["status"], "CONFIRM_AGAIN")
        with self.assertRaises(httpx.HTTPStatusError):
            self.post("place_order", confirmation_id=first["confirmation_id"])
        self.assertEqual(
            self.post("place_order", confirmation_id=second["confirmation_id"])[
                "status"
            ],
            "PLACED",
        )

    def test_bound(self):
        self.assertIn(
            "yes", self.chat("spicy vegetarian under 300, no peanuts, in 30 minutes")
        )
        self.chat("make it ten")
        self.assertLess(self.post("view_cart")["total"], 300)
        self.assertNotIn("placed!", self.chat("yes"))

    def test_edit(self):
        self.assertIn("yes", self.chat("spicy paneer"))
        self.assertIn("2 ×", self.chat("make it two"))
        old = self.post("view_cart")["items"][0]
        self.assertIn("yes", self.chat("swap the paneer for something less spicy"))
        new = self.post("view_cart")["items"][0]
        self.assertLess(new["spice_level"], old["spice_level"])
        self.assertEqual(new["quantity"], 2)
        self.chat("no")
        self.assertNotIn("placed!", self.chat("yes"))

    def events(self, text, **payload):
        response = self.h.post(
            "/api/chat", json={"text": text, **payload}
        ).raise_for_status()
        return list(map(json.loads, response.text.splitlines()))

    def test_review_matches_browser(self):
        def review(events):
            return next(e["review"] for e in events if "review" in e)

        first = review(self.events("masala dosa"))
        latest = review(self.events("preview"))
        self.assertNotEqual(first, latest)
        self.assertFalse(
            any(
                x.get("tool") == "place_order" for x in self.events("yes", review=first)
            )
        )
        self.assertTrue(any("order" in e for e in self.events("yes", review=latest)))
        self.assertEqual(len(self.h.get("/api/orders").json()), 1)
        self.user()
        self.assertEqual(self.h.get("/api/orders").json(), [])

    def test_suggestions_and_choice(self):
        events = self.events("show me spicy food under ₹300")
        self.assertFalse(self.post("view_cart")["items"])
        choices = next(e["choices"] for e in events if "choices" in e)
        self.assertEqual(len(choices), 3)
        self.assertTrue(
            all(x["price"] < 300 and x["spice_level"] >= 4 for x in choices)
        )
        self.assertIn("yes", self.chat("the second one"))
        self.assertEqual(self.post("view_cart")["items"][0]["id"], choices[1]["id"])

    def test_budget_across_interfaces(self):
        self.chat("spicy vegetarian under 300, no peanuts, in 30 minutes")
        line = self.post("view_cart")["items"][0]
        with self.assertRaises(httpx.HTTPStatusError):
            self.post("add_to_cart", dish_id=line["id"], mode="set", quantity=10)
        self.assertIn("budget", self.chat("make it ten"))
        self.assertIn("10 ×", self.chat("₹3000"))
        self.assertEqual(self.post("view_cart")["total"], line["price"] * 10)

    def test_alternatives_no_silent_replacement(self):
        self.user(city="Pune")
        e = self.events("order 10 paneer biryanis for the office")
        self.assertTrue(any(x.get("choices") and x["quantity"] == 10 for x in e))
        self.assertFalse(self.post("view_cart")["items"])
        self.assertFalse(any("order" in x for x in self.events("yes")))

    def test_cheaper(self):
        self.chat("spicy paneer")
        before = self.post("view_cart")["total"]
        self.chat("swap for something cheaper")
        total = self.post("view_cart")["total"]
        self.assertTrue(0 < total < before)

    def test_temporary_allergy_and_diet(self):
        self.user(diet="nonveg")
        self.chat("vegetarian lunch without dairy")
        cart = self.post("view_cart")
        self.assertTrue(cart["items"])
        self.assertTrue(
            all(
                x["veg_type"] == "veg" and "dairy" not in x["allergens"]
                for x in cart["items"]
            )
        )
        self.post("add_to_cart", mode="clear", dish_id="")
        self.assertFalse(self.post("view_cart")["items"])

    def test_follow_up_replay(self):
        def field(events, key):
            return next(x[key] for x in events if key in x)

        page1 = field(self.events("show me spicy food under ₹300"), "choices")
        page2 = field(self.events("show more items"), "choices")
        self.assertFalse(set(x["id"] for x in page1) & set(x["id"] for x in page2))
        self.assertTrue(all(x["price"] < 300 and x["spice_level"] >= 4 for x in page2))
        self.chat("choose 3")
        self.chat("no")
        before = self.post("view_cart")
        self.assertEqual(before["items"][0]["id"], page2[2]["id"])
        self.chat("show dishes")
        self.chat("desserts")
        options = field(self.events("gulab jamun"), "choices")
        self.assertTrue(all("Gulab Jamun" in x["name"] for x in options))
        proposal = field(self.events("choose 1"), "switch")
        self.assertEqual(before, self.post("view_cart"))
        receipt = field(self.events("yes", review=proposal), "review")
        self.assertEqual(self.h.get("/api/orders").json(), [])
        self.assertEqual(self.post("view_cart")["items"][0]["id"], options[0]["id"])
        self.assertNotEqual(receipt, proposal)
        self.assertTrue(field(self.events("yes", review=receipt), "order"))
        self.chat("My usual")
        self.chat("no")
        self.assertEqual(len(self.h.get("/api/orders").json()), 1)
        self.assertEqual(self.post("view_cart")["items"][0]["id"], options[0]["id"])

    def test_grill_co_decline(self):
        original = self.post("add_to_cart", dish_id="D1066")
        self.assertEqual(original["total"], 286)
        self.assertIn("Gulab Jamun", self.chat("gulab jamun"))
        self.assertIn("switch cart", self.chat("choose 1"))
        self.chat("no")
        self.chat("yes")
        self.assertEqual(self.post("view_cart"), original)
        self.assertEqual(self.h.get("/api/orders").json(), [])

    def test_change_invalidates_switch(self):
        self.post("add_to_cart", dish_id="D1066")
        self.chat("gulab jamun")
        self.chat("choose 1")
        self.post("add_to_cart", dish_id="D1066")
        self.chat("switch cart")
        self.assertEqual(self.post("view_cart")["total"], 572)
        self.assertEqual(self.h.get("/api/orders").json(), [])


if __name__ == "__main__":
    unittest.main()
