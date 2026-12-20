"""Only the DynamoDB transaction makes an action durable."""

import json
import os
import random
import time
import uuid
from threading import Lock

import boto3
from botocore.config import Config
from botocore.exceptions import ClientError, ConnectionError, HTTPClientError
from fastapi import HTTPException

from .roles import digest, role, VOL
from .policy import evaluate
from .domain import Pickup
from .domain import apply, conflict, sample
from .inventory import inventory

LOCAL = os.getenv("COATBANK_LOCAL") == "1" and not os.getenv("AWS_LAMBDA_FUNCTION_NAME")
TABLE = os.getenv("COATBANK_TABLE", "CoatBankLocal")
NAMES = ("three", "delhi", "two") + (("rescue",) if LOCAL else ()) + ("fresh",)
LIMIT = 345000
PUT = "attribute_not_exists(PK) OR expires_at <= :now"
UPDATE = "version = :expected"
TRANSIENT = {
    "TransactionConflict",
    "TransactionConflictException",
    "TransactionInProgressException",
    "ThrottlingError",
    "ThrottlingException",
    "ProvisionedThroughputExceeded",
    "ProvisionedThroughputExceededException",
    "RequestLimitExceeded",
    "InternalServerError",
    "RequestTimeout",
    "ServiceUnavailable",
}
cache = {}
lock = Lock()


def client():
    options = (
        dict(
            endpoint_url=os.getenv("COATBANK_ENDPOINT", "http://127.0.0.1:8765"),
            aws_access_key_id="local",
            aws_secret_access_key="local",
            region_name="ap-south-1",
        )
        if LOCAL
        else {}
    )
    return boto3.client(
        "dynamodb",
        config=Config(
            connect_timeout=2,
            read_timeout=4,
            retries={"total_max_attempts": 1},
            max_pool_connections=32,
        ),
        **options,
    )


def encode(x):
    return json.dumps(x, separators=(",", ":"), ensure_ascii=False)


def key(name, sk="STATE"):
    return {"PK": {"S": "CoatBank#" + name}, "SK": {"S": sk}}


def estimate(item):
    # Flat strings and numbers only. Reserve 1 KiB plus 32 bytes per field.
    size = 1024 + sum(
        32 + len(k.encode()) + len(next(iter(v.values())).encode())
        for k, v in item.items()
    )
    if size >= LIMIT:
        raise HTTPException(
            413, "Drive or receipt exceeds the 345,000 byte safety limit."
        )
    return size


def record(name, d):
    return dict(key(name), version={"N": str(d["version"])}, body={"S": encode(d)})


def bootstrap(db, names=NAMES):
    if LOCAL:
        try:
            db.create_table(
                TableName=TABLE,
                BillingMode="PAY_PER_REQUEST",
                AttributeDefinitions=[
                    dict(AttributeName=k, AttributeType="S") for k in ("PK", "SK")
                ],
                KeySchema=[
                    dict(AttributeName="PK", KeyType="HASH"),
                    dict(AttributeName="SK", KeyType="RANGE"),
                ],
            )
        except db.exceptions.ResourceInUseException:
            pass
        if (
            db.describe_time_to_live(TableName=TABLE)["TimeToLiveDescription"][
                "TimeToLiveStatus"
            ]
            == "DISABLED"
        ):
            db.update_time_to_live(
                TableName=TABLE,
                TimeToLiveSpecification=dict(Enabled=True, AttributeName="expires_at"),
            )
    for name in names:
        d = sample(name)
        d["stock"] = {k: j["size"] for k, j in d["j"].items()}
        d.update(created_at=int(time.time()), updated_at=int(time.time()))
        item = record(name, d)
        estimate(item)
        try:
            db.put_item(
                TableName=TABLE,
                Item=item,
                ConditionExpression="attribute_not_exists(PK)",
            )
        except db.exceptions.ConditionalCheckFailedException:
            pass


def read(db, name):
    return unpack(
        db.get_item(TableName=TABLE, Key=key(name), ConsistentRead=True).get("Item")
    )


def unpack(item):
    if not item:
        raise HTTPException(404, "Drive not seeded.")
    d = json.loads(item["body"]["S"])
    if d["version"] != int(item["version"]["N"]):
        raise HTTPException(500, "Stored version mismatch.")
    # One legacy Delhi fixture pre-dates recorded actors. Do not guess real owners.
    if item.get("PK", {}).get("S") == "CoatBank#delhi":
        initial = d["j"].get("CB-001", {})
        if initial.get("status") == "IN_TRANSIT" and initial.get("slot") == "R01":
            initial.setdefault("actor", VOL)
    return d


def current(db, name):
    d = read(db, name)
    # Lease and snapshot revision must both match at write time.
    for tag, j in d["j"].items():
        if j["status"] == "RESERVED" and time.time() >= j["until"]:
            try:
                mutate(
                    db,
                    name,
                    "clock",
                    j["lease"],
                    Pickup(
                        op="expire", tag=tag, lease=j["lease"], version=d["version"]
                    ),
                )
            except HTTPException as exc:
                if exc.status_code != 409:
                    raise
            d = read(db, name)
    return d


def public(d):
    return {
        **{k: v for k, v in d.items() if k not in ("stock", "reports")},
        "inventory": inventory(d),
        "reports": {
            k: dict(
                expected=r["expected"],
                revision=r["revision"],
                mismatch=r.get("mismatch", False),
                carrier="carrier" in r,
                shelter="shelter" in r,
                **(
                    dict(sent=r["carrier"], received=r["shelter"])
                    if r.get("mismatch")
                    else {}
                ),
            )
            for k, r in d.get("reports", {}).items()
        },
        "j": {
            k: dict(
                {a: b for a, b in j.items() if a != "actor"},
                holder=role(j.get("actor")) if j.get("actor") else None,
            )
            for k, j in d["j"].items()
        },
    }


