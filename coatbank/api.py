import json
import os
import secrets
import time
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import Depends, FastAPI, Header, HTTPException, Request, Response
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles
from mangum import Mangum
from pydantic import Field

from . import intake, store
from .custody import propose
from .domain import POINTS, Action, Confirm, Input, apply
from .planning import Inquiry, advice, shortages

sessions = {}
db = None


@asynccontextmanager
async def lifespan(app):
    global db
    if db is None:
        db = store.client()
        if store.LOCAL:
            store.bootstrap(db)
    yield


app = FastAPI(lifespan=lifespan, docs_url=None, redoc_url=None, openapi_url=None)
handler = Mangum(app)


@app.exception_handler(RequestValidationError)
def invalid(request, exc):
    return JSONResponse(
        {"detail": "Check the tag, sizes and required fields."}, status_code=422
    )


@app.get("/api/config")
def config():
    return dict(local=store.LOCAL, points=list(POINTS))


if store.LOCAL:

    @app.post("/api/session")
    def session(req: Request, volunteer: int = 0):
        if volunteer not in (0, 1) or req.url.hostname not in (
            "localhost",
            "127.0.0.1",
            "testserver",
        ):
            raise HTTPException(403)
        now = time.time()
        for k, (_, expiry) in list(sessions.items()):
            if expiry < now:
                sessions.pop(k, None)
        token = secrets.token_urlsafe()
        sessions[token] = (f"demo{volunteer}", now + 3600)
        return dict(token=token)


def access(name: str, req: Request, authorization: str = Header("")):
    if name not in store.NAMES or (name == "rescue" and not store.LOCAL):
        raise HTTPException(404)
    if store.LOCAL:
        actor, expires = sessions.get(authorization.removeprefix("Bearer "), (None, 0))
        if time.time() >= expires:
            raise HTTPException(401, "Session expired.")
    else:
        claims = (
            req.scope.get("aws.event", {})
            .get("requestContext", {})
            .get("authorizer", {})
            .get("jwt", {})
            .get("claims", {})
        )
        actor = claims.get("sub")
        if not actor:
            raise HTTPException(401, "Sign in again.")
        # A malformed string here would make "in" test substrings, not drive IDs.
        try:
            scopes = json.loads(os.getenv("COATBANK_ACCESS", "{}"))
        except ValueError:
            scopes = {}
        grants = scopes.get(actor) if isinstance(scopes, dict) else None
        if not isinstance(grants, list) or name not in grants:
            raise HTTPException(403, "Drive access required.")
    return store.digest(actor)


@app.get("/api/{name}")
def state(name: str, actor=Depends(access)):
    d = store.read(db, name)
    return dict(
        **store.public(d),
        summary=intake.summary(d),
        shortages=shortages(d),
        estimated_bytes=store.estimate(store.record(name, d)),
    )


@app.post("/api/{name}/route")
def route(name: str, body: Confirm, actor=Depends(access)):
    if not store.LOCAL or name != "rescue":
        raise HTTPException(403)
    return dict(offer=propose(store.read(db, name), actor, body.version))


@app.post("/api/{name}/advice")
def recommend(name: str, body: Inquiry, actor=Depends(access)):
    return advice(store.read(db, name), body)


class Message(Input):
    message: str = Field(min_length=1, max_length=200)


@app.post("/api/{name}/parse")
def draft(name: str, body: Message, actor=Depends(access)):
    return intake.parse(body.message)


@app.post("/api/{name}/preview")
def preview(name: str, body: Action, actor=Depends(access)):
    if body.op not in ("donate", "escalate", "request"):
        raise HTTPException(422)
    d = store.read(db, name)
    return store.public(apply(name, d, body, actor, store.cached(name, d))[0])


@app.post("/api/{name}/save")
def save(
    name: str,
    body: Action,
    response: Response,
    actor=Depends(access),
    idempotency_key: str = Header(min_length=1, max_length=100),
):
    if body.op == "reset" and (not store.LOCAL or name == "fresh"):
        raise HTTPException(403, "Only local samples can reset.")
    out = intake.dispatch(
        body, lambda m: store.mutate(db, name, actor, idempotency_key, m)
    )
    response.headers["X-CoatBank-Replay"] = str(out["replay"]).lower()
    return out


static = Path(__file__).parent / "dist"
if static.is_dir():
    app.mount("/", StaticFiles(directory=static, html=True))
