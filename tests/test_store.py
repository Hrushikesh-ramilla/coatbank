import os

os.environ.update(COATBANK_LOCAL="1", COATBANK_TABLE="CoatBankTests")
import threading
import time
import uuid
from concurrent.futures import ThreadPoolExecutor
from statistics import median

import pytest
from botocore.exceptions import ClientError, ReadTimeoutError
from fastapi import HTTPException
from fastapi.testclient import TestClient

from coatbank import api, intake
from coatbank.roles import VOL
from coatbank import store as s
from coatbank.domain import Donate, Move, jacket, request, sample


@pytest.fixture(scope="module")
def db():
    assert s.LOCAL and s.TABLE == "CoatBankTests"
    db = s.client()
    s.bootstrap(db, ())
    return db


def create(db, kind="three", data=None):
    name = uuid.uuid4().hex
    d = data or sample(kind)
    d.update(created_at=0, updated_at=0)
    db.put_item(
        TableName=s.TABLE,
        Item=s.record(name, d),
        ConditionExpression="attribute_not_exists(PK)",
    )
    return name


def donate(version=0, tag="X"):
    return Donate(
        op="donate", tag=tag, point="Kashmere Gate", size="L", version=version
    )


def move(i=1, op="claim"):
    return Move(op=op, tag=f"CB-{i:03}", slot=f"R{i:02}")


def status(code, fn, *args, **kwargs):
    with pytest.raises(HTTPException) as e:
        fn(*args, **kwargs)
    assert e.value.status_code == code
    return e.value


def test_replay(db):
    name = create(db)

    def send(actor, m, key="req-1"):
        return s.mutate(db, name, actor, key, m)

    with ThreadPoolExecutor(6) as pool:
        answers = list(pool.map(lambda _: send("A", donate()), range(6)))
    assert sum(not a["replay"] for a in answers) == 1
    independent = create(db)
    assert not s.mutate(db, independent, "A", "req-1", donate())["replay"]
    assert send("B", donate(1, "Y"))["result"]["version"] == 2
    assert send("A", donate())["result"]["version"] == 1
    status(422, send, "A", donate(0, "Y"))
    status(409, send, "A", donate(2), "new")
    rkey = s.key(name, "RECEIPT#" + s.digest([name, "A", "req-1"]))
    db.update_item(
        TableName=s.TABLE,
        Key=rkey,
        UpdateExpression="SET expires_at = :t",
        ExpressionAttributeValues={":t": {"N": str(int(time.time()) - 1)}},
    )
    status(409, send, "A", donate(2))
    assert send("A", donate(2, "Z"))["result"]["version"] == 3


def test_repeated_replay(db):
    name = create(db)
    intent = donate()
    original = s.mutate(db, name, "A", "repeat", intent)
    times = []
    for _ in range(40):
        start = time.perf_counter_ns()
        recovered = s.mutate(db, name, "A", "repeat", intent)
        times.append((time.perf_counter_ns() - start) / 1e6)
        assert recovered["replay"] and recovered["result"] == original["result"]
    saved = s.read(db, name)
    assert saved["version"] == saved["transactions"] == 1
    print(
        f"40 local receipt reads, median {median(times):.3f} ms, p95 {sorted(times)[37]:.3f} ms"
    )


@pytest.mark.parametrize("claim", [True, False])
def test_lost_response(db, monkeypatch, claim):
    name = create(db, "two")
    original = db.transact_write_items

    def lost(**kwargs):
        original(**kwargs)
        raise ReadTimeoutError(endpoint_url="local")

    monkeypatch.setattr(db, "transact_write_items", lost)
    intent = move() if claim else donate()
    answer = s.mutate(db, name, "a", "lost", intent)
    assert answer["replay"] and s.read(db, name)["version"] == 1
    assert s.mutate(db, name, "a", "lost", intent)["replay"]
    print("Dropped", intent.op, "reply recovered, version", s.read(db, name)["version"])


def test_frozen(db):
    name = create(db, "two")

    def send(m):
        return s.mutate(db, name, "a", uuid.uuid4().hex, m)

    bad = move().model_copy(update={"slot": "R02"})
    status(409, send, bad)
    send(move())
    status(409, send, bad.model_copy(update={"op": "deliver"}))
    assert status(409, send, move()).detail["alternative"]["tag"] == "CB-002"
    status(409, send, move(1, "deliver"))
    assert s.read(db, name)["version"] == 1