def snapshot(db, name, rkey):
    rows = db.transact_get_items(
        TransactItems=[{"Get": dict(TableName=TABLE, Key=k)} for k in (rkey, key(name))]
    )["Responses"]
    return rows[0].get("Item"), unpack(rows[1].get("Item"))


def cached(name, d):
    with lock:
        return cache.get((TABLE, name, d["version"], *d["bounds"], 0))


def reasons(exc):
    if not isinstance(exc, ClientError):
        return ["Transport"]
    code = exc.response["Error"]["Code"]
    if code == "TransactionCanceledException":
        codes = []
        for i, reason in enumerate(exc.response.get("CancellationReasons", [])):
            r = reason.get("Code")
            if r == "ConditionalCheckFailed":
                codes.append("ReceiptCollision" if i == 0 else "StaleVersion")
            elif r and r != "None":
                codes.append(r)
        return codes or ["UnknownCancellation"]
    return [code]


def mutate(db, name, actor, action_key, m):
    start = time.perf_counter()
    rkey = key(name, "RECEIPT#" + digest([name, actor, action_key]))
    fingerprint = digest([name, actor, m.model_dump()])
    failures = []
    timing = {"read_ms": 0, "write_ms": 0, "backoff_ms": 0}

    def timed(label, f):
        t = time.perf_counter()
        try:
            return f()
        finally:
            timing[label] += round((time.perf_counter() - t) * 1000, 2)

    def report(result, replay, attempt, **extra):
        return dict(
            result=result,
            replay=replay,
            diagnostics=dict(
                database="DynamoDB Local" if LOCAL else "DynamoDB",
                retries=min(attempt, 5),
                reasons=failures,
                elapsed_ms=round((time.perf_counter() - start) * 1000, 2),
                **timing,
                **extra,
            ),
        )

    for attempt in range(7):
        if 0 < attempt < 6:
            timed(
                "backoff_ms",
                lambda: time.sleep(
                    random.uniform(0, min(0.25, 0.015 * 2 ** (attempt - 1)))
                ),
            )
        try:
            rec, d = timed("read_ms", lambda: snapshot(db, name, rkey))
            now = int(time.time())
            if rec and int(rec["expires_at"]["N"]) > now:
                if rec["fingerprint"]["S"] != fingerprint:
                    raise HTTPException(
                        422, "Action key already used for another intent."
                    )
                return report(
                    json.loads(rec["result"]["S"]),
                    True,
                    attempt,
                    mode="replay",
                    actions=["TransactGetItems"],
                )
            if attempt == 6:
                conflict(d, m)
                break
            conflict(d, m)
            policy = evaluate(actor, name, m, d)
            new, graph, metrics = apply(name, d, m, actor, cached(name, d))
            new.update(updated_at=now, created_at=d["created_at"])
            result = new["last"]
            receipt = dict(
                rkey,
                fingerprint={"S": fingerprint},
                created_at={"N": str(now)},
                expires_at={"N": str(now + 86400)},
                status={"N": "200"},
                result={"S": encode(result)},
            )
            item = record(name, new)
            sizes = dict(drive_bytes=estimate(item), receipt_bytes=estimate(receipt))
            tx = [
                {
                    "Put": dict(
                        TableName=TABLE,
                        Item=receipt,
                        ConditionExpression=PUT,
                        ExpressionAttributeValues={":now": {"N": str(now)}},
                        ReturnValuesOnConditionCheckFailure="ALL_OLD",
                    )
                },
                {
                    "Update": dict(
                        TableName=TABLE,
                        Key=key(name),
                        ConditionExpression=UPDATE,
                        UpdateExpression="SET #b = :body, version = version + :one",
                        ExpressionAttributeNames={"#b": "body"},
                        ExpressionAttributeValues={
                            ":expected": {"N": str(d["version"])},
                            ":one": {"N": "1"},
                            ":body": item["body"],
                        },
                    )
                },
            ]
            # One send per rebuilt transaction. SDK retries, if enabled, reuse its token.
            token = str(uuid.uuid4())
            timed(
                "write_ms",
                lambda: db.transact_write_items(
                    TransactItems=tx, ClientRequestToken=token
                ),
            )
            with lock:
                for k in list(cache):
                    if k[:2] == (TABLE, name):
                        del cache[k]
                cache[(TABLE, name, new["version"], *new["bounds"], 0)] = graph
            return report(
                result,
                False,
                attempt,
                **metrics,
                **sizes,
                policy=policy,
                actions=["Put", "Update"],
                conditions=[PUT, UPDATE],
                versions=[d["version"], new["version"]],
            )
        except (ClientError, ConnectionError, HTTPClientError) as exc:
            codes = reasons(exc)
            if (
                set(codes)
                - TRANSIENT
                - {
                    "ReceiptCollision",
                    "StaleVersion",
                    "Transport",
                    "UnknownCancellation",
                }
            ):
                raise HTTPException(
                    422 if any("Validation" in c for c in codes) else 500,
                    "Database rejected the transaction.",
                ) from None
            failures.extend(codes)
    raise HTTPException(
        503, "Drive busy. Retry this same action.", headers={"Retry-After": "1"}
    )


if __name__ == "__main__":
    if not LOCAL:
        raise SystemExit("Use COATBANK_LOCAL=1 for local seed.")
    bootstrap(client())
