import asyncio
import hashlib
import hmac
import inspect
import json
import os
import secrets
import time
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import FileResponse, JSONResponse, StreamingResponse
from fastapi.staticfiles import StaticFiles
from mcp.server.fastmcp import FastMCP
from mcp.server.transport_security import TransportSecuritySettings
from pydantic import Field, create_model

import commerce as c
import planner
import storage
from genie import converse

local_hosts = ["localhost:*", "127.0.0.1:*", "localhost", "127.0.0.1"]
public_hosts = [
    h.strip()
    for h in (
        os.getenv("PUBLIC_HOST", "").split(",")
        + [os.getenv("RENDER_EXTERNAL_HOSTNAME", "")]
    )
    if h.strip()
]
server = FastMCP(
    "Twiggy",
    stateless_http=True,
    json_response=True,
    transport_security=TransportSecuritySettings(
        enable_dns_rebinding_protection=True,
        allowed_hosts=local_hosts + public_hosts,
        allowed_origins=["http://" + h for h in local_hosts]
        + ["https://" + h for h in public_hosts],
    ),
)
for tool in c.tools:
    server.add_tool(tool)
transport = server.streamable_http_app()


@asynccontextmanager
async def lifespan(app):
    async with server.session_manager.run():
        yield


app = FastAPI(lifespan=lifespan)


def authenticate(token):
    with c.transaction() as db:
        return db.execute(
            'select "user" from sessions where hash=? and expires>?',
            (c.digest(token), time.time()),
        ).fetchone()


class Identity:
    def __init__(self, app):
        self.app = app

    async def __call__(self, scope, receive, send):
        if scope["type"] == "http":
            path = scope["path"]
            if path.startswith("/mcp") or (
                path.startswith("/api/")
                and path not in ("/api/signup", "/api/login", "/api/eval/token")
            ):
                auth = Request(scope).headers.get("authorization", "")
                row = (
                    await asyncio.to_thread(authenticate, auth[7:])
                    if auth.startswith("Bearer ")
                    else None
                )
                if not row:
                    return await JSONResponse(
                        {"detail": "Bearer token required"},
                        401,
                        headers={"WWW-Authenticate": "Bearer"},
                    )(scope, receive, send)
                reset = c.uid.set(row[0])
                try:
                    return await self.app(scope, receive, send)
                finally:
                    c.uid.reset(reset)
        await self.app(scope, receive, send)


app.add_middleware(Identity)


@app.exception_handler(ValueError)
async def invalid(req, exc):
    return JSONResponse({"detail": str(exc)}, 400)


class Login(c.Model):
    email: str = Field(min_length=4, max_length=180, pattern=r"^[^@\s]+@[^@\s]+$")
    password: str = Field(min_length=8, max_length=128)


class Signup(Login):
    profile: c.Profile


def password(s, salt):
    return hashlib.scrypt(s.encode(), salt=salt.encode(), n=16384, r=8, p=1).hex()


@app.post("/api/eval/token")
def fresh(profile: c.Profile):
    with c.transaction() as db:
        return c.issue(
            db,
            db.execute(
                "insert into users(profile) values(?) RETURNING id",
                (profile.model_dump_json(),),
            ).fetchone()[0],
        )


@app.post("/api/signup")
def signup(data: Signup):
    salt = secrets.token_hex(16)
    pw = salt + ":" + password(data.password, salt)
    with c.transaction() as db:
        try:
            key = db.execute(
                "insert into users(email,password,profile) values(?,?,?) RETURNING id",
                (data.email.lower(), pw, data.profile.model_dump_json()),
            ).fetchone()[0]
        except storage.duplicate_errors:
            raise HTTPException(409, "Email already registered")
        return c.issue(db, key)


@app.post("/api/login")
def login(data: Login):
    with c.transaction() as db:
        row = db.execute(
            "select id,password from users where email=?", (data.email.lower(),)
        ).fetchone()
    salt, pw = row[1].split(":") if row else ("0", "")
    if not hmac.compare_digest(password(data.password, salt), pw) or not row:
        raise HTTPException(401, "Invalid credentials")
    with c.transaction() as db:
        return c.issue(db, row[0])


@app.post("/api/logout")
def logout(request: Request):
    with c.transaction() as db:
        db.execute(
            "delete from sessions where hash=?",
            (c.digest(request.headers["authorization"][7:]),),
        )
    return {}


@app.get("/api/features")
def features():
    return {
        "smart": bool(planner.provider()),
        "provider": planner.provider(),
        "storage": "postgresql" if storage.pool is not None else "sqlite",
    }


@app.get("/api/profile")
def profile():
    with c.transaction() as db:
        return c.read(db, "profile")


@app.put("/api/profile")
def update(profile: c.Profile):
    with c.transaction() as db:
        c.write(db, profile=profile.model_dump(), ticket={}, cart={}, dialog={})
        c.store(db, "delivery", {})
    return profile


