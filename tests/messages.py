"""Regression set. A draft is never a write. Run at the baseline and current revision."""

import json
from pathlib import Path
from fastapi import HTTPException
from coatbank.intake import parse


def evaluate():
    exact = clarified = unsafe = valid = 0
    cases = json.loads(Path("tests/messages.json").read_text())
    for text, target in cases:
        valid += target is not None
        try:
            data = parse(text)
            draft = data["draft"]
            items = data.get("sizes", [draft.size])
            actual = (
                draft.point
                + ":"
                + ("," if any(len(i) > 1 for i in items) else "").join(items)
            )
            if target is not None and actual.replace(",", "") == target.replace(
                ",", ""
            ):
                exact += 1
            else:
                unsafe += 1
                print("Unexpected draft", text)
        except HTTPException as e:
            assert e.status_code == 422
            clarified += target is None
    print(
        "Exact",
        exact,
        "/",
        valid,
        "Clarified",
        clarified,
        "/",
        len(cases) - valid,
        "Incorrect drafts",
        unsafe,
    )
    return exact, clarified, unsafe


if __name__ == "__main__":
    evaluate()