def test_guard(db, monkeypatch):
    name = create(db)
    monkeypatch.setattr(s, "LIMIT", 1600)
    status(413, s.mutate, db, name, "a", "req", donate())
    assert s.read(db, name)["version"] == 0
    status(413, s.estimate, {"body": {"S": "ज" * 120000}})


def test_atomic_and_absent_image(db, monkeypatch):
    name = create(db)
    original = db.transact_write_items
    txs = []

    def intercept(**kw):
        txs.append(kw)
        return original(**kw)

    monkeypatch.setattr(db, "transact_write_items", intercept)
    s.mutate(db, name, "A", "k", donate())
    tx = txs[0]["TransactItems"]
    put = tx[0]["Put"]
    vals = tx[1]["Update"]["ExpressionAttributeValues"]
    vals[":expected"]["N"] = "1"
    with pytest.raises(ClientError):
        original(TransactItems=tx)
    assert s.read(db, name)["version"] == 1
    put["Item"]["SK"]["S"] = "RECEIPT#absent"
    vals[":expected"]["N"] = "0"
    with pytest.raises(ClientError):
        original(TransactItems=tx)
    assert "Item" not in db.get_item(
        TableName=s.TABLE, Key=s.key(name, "RECEIPT#absent"), ConsistentRead=True
    )

    def missing(**kw):
        original(**kw)
        raise ClientError(
            {
                "Error": {"Code": "TransactionCanceledException"},
                "CancellationReasons": [{"Code": "ConditionalCheckFailed"}, {}],
            },
            "TransactWriteItems",
        )

    monkeypatch.setattr(db, "transact_write_items", missing)
    assert s.mutate(db, name, "B", "z", donate(1, "B"))["replay"]


def test_exhaustion(db, monkeypatch):
    name = create(db)
    tokens = set()

    def conflict(**kw):
        tokens.add(kw["ClientRequestToken"])
        raise ClientError(
            {
                "Error": {"Code": "TransactionCanceledException"},
                "CancellationReasons": [{}, {"Code": "TransactionConflict"}],
            },
            "TransactWriteItems",
        )

    monkeypatch.setattr(db, "transact_write_items", conflict)
    assert (
        status(503, s.mutate, db, name, "A", "key", donate()).headers["Retry-After"]
        == "1"
    )
    assert len(tokens) == 6 and s.read(db, name)["version"] == 0


@pytest.mark.parametrize("same", [True, False])
def test_race(db, same):
    n = 20 if same else 10
    d = sample("fresh")
    # Explicit eligible destinations for previously unassigned supply.
    for i in range(1, 2 if same else 11):
        d["j"][f"CB-{i:03}"] = jacket(str(i))
        d["r"][f"R{i:02}"] = request(str(i))
    name = create(db, data=d)
    deadline = time.monotonic() + 40
    gate = threading.Barrier(n)
    started = time.monotonic()

    def run(i):
        gate.wait(timeout=10)
        transient = 0
        while True:
            try:
                a = s.mutate(db, name, "actor" + str(i), str(i), move(1 if same else i))
                assert not a["replay"]
                return 200, transient, a["diagnostics"]["retries"]
            except HTTPException as e:
                if e.status_code == 503 and time.monotonic() < deadline:
                    transient += 1
                    continue
                assert e.status_code == 409
                return 409, transient, 0

    with ThreadPoolExecutor(n) as pool:
        outcomes = list(pool.map(run, range(1, n + 1)))
    ok = sum(o[0] == 200 for o in outcomes)
    saved = s.read(db, name)
    print(
        "Race",
        n,
        "commits",
        ok,
        "409",
        n - ok,
        "503",
        sum(o[1] for o in outcomes),
        "winner retries",
        sum(o[2] for o in outcomes),
    )
    owners = set(j["actor"] for j in saved["j"].values())
    assert len(owners) == ok
    print(
        "workers",
        n,
        "attempts",
        n + sum(o[1] for o in outcomes),
        "owners",
        len(owners),
        "elapsed_ms",
        round((time.monotonic() - started) * 1000, 1),
        "bytes",
        s.estimate(s.record(name, saved)),
    )
    assert ok == saved["version"] == (1 if same else 10)
    assert all(j["status"] == "RESERVED" for j in saved["j"].values())
    assert len({j["slot"] for j in saved["j"].values()}) == ok


