"""Capture-only observers, no changes to the app or return values."""

from pathlib import Path
import os
import threading
import time
import json

os.environ.update(
    COATBANK_LOCAL="1",
    COATBANK_TABLE="CoatBankFilm" + str(time.time_ns()),
    COATBANK_MODEL="",
    COATBANK_ENDPOINT="http://127.0.0.1:8765",
)
from tests.browser import browser, expect, sync_playwright
from coatbank import store, api
from strands.tools.decorator import DecoratedFunctionTool
import uvicorn

root = Path(__file__).resolve().parents[1]
os.chdir(root)
out = root / ".local/review"
out.mkdir(parents=True, exist_ok=True)
trace = []
tracked = False


def log(line):
    print(line, flush=True)
    trace.append(line)


old_stream = DecoratedFunctionTool.stream


async def stream(self, spec, *args, **kw):
    if tracked and self.tool_name == "donate":
        log(f"Strands Agents   tool={self.tool_name}   tag={spec['input']['tag']}")
    async for result in old_stream(self, spec, *args, **kw):
        yield result


DecoratedFunctionTool.stream = stream
old_mutate, old_snap = store.mutate, store.snapshot
barrier = threading.Barrier(2)
release = threading.Event()
ctx = threading.local()
controlled = False


def mutate(db, name, who, key, m):
    ctx.tag = getattr(m, "tag", None)
    if tracked:
        log(
            f"Python           {old_mutate.__module__}.{old_mutate.__name__}   op={m.op}"
        )
    r = old_mutate(db, name, who, key, m)
    if controlled and ctx.tag == "CB-002":
        release.set()
    if tracked:
        log(f"Result           version={r['result']['version']}   replay={r['replay']}")
    return r


def snap(db, name, k):
    rec, d = old_snap(db, name, k)
    if controlled and name == "two" and d["version"] == before:
        barrier.wait(8)
        if ctx.tag == "CB-003":
            assert release.wait(8)
    if tracked:
        if rec:
            result = json.loads(rec["result"]["S"])
            log(
                f"TransactGetItems   receipt found   {result['tag']}   v{result['version']}"
            )
        else:
            log(f"TransactGetItems   v{d['version']}   no receipt for this action")
    return rec, d


store.snapshot = snap
store.mutate = mutate
server = uvicorn.Server(
    uvicorn.Config(
        api.app, host="127.0.0.1", port=8078, access_log=False, log_level="warning"
    )
)
threading.Thread(target=server.run, daemon=True).start()
for _ in range(150):
    if server.started:
        break
    time.sleep(0.1)
assert server.started
db = api.db
write = db.transact_write_items


def tx(**kw):
    res = write(**kw)
    if tracked:
        put, update = kw["TransactItems"]
        a = put["Put"]
        b = update["Update"]
        assert a["Item"]["SK"]["S"].startswith("RECEIPT#")
        assert b["Key"]["SK"]["S"] == "STATE"
        log(
            f"DynamoDB Local   TransactWriteItems   HTTP {res['ResponseMetadata']['HTTPStatusCode']}"
        )
        log("  Put receipt    " + a["ConditionExpression"])
        log(
            "  Update drive   "
            + b["ConditionExpression"]
            + "   ("
            + b["ExpressionAttributeValues"][":expected"]["N"]
            + ")"
        )
    return res


