"""Self-contained, static compatibility report, linked from the camera and archived by CI."""

from html import escape as esc

LEVELS = {"arm": "ARM", "menu": "Menu only", "switch": "Switch only", "controls": "Control preview"}


def generate(db):
    v = db["versions"]

    def rows(mods):
        rows = []
        for app in mods:
            proof = (
                f'<a href="{esc(app["evidence"])}">Test notes ↗</a>'
                if app["evidence"]
                else "Unconfirmed"
            )
            rows.append(f"""<tr><th><a href="{esc(app["source"])}">{esc(app["name"])}</a>
             <code title="{app["hash"]}">{app["hash"][:12]}</code></th>
             <td>{LEVELS[app["level"]]}</td><td>{proof}</td></tr>""")
        return (
            "<table><thead><tr><th>Mod / SHA-256</th><th>Simulator</th><th>α7 III evidence</th></tr></thead>"
            + "".join(rows)
            + "</table>"
        )

    other = "".join(
        f'<li><a href="{esc(url)}">{esc(name)}</a></li>' for name, url in db["other"].items()
    )
    return f"""<!DOCTYPE html><html lang="en"><meta charset="utf-8"><meta name="viewport" content="width=device-width">
<title>Compatibility · AlphaPrism Simulator</title>
<style>
*{{box-sizing:border-box}}body{{background:#15181b;color:#e8ebed;max-width:860px;margin:auto;padding:4vw 4vw 12vh;font:16px/1.55 system-ui}}
nav{{display:flex;gap:14px;flex-wrap:wrap;position:sticky;top:0;background:#15181bf5;padding:16px 0;border-bottom:1px solid #414549;font-size:14px}}
h1{{font-size:clamp(32px,6vw,54px);letter-spacing:-.05em;line-height:1.07;margin:40px 0 20px}}h2{{margin-top:44px;scroll-margin-top:120px;letter-spacing:-.025em}}
a{{color:#8fe3d4;text-decoration:none}}a:hover{{text-decoration:underline}}p,td{{color:#bcc4cb}}table{{width:100%;border-collapse:collapse;text-align:left}}
td,th{{border-bottom:1px solid #373a3e;padding:12px 6px;overflow-wrap:anywhere}}code{{display:block;color:#a4aab1;font-weight:400;font-size:12px}}
li{{padding:4px 0;break-inside:avoid}}ul{{columns:2}}@media(max-width:550px){{table{{font-size:13px}}ul{{columns:1}}th,td{{padding:8px 3px}}}}
</style>
<nav><a href="./">← Camera</a><a href="#stable">Stable</a><a href="#package">Package</a><a href="#dev">Development</a><a href="#other">Other projects</a></nav>
<h1>Sony α7 III <span style="color:#9aa6b2">/ 4.04</span></h1>
<p>AlphaPrism Simulator · <a href="https://github.com/AlphaPrism-dev/prism-mods/tree/{v["mods"]}">Mods {v["mods"][:8]}</a> ·
<a href="https://github.com/AlphaPrism-dev/prism-loader/tree/{v["loader"]}">Loader {v["loader"][:8]}</a> · <a href="source.zip">Source and notices ↓</a></p>
<p>ARM runs the original mod instructions against simulated camera services. Recipe Lab and Film Sims 3D draw their own pickers over a static photograph. Time Lapse Overdrive runs its controller and configuration callbacks. ON arms the controller. Use <a href="time-lapse.html">the separate sequence simulator</a> to try playback. Hello A7M3 runs its diagnostic. The display, menus and input surround these guests.</p>
<p>Control previews cover the tab icon and touch navigation. Menu and switch previews use the upstream loader, with no sensor, image processing, video or network effects. Sony’s other tabs are navigation only. Camera evidence links describe specific prior observations. “Unconfirmed” means there is no matched citation here. Browser tests cannot establish physical compatibility.</p>
<h2 id="stable">Stable · published test pack</h2>
<p><a href="{esc(v["releaseUrl"])}">{esc(v["release"])}</a> is experimental. The channel follows published packages. The camera shell and menu engine are shared across channels.</p>{rows(db["stable"])}
<h2 id="package">Development · package preview</h2>
<p>The list follows the <a href="https://github.com/AlphaPrism-dev/prism-mods/tree/{v["mods"]}/mods/ilce_7m3/pack_v4">v4 recipe</a> with updated menu touch support. Only the base mod archive matches the recipe. Its required launcher differs from the public download. No installer is built.</p>{rows(db["package"])}
<h2 id="dev">All α7 III mods</h2>
<p>Includes experimental builds and individual apps outside the package. This view is for exploration and does not establish that the whole set can run together on hardware.</p>{rows(db["all"])}
<h2 id="other">Other builds and source projects</h2>
<p>Discovered outside the simulated α7 III set. Some projects are source-only or test tools. No other model is emulated.</p><ul>{other}</ul>
<p><a href="https://github.com/AlphaPrism-dev/prism-mods/tree/{v["mods"]}/mods">Browse the complete upstream tree ↗</a></p></html>"""
