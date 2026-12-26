import os, sqlite3, time, json, secrets, hashlib, math
from contextlib import contextmanager
from contextvars import ContextVar
from pathlib import Path
from typing import Literal
from pydantic import BaseModel, Field, ConfigDict, field_validator, model_validator

data = Path(__file__).parent / "twiggy_genie_v1"


def load(name):
    return {
        x["id"]: x
        for x in json.loads((data / (name + ".json")).read_text(encoding="utf-8"))
    }


restaurants = load("restaurants")
dishes = load("dishes")
for r in restaurants.values():
    r.pop("description", None)
centers = {
    "Bengaluru": (12.9716, 77.5946),
    "Mumbai": (19.076, 72.8777),
    "Delhi": (28.6139, 77.209),
    "Hyderabad": (17.385, 78.4867),
    "Chennai": (13.0827, 80.2707),
    "Pune": (18.5204, 73.8567),
}
Diet = Literal["veg", "jain", "nonveg", "eggetarian"]
aliases = {
    "milk": "dairy",
    "lactose": "dairy",
    "peanuts": "peanut",
    "eggs": "egg",
    "tree_nuts": "tree_nut",
    "wheat": "gluten",
    "soya": "soy",
    "prawn": "shellfish",
    "cashew": "tree_nut",
    "almond": "tree_nut",
}


def normalize(values):
    out = set()
    for v in values:
        key = v.strip().lower().replace(" ", "_").replace("-", "_")
        if key in ("nuts", "nut"):
            out.update(["tree_nut", "peanut"])
        else:
            out.add(aliases.get(key, key))
    if out - {"peanut", "dairy", "soy", "tree_nut", "gluten", "egg", "shellfish"}:
        raise ValueError("Unsupported allergen. Check the supported list.")
    return sorted(out)


class Model(BaseModel):
    model_config = ConfigDict(extra="forbid")


class Profile(Model):
    diet: Diet
    city: str
    budget: int = Field(500, gt=0, le=100000)
    allergens: list[str] = []
    address: str = Field("City centre", min_length=1, max_length=200)
    lat: float | None = Field(None, ge=-90, le=90)
    lng: float | None = Field(None, ge=-180, le=180)

    @field_validator("city")
    @classmethod
    def city_name(cls, v):
        v = v.strip().title().replace("Bangalore", "Bengaluru")
        if v not in centers:
            raise ValueError("Unsupported city")
        return v

    @field_validator("allergens")
    @classmethod
    def allergens_list(cls, v):
        return normalize(v)

    @model_validator(mode="after")
    def coords(self):
        if (self.lat is None) != (self.lng is None):
            raise ValueError("Supply both coordinates")
        return self


dbpath = os.getenv("DB", "twiggy.db")
uid = ContextVar("uid")


@contextmanager
def transaction():
    db = sqlite3.connect(dbpath, isolation_level=None)
    try:
        db.execute("PRAGMA foreign_keys=ON")
        db.execute("BEGIN IMMEDIATE")
        yield db
        db.commit()
    finally:
        db.close()


def initialize():
    with transaction() as db:
        db.executescript("""
     CREATE TABLE IF NOT EXISTS users(id INTEGER PRIMARY KEY,email TEXT UNIQUE,password TEXT,profile TEXT NOT NULL,cart TEXT DEFAULT '{}',ticket TEXT,dialog TEXT DEFAULT '{}');
     CREATE TABLE IF NOT EXISTS sessions(hash TEXT PRIMARY KEY,user INTEGER REFERENCES users,expires REAL);
     CREATE TABLE IF NOT EXISTS orders(id TEXT PRIMARY KEY,user INTEGER REFERENCES users,receipt TEXT,created REAL,cancelled INTEGER DEFAULT 0);
     CREATE TABLE IF NOT EXISTS extras(user INTEGER REFERENCES users, name TEXT, value TEXT, PRIMARY KEY(user,name));
     CREATE INDEX IF NOT EXISTS history ON orders(user,created);
     """)


initialize()


def digest(s):
    return hashlib.sha256(s.encode()).hexdigest()


def issue(db, user):
    token = secrets.token_urlsafe(32)
    db.execute(
        "insert into sessions values(?,?,?)", (digest(token), user, time.time() + 86400)
    )
    return {"token": token}


def read(db, key):
    assert key in ("profile", "cart", "ticket", "dialog")
    return json.loads(
        db.execute(f"select {key} from users where id=?", (uid.get(),)).fetchone()[0]
        or "{}"
    )


