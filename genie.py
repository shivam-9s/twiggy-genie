import asyncio
import logging
import os
import re
import secrets
import time

import httpx
from mcp import ClientSession
from mcp.client.streamable_http import streamable_http_client

import commerce as c
from planner import plan, provider


class StopTurn(Exception):
    pass


numbers = "zero one two three four five six seven eight nine ten".split()


def count(s):
    return numbers.index(s) if s in numbers else int(s)


def describe(cart):
    return (
        ", ".join(f"{x['quantity']} × {x['name']}" for x in cart["items"])
        + f" from {cart['items'][0]['restaurant']} · ₹{cart['total']} · {cart['eta_minutes']} min · {cart['address']}, {cart['city']}"
    )


def state():
    with c.transaction() as db:
        return c.read(db, "dialog"), c.read(db, "profile")


def clear_ticket():
    with c.transaction() as db:
        c.write(db, ticket={})


def check_replacement(dish_id, quantity, requested):
    with c.transaction() as db:
        c.enforce(c.snapshot(db, {dish_id: quantity}), requested)


def remember(**kw):
    with c.transaction() as db:
        c.write(db, dialog=kw)


def filters(text):
    f = {}
    if "jain" in text:
        f["diet"] = "jain"
    elif re.search(
        r"\bveg(etarian)?\b",
        text.replace("non veg", "nonveg").replace("non-veg", "nonveg"),
    ):
        f["veg"] = True
    if re.search("less spicy|mild|not spicy|kam teekha", text):
        f["max_spice"] = 2
    elif re.search("spicy|teekha|tikha", text):
        f["min_spice"] = 4
    if m := re.search(r"(\d+)\s*(?:min|minute)", text):
        f["max_eta"] = int(m[1])
    if m := re.search(
        r"(?:rated|rating|stars?)\s*(?:above|over|of|at least)?\s*(\d(?:\.\d)?)", text
    ):
        f["min_rating"] = float(m[1])
    if m := re.search(
        r"north indian|south indian|street food|healthy|chinese|desserts?|seafood", text
    ):
        f["cuisine"] = m[0].rstrip("s")
    denied = []
    for m in re.finditer(
        r"\b(peanuts?|tree[ _-]?nuts?|nuts?|dairy|milk|eggs?|gluten|shellfish|soy|wheat|almonds?|cashews?)\b",
        text,
    ):
        if re.search(
            r"(?:without|no|allerg\w*|avoid|exclude|free of|bina)\b.{0,26}$",
            text[: m.start()],
        ) or re.match(r"[- ]free|\s+allerg", text[m.end() :]):
            denied.append(m[0].replace("treenut", "tree_nut").rstrip("s"))
    f["exclude_allergens"] = denied
    return f


names = {d["name"].split(" (")[0].lower() for d in c.dishes.values()}
words = set(" ".join(names).split()) - {"veg", "egg", "butter", "large"}


