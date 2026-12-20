"""Run in a disposable local table. All edits use the public browser UI."""

from pathlib import Path
import os
import uuid
from tests.browser import browser, expect, sync_playwright, start, url

out = Path(".local/review")


def flow(b):
    out.mkdir(exist_ok=True, parents=True)
    p = b.new_page(viewport=dict(width=1280, height=720), device_scale_factor=2)
    p.set_default_timeout(5500)
    p.on("pageerror", lambda e: print(e))
    p.on(
        "response",
        lambda r: print(r.status, r.url, flush=True) if r.status >= 400 else None,
    )

    def see(s):
        expect(p.get_by_text(s, exact=False).first).to_be_visible()

    def click(s):
        p.get_by_role("button", name=s, exact=True).first.click()

    def snap(s):
        p.mouse.move(2, 2)
        p.wait_for_timeout(280)
        p.screenshot(path=out / (s + ".png"))
        print(s, p.locator("footer").inner_text(), flush=True)

    def actor(i):
        p.get_by_label("Acting as").select_option(str(i))

    def row(k):
        return p.locator(".packing .row").filter(has_text=k).first

    def choose(k):
        p.locator(".manifest button").filter(has_text=k).click()

    def request(s, n, stop):
        click("Add request")
        p.locator("input[name=slot]").fill(s)
        p.get_by_label("Jackets needed").fill(str(n))
        p.get_by_label("Destination").select_option(stop)
        p.get_by_label("Preferred size").select_option("L")
        click("Preview request")
        click("Confirm request")
        see("Request added")

    try:
        p.goto(url)
        click("Fresh drive")
        request("NORTH", 3, "Nizamuddin Shelter")
        tags = ["SKY-14", "SKY-26", "SKY-38"]
        for tag in tags:
            p.get_by_label("Collection point").select_option("Kashmere Gate")
            p.get_by_label("Jacket tag").fill(tag)
            click("Preview match")
            click("Confirm donation")
            see("Donation saved")
        q = b.new_page()
        q.goto(url)
        q.get_by_role("button", name="Fresh drive").click()
        expect(q.get_by_text("3 of 3 matched")).to_be_visible()
        for tag in tags:
            row(tag).get_by_role("button", name="Claim", exact=True).click()
            row(tag).get_by_role("button", name="Pickup", exact=True).click()
            click("Confirm pickup")
            see("Pickup confirmed")
            click("Close")
        expect(q.get_by_text("3 in transit")).to_be_visible(timeout=8000)
        q.close()
        request("EAST", 1, "Civil Lines")
        snap("fresh")
        row(tags[0]).get_by_text("Change need").click()
        actor(2)
        p.get_by_label("New count").fill("1")
        click("Preview change")
        see("Keep this stop")
        snap("cut")
        click("Confirm change")
        see("Demand updated")
        see("2 awaiting destination")
        snap("held")
        actor(0)
        click("Find a new destination")
        see("Accept new stop")
        snap("plan")
        actor(1)
        click("Accept new stop")
        see("denied")
        snap("denial")
        actor(0)
        click("Accept new stop")
        see("New destination accepted")
        snap("divert")
        choose(tags[2])
        click("Find a new destination")
        see("No additional match")
        click("Start return")
        see("Return pending · still")
        snap("returning")
        click("Confirm hub receipt")
        see("denied")
        actor(2)
        click("Confirm hub receipt")
        see("Hub received")
        snap("received")
        choose(tags[1])
        actor(0)
        p.get_by_placeholder("Type NONE", exact=False).fill(tags[1])
        click("Submit independent report")
        see("Carrier submitted")
        snap("first")
        actor(4)
        p.get_by_placeholder("Type NONE", exact=False).fill(tags[1])
        click("Submit independent report")
        see("Delivered · Civil Lines")
        snap("both")
        click("Close")
        p.reload()
        click("Fresh drive")
        see("1 at hub · 1 carried · 1 delivered")
        p.set_viewport_size(dict(width=390, height=844))
        click("Drive desk")
        see("Stock & shelter demand")
        assert p.locator(".desk").evaluate("e=>e.scrollWidth<=e.clientWidth")
        snap("phone")
        click("Close")
        p.get_by_text("English / Hinglish intake").click()
        p.get_by_label("Donation message").fill("Kashmere Gate. 2 M aur 1 L.")
        click("Read message")
        see("Check each jacket")
        for i in range(1, 4):
            p.get_by_label(f"Tag {i} ·").fill(f"MIX-{i}")
        click("Preview tagged donation")
        see("MIX-3 (L)")
        click("Confirm tagged donation")
        see("Tagged donation saved")
        see("6 tags checked")
        click("Delhi winter drive")
        click("Reset sample")
        see("Sample reset.")
        row("R21").get_by_text("Change need").click()
        actor(2)
        p.get_by_label("New count").fill("0")
        click("Preview change")
        click("Confirm change")
        see("Demand updated")
        click("Close")
        see("20 of 24 matched")
        print(
            "PASS fresh, two contexts, reduction, authorization, reroute, hub, two reports, refresh, mobile and Delhi"
        )
    except Exception:
        print(p.locator("body").inner_text()[-1800:])
        p.screenshot(path=out / "error.png")
        raise


if __name__ == "__main__":
    os.environ["COATBANK_BROWSER_TABLE"] = "CoatBankJourney" + uuid.uuid4().hex[:10]
    proc = start()
    try:
        with sync_playwright() as w:
            b = browser(w)
            flow(b)
            b.close()
    finally:
        proc.terminate()
        proc.wait()