def write(db, **fields):
    for k, v in fields.items():
        assert k in ("profile", "cart", "ticket", "dialog")
        db.execute(f"update users set {k}=? where id=?", (json.dumps(v), uid.get()))


def allowed(d, diet):
    return {
        "jain": d["jain_friendly"] and d["veg_type"] == "veg",
        "veg": d["veg_type"] == "veg",
        "eggetarian": d["veg_type"] != "nonveg",
        "nonveg": True,
    }[diet]


def risks(d):
    a = set(d["allergens"])
    name = d["name"].lower()
    for term, key in [
        ("paneer", "dairy"),
        ("prawn", "shellfish"),
        ("crab", "shellfish"),
        ("peanut", "peanut"),
        ("egg ", "egg"),
    ]:
        if term in name:
            a.add(key)
    if d["veg_type"] == "egg":
        a.add("egg")
    return a


def distance(r, p):
    lat, lng = centers[p["city"]] if p["lat"] is None else (p["lat"], p["lng"])
    a, b, c, e = map(math.radians, [lat, lng, r["lat"], r["lng"]])
    return 12742 * math.asin(
        min(
            1,
            math.sqrt(
                math.sin((a - c) / 2) ** 2
                + math.cos(a) * math.cos(c) * math.sin((b - e) / 2) ** 2
            ),
        )
    )


def validate(d, p):
    if not d:
        raise ValueError("Unknown dish")
    r = restaurants[d["restaurant_id"]]
    if r["city"] != p["city"]:
        raise ValueError("Outside delivery city")
    if not r["is_open"]:
        raise ValueError("Restaurant closed")
    if not allowed(d, p["diet"]):
        raise ValueError("Diet conflict")
    if risks(d).intersection(p["allergens"]):
        raise ValueError("Allergen conflict")
    return dict(
        d,
        allergens=sorted(risks(d)),
        eta_minutes=d["prep_minutes"] + math.ceil(distance(r, p) * 2.5),
        restaurant=r["name"],
    )


class Dish(Model):
    id: str
    restaurant_id: str
    restaurant: str
    name: str
    price: int
    rating: float
    allergens: list[str]
    veg_type: str
    jain_friendly: bool
    spice_level: int
    prep_minutes: int
    eta_minutes: int


class Match(Model):
    id: str
    name: str
    cuisine: str
    rating: float
    city: str
    is_open: bool
    distance_km: float
    eta_minutes: int
    dishes: list[Dish]


class Results(Model):
    restaurants: list[Match]


class Menu(Model):
    restaurant_id: str
    is_open: bool
    dishes: list[Dish]


def search_restaurants(
    query: str = "",
    cuisine: str = "",
    veg: bool = False,
    max_price: int | None = None,
    min_rating: float = 0,
    max_eta: int | None = None,
    min_spice: int = 1,
    max_spice: int = 5,
    diet: Diet | None = None,
    exclude_allergens: list[str] = [],
    restaurant_id: str = "",
    city: str = "",
) -> Results:
    """Find open local restaurants with compatible dishes. Prices in INR per item, ETA in minutes, spice 1–5. Profile always enforced."""
    with transaction() as db:
        p = read(db, "profile")
    blocked = set(normalize(exclude_allergens))
    groups = {}
    for d in dishes.values():
        r = restaurants[d["restaurant_id"]]
        if (
            r["city"] != p["city"]
            or (city and city.lower() != r["city"].lower())
            or (restaurant_id and restaurant_id != r["id"])
        ):
            continue
        if cuisine.lower() not in r["cuisine"].lower() or r["rating"] < min_rating:
            continue
        if not all(
            w in (d["name"] + " " + r["name"] + " " + r["cuisine"]).lower()
            for w in query.lower().split()
        ):
            continue
        if (
            (veg and d["veg_type"] != "veg")
            or (diet and not allowed(d, diet))
            or risks(d) & blocked
        ):
            continue
        if (max_price is not None and d["price"] > max_price) or not min_spice <= d[
            "spice_level"
        ] <= max_spice:
            continue
        try:
            item = validate(d, p)
        except ValueError:
            continue
        if max_eta is None or item["eta_minutes"] <= max_eta:
            groups.setdefault(r["id"], []).append(item)
    out = []
    for key, items in groups.items():
        r = restaurants[key]
        out.append(
            Match(
                **{
                    k: r[k]
                    for k in ["id", "name", "cuisine", "rating", "city", "is_open"]
                },
                distance_km=round(distance(r, p), 2),
                eta_minutes=min(x["eta_minutes"] for x in items),
                dishes=items,
            )
        )
    return Results(restaurants=sorted(out, key=lambda x: -x.rating))