async def turn(text, call, emit, review=None, smart=False):
    s = text.strip().lower().rstrip("!.? ").replace("biryanis", "biryani")
    dialog, p = await asyncio.to_thread(state)
    pending = dialog.get("id")
    limits = dialog.get("limits", {})
    affirmative = {"yes", "yes please", "confirm", "haan", "ha", "yes confirm"}
    switch = dialog.get("switch")
    accepting_switch = switch and s in affirmative | {"switch cart", "replace cart"}
    if (
        (s in affirmative or accepting_switch)
        and review is not None
        and (not review or review != dialog.get("review"))
    ):
        return "That review is no longer current. Review your cart again."
    if not accepting_switch:
        await asyncio.to_thread(remember, limits=limits)

    async def offer(a, second=False):
        marker = secrets.token_hex(12)
        await asyncio.to_thread(
            remember, id=a["confirmation_id"], review=marker, limits=limits
        )
        emit(
            {
                "preview": a.get("total", a.get("cart", {}).get("total")),
                "review": marker,
                "second": second,
            }
        )

    if s in affirmative and not accepting_switch:
        if not pending:
            return "Please request a cart preview first. What would you like?"
        order = await call("place_order", confirmation_id=pending)
        if order["status"] == "CONFIRM_AGAIN":
            await offer(order, True)
            bill = order["cart"]
            reason = (
                "The subtotal exceeds ₹2,000."
                if bill["subtotal"] > 2000
                else "This exceeds your default budget."
            )
            return f"{reason} Your total is ₹{bill['total']}. Please reply yes again to confirm."
        emit({"order": order["order_id"]})
        return "Order placed! Your order number is " + order["order_id"] + "."
    if s in ("no", "nope", "nahi", "stop"):
        await asyncio.to_thread(clear_ticket)
        return "I haven’t placed anything. Your cart is unchanged."
    if s in ("clear", "clear cart", "empty cart", "remove everything"):
        await call("add_to_cart", dish_id="", mode="clear")
        return "Your cart is empty."
    if re.search(r"\b(track|status|cancel|usual|reorder)\b", s):
        try:
            o = await call("track_order")
        except StopTurn:
            return "I couldn’t find a previous order for this account. What would you like to try?"
        if "cancel" in s:
            if not re.fullmatch(r"cancel (?:my |the )?(?:last )?order", s):
                return "Do you want to cancel your order? Say “cancel my order”."
            await call("cancel_order", order_id=o["order_id"])
            return "Order cancelled."
        if not re.search("usual|reorder", s):
            emit({"order": o["order_id"]})
            return "Your latest order is " + o["status"].lower().replace("_", " ") + "."
        if o["status"] == "CANCELLED" or len(o["cart"]["items"]) != 1:
            return "Which dish would you like again?"
        last = o["cart"]["items"][0]
        s = str(last["quantity"]) + " " + last["name"].lower()
        exact = last["id"]
    else:
        exact = None
    cart = await call("view_cart")
    items = cart["items"]

    if exact and items:
        return "You already have a cart. Clear it before reordering your usual."

    async def preview():
        if not cart["items"]:
            return "Your cart is empty. What would you like?"
        a = await call("preview_order")
        await offer(a)
        warning = " Above your default budget." if a["over_budget"] else ""
        if a["requires_extra_confirmation"]:
            warning += " I’ll ask twice."
        delivery = a["delivery"]
        saving = (
            f" You save ₹{a['discount']} with {delivery['coupon']}."
            if a["discount"]
            else ""
        )
        return (
            describe(a)
            + f". {delivery['handoff']} · {delivery['payment']}."
            + saving
            + warning
            + " Place this order? Reply yes or no."
        )

    async def propose_switch(dish, quantity, requested):
        try:
            await asyncio.to_thread(check_replacement, dish["id"], quantity, requested)
        except ValueError:
            return "That selection conflicts with your current limits. Your cart is unchanged."
        marker = secrets.token_hex(12)
        change = {
            "id": dish["id"],
            "quantity": quantity,
            "cart": {x["id"]: x["quantity"] for x in items},
            "limits": requested,
            "expires": time.time() + 300,
        }
        await asyncio.to_thread(
            remember, limits=dialog.get("limits", {}), switch=change, review=marker
        )
        emit({"switch": marker})
        return (
            f"One restaurant per order. Replace {describe(cart)} with "
            f"{quantity} × {dish['name']} from {dish['restaurant']} "
            f"for ₹{dish['price'] * quantity}? Reply “switch cart” or “no”. "
            "You’ll review the new cart before ordering."
        )

    if selected := re.fullmatch(
        r"select dish (d\d{4})(?: quantity ([1-9]\d?|100))?", s
    ):
        candidate = c.dishes.get(selected[1].upper())
        if not items or not candidate:
            return "Your cart has changed. Please select your dish again."
        menu = await call("get_menu", restaurant_id=candidate["restaurant_id"])
        dish = next((d for d in menu["dishes"] if d["id"] == candidate["id"]), None)
        if not dish or dish["restaurant_id"] == items[0]["restaurant_id"]:
            return "Please review the current menu and select your dish again."
        return await propose_switch(dish, int(selected[2] or 1), limits)

    if accepting_switch:
        limits = switch["limits"]
        cart = await call(
            "add_to_cart",
            dish_id=switch["id"],
            quantity=switch["quantity"],
            mode="switch",
        )
        return await preview()

    if s in ("switch cart", "replace cart"):
        return "There’s no pending restaurant change. Which dish would you like?"

    async def show_page(candidates, quantity, requested, lead, query):
        options = candidates[:3]
        if not options:
            return "There are no more matches for those filters. What would you like to change?"
        marker = secrets.token_hex(12)
        remaining = [d["id"] for d in candidates[3:]]
        await asyncio.to_thread(
            remember,
            limits=dialog.get("limits", {}),
            requested=requested,
            options=[d["id"] for d in options],
            quantity=quantity,
            remaining=remaining,
            query=query,
            review=marker,
        )
        emit(
            {
                "choices": options,
                "quantity": quantity,
                "more": bool(remaining),
                "selection": marker,
                "lead": lead,
            }
        )
        summary = " · ".join(
            f"{i}. {d['name']} from {d['restaurant']} ₹{d['price'] * quantity}"
            for i, d in enumerate(options, 1)
        )
        return f"{lead} {summary}. Which would you like?"

    if re.fullmatch(
        r"(?:show |see |view |show me |give me )?(?:more|next)(?: (?:items|options|dishes|choices|results|page|ones))?(?: please)?",
        s,
    ):
        if not dialog.get("options"):
            return "Which dish or cuisine should I look for?"
        if review is not None and review != dialog.get("review"):
            return "Those choices have changed. Please repeat the search."
        if not dialog.get("remaining"):
            return "You’ve seen every match. Which filter would you like to change?"
        result = await call("search_restaurants", **dialog["query"])
        eligible = {x["id"]: x for r in result["restaurants"] for x in r["dishes"]}
        return await show_page(
            [eligible[k] for k in dialog["remaining"] if k in eligible],
            dialog["quantity"],
            dialog["requested"],
            "More matches for the same filters.",
            dialog["query"],
        )

    if s in (
        "cart",
        "checkout",
        "place order",
        "preview",
        "view cart",
        "preview order",
        "show cart",
        "order now",
        "show my cart",
    ):
        return await preview()
    if re.fullmatch(r"(?:hi|hello|hey|help|namaste|hey genie|hi genie)", s):
        return (
            "I can find meals, compare menus and edit your cart. What are you craving?"
        )
    if re.search(r"\b(?:do not|don’t|don't|never)\s+(?:add|order|buy|place)", s):
        return "I left your cart unchanged. Which dishes would you like to explore?"
    # Resolve a previous quantity edit only against its original, unchanged cart.
    if dialog.get("resize") and (
        budget := re.fullmatch(
            r"(?:budget(?: of)? |up to |within )?₹?\s*(\d{1,6})(?: rupees)?", s
        )
    ):
        resize = dialog["resize"]
        if resize["total"] > int(budget[1]):
            await asyncio.to_thread(remember, limits=limits, resize=resize)
            return f"That edit would cost ₹{resize['total']}. What new budget should I use?"
        limits["cap"] = int(budget[1])
        await asyncio.to_thread(remember, limits=limits)
        cart = await call(
            "add_to_cart", dish_id=resize["id"], quantity=resize["quantity"], mode="set"
        )
        return await preview()
    choose = re.fullmatch(
        r"(?:choose |add |take |option |the )?(first|second|third|1|2|3)(?: one)?", s
    )
    if choose:
        if not dialog.get("options") or (
            review is not None and review != dialog.get("review")
        ):
            return "There’s no current list to choose from. What would you like to see?"
        index = {"first": 0, "second": 1, "third": 2, "1": 0, "2": 1, "3": 2}[choose[1]]
        if index >= len(dialog["options"]):
            await asyncio.to_thread(remember, **dialog)
            return "Which of the listed options would you like?"
        key = dialog["options"][index]
        limits = dialog["requested"]
        quantity = dialog["quantity"]
        dish = c.validate(c.dishes[key], p)
        if items and dish["restaurant_id"] != items[0]["restaurant_id"]:
            return await propose_switch(dish, quantity, limits)
        await asyncio.to_thread(remember, limits=limits)
        cart = await call("add_to_cart", dish_id=key, quantity=quantity)
        return await preview()
    s = re.sub(r"\b(dosas|idlis|rolls|salads|thalis)\b", lambda m: m[0][:-1], s)
    s = re.sub(r"\b(moongphali|moongfali|mungfali)\b", "peanut", s)
    s = re.sub(r"\b(chatpata|chatpati|teekhi)\b", "spicy", s)
    s = re.sub(
        r"\b(\d+)\s*(?:minute[s]?|mins?)\s*(?:mein|me|ke andar)\b", r"\1 minutes", s
    )
    s = re.sub(r"\b(\d+)\s*(?:rs|rupaye|rupees?)\b", r"₹\1", s)
    s = re.sub(r"\b(meetha|sweet dish|something sweet|sweets)\b", "dessert", s)
    s = re.sub(r"\b(fatafat|jaldi|quick|fast)\b", "in 30 minutes", s)
    s = re.sub(r"\b(zyada|bahut) teekha\b", "spicy", s)
    s = re.sub(
        r"\b(do|ek)\s+(?=dosa|paneer|biryani|samosa|idli)",
        lambda m: "2 " if m[1] == "do" else "1 ",
        s,
    )
    if re.search(
        r"\b(pizza|burger|sushi|pasta|sandwich|momos?|samosas?|coffee|tea|ice cream)\b",
        s,
    ):
        return "That item isn’t on the menu. Which other dish would you like?"
    qty = re.search(
        r"\b(\d+|one|two|three|four|five|six|seven|eight|nine|ten)\b",
        re.sub(
            r"from [^,]+?\d+|(?:under|below|within|budget|₹|in|rated|above|rating|up to|less than)\s*₹?\s*\d+(?:\.\d+)?|\d+\s*(?:min|rupee|ke andar)",
            "",
            s,
        ),
    )
    q = count(qty[1]) if qty else 1
    edit = bool(
        re.search(r"make (?:it|that)|change quantity|^double|^two$|^remove|^delete", s)
    )
    swap = bool(
        re.search("swap|replace|less spicy|instead|cheaper|faster|milder", s)
    ) and bool(items)
    if edit or swap:
        target = (
            [i for i in items if set(i["name"].lower().split()) & set(s.split())]
            if len(items) > 1
            else items
        )
        if len(target) != 1:
            return "Which dish would you like to change?"
        old = target[0]
        if edit and not swap:
            if s.startswith(("remove", "delete")):
                q = 0
            elif s.startswith("double"):
                q = old["quantity"] * 2
            elif not qty:
                return "How many portions would you like?"
            if (
                q
                and "cap" in limits
                and cart["total"] + (q - old["quantity"]) * old["price"] > limits["cap"]
            ):
                await asyncio.to_thread(
                    remember,
                    limits=limits,
                    resize=dict(
                        id=old["id"],
                        quantity=q,
                        total=cart["total"] + (q - old["quantity"]) * old["price"],
                    ),
                )
                return f"That would exceed the ₹{limits['cap']} limit. What new budget should I use?"
            cart = await call("add_to_cart", dish_id=old["id"], mode="set", quantity=q)
            return await preview()
        q = old["quantity"]
        s = re.split(r"\b(?:for|with)\b", s)[-1]
    if not 1 <= q <= 100:
        return "How many portions between 1 and 100 would you like?"
    if re.search(r"\b(vegan|kosher|halal|keto|fish allergy)\b", s):
        return "I can’t verify that dietary requirement from this menu."
    exclusions = []

    def negative(m):
        term = m[1] or m[2]
        exclusions.append(term)
        return " no egg " if term == "egg" else " "

    ingredient = r"(paneer|chicken|mutton|egg|prawn|fish|crab)"
    s = re.sub(
        r"\b(?:(?:without|avoid|no|exclude|bina)\s+"
        + ingredient
        + r"|"
        + ingredient
        + r"\s+(?:nahi|nahin|mat|nhi|nahi chahiye))\b",
        negative,
        s,
    )
    s = re.sub(
        r"\b(peanuts?|milk|dairy|gluten|soy|nuts?|shellfish)\s+(?:nahi|nahin|mat|nhi|se allergy)\b",
        r"no \1",
        s,
    )
    f = filters(s)
    if exclusions or (items and limits.get("exclude_terms")):
        f["exclude_terms"] = sorted(set(exclusions + limits.get("exclude_terms", [])))
    if items:
        f["exclude_allergens"] = sorted(
            set(f["exclude_allergens"] + limits.get("exclude_allergens", []))
        )
        for k in ("diet", "veg", "max_eta"):
            if k in limits:
                f.setdefault(k, limits[k])
    else:
        limits = {}

    if swap and "faster" in s:
        f["max_eta"] = min(f.get("max_eta", 9999), old["eta_minutes"] - 1)
    if swap and ("less spicy" in s or "milder" in s):
        f["max_spice"] = old["spice_level"] - 1
    price = re.search(
        r"(under|below|within|budget(?: of)?|up to|₹|less than)\s*₹?\s*(\d+)|(\d+)\s*(?:ke andar|rupees)",
        s,
    )
    cap = (
        int(price[2] or price[3]) - (price[1] in ("under", "below", "less than"))
        if price
        else None
    )
    if cap is None:
        cap = limits.get("cap")
    explore = bool(
        exclusions
        or re.search(
            r"\b(show|suggest|find|list|options|recommendations|compare|browse|menu|choices|ideas|dikhao|batao)\b",
            s,
        )
    )
    model_search = False
    if smart and provider() and not exact and not swap:
        # Gemini may refine discovery. Never let a model failure turn a suggestion
        # into an automatic cart edit, or let it override an explicit constraint.
        explore = True
        extra = await plan(text)
        if extra:
            model_search = True
            if cap is None:
                cap = extra.get("max_price")
            for key in ("exclude_terms", "exclude_allergens"):
                if key in extra:
                    f[key] = sorted(set(f.get(key, [])) | set(extra[key]))
            for key in ("diet", "max_eta", "cuisine", "query"):
                if key in extra and key not in f:
                    f[key] = extra[key]
            if "min_spice" not in f and "max_spice" not in f:
                for key in ("min_spice", "max_spice"):
                    if key in extra:
                        f[key] = extra[key]
            emit({"planner": provider() + " proposed search filters"})
        else:
            emit({"planner": "Using local search. No model filters available."})
    limits = {
        k: v
        for k, v in f.items()
        if k in ("diet", "veg", "max_eta", "exclude_allergens", "exclude_terms")
    }
    if cap is not None:
        limits["cap"] = cap
    spent = cart["total"] - (old["quantity"] * old["price"] if swap else 0)
    if cap is not None:
        f["max_price"] = (cap - spent) // q
    if swap and "cheaper" in s:
        f["max_price"] = min(old["price"] - 1, f.get("max_price", 100000))
    specified_place = False
    if items and not (swap and len(items) == 1):
        f["restaurant_id"] = items[0]["restaurant_id"]
    if m := re.search(r"\bfrom (?:the )?([^,?.]+?)(?:,|$| under | for )", s):
        specified_place = True
        place = m[1].strip()
        matches = [
            r
            for r in c.restaurants.values()
            if r["name"].lower() == place and p["city"] == r["city"]
        ]
        if not matches:
            return "I couldn’t find that restaurant in your city. Should I search other restaurants?"
        f["restaurant_id"] = matches[0]["id"]
        s = s.replace(m[0], "")
    if (
        re.search(r"\b(allergic|allergy|without|avoid|no |free\b)", s)
        and not f["exclude_allergens"]
        and "no spice" not in s
    ):
        return "Which listed allergen should I exclude?"
    if "no spice" in s:
        f["max_spice"] = 1
    cleaned = re.sub(r"\b(?:no|without|avoid|allergic to) \w+|\w+[- ]free", "", s)
    terms = [w for w in re.findall("[a-z]+", cleaned) if w in words or w == "egg"]
    if (
        "egg" in terms
        and "egg" in p["allergens"]
        or set(terms) & {"prawn", "crab"}
        and "shellfish" in p["allergens"]
    ):
        return "I can’t add that dish because it conflicts with your allergy. Would you like another option?"
    if "nonveg" in s.replace("-", "").replace(" ", "") and p["diet"] != "nonveg":
        return "Non-vegetarian dishes conflict with your diet. Would you like a vegetarian option?"
    if terms:
        f["query"] = " ".join(terms)
    if (
        not terms
        and not model_search
        and not exact
        and not swap
        and not any(
            k in f
            for k in [
                "cuisine",
                "max_spice",
                "min_spice",
                "diet",
                "max_price",
                "restaurant_id",
                "max_eta",
            ]
        )
        and (
            not explore
            or (
                smart
                and provider()
                and not exclusions
                and not re.search(r"\b(show|list|suggest|find|menu|options)\b", s)
            )
        )
        and not re.search(
            r"lunch|dinner|breakfast|recommend|surprise|vegetarian|khana", s
        )
    ):
        return "What dish or cuisine would you like?"
    results = await call("search_restaurants", **f)
    choices = [
        x
        for r in results["restaurants"]
        for x in r["dishes"]
        if (
            "nonveg" not in s.replace("-", "").replace(" ", "")
            or x["veg_type"] == "nonveg"
        )
        and (not exact or exact == x["id"])
        and (not swap or x["id"] != old["id"])
        and all(w in x["name"].lower().split() for w in terms)
    ]
    alternative = False
    different = bool(
        items
        and not swap
        and specified_place
        and f["restaurant_id"] != items[0]["restaurant_id"]
    )
    if (
        items
        and not choices
        and not swap
        and not specified_place
        and (terms or "cuisine" in f or exact or explore)
    ):
        # A new restaurant means a separate cart. Apply the entire cap to the new meal.
        f.pop("restaurant_id", None)
        if cap is not None:
            f["max_price"] = cap // q
        nearby = await call("search_restaurants", **f)
        choices = [
            d
            for r in nearby["restaurants"]
            for d in r["dishes"]
            if r["id"] != items[0]["restaurant_id"]
            and (not exact or d["id"] == exact)
            and all(w in d["name"].lower().split() for w in terms)
            and (
                "nonveg" not in s.replace("-", "").replace(" ", "")
                or d["veg_type"] == "nonveg"
            )
        ]
        different = True
        spent = 0
    if (
        not choices
        and not items
        and not (swap or exact)
        and ("query" in f or "cuisine" in f)
    ):
        # Keep alternatives separate from the actual request.
        f = {k: v for k, v in f.items() if k not in ("query", "cuisine")}
        nearby = await call("search_restaurants", **f)
        choices = [d for r in nearby["restaurants"] for d in r["dishes"]]
        alternative = True
    if not choices:
        if items and cap is not None and not different and not swap:
            return f"You have ₹{max(0, cap - cart['total'])} left within the current limit at {items[0]['restaurant']}. What other dish should I look for?"
        if items:
            return "No matching dish fits the current filters. I kept your cart unchanged. What would you like to change?"
        return "I couldn’t find a compatible match nearby. Would you like a different dish?"
    ranked = sorted(
        choices,
        key=lambda a: (
            spent + q * a["price"] > p["budget"],
            a["price"] if "cheap" in s else 0,
            a["eta_minutes"] if "fast" in s else 0,
            -a["rating"],
            a["eta_minutes"],
            a["price"],
        ),
    )
    if re.search(r"\bsurprise\b", s) and not items and not terms and not model_search:
        # Local time in the supported delivery cities (IST), no device location required.
        hour = time.gmtime(time.time() + 19800).tm_hour
        theme = (
            "idli|dosa|upma|paratha"
            if 5 <= hour < 11
            else "biryani|paneer|rice|salad"
            if 11 <= hour < 16
            else "chaat|pav|puri|roll"
            if 16 <= hour < 19
            else "dal|paneer|noodles|biryani|khichdi"
        )
        preferred = [
            d
            for d in ranked
            if d["price"] <= p["budget"] and re.search(theme, d["name"], re.I)
        ]
        if preferred:
            ranked = preferred
    if different or ((explore or alternative or model_search) and not (swap or exact)):
        picks = {}
        for item in ranked:
            key = item["name"].split(" (")[0]
            if different and terms:
                key = (key, item["restaurant_id"])
            picks.setdefault(key, item)
        lead = "Here are my picks."
        if alternative:
            lead = "I couldn’t find a compatible match nearby. Here are alternatives."
        if different:
            lead = f"These are from other restaurants. Your cart at {items[0]['restaurant']} stays unchanged until you approve a switch."
        if q > 1:
            lead += f" Totals for {q} portions."
        return await show_page(list(picks.values()), q, limits, lead, f)
    x = ranked[0]
    if items and not swap:
        try:
            c.enforce(c.Cart.model_validate(cart), limits)
        except ValueError:
            return "The current cart conflicts with that request. Would you like to clear it first?"
    await asyncio.to_thread(remember, limits=limits)
    cart = await call(
        "add_to_cart",
        dish_id=x["id"],
        quantity=q,
        mode="swap" if swap else "add",
        replace_id=old["id"] if swap else "",
    )
    return await preview()