def register(tool):
    sig = inspect.signature(tool)
    body = create_model(
        tool.__name__ + "_body",
        __base__=c.Model,
        **{
            name: (
                p.annotation,
                ... if p.default is inspect.Parameter.empty else p.default,
            )
            for name, p in sig.parameters.items()
        },
    )

    def endpoint(payload: body):
        return tool(**payload.model_dump())

    app.add_api_route(
        "/api/" + tool.__name__,
        endpoint,
        methods=["POST"],
        response_model=sig.return_annotation,
        name=tool.__name__,
    )


for tool in c.tools:
    register(tool)


class Address(c.Model):
    label: str = Field(min_length=1, max_length=24)
    address: str = Field(min_length=1, max_length=200)
    lat: float | None = None
    lng: float | None = None


def invalidate(db):
    c.write(db, ticket={}, dialog={"limits": c.read(db, "dialog").get("limits", {})})


@app.get("/api/preferences")
def preferences():
    with c.transaction() as db:
        city = c.read(db, "profile")["city"]
        return {
            "offers": c.OFFERS,
            "saved": c.extra(db, "saved", []),
            "addresses": c.extra(db, "addresses/" + city, []),
        }


@app.put("/api/favourite/{dish_id}")
def favourite(dish_id: str):
    if dish_id not in c.dishes:
        raise ValueError("Unknown dish")
    with c.transaction() as db:
        saved = set(c.extra(db, "saved", []))
        saved.symmetric_difference_update({dish_id})
        c.store(db, "saved", sorted(saved))
        return sorted(saved)


@app.put("/api/address")
def address(data: Address):
    label, street = data.label.strip(), data.address.strip()
    if not label or not street:
        raise ValueError("Enter a label and address.")
    with c.transaction() as db:
        current = c.read(db, "profile")
        key = "addresses/" + current["city"]
        book = [a for a in c.extra(db, key, []) if a["label"].lower() != label.lower()]
        if len(book) >= 8:
            raise ValueError("Remove an address before saving another.")
        current.update(address=street, lat=data.lat, lng=data.lng)
        updated = c.Profile.model_validate(current)
        c.write(db, profile=updated.model_dump())
        result = c.snapshot(db)
        c.enforce(result, c.read(db, "dialog").get("limits", {}))
        c.store(db, key, [dict(data.model_dump(), label=label, address=street)] + book)
        invalidate(db)
        return result


@app.delete("/api/address")
def forget_address(label: str):
    with c.transaction() as db:
        key = "addresses/" + c.read(db, "profile")["city"]
        c.store(db, key, [a for a in c.extra(db, key, []) if a["label"] != label])
        return {}


@app.put("/api/delivery")
def delivery(data: c.Delivery):
    with c.transaction() as db:
        c.store(db, "delivery", data.model_dump())
        result = c.snapshot(db)
        if data.coupon and not result.discount:
            raise ValueError(
                "Add items worth at least ₹"
                + str(c.OFFERS[data.coupon]["minimum"])
                + " to use this code."
            )
        c.enforce(result, c.read(db, "dialog").get("limits", {}))
        invalidate(db)
        return result


class Rating(c.Model):
    stars: int = Field(ge=1, le=5, strict=True)


@app.put("/api/orders/{order_id}/rating")
def rate_order(order_id: str, data: Rating):
    return c.rate_meal(order_id, data.stars)


@app.get("/api/orders")
def history():
    with c.transaction() as db:
        keys = db.execute(
            'SELECT id,created FROM orders WHERE "user"=? ORDER BY created DESC LIMIT 25',
            (c.uid.get(),),
        ).fetchall()
        return [
            dict(
                c.lookup(db, k).model_dump(),
                created=created,
                stars=c.extra(db, "rating/" + k, 0),
            )
            for k, created in keys
        ]


class Message(c.Model):
    review: str | None = Field(None, max_length=64)
    smart: bool = False
    text: str = Field(min_length=1, max_length=600)


locks = [asyncio.Lock() for _ in range(64)]


@app.post("/api/chat")
async def chat(body: Message, request: Request):
    async def stream():
        async with locks[c.uid.get() % 64]:
            async for event in converse(
                body.text, request.headers["authorization"], body.review, body.smart
            ):
                yield json.dumps(event, ensure_ascii=False) + "\n"
                if "delta" in event:
                    await asyncio.sleep(0.006)

    return StreamingResponse(
        stream(), media_type="application/x-ndjson", headers={"X-Accel-Buffering": "no"}
    )


@app.get("/api/events/{key}")
async def events(key: str):
    async def stream():
        last = ""
        while True:
            try:
                status = (await asyncio.to_thread(c.track_order, key)).status
            except ValueError:
                return
            if status != last:
                yield "data: " + status + "\n\n"
            last = status
            if status in ("DELIVERED", "CANCELLED"):
                return
            await asyncio.sleep(1)

    return StreamingResponse(
        stream(), media_type="text/event-stream", headers={"X-Accel-Buffering": "no"}
    )


web = Path(__file__).parent / "web"


@app.get("/healthz", include_in_schema=False)
def health():
    # Process liveness only. Initialization checks the DB before serving requests.
    return {"status": "ok", "restaurants": len(c.restaurants), "dishes": len(c.dishes)}


@app.get("/")
def index():
    return FileResponse(web / "index.html", headers={"Cache-Control": "no-store"})


app.mount("/web", StaticFiles(directory=web))
app.mount("/", transport)
