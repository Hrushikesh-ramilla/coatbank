"""Authorization from server-side session and stored state. No user-supplied roles."""

import logging
import os
from fastapi import HTTPException
from .roles import HUB, receiver
from .domain import POINTS
from .solver import HELD

log = logging.getLogger("coatbank.audit")
LOCAL = os.getenv("COATBANK_LOCAL") == "1" and not os.getenv("AWS_LAMBDA_FUNCTION_NAME")
CEDAR = LOCAL and os.getenv("COATBANK_POLICY", "cedar") == "cedar"
if LOCAL and os.getenv("COATBANK_POLICY", "cedar") not in ("cedar", "domain"):
    raise RuntimeError("Unknown policy engine")
SOURCE = """
permit(principal, action, resource)
when { principal.drive == resource.drive && context.confirmed && context.compatible &&
    ((principal.role == "volunteer" &&
        (action in [Action::"request",Action::"bundle",Action::"donate",Action::"claim",Action::"escalate",Action::"reset"] ||
        (context.owner && action in [Action::"reroute",Action::"pickup",Action::"start_return",Action::"report"]))) ||
     (principal.role == "hub" && action in [Action::"need", Action::"cancel_stop",Action::"reconcile",Action::"reset",Action::"receive"]) ||
     (principal.role == "shelter" && action == Action::"report" && context.destination) ||
     (principal.role == "clock" && action == Action::"expire")) };
"""
if CEDAR:
    import cedarpy

    policies = cedarpy.PolicySet.from_str(SOURCE)


def evaluate(actor, name, m, d, confirmed=True):
    if not actor or not name:
        raise HTTPException(403, "Missing identity.")
    j = d["j"].get(getattr(m, "tag", None), {})
    r = d["r"].get(j.get("slot"), {})
    desk = next((p for p in POINTS if actor == receiver(p)), None)
    kind = (
        "shelter"
        if desk
        else "hub"
        if actor == HUB
        else "clock"
        if actor == "clock"
        else "volunteer"
    )
    dest = d["r"].get(getattr(m, "slot", None), {})
    compatible = True
    if m.op == "claim" and j and dest and j["status"] not in HELD:
        compatible = j["size"] in dest["fit"] and j["status"] != "DELIVERED"
    if m.op == "reroute":
        compatible = all(
            t in d["j"] and s in d["r"] and d["j"][t]["size"] in d["r"][s]["fit"]
            for t, s in m.assignments.items()
        )
    context = dict(
        confirmed=confirmed,
        compatible=compatible,
        owner=actor == j.get("actor"),
        destination=bool(desk and desk == r.get("point")),
    )
    allowed = (
        kind == "volunteer"
        and (
            m.op in ("request", "bundle", "donate", "claim", "escalate", "reset")
            or (
                context["owner"]
                and m.op in ("reroute", "pickup", "start_return", "report")
            )
        )
        or kind == "hub"
        and m.op in ("need", "cancel_stop", "reconcile", "reset", "receive")
        or kind == "shelter"
        and m.op == "report"
        and context["destination"]
        or kind == "clock"
        and m.op == "expire"
    )
    if CEDAR:
        principal = dict(type="User", id=actor)
        resource = dict(type="Drive", id=name)
        entities = [
            dict(uid=principal, attrs=dict(role=kind, drive=name), parents=[]),
            dict(uid=resource, attrs=dict(drive=name), parents=[]),
        ]
        try:
            answer = cedarpy.is_authorized(
                dict(
                    principal=principal,
                    resource=resource,
                    action=dict(type="Action", id=m.op),
                    context=context,
                ),
                policies,
                entities,
            )
            if answer.diagnostics.errors:
                raise ValueError("Policy evaluation failed")
            allowed = answer.allowed and allowed
        except Exception as exc:
            raise HTTPException(503, "Policy evaluation unavailable.") from exc
    if not allowed or not confirmed or not compatible:
        log.warning(
            "role=%s action=%s decision=deny version=%s reason=scope_or_fit",
            kind,
            m.op,
            d["version"],
        )
        if not compatible:
            raise HTTPException(409, "Incompatible or protected destination.")
        raise HTTPException(403, "Access denied. Check the assigned role and carrier.")
    log.info(
        "role=%s action=%s decision=allow version=%s reason=role_and_scope",
        kind,
        m.op,
        d["version"],
    )
    return "Cedar" if CEDAR else "Domain"
