"""Run against an isolated CoatBankBrowser table on loopback only."""

import os
import subprocess
import sys
import time
import urllib.request
from pathlib import Path

from playwright.sync_api import expect, sync_playwright

url = "http://127.0.0.1:8077"
evidence = Path(".local/browser")


def start():
    proc = subprocess.Popen(
        [
            sys.executable,
            "-m",
            "uvicorn",
            "coatbank.api:app",
            "--port",
            "8077",
            "--no-access-log",
        ],
        env=dict(
            os.environ,
            COATBANK_LOCAL="1",
            COATBANK_TABLE=os.environ.get("COATBANK_BROWSER_TABLE", "CoatBankBrowser"),
            COATBANK_MODEL="",
        ),
    )
    for _ in range(100):
        if proc.poll() is not None:
            raise RuntimeError("Isolated server did not start")
        try:
            urllib.request.urlopen(url + "/api/config").close()
            return proc
        except OSError:
            time.sleep(0.15)
    proc.terminate()
    raise TimeoutError("Server startup")


def browser(w):
    try:
        return w.chromium.launch(channel="chrome")
    except Exception:
        return w.chromium.launch()


def check(b):
    evidence.mkdir(parents=True, exist_ok=True)
    errors = []
    failures = []
    expected = []
    p = b.new_page(viewport={"width": 1280, "height": 720})
    p.on("pageerror", lambda e: errors.append(str(e)))

    def console(m):
        if m.type == "error":
            if any(
                x in m.text
                for x in ("401", "409", "ERR_FAILED", "ERR_INTERNET_DISCONNECTED")
            ):
                expected.append(m.text)
            else:
                errors.append(m.text)

    p.on("console", console)
    p.set_default_timeout(6000)

    def watch(page):
        page.on(
            "requestfailed",
            lambda req: failures.append((req.url.split("?")[0], req.failure)),
        )
        page.on(
            "response",
            lambda res: (
                failures.append((res.url.split("?")[0], res.status))
                if res.status >= 400
                else None
            ),
        )

    watch(p)
    p.goto(url)

    def btn(s):
        return p.get_by_role("button", name=s, exact=True).first

    def click(s):
        btn(s).click()

    def see(s):
        expect(p.get_by_text(s, exact=False).first).to_be_visible()

    def snap(s):
        p.evaluate("document.fonts.ready")
        assert p.evaluate("document.documentElement.scrollWidth<=innerWidth")
        p.screenshot(path=evidence / ("CoatBank-" + s + ".png"))

    def reset():
        click("Reset sample")
        see("Sample reset.")

    reset()
    p.reload()
    see("2 of 3 matched")
    snap("desktop")
    click("Compare results")
    assert p.locator(".six tbody tr").count() == 6
    snap("orders")
    click("Synthetic drives")
    see("Final offer · one change allowed")
    snap("study")
    click("Close")
    p.evaluate(
        "Object.defineProperty(navigator, 'clipboard', {value:{writeText: async t=>window.copied=t}})"
    )
    click("Which sizes would help?")
    see("S, M or L")
    click("Copy request")
    see("Copied")
    assert "Kashmere Gate" in p.evaluate("window.copied")
    click("Show all six sizes")
    assert p.locator(".offer").count() == 6
    click("See moves for L")
    expect(p.locator(".chain strong")).to_have_text(
        ["Request B", "Request A", "Request C"]
    )
    click("Close")
    saved = p.locator("footer").inner_text()
    click("Preview pickup")
    see("Helpful after pickup")
    expect(p.locator(".beforeAfter b")).to_have_text(["S", "M", "L", "S"])
    click("Close without claiming")
    expect(p.locator("footer")).to_have_text(saved)
    print("PASS all sizes, anonymous clipboard payload, moves and read-only pickup")
    btn("Preview match").focus()
    p.keyboard.press("Enter")
    see("Direct assignment 2/3 · CoatBank 3/3")
    see("2 assignments changed")
    snap("preview")
    click("Cancel")
    click("XL")
    click("Preview match")
    see("No request accepts XL")
    click("Cancel")
    click("L")
    click("Preview match")
    q = b.new_page()
    watch(q)
    q.on("pageerror", lambda e: errors.append(str(e)))
    q.on("console", console)
    q.goto(url)
    q.get_by_role("button", name="Claim", exact=True).first.click()
    expect(q.get_by_text("1 reserved")).to_be_visible()
    click("Confirm donation")
    see("Review the updated preview")
    see("for A is locked")
    click("Cancel")
    reset()
    click("Preview match")
    click("Confirm donation")
    see("Donation saved")
    p.reload()
    see("3 of 3 matched")
    click("Claim")
    see("1 reserved")
    click("Pickup")
    click("Confirm pickup")
    see("Pickup confirmed")
    p.get_by_placeholder("Type NONE", exact=False).fill("CB-002")
    click("Submit independent report")
    see("Carrier submitted")
    p.get_by_label("Acting as").select_option("3")
    p.get_by_placeholder("Type NONE", exact=False).fill("CB-002")
    click("Submit independent report")
    see("Delivered · Kashmere Gate")
    click("Close")
    see("1 delivered")
    print("PASS opening, keyboard, XL, stale confirmation, frozen, reload, delivery")
    click("Reroute")
    reset()
    see("3 of 4 matched")
    click("Record cancellation from D")
    see("2 of 3 active requests matched")
    click("Find a new destination")
    see("2 of 3 → 3 of 3")
    p.wait_for_timeout(1800)
    snap("reroute")
    click("Accept as Volunteer 2")
    see("Reroute confirmed")
    see("3 tags accounted for")
    see("3 of 3 matched")
    snap("accepted")
    reset()
    click("Record cancellation from D")
    see("D cancelled mid-route")
    click("Start return")
    see("On the way back")
    click("Hub · Confirm physical receipt")
    see("Return received")
    see("3 at hub")
    print("PASS redirected cargo, confirmed carrier, reconciled physical return")
    click("Delhi winter drive")
    reset()
    click("Make R21 critical")
    see("Critical requests served 0 → 1")
    snap("Delhi")
    click("Confirm urgency")
    see("Urgency updated")
    click("Two volunteers")
    reset()
    click("Claim the same jacket")
    see("Already taken")
    see("1 reserved")
    snap("same")
    click("Claim different jackets")
    see("3 reserved")
    p.get_by_text("Transaction evidence").click()
    see("Strands Agents")
    snap("different")
    print("PASS Delhi escalation, two signed sessions, same and distinct claims")
    click("Three jackets")
    reset()
    p.get_by_text("English / Hinglish intake").click()
    p.get_by_label("Donation message").fill("Kashmere Gate pe 1 L jacket aaya hai")
    click("Read message")
    see("Local rules")
    click("Preview match")

    def lost(route):
        response = route.fetch()
        assert response.ok
        route.abort()

    p.route("**/three/save", lost, times=1)
    click("Confirm donation")
    see("Retry saved action")
    see("Reply lost or delayed")
    p.reload()
    see("3 of 3 matched")
    saved = p.locator("footer").inner_text()
    click("Retry saved action")
    see("Original result recovered")
    p.get_by_text("Transaction evidence").click()
    see("TransactGetItems")
    expect(p.locator("footer")).to_have_text(saved)
    snap("replay")
    p.route(
        "**/api/three",
        lambda r: r.fulfill(status=401, json={"detail": "Session expired."}),
        times=1,
    )
    click("Refresh saved plan")
    see("Session expired")
    click("Reload")
    see("Saved plan loaded")
    p.context.set_offline(True)
    click("Refresh saved plan")
    see("Reload")
    p.context.set_offline(False)
    click("Reload")
    see("Saved plan loaded")
    print(
        "PASS local rules, actual dropped response after commit, stable retry after reload, simulated 401, offline recovery"
    )
    p.set_viewport_size({"width": 390, "height": 844})
    p.emulate_media(reduced_motion="reduce")
    reset()
    p.reload()
    see("2 of 3 matched")
    snap("phone")
    click("Compare results")
    click("Synthetic drives")
    snap("phone-study")
    click("Close")
    click("Which sizes would help?")
    click("See moves for L")
    snap("phone-advice")
    click("Close")
    click("Preview match")
    see("2 assignments changed")
    p.wait_for_timeout(200)
    assert not p.locator(".travel").first.is_visible()
    snap("phone-preview")
    click("Cancel")
    click("Fresh drive")
    click("Add request")
    p.locator("fieldset button").filter(has_text="M").first.click()
    click("Preview request")
    see("Alternates M")
    click("Confirm request")
    see("Request added")
    click("S")
    click("Preview match")
    click("Confirm donation")
    see("Donation saved")
    snap("fresh")
    expected_failures = [
        (url + "/api/three/save", 409),
        (url + "/api/two/save", 409),
        (url + "/api/three/save", "net::ERR_FAILED"),
        (url + "/api/three", 401),
        (url + "/api/three", "net::ERR_INTERNET_DISCONNECTED"),
    ]
    actual = failures
    assert actual == expected_failures, actual
    print(
        "Expected request failures",
        len(actual),
        "unexpected failures",
        len(actual) - len(expected_failures),
    )
    assert not errors, errors
    print(
        "PASS 390px, reduced motion, fresh request and donation. Unexpected console/page errors",
        len(errors),
        "expected network messages",
        len(expected),
    )
    print("Browser", b.version)


if __name__ == "__main__":
    proc = start()
    try:
        with sync_playwright() as w:
            b = browser(w)
            check(b)
            b.close()
    finally:
        proc.terminate()
        proc.wait()
