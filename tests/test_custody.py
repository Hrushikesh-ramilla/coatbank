"""Behaviour under actual conditional updates in disposable local drives."""

import os
import uuid
import time

os.environ.update(COATBANK_LOCAL="1", COATBANK_TABLE="CoatBankTests")
from fastapi.testclient import TestClient
from coatbank import policy, api, store
from coatbank.domain import validate, sample, Move
from coatbank.roles import VOL, HUB, CARRIER, receiver
from coatbank.inventory import inventory
from tests.test_store import create, status
import pytest


@pytest.fixture(scope="module")
def db():
    assert store.LOCAL and store.TABLE == "CoatBankTests"
    client = store.client()
    store.bootstrap(client, ())
    return client


def scenario(db):
    name = create(db, "fresh")

    def read():
        return store.read(db, name)

    def send(op, actor=VOL, key=None, **body):
        if op != "claim":
            body.setdefault("version", read()["version"])
        m = validate.validate_python(dict(op=op, **body))
        return store.mutate(db, name, actor, key or uuid.uuid4().hex, m)

    return name, read, send


def test_two_stops_and_twenty(db):
    name, read, send = scenario(db)
    for slot, point, n in [
        ("SUN", "Yamuna Shelter", 20),
        ("MIST", "Nizamuddin Shelter", 2),
    ]:
        send("request", slot=slot, count=n, preferred="M", point=point)
        tags = [slot + str(i) for i in range(n)]
        send("bundle", items=dict.fromkeys(tags, "M"), point="Kashmere Gate")
        for i, tag in enumerate(tags):
            actor = [VOL, CARRIER][i % 2]
            send("claim", actor, tag=tag, slot=read()["j"][tag]["slot"])
            send("pickup", actor, tag=tag, lease=read()["j"][tag]["lease"])
    send("need", HUB, slot="SUN", count=8)
    d = read()
    assert len(d["change"]["kept"]) == 8 and len(d["change"]["surplus"]) == 12
    assert inventory(d)["carried"] == 22
    assert len({d["j"][k]["actor"] for k in d["change"]["surplus"]}) == 2
    send("need", HUB, slot="MIST", count=1)
    send("need", HUB, slot="SUN", count=9)
    assert sum(j["status"] == "DIVERTED" for j in read()["j"].values()) == 13
    assert len(read()["r"]) == 10
    assert len(read()["stock"]) == 22


def test_report_dispute_and_replay(db):
    _, read, send = scenario(db)
    point = "Civil Lines"
    desk = receiver(point)
    send("request", slot="N", count=4, preferred="S", point=point)
    send("bundle", items=dict.fromkeys(["X", "Y", "Z"], "S"), point="Kashmere Gate")
    j = read()["j"]["X"]
    send("claim", tag="X", slot=j["slot"])
    lease = read()["j"]["X"]["lease"]
    status(403, send, "pickup", CARRIER, tag="X", lease=lease)
    send("pickup", tag="X", lease=lease)
    send("need", HUB, slot="N", count=1)
    assert read()["j"]["X"]["status"] == "IN_TRANSIT"
    assert len(read()["change"]["released"]) == 2
    rev = read()["version"]
    send("report", key="once", tag="X", tags=["X"])
    public = store.public(read())
    assert all(
        "sent" not in r and "received" not in r for r in public["reports"].values()
    )
    status(403, send, "report", receiver("Yamuna Shelter"), tag="X", tags=["X"])
    status(409, send, "report", tag="X", tags=["X"])
    send("report", desk, tag="X", tags=["Y"])
    assert inventory(read())["delivered"] == 0
    assert next(iter(read()["reports"].values()))["mismatch"]
    status(409, send, "need", HUB, slot="N", count=0)
    send("reconcile", HUB, tag="X")
    send("report", desk, tag="X", tags=["X"])
    send("report", tag="X", tags=["X"])
    assert inventory(read())["delivered"] == 1
    after = read()
    assert send("report", key="once", tag="X", tags=["X"], version=rev)["replay"]
    status(409, send, "need", HUB, slot="N", count=0)
    assert read() == after


def test_lease_race(db, monkeypatch):
    name, read, send = scenario(db)
    send("request", slot="P", point="Civil Lines", preferred="S")
    send("donate", tag="TAG", size="S", point="Kashmere Gate")
    send("claim", tag="TAG", slot="P")
    old = read()["j"]["TAG"]
    with monkeypatch.context() as mp:
        mp.setattr(time, "time", lambda: old["until"] + 1)
        status(409, send, "pickup", tag="TAG", lease=old["lease"])
        assert store.current(db, name)["j"]["TAG"]["status"] == "PLANNED"
    send("claim", CARRIER, tag="TAG", slot="P")
    lease = read()["j"]["TAG"]["lease"]
    status(409, send, "expire", "clock", tag="TAG", lease=old["lease"])
    send("pickup", CARRIER, tag="TAG", lease=lease)
    status(409, send, "expire", "clock", tag="TAG", lease=lease)
    assert inventory(read())["carried"] == 1


def test_isolation_and_policy(db, monkeypatch):
    with TestClient(api.app) as client:
        token = client.post("/api/session?drive=fresh").json()["token"]
        assert (
            client.get(
                "/api/delhi", headers={"Authorization": "Bearer " + token}
            ).status_code
            == 403
        )
        h = {"Authorization": "Bearer " + token}
        before = client.get("/api/fresh", headers=h).json()
        r = client.post(
            "/api/fresh/save",
            headers={**h, "Idempotency-Key": "unconfirmed"},
            json=dict(
                op="donate",
                version=before["version"],
                size="M",
                tag="NO-WRITE",
                point="Civil Lines",
            ),
        )
        assert r.status_code == 403
        from tests.messages import evaluate

        assert evaluate() == (8, 12, 0)
        import json
        from pathlib import Path

        for text, target in json.loads(Path("tests/messages.json").read_text()):
            response = client.post(
                "/api/fresh/parse", headers=h, json={"message": text}
            )
            assert response.status_code == (200 if target else 422)
        after = client.get("/api/fresh", headers=h).json()
        assert (
            after["transactions"] == before["transactions"]
            and after["version"] == before["version"]
        )
    d = sample("three")
    m = Move(op="claim", tag="CB-001", slot="A")
    status(403, policy.evaluate, VOL, "three", m, d, False)
    if policy.CEDAR:
        monkeypatch.setattr(
            policy,
            "policies",
            policy.cedarpy.PolicySet.from_str(
                "permit(principal,action,resource); permit(principal,action,resource) when {context.missing};"
            ),
        )
        status(503, policy.evaluate, VOL, "three", m, d)
