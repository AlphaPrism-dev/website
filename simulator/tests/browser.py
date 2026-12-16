"""Drive the actual static site and verify output, including guest state and framebuffer."""

import os
from pathlib import Path
import subprocess
import sys
from time import sleep
from urllib.request import urlopen
import zipfile
from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parents[1]
URL = "http://127.0.0.1:8743/AlphaPrism/"


def exercise(browser):
    page = browser.new_page(viewport={"width": 1280, "height": 850})
    errors = []
    page.on("pageerror", lambda exc: errors.append(str(exc)))
    page.on("console", lambda msg: errors.append(msg.text) if msg.type == "error" else None)
    page.set_default_timeout(6000)
    page.goto(URL)
    page.wait_for_selector("#status[data-ready]")

    def click(selector):
        page.locator(selector).click()

    def check(condition):
        if not page.evaluate(condition):
            raise AssertionError((condition, errors, page.locator("#rows").text_content()))

    def key(*keys):
        for k in keys:
            page.keyboard.press(k)

    def select(name):
        for _ in range(3):
            rows = page.locator("#rows button")
            for i in range(rows.count()):
                row = rows.nth(i)
                if row.locator("span").first.text_content() != name:
                    continue
                if "selected" not in (row.get_attribute("class") or ""):
                    row.click()
                row.click()
                return
            if page.evaluate("api.page()+1>=api.pages()"):
                break
            key("ArrowRight")
        raise AssertionError("Missing row " + name)

    def wait_for(expr):
        try:
            page.wait_for_function(expr)
        except Exception:
            print(page.evaluate("stats"), errors)
            raise

    pixels = "ctx.getImageData(0,0,640,480).data.filter((v,i)=>i%4===3&&v>0).length"
    check('tab===6 && !live && !topFocus && string(api.title())==="Mods"')
    page.screenshot(path=ROOT / ".work/desktop.png")
    # The upstream Mods artwork includes a teal band. Only the active border should be visible.
    check('getComputedStyle($("icon")).clipPath !== "none"')
    for index in range(7):
        page.locator("#tabs button").nth(index).click()
        check(f"""tab === {index} && tabs.every((button,i) =>
            (button.getAttribute("aria-selected")==="true") === (tab===i) &&
            (getComputedStyle(button).borderBottomColor !== "rgba(0, 0, 0, 0)") === (tab===i))""")
        if index in (4, 6):
            page.locator("#tabs").screenshot(path=ROOT / f".work/tabs-{index}.png")
    check('$("timePreview").hidden')
    # Click physical control caps, then send keys before the worker finishes loading.
    click("#ok")
    check('string(api.title())==="Color"')
    click("#down")
    check("api.row()===1")
    key("ArrowDown", "Enter", "ArrowRight")
    wait_for('stats.RecipeLab?.summary.includes("Classic Negative")')
    check(pixels + "===33948")
    page.screenshot(path=ROOT / ".work/picker.png")
    key("ArrowDown")
    wait_for('stats.RecipeLab?.summary.includes("Fuji Pro 400H")')
    key("Enter")
    wait_for('stats.RecipeLab?.summary.startsWith("Picker closed")')
    check("live && !picker && " + pixels + "===0")
    click("#menu")
    select("Film Sims 3D")
    wait_for('stats.FilmSims3D?.summary.includes("Classic Chrome")')
    check('active("FilmSims3D") && !active("RecipeLab") && ' + pixels + "===33948")
    key("ArrowRight")
    wait_for('stats.FilmSims3D?.summary.includes("Pro Neg. Std")')
    key("Escape")
    wait_for('stats.FilmSims3D?.summary.startsWith("Picker closed")')
    check("!live && !picker")
    select("Film Sims 3D")
    check('!active("FilmSims3D")')
    select("< Back")
    select("Time Lapse Overdrive")
    check("api.pages()===2 && api.row()===1")
    select("Mod Status")
    wait_for('stats.GRAIL?.summary.startsWith("Armed · 900 frames")')
    for _ in range(2):
        select("Frames")
    wait_for('stats.GRAIL?.summary.startsWith("Armed · 60 frames")')
    select("Shutter ceiling")
    wait_for('stats.GRAIL?.summary.endsWith("1 s ceiling")')
    check('!$("timePreview").hidden && $("timeState").textContent.includes("60 frames")')
    page.screenshot(path=ROOT / ".work/time-menu.png")
    click("#timePreview")
    preview = page.frame_locator("#timeLab iframe")
    preview.locator("#option8").wait_for()
    wait_for('$("timeNote").textContent.startsWith("Separate simulator")')
    assert preview.locator("#scrub").get_attribute("max") == "60"
    assert preview.locator("#option8").input_value() == "0"
    preview.locator("#play").click()
    preview.locator('[aria-label="Pause sequence"]').wait_for()
    preview.locator("#option3").select_option("1")
    assert preview.locator("#scrub").get_attribute("max") == "120"
    click("#timeLab button")
    check('!timeLab.open && active("GRAIL") && options(api.sub())[3]===0')
    key("Escape")
    check('api.sub()<0 && active("GRAIL")')
    key("Escape", "Escape")
    check("!live")
    select("Hello A7M3")
    check('$("timePreview").hidden')
    wait_for('stats.HelloA7M3?.summary==="HELLO_A7M3 on"')
    select("Hello A7M3")
    wait_for('stats.HelloA7M3?.summary==="HELLO_A7M3 off"')
    check("!Object.values(stats).some(s=>s.error)")
    click("#restart")
    select("Menu Touch Full")
    check('active("MenuTouchFull")')
    rect = page.locator("#rows").bounding_box()
    page.mouse.move(rect["x"] + 200, rect["y"] + 15)
    page.mouse.down()
    page.mouse.move(rect["x"] + 80, rect["y"] + 15, steps=5)
    page.mouse.up()
    check("api.page()===1 && api.sub()<0 && !api.folder()")
    key("ArrowLeft")
    select("Mods Tab Look")
    check('!active("ModsTabLook") && $("icon").hidden')
    for name in ["Cine422", "Film Post", "Bitrate Boost", "Movie NR", "WiFiSync"]:
        click("#restart")
        select(name)
        check("api.sub()>=0 && api.count()>2")
        check('Array.from($("rows").children).every(b=>b.scrollWidth<=b.clientWidth+1)')
        key("Escape")
        check("api.sub()<0")
    for channel in ["stable", "dev"]:
        page.select_option("#channel", channel)
        for scope in ["verified", "package"]:
            page.select_option("#scope", scope)
            check("mods.length && api.count()")
            if scope == "verified":
                check("mods.every(m=>m.evidence)")
            if channel == "stable":
                check("mods.every(m=>db.stable.some(a=>a.hash===m.hash))")
        if channel == "stable":
            check("mods.length===db.stable.length")
            select("Hello A7M3")
            wait_for('stats.HelloA7M3?.summary==="HELLO_A7M3 on"')
        else:
            check("mods.length===db.package.length")
    page.select_option("#scope", "catalog")
    check('$("report").open && $("details").children.length>mods.length')
    key("Escape")
    page.select_option("#scope", "all")
    for w, h in [(390, 844), (320, 568), (844, 390), (1280, 720)]:
        page.set_viewport_size({"width": w, "height": h})
        page.wait_for_timeout(120)
        if w == 390:
            page.screenshot(path=ROOT / ".work/mobile.png")
            select("Time Lapse Overdrive")
            check('$("timePreview").getBoundingClientRect().bottom <= innerHeight')
            click("#timePreview")
            wait_for('$("timeNote").textContent.startsWith("Separate simulator")')
            assert preview.locator("#scrub").get_attribute("max") == "900"
            page.screenshot(path=ROOT / ".work/time-mobile.png")
            click("#timeLab button")
            click("#restart")
        for view in ["camera", "lcd", "stacked"]:
            click("#view-" + view)
            page.wait_for_timeout(70)
            for selector in ["#display", "#views", "#compat", "#scope", "#channel"]:
                r = page.locator(selector).bounding_box()
                assert (
                    r
                    and r["x"] >= -1
                    and r["y"] >= -1
                    and r["x"] + r["width"] <= w + 1
                    and r["y"] + r["height"] <= h + 1
                ), (w, h, view, selector, r)
    for selector in ["#help", "#compat", "#about"]:
        click(selector)
        check('document.querySelector("dialog[open]")!==null')
        key("Escape")
    assert not errors, errors
    print("PASS — four ARM guests, time-lapse playback, tab selection, channels, menus and responsive views")
    page.close()


def main():
    process = None
    try:
        if "--existing" not in sys.argv:
            process = subprocess.Popen(
                [sys.executable, ROOT / "serve.py"], stderr=subprocess.DEVNULL
            )
            for _ in range(50):
                if process.poll() is not None:
                    raise RuntimeError("Port 8743 unavailable")
                try:
                    with urlopen(URL, timeout=1):
                        break
                except OSError:
                    sleep(0.1)
            if process.poll() is not None:
                raise RuntimeError("Port 8743 unavailable")
        with urlopen(URL + "compatibility.html") as r:
            assert b"All " + "α7 III".encode() in r.read()
        with zipfile.ZipFile(ROOT / "dist/source.zip") as z:
            assert z.testzip() is None and "tools/menu.c" in z.namelist()
        with sync_playwright() as pw:
            for name in os.environ.get("BROWSERS", "chromium").split(","):
                channel = os.environ.get("CHROME_CHANNEL") if name == "chromium" else None
                b = getattr(pw, name).launch(channel=channel)
                exercise(b)
                b.close()
    finally:
        if process:
            process.terminate()
            process.wait()


if __name__ == "__main__":
    main()