async def converse(text, auth, review=None, smart=False):
    queue = asyncio.Queue()
    emit = queue.put_nowait

    async def run():
        answer = "I couldn’t verify the result. Check your cart and latest order before retrying."
        try:
            async with httpx.AsyncClient(
                headers={"Authorization": auth}, trust_env=False
            ) as http:
                async with streamable_http_client(
                    os.getenv("MCP_URL", "http://127.0.0.1:8000/mcp"), http_client=http
                ) as (reader, writer, _):
                    async with ClientSession(reader, writer) as client:
                        await client.initialize()

                        async def call(name, **kwargs):
                            started = time.perf_counter()
                            result = await client.call_tool(name, kwargs)
                            emit(
                                {
                                    "tool": name,
                                    "ok": not result.isError,
                                    "ms": round((time.perf_counter() - started) * 1000),
                                    "inputs": {
                                        k: v
                                        for k, v in kwargs.items()
                                        if k not in ("confirmation_id", "order_id")
                                        and v != ""
                                    },
                                }
                            )
                            if result.isError:
                                raise StopTurn(
                                    result.content[0].text.split(":")[-1].strip()
                                )
                            return result.structuredContent

                        try:
                            answer = await turn(text, call, emit, review, smart)
                        except StopTurn as exc:
                            answer = str(exc)
        except Exception:
            logging.exception("MCP turn failed")
        finally:
            emit({"answer": answer})

    task = asyncio.create_task(run())
    try:
        while True:
            event = await queue.get()
            if "answer" in event:
                for word in re.findall(r"\S+\s*", event["answer"]):
                    yield {"delta": word}
                break
            yield event
    finally:
        if not task.done():
            task.cancel()
        await asyncio.gather(task, return_exceptions=True)