def test_synchronized(db, monkeypatch):
    original = s.snapshot
    name = create(db, "two")
    gate = threading.Barrier(2)
    release = threading.Event()

    def sync(*args):
        rec, d = original(*args)
        if d["version"] == 0:
            gate.wait(timeout=8)
            if threading.current_thread().name.startswith("B"):
                assert release.wait(8)
        return rec, d

    monkeypatch.setattr(s, "snapshot", sync)
    with ThreadPoolExecutor(1, thread_name_prefix="B") as pool:
        b = pool.submit(s.mutate, db, name, "B", "b", move(2))
        s.mutate(db, name, "A", "a", move())
        release.set()
        out = b.result()
    assert out["diagnostics"]["retries"] == 1
    print("Controlled same-version read, B retries", out["diagnostics"]["retries"])


def test_six_real_stale_versions(db, monkeypatch):
    # Finish a different, genuine transaction after each of the six reads.
    name = create(db, "two")
    original = s.snapshot
    collisions = []
    target = s.key(name, "RECEIPT#" + s.digest([name, "A", "held"]))

    def interleave(db, n, k):
        rec, d = original(db, n, k)
        if k == target and len(collisions) < 6:
            i = len(collisions)
            collisions.append(
                s.mutate(db, n, "B", str(i), donate(d["version"], "Z" + str(i)))
            )
        return rec, d

    monkeypatch.setattr(s, "snapshot", interleave)
    status(503, s.mutate, db, name, "A", "held", move())
    assert len(collisions) == 6 and s.read(db, name)["version"] == 6
    assert not s.mutate(db, name, "A", "held", move())["replay"]
    assert s.mutate(db, name, "A", "held", move())["replay"]
    assert s.read(db, name)["version"] == 7
    print("Controlled six real stale versions -> 503 -> same-key success then replay")


def test_intake(db):
    name = create(db)
    message = "Kashmere Gate pe 1 L jacket aaya hai"
    assert (
        intake.parse(
            message, lambda _: intake.Draft(point="Kashmere Gate", size="L", quantity=1)
        )["mode"]
        == "Strands + Bedrock"
    )
    for code in ("timeout", "429", "503"):

        def unavailable(_):
            if code == "timeout":
                raise TimeoutError(code)
            raise ClientError({"Error": {"Code": code}}, "Converse")

        assert intake.parse(message, unavailable)["mode"] == "Local rules"
    for bad in ("L", "1 M or L Kashmere Gate", "2 M aur L Civil Lines"):
        status(422, intake.parse, bad)
    assert s.read(db, name)["version"] == 0
    out = intake.dispatch(
        donate(),
        lambda m: s.mutate(db, name, "a", "same", m),
        lambda: unavailable(None),
    )
    assert out["replay"] and s.read(db, name)["version"] == 1
    assert intake.summary(s.read(db, name))["matched"] == 3


def test_access(db, monkeypatch):
    with TestClient(api.app) as c:
        assert c.get("/api/three").status_code == 401
        token = c.post("/api/session").json()["token"]
        h = {"Authorization": "Bearer " + token}
        assert c.get("/api/three", headers=h).status_code == 200
        api.sessions[token] = ("a", 0)
        assert c.get("/api/three", headers=h).status_code == 401
        monkeypatch.setattr(s, "LOCAL", False)
        assert c.get("/api/three", headers=h).status_code == 401
        req = type(
            "Req",
            (),
            dict(
                scope={
                    "aws.event": {
                        "requestContext": {
                            "authorizer": {"jwt": {"claims": {"sub": "a"}}}
                        }
                    }
                }
            ),
        )
        monkeypatch.setenv("COATBANK_ACCESS", '{"a":["three"]}')
        assert api.access("three", req, "") == s.digest(["jwt", "a"])
        status(403, api.access, "two", req, "")
        monkeypatch.setenv("COATBANK_ACCESS", '{"a":"three-extra"}')
        status(403, api.access, "three", req, "")