def get_menu(restaurant_id: str) -> Menu:
    """List orderable dishes for the signed-in profile."""
    if restaurant_id not in restaurants:
        raise ValueError("Unknown restaurant")
    result = search_restaurants(restaurant_id=restaurant_id).restaurants
    return Menu(
        restaurant_id=restaurant_id,
        is_open=restaurants[restaurant_id]["is_open"],
        dishes=result[0].dishes if result else [],
    )


class Line(Dish):
    quantity: int


def extra(db, name, default=None):
    row = db.execute(
        "SELECT value FROM extras WHERE user=? AND name=?", (uid.get(), name)
    ).fetchone()
    return json.loads(row[0]) if row else default


def store(db, name, value):
    db.execute(
        "INSERT OR REPLACE INTO extras VALUES(?,?,?)",
        (uid.get(), name, json.dumps(value)),
    )


OFFERS = {
    "GENIE15": {"minimum": 250, "percent": 15, "maximum": 100},
    "FEAST150": {"minimum": 799, "percent": 100, "maximum": 150},
}


def savings(code, subtotal):
    rule = OFFERS.get(code)
    if not rule or subtotal < rule["minimum"]:
        return 0
    return min(rule["maximum"], subtotal * rule["percent"] // 100)


class Delivery(Model):
    coupon: Literal["", "GENIE15", "FEAST150"] = ""
    instructions: str = Field("", max_length=140)
    handoff: Literal["Meet at door", "Leave at door", "Meet at gate"] = "Meet at door"
    payment: Literal["Cash on delivery", "UPI on delivery"] = "Cash on delivery"
    cutlery: bool = False


class Cart(Model):
    subtotal: int = 0
    discount: int = 0
    delivery: Delivery = Field(default_factory=Delivery)
    items: list[Line]
    total: int
    eta_minutes: int
    budget: int
    over_budget: bool
    address: str
    city: str


def snapshot(db, cart=None):
    p = read(db, "profile")
    if cart is None:
        cart = read(db, "cart")
    lines = [Line(**validate(dishes.get(k), p), quantity=q) for k, q in cart.items()]
    if len({x.restaurant_id for x in lines}) > 1:
        raise ValueError("One restaurant per cart. Clear the cart before switching.")
    subtotal = sum(x.price * x.quantity for x in lines)
    delivery = Delivery.model_validate(extra(db, "delivery", {}))
    discount = savings(delivery.coupon, subtotal)
    total = subtotal - discount
    return Cart(
        subtotal=subtotal,
        discount=discount,
        delivery=delivery,
        items=lines,
        total=total,
        eta_minutes=max((x.eta_minutes for x in lines), default=0),
        budget=p["budget"],
        over_budget=total > p["budget"],
        address=p["address"],
        city=p["city"],
    )


def enforce(cart, rules):
    if not cart.items:
        return
    if "cap" in rules and cart.total > rules["cap"]:
        raise ValueError(
            f"Above the ₹{rules['cap']} cart limit. Clear cart to start a new request."
        )
    if "max_eta" in rules and cart.eta_minutes > rules["max_eta"]:
        raise ValueError("That would exceed your delivery time limit.")
    for line in cart.items:
        dish = dishes[line.id]
        if (
            rules.get("veg")
            and not allowed(dish, "veg")
            or "diet" in rules
            and not allowed(dish, rules["diet"])
        ):
            raise ValueError("That conflicts with the requested diet.")
        if risks(dish).intersection(normalize(rules.get("exclude_allergens", []))):
            raise ValueError("That conflicts with an ingredient you excluded.")


def add_to_cart(
    dish_id: str,
    quantity: int = 1,
    mode: Literal["add", "set", "swap", "clear", "switch"] = "add",
    replace_id: str = "",
) -> Cart:
    """Increment quantity, set absolute quantity (0 removes), swap replace_id atomically, clear (dish_id=''), or switch after explicit approval of a pending replacement."""
    with transaction() as db:
        cart = read(db, "cart")
        dialog = read(db, "dialog")
        if mode == "switch":
            proposal = dialog.get("switch", {})
            if (
                not proposal
                or proposal["expires"] <= time.time()
                or proposal["cart"] != cart
                or proposal["id"] != dish_id
                or proposal["quantity"] != quantity
                or not 1 <= quantity <= 100
            ):
                raise ValueError("Cart change expired. Select your dish again.")
            cart = {dish_id: quantity}
        elif mode == "clear":
            cart = {}
        else:
            if mode == "swap":
                if replace_id not in cart:
                    raise ValueError("Missing original item")
                del cart[replace_id]
            if mode == "set" and quantity == 0:
                cart.pop(dish_id, None)
            else:
                if quantity < 1:
                    raise ValueError("Positive quantity required")
                cart[dish_id] = quantity + (
                    0 if mode == "set" else cart.get(dish_id, 0)
                )
                if cart[dish_id] > 100:
                    raise ValueError("Maximum 100 per dish")
        if not cart or mode == "switch":
            store(db, "delivery", {})
        result = snapshot(db, cart)
        rules = dialog.get("limits", {}) if cart else {}
        if mode == "switch":
            rules = proposal["limits"]
        enforce(result, rules)
        write(db, cart=cart, ticket={}, dialog={"limits": rules})
        return result


def view_cart() -> Cart:
    """Show current prices, delivery and budget."""
    with transaction() as db:
        return snapshot(db)


class Preview(Cart):
    confirmation_id: str
    expires_at: float
    requires_extra_confirmation: bool


def preview_order() -> Preview:
    """Get a single-use 5-minute ticket. Show total and wait for explicit consent."""
    with transaction() as db:
        c = snapshot(db)
        if not c.items:
            raise ValueError("Empty cart")
        enforce(c, read(db, "dialog").get("limits", {}))
        token = secrets.token_urlsafe(24)
        expires = time.time() + 300
        write(
            db,
            ticket=dict(
                hash=digest(token), expires=expires, cart=c.model_dump(), stage=1
            ),
        )
        return Preview(
            **c.model_dump(),
            confirmation_id=token,
            expires_at=expires,
            requires_extra_confirmation=c.subtotal > 2000 or c.over_budget,
        )


class Order(Model):
    order_id: str
    status: str
    cart: Cart
    confirmation_id: str | None = None


def place_order(confirmation_id: str) -> Order:
    """Use only after consent. If CONFIRM_AGAIN, ask again and use the NEW id after a second yes."""
    with transaction() as db:
        t = read(db, "ticket")
        if (
            not t
            or not secrets.compare_digest(t["hash"], digest(confirmation_id))
            or t["expires"] <= time.time()
        ):
            raise ValueError("Invalid or expired confirmation. Preview again.")
        c = snapshot(db)
        if t["cart"] != c.model_dump():
            raise ValueError("Cart changed")
        if (c.subtotal > 2000 or c.over_budget) and t["stage"] == 1:
            token = secrets.token_urlsafe(24)
            write(db, ticket=dict(t, hash=digest(token), stage=2))
            return Order(
                order_id="", status="CONFIRM_AGAIN", cart=c, confirmation_id=token
            )
        key = secrets.token_hex(8)
        db.execute(
            "insert into orders values(?,?,?,?,0)",
            (key, uid.get(), c.model_dump_json(), time.time()),
        )
        write(db, cart={}, ticket={}, dialog={})
        store(db, "delivery", {})
        return Order(order_id=key, status="PLACED", cart=c)


states = ["PLACED", "ACCEPTED", "PREPARING", "OUT_FOR_DELIVERY", "DELIVERED"]


def lookup(db, key):
    row = db.execute(
        'select id,receipt,created,cancelled from orders where user=? and (?="" or id=?) order by created desc limit 1',
        (uid.get(), key, key),
    ).fetchone()
    if not row:
        raise ValueError("Order not found")
    key, cart, start, cancelled = row
    return Order(
        order_id=key,
        cart=Cart.model_validate_json(cart),
        status="CANCELLED"
        if cancelled
        else states[max(0, min(4, int((time.time() - start) / 15)))],
    )


def rate_meal(order_id: str, stars: int):
    """Store the owner's private feedback separately from their immutable receipt."""
    if not order_id or not 1 <= stars <= 5:
        raise ValueError("Choose a delivered order and a rating from 1 to 5.")
    with transaction() as db:
        if lookup(db, order_id).status != "DELIVERED":
            raise ValueError("You can rate the meal after delivery.")
        store(db, "rating/" + order_id, stars)
        return {"stars": stars}


def track_order(order_id: str = "") -> Order:
    """Track your order. Omit id for latest."""
    with transaction() as db:
        return lookup(db, order_id)


def cancel_order(order_id: str) -> Order:
    """Cancel before dispatch."""
    with transaction() as db:
        order = lookup(db, order_id)
        if order.status in states[3:]:
            raise ValueError("Too late to cancel")
        db.execute(
            "update orders set cancelled=1 where id=? and user=?", (order_id, uid.get())
        )
        return lookup(db, order_id)


tools = [
    search_restaurants,
    get_menu,
    add_to_cart,
    view_cart,
    preview_order,
    place_order,
    track_order,
    cancel_order,
]
