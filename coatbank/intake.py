"""The provider can draft. Only an authenticated, confirmed intent can write."""

import asyncio
import os
import re

from botocore.config import Config
from fastapi import HTTPException
from pydantic import BaseModel
from strands import Agent, tool
from strands.models import BedrockModel

from .domain import POINTS, Point, Size, pairs, validate


class Draft(BaseModel):
    size: Size
    point: Point
    quantity: int


def bedrock(message):
    model = BedrockModel(
        model_id=os.environ["COATBANK_MODEL"],
        boto_client_config=Config(
            connect_timeout=2, read_timeout=5, retries={"total_max_attempts": 1}
        ),
    )
    agent = Agent(
        model=model,
        callback_handler=None,
        system_prompt="Extract a single jacket donation. Do not infer missing fields.",
    )
    return agent.structured_output(Draft, message)


def parse(message, provider=None):
    words = message.lower()
    points = [p for p in POINTS if p.lower() in words]
    sizes = re.findall(r"\b(?:xxl|xl|xs|s|m|l|small|medium|large)\b", words)
    nums = re.findall(r"\b(?:\d+|one|ek|two|do|three|teen)\b", words)
    if (
        len(points) != 1
        or len(sizes) != 1
        or nums not in (["1"], ["one"], ["ek"])
        or re.search(
            r"\b(or|ya|and|aur|not|no|cancel|nahi|zero|four|five|six|seven|eight|nine|ten)\b|[-/]",
            words,
        )
    ):
        raise HTTPException(
            422, "Specify one jacket, one size and one listed collection point."
        )
    draft = Draft(
        size={"small": "S", "medium": "M", "large": "L"}.get(
            sizes[0], sizes[0].upper()
        ),
        point=points[0],
        quantity=1,
    )
    if provider or os.getenv("COATBANK_MODEL"):
        try:
            if (provider or bedrock)(message) == draft:
                return dict(mode="Strands + Bedrock", draft=draft)
        except Exception:
            pass
    return dict(mode="Local rules", draft=draft)


def dispatch(intent, commit, after=None):
    outcome = []

    def run(data):
        action = validate.validate_python(data)
        if action != intent:
            raise HTTPException(422, "Confirmation mismatch")
        try:
            outcome.append(commit(action))
        except HTTPException as error:
            outcome.append(error)
        return "Handled"

    @tool
    def donate(tag: str, size: str, point: str, version: int):
        """Record a confirmed single jacket."""
        return run(dict(op="donate", tag=tag, size=size, point=point, version=version))

    @tool
    def escalate(slot: str, version: int):
        """Make one waiting slot critical."""
        return run(dict(op="escalate", slot=slot, version=version))

    @tool
    def claim(tag: str, slot: str):
        """Take one jacket for the committed destination."""
        return run(dict(op="claim", tag=tag, slot=slot))

    tools = {t.tool_name: t for t in (donate, escalate, claim)}
    if intent.op not in tools:
        return commit(intent)

    async def invoke():
        spec = dict(
            name=intent.op,
            toolUseId="confirmed",
            input=intent.model_dump(exclude={"op"}),
        )
        async for _ in tools[intent.op].stream(spec, {}):
            pass

    asyncio.run(invoke())
    if not outcome:
        raise HTTPException(503, "Retry the same action.", headers={"Retry-After": "1"})
    if isinstance(outcome[0], HTTPException):
        raise outcome[0]
    if after:
        try:
            after()
        except Exception:
            return commit(intent)
    outcome[0]["diagnostics"]["tool"] = "Strands Agents · " + intent.op
    return outcome[0]


def summary(d):
    @tool
    def drive_summary():
        """Count assigned and waiting requests."""
        return dict(matched=len(pairs(d)), waiting=len(d["r"]) - len(pairs(d)))

    return drive_summary()
