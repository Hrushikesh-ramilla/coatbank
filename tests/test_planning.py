from copy import deepcopy

import pytest
from fastapi import HTTPException

from coatbank.domain import Donate, apply, sample
from coatbank.inventory import inventory
from coatbank.planning import OFFER, Inquiry, advice, shortages


def test_offers_are_alternatives():
    d = sample("three")
    prior = deepcopy(d)
    query = Inquiry(version=0, point="Kashmere Gate", pickup="CB-001")
    result = advice(d, query)
    assert [(x["size"], x["gain"], x["changed"]) for x in result["before"]] == [
        ("XS", 0, 0),
        ("S", 1, 0),
        ("M", 1, 1),
        ("L", 1, 2),
        ("XL", 0, 0),
        ("XXL", 0, 0),
    ]
    large = result["before"][3]
    assert large["assignments"] == {OFFER: "B", "CB-002": "A", "CB-001": "C"}
    assert large["covered"] == ["C"] and large["waiting"] == []
    assert [x["size"] for x in result["after"] if x["gain"]] == ["S"]
    assert all(x["assignments"]["CB-001"] == "A" for x in result["after"])
    assert "S, M or L" in result["message"] and "CB-" not in result["message"]
    assert d == prior and "only S" in shortages(d)["C"]
    full = apply(
        "three",
        d,
        Donate(op="donate", size="L", tag="X", point=query.point, version=0),
        "demo",
    )[0]
    with pytest.raises(HTTPException) as stale:
        advice(full, query)
    assert stale.value.status_code == 409
    assert not advice(full, Inquiry(point=query.point, version=1))["message"]
    assert not shortages(full)
    del full["j"]["X"]
    with pytest.raises(ValueError):
        inventory(full)


def test_immutable_delhi():
    d = sample("delhi")
    result = advice(d, Inquiry(version=0, point="Civil Lines"))
    assert result["point"] == "Civil Lines"
    for offer in result["before"]:
        assert len(offer["assignments"]) == 20 + offer["gain"]
        assert offer["assignments"]["CB-001"] == "R01"
        assert offer["assignments"]["CB-002"] == "R02"