db.transact_write_items = tx
with sync_playwright() as w:
    b = browser(w)
    p = b.new_page(viewport=dict(width=1280, height=720), device_scale_factor=2)
    p.set_default_timeout(9000)
    p.context.grant_permissions(["clipboard-write", "clipboard-read"])
    p.goto("http://127.0.0.1:8078")

    def see(x):
        expect(p.get_by_text(x, exact=False).first).to_be_visible()

    def btn(s):
        return p.get_by_role("button", name=s, exact=True).first

    def click(s):
        btn(s).click()

    def snapui(file):
        p.evaluate("document.fonts.ready")
        p.wait_for_timeout(180)
        p.mouse.move(2, 2)
        p.wait_for_timeout(170)
        p.screenshot(path=out / (file + ".png"))
        print(file, p.locator("footer").inner_text(), flush=True)

    def bottom():
        p.evaluate("window.scrollTo(0,document.body.scrollHeight)")

    def reset():
        click("Reset sample")
        see("Sample reset.")

    def motion(file, selector, count):
        loc = p.locator(selector)
        area = loc.bounding_box()
        (out / (file + ".json")).write_text(json.dumps(area))
        p.evaluate("document.getAnimations().forEach(a=>{a.pause();a.currentTime=0})")
        for i in range(count):
            p.evaluate(
                "t=>document.getAnimations().forEach(a=>{a.currentTime=t})",
                i * 1000 / 24,
            )
            p.screenshot(path=out / f"{file}{i}.png", clip=area)
        p.evaluate("document.getAnimations().forEach(a=>a.play())")

    for n in ["Two volunteers", "Delhi winter drive", "Reroute"]:
        click(n)
        reset()
    click("Three jackets")
    reset()
    p.reload()
    see("2 of 3 matched")
    snapui("opening")
    click("Which sizes would help?")
    see("S, M or L")
    snapui("advice")
    click("See moves for L")
    p.wait_for_timeout(1800)
    snapui("steps")
    click("Preview L donation")
    see("2 assignments changed")
    snapui("preview")
    motion("swap", ".preview svg[role=img]", 72)
    click("Cancel")
    click("Which sizes would help?")
    see("S, M or L")
    click("Copy request")
    see("Copied")
    assert (
        p.evaluate("navigator.clipboard.readText()")
        == p.locator(".appeal p").inner_text()
    )
    snapui("copy")
    click("हिंदी")
    snapui("hindi")
    click("Close")
    click("Preview pickup")
    see("Helpful after pickup")
    snapui("pickup")
    click("Close without claiming")
    snapui("unchanged")
    click("Delhi winter drive")
    see("20 of 25 matched")
    snapui("delhi")
    click("Make R21 critical")
    see("Critical requests served 0")
    snapui("urgent")
    click("Confirm urgency")
    see("Urgency updated")
    snapui("delhi2")
    click("Reroute")
    see("3 of 4 matched")
    snapui("route")
    click("Record cancellation from D")
    see("D cancelled mid-route")
    snapui("cancelled")
    click("Find a new destination")
    see("2 of 3 → 3 of 3")
    p.wait_for_timeout(1950)
    snapui("offer")
    motion("chain", ".proposal .chain", 50)
    click("Accept as Volunteer 2")
    see("Reroute confirmed")
    see("3 of 3 matched")
    snapui("accepted")
    click("Reset sample")
    see("Sample reset.")
    click("Record cancellation from D")
    see("D cancelled mid-route")
    click("Start return")
    see("On the way back")
    snapui("sampleReturn")
    click("Hub · Confirm physical receipt")
    see("Return received")
    snapui("sampleReturned")
    click("Two volunteers")
    see("Ready to claim")
    p.set_viewport_size(dict(width=1280, height=720))
    snapui("volunteers")
    with p.expect_response(
        lambda r: r.url.endswith("/two/save") and r.status == 409
    ) as bad:
        click("Claim the same jacket")
        see("Already taken")
        see("1 reserved")
    print("Conflict", bad.value.status)
    snapui("same")
    before = store.read(db, "two")["version"]
    controlled = True
    click("Claim different jackets")
    see("3 reserved")
    controlled = False
    snapui("different")
    p.get_by_text("Transaction evidence").click()
    see("StaleVersion")
    p.locator(".race").evaluate("el=>el.scrollIntoView({block:'center'})")
    snapui("evidence")
    print(p.locator(".race").inner_text())
    p.set_viewport_size(dict(width=1280, height=720))
    click("Three jackets")
    reset()
    p.reload()
    see("2 of 3 matched")
    p.get_by_text("English / Hinglish intake").click()
    bottom()
    msg = p.get_by_label("Donation message")
    msg.focus()
    for i, word in enumerate(
        ["", "Kashmere", " Gate", " pe", " 1", " L", " jacket", " aaya", " hai"]
    ):
        msg.press_sequentially(word, delay=18)
        p.screenshot(path=out / f"input{i}.png")
    click("Read message")
    see("Local rules")
    bottom()
    snapui("draft")
    click("Preview match")
    see("2 assignments changed")
    snapui("review")

    def lost(route):
        reply = route.fetch()
        assert reply.ok and not reply.json()["replay"]
        assert reply.json()["diagnostics"]["tool"].endswith("donate")
        route.abort()

    p.route("**/three/save", lost, times=1)
    tracked = True
    click("Confirm donation")
    see("Retry saved action")
    see("Reply lost or delayed")
    see("3 of 3 matched")
    bottom()
    snapui("lost")
    v = p.locator("footer").inner_text()
    with p.expect_response(lambda r: r.url.endswith("/three/save")) as retried:
        click("Retry saved action")
        see("Original result recovered")
    assert retried.value.json()["replay"]
    tracked = False
    snapui("recovered")
    p.get_by_text("Transaction evidence").click()
    see("TransactGetItems")
    bottom()
    snapui("receipt")
    assert v == p.locator("footer").inner_text()
    (out / "trace.txt").write_text("\n".join(trace) + "\n", encoding="utf8")
    (out / "state.txt").write_text(v, encoding="utf8")
    p.reload()
    see("3 of 3 matched")
    snapui("close")
    click("Compare results")
    see("Six arrival orders")
    snapui("orders")
    click("Synthetic drives")
    see("Final offer")
    snapui("study")
    b.close()
server.should_exit = True
