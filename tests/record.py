"""Timed capture of the built app. Windows voice clips are produced by voice.ps1."""

import json
import subprocess
import time
import wave

from .browser import browser, expect, start, sync_playwright, url


def audio():
    chunks = []
    for t, script in json.load(open("tests/narration.json")):
        with wave.open(f".local/CoatBank-{t}.wav", "rb") as w:
            hz = w.getframerate()
            assert w.getsampwidth() == 2 and w.getnchannels() == 1
            raw = w.readframes(w.getnframes())
            chunks.append((t, raw))
    track = bytearray(160 * hz * 2)
    end = 0
    for t, raw in chunks:
        print("Voice", t, round(len(raw) / hz / 2, 2), flush=True)
        assert end <= t * hz * 2
        end = t * hz * 2 + len(raw)
        track[t * hz * 2 : end] = raw
    assert end < len(track)
    with wave.open(".local/CoatBank.wav", "wb") as w:
        w.setparams((1, 2, hz, 0, "NONE", "NONE"))
        w.writeframes(track)


def record(b):
    p = b.new_page(viewport=dict(width=1280, height=720))
    p.set_default_timeout(6000)
    p.goto(url)

    def click(s):
        p.get_by_role("button", name=s, exact=True).first.click()

    def see(s):
        expect(p.get_by_text(s, exact=False).first).to_be_visible()

    for n in ("Delhi winter drive", "Two volunteers", "Three jackets"):
        click(n)
        click("Reset sample")
        see("Sample reset.")
    p.reload()
    see("2 of 3 matched")
    p.evaluate("document.fonts.ready")
    enc = subprocess.Popen(
        [
            "ffmpeg",
            "-loglevel",
            "error",
            "-y",
            "-f",
            "image2pipe",
            "-framerate",
            "6",
            "-i",
            "-",
            "-i",
            ".local/CoatBank.wav",
            "-c:v",
            "libx264",
            "-preset",
            "veryfast",
            "-crf",
            "16",
            "-r",
            "24",
            "-pix_fmt",
            "yuv420p",
            "-c:a",
            "aac",
            "-movflags",
            "+faststart",
            "CoatBank-demo.mp4",
        ],
        stdin=subprocess.PIPE,
    )
    t0 = time.monotonic()
    frame = 0

    def until(second):
        nonlocal frame
        print("Capture until", second, flush=True)
        while frame < 6 * second:
            delay = t0 + frame / 6 - time.monotonic()
            if delay > 0:
                time.sleep(delay)
            shot = p.screenshot(type="jpeg", quality=95)
            while frame < 6 * second and frame <= 6 * (time.monotonic() - t0):
                enc.stdin.write(shot)
                frame += 1

    def bottom():
        p.evaluate(
            "window.scrollTo({top:document.body.scrollHeight,behavior:'smooth'})"
        )

    until(12)
    p.get_by_role("button", name="Preview match").hover()
    until(22)
    click("Preview match")
    see("2 assignments changed")
    until(38)
    click("Confirm donation")
    see("Donation saved")
    until(45)
    click("Delhi winter drive")
    see("20 of 25 matched")
    until(56)
    click("Make R21 critical")
    see("Critical requests served 0")
    until(68)
    click("Confirm urgency")
    see("Urgency updated")
    until(74)
    click("Two volunteers")
    until(78)
    click("Claim the same jacket")
    see("Already taken")
    until(90)
    click("Claim different jackets")
    see("3 in transit")
    until(96)
    p.get_by_text("Transaction evidence").click()
    see("Strands Agents")
    until(105)
    click("Three jackets")
    click("Reset sample")
    see("Sample reset.")
    until(107)
    p.get_by_text("English / Hinglish intake").click()
    bottom()
    p.get_by_label("Donation message").press_sequentially(
        "Kashmere Gate pe 1 L jacket aaya hai", delay=36
    )
    until(112)
    click("Read message")
    see("Local rules")
    bottom()
    until(117)
    click("Preview match")
    see("2 assignments changed")

    def lose(route):
        assert route.fetch().ok
        route.abort()

    p.route("**/three/save", lose, times=1)
    until(122)
    click("Confirm donation")
    see("Retry saved action")
    see("3 of 3 matched")
    bottom()
    until(131)
    click("Retry saved action")
    see("Original result recovered")
    until(135)
    p.get_by_text("Transaction evidence").click()
    bottom()
    see("TransactGetItems")
    until(148)
    p.reload()
    see("3 of 3 matched")
    until(160)
    enc.stdin.close()
    assert enc.wait() == 0


if __name__ == "__main__":
    audio()
    proc = start()
    try:
        with sync_playwright() as w:
            b = browser(w)
            record(b)
            b.close()
    finally:
        proc.terminate()
        proc.wait()