@pytest.fixture
def cancelled(db):
    from coatbank.custody import CARGO, CARRIER, HUB, propose
    from coatbank.domain import Reset, Transfer

    s.bootstrap(db, ("rescue",))

    def send(action, actor=CARRIER, key=None):
        return s.mutate(db, "rescue", actor, key or uuid.uuid4().hex, action)

    def read():
        return s.read(db, "rescue")

    send(Reset(op="reset", version=read()["version"]), HUB)
    send(Transfer(op="cancel_stop", tag=CARGO, version=read()["version"]), HUB)
    d = read()
    assert len(d["r"]) == 3 and "D" not in d["r"]
    offer = propose(d, CARRIER, d["version"])
    assert read() == d and offer["changed"] == 2 and offer["gain"] == 1
    from coatbank.domain import Reroute

    return (
        send,
        read,
        Reroute(
            op="reroute",
            tag=CARGO,
            version=d["version"],
            assignments=offer["assignments"],
        ),
    )


def test_reroute_receipt(cancelled, db, monkeypatch):
    from coatbank.custody import CARGO, CARRIER, HUB
    from coatbank.inventory import inventory, pairs

    send, read, approval = cancelled
    status(403, send, approval, HUB)
    invalid = approval.model_copy(update={"assignments": {CARGO: "A"}})
    status(409, send, invalid)
    for op in ("claim", "deliver"):
        status(409, send, Move(op=op, tag=CARGO, slot="D"))
    key = uuid.uuid4().hex
    original = db.transact_write_items

    def lost(**kw):
        original(**kw)
        raise ReadTimeoutError(endpoint_url="local")

    monkeypatch.setattr(db, "transact_write_items", lost)
    assert send(approval, CARRIER, key)["replay"]
    assert send(approval, CARRIER, key)["replay"]
    status(422, send, invalid, CARRIER, key)
    d = read()
    assert d["version"] == approval.version + 1
    assert pairs(d) == {"CB-001": "C", "CB-002": "A", CARGO: "B"}
    assert d["j"][CARGO]["actor"] == CARRIER
    assert inventory(d) == dict(total=3, hub=2, carried=1, delivered=0)
    status(403, send, Move(op="deliver", tag=CARGO, slot="B"), HUB)


def test_return_and_stale_route(cancelled):
    from coatbank.custody import CARGO, CARRIER, HUB, propose
    from coatbank.domain import Transfer
    from coatbank.inventory import inventory

    send, read, approval = cancelled
    send(Move(op="claim", tag="CB-002", slot="B"), VOL)
    status(409, send, approval)
    assert propose(read(), CARRIER, read()["version"]) is None

    def action(op):
        return Transfer(op=op, tag=CARGO, version=read()["version"])

    status(409, send, action("receive"), HUB)
    status(403, send, action("start_return"), HUB)
    send(action("start_return"))
    assert inventory(read()) == dict(total=3, hub=2, carried=1, delivered=0)
    status(409, send, Move(op="claim", tag=CARGO, slot="B"))
    status(403, send, action("receive"))
    send(action("receive"), HUB)
    assert read()["j"][CARGO]["status"] == "AVAILABLE"
    assert inventory(read()) == dict(total=3, hub=3, carried=0, delivered=0)
    assert read()["j"]["CB-002"]["slot"] == "B"


def test_last_destination_race(cancelled, monkeypatch):
    from coatbank.custody import CARRIER
    from coatbank.inventory import inventory

    send, read, approval = cancelled
    snapshot = s.snapshot
    gate = threading.Barrier(2)

    def synchronized(*args):
        rec, d = snapshot(*args)
        if d["version"] == approval.version:
            gate.wait(6)
        return rec, d

    monkeypatch.setattr(s, "snapshot", synchronized)

    def run(pair):
        try:
            send(*pair)
            return 200
        except HTTPException as exc:
            return exc.status_code

    with ThreadPoolExecutor(2) as pool:
        codes = list(
            pool.map(
                run,
                [(approval, CARRIER), (Move(op="claim", tag="CB-002", slot="B"), VOL)],
            )
        )
    assert sorted(codes) == [200, 409]
    assert inventory(read())["total"] == 3
    assert read()["version"] == approval.version + 1
