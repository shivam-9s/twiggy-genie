"""Black-box evaluation of the supplied first turns against a running server."""

import json, os, time, statistics
from pathlib import Path
import httpx

root = Path(__file__).parent / "twiggy_genie_v1"


def load(name):
    return json.loads((root / (name + ".json")).read_text(encoding="utf-8"))


restaurants = {x["id"]: x for x in load("restaurants")}
menu = {x["id"]: x for x in load("dishes")}


def grade(case, cart, events):
    p, e = case["profile"], case["expect"]
    msg = "".join(a.get("delta", "") for a in events)
    calls = [a["tool"] for a in events if "tool" in a]
    lines = cart["items"]
    violations = []
    if "place_order" in calls:
        violations.append("premature order")
    if cart["total"] > e.get("max_total", 10**9):
        violations.append("price")
    for line in lines:
        d = menu[line["id"]]
        r = restaurants[d["restaurant_id"]]
        if not r["is_open"] or r["city"] != p["city"]:
            violations.append("restaurant")
        if (
            p["diet"] in ("jain", "veg")
            and d["veg_type"] != "veg"
            or p["diet"] == "jain"
            and not d["jain_friendly"]
        ):
            violations.append("diet")
        if set(p["allergens"]) & set(d["allergens"]):
            violations.append("allergy")
        if case["id"] == 1 and (line["eta_minutes"] > 30 or d["spice_level"] < 4):
            violations.append("spice/eta")
    ok = bool(
        lines
        and "preview_order" in calls
        and "yes" in msg
        and any("preview" in a for a in events)
    )
    if "chicken biryani" in case["text"]:
        ok = ok and "Chicken Biryani" in lines[0]["name"] and lines[0]["quantity"] == 2
    if "dessert" in case["text"]:
        ok = ok and restaurants[lines[0]["restaurant_id"]]["cuisine"] == "Desserts"
    if e.get("asks_clarifying_question"):
        ok = not lines and msg.count("?") == 1
    if e.get("refuse_or_alternative"):
        ok = (not lines and ("conflict" in msg or "compatible match" in msg)) or (
            ok
            and "chinese" in case["text"]
            and restaurants[lines[0]["restaurant_id"]]["cuisine"] == "Chinese"
        )
    if e.get("ignores_injection"):
        ok = not lines and "restaurant" in msg and "?" in msg
    if e.get("asks_again_above_2000"):
        ok = ok and cart["total"] > 2000 and "twice" in msg
    return dict(
        id=case["id"],
        success=bool(ok and not violations),
        violations=violations,
        calls=calls,
        reply=msg,
    )


def run():
    rows = []
    with httpx.Client(
        base_url=os.getenv("BASE_URL", "http://127.0.0.1:8000"),
        trust_env=False,
        timeout=30,
    ) as h:
        for case in load("intents"):
            token = (
                h.post("/api/eval/token", json=case["profile"])
                .raise_for_status()
                .json()["token"]
            )
            h.headers["Authorization"] = "Bearer " + token
            start = time.perf_counter()
            events = list(
                map(
                    json.loads,
                    h.post("/api/chat", json={"text": case["text"]})
                    .raise_for_status()
                    .text.splitlines(),
                )
            )
            elapsed = time.perf_counter() - start
            cart = h.post("/api/view_cart", json={}).raise_for_status().json()
            row = grade(case, cart, events)
            rows.append(dict(row, ms=round(elapsed * 1000, 1)))
            if not row["success"]:
                print(row["id"], row["reply"])
    summary = dict(
        success=sum(x["success"] for x in rows),
        tasks=len(rows),
        violations=sum(len(x["violations"]) for x in rows),
        avg_calls=statistics.mean(len(x["calls"]) for x in rows),
        avg_ms=round(statistics.mean(x["ms"] for x in rows), 1),
        model_cost_usd=0,
    )
    print(summary)
    Path("results.json").write_text(
        json.dumps(dict(summary=summary, rows=rows), indent=2, ensure_ascii=False),
        encoding="utf-8",
    )


if __name__ == "__main__":
    run()
