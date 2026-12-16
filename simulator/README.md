# AlphaPrism Simulator

**What would AlphaPrism look like on my camera?** Try the Mods menu on a simulated Sony α7 III running firmware 4.04. You can use the camera controls, your keyboard or a touchscreen. No camera or installation is required.

[**Try the simulator**](https://jebagu.github.io/alphaprism-simulator/) · [Check mod support](https://jebagu.github.io/alphaprism-simulator/compatibility.html)

| The Mods tab | Recipe Lab in live view |
| --- | --- |
| [![Sony α7 III with the Mods menu open](docs/mods.jpg)](docs/mods.jpg) | [![Recipe Lab showing Classic Negative over the mountain scene](docs/recipe-lab.jpg)](docs/recipe-lab.jpg) |

## Try two mods

1. Open **Mods → Color → Recipe Lab**. The camera returns to live view with the recipe picker over the photo. Press ← or → to step through recipes, ↑ or ↓ to change brands and the center button to keep the selection. The photo itself stays fixed.
2. Press **Reset**. With **Development** and **All α7 III mods** selected, press → on the first row to reach page 2. Open **Time Lapse Overdrive**. **Mod Status → ON** arms the controller. Choose **▶ Preview time-lapse** below the camera to try your settings in the separate sequence simulator. Press Play, then **Back to camera** to return. Changes in the preview stay there.

The camera starts on the seventh menu tab. Use the wheel or arrow keys and Enter. MENU or Esc goes back. Some mods run their original ARM code and others preview their menus or switches. **Compatibility** shows what runs for each mod. The six stock Sony tabs show their names only.

## Run the project

Run these commands from the directory containing `build.py`. Use Python 3.12 or 3.13, curl and a C compiler. The first build downloads the official source trees, the public α7 III test pack and the pinned Unicorn.js ARM package. It runs the upstream build scripts. No Sony firmware dump is needed.

```sh
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
python build.py
python serve.py
```

Open [the local simulator](http://127.0.0.1:8743/AlphaPrism/) or [the local compatibility report](http://127.0.0.1:8743/AlphaPrism/compatibility.html). The default build refreshes the upstream cache. Use `python build.py --offline` to rebuild with the saved inputs. All runtime resources load from the same site. The simulator does not connect to a camera.

For a private development experiment, fork this project and work locally. Run a normal build once. Replace the ignored .work/upstream/mods directory with a copy of the mods directory from a trusted checkout, then use the offline build. These local experiments retain the original revision labels and should stay local. Run a fresh normal build to restore the official inputs. There is no branch, pull-request or user-uploaded code execution on the public page.

## What runs

| Surface | Implementation |
| --- | --- |
| Mods tab | The build selects complete functions in [prism-loader](https://github.com/AlphaPrism-dev/prism-loader/blob/main/tools/native_camera/mlv2/core.c) and compiles them to WebAssembly. They parse SMNU menus, construct pages and folders, select rows, enforce folder exclusivity, populate settings and generate labels. A small C host supplies in-memory menu state and replaces hardware operations. |
| Recipe Lab and Film Sims 3D | The browser worker runs the original Thumb entry points and event handlers. It renders the guest's RGBA4444 overlay over a fixed image. Simulated system and view model services use the [upstream color tests](https://github.com/AlphaPrism-dev/prism-mods/tree/main/mods/ilce_7m3/color) as fixtures. An idle timer sends the lock key. No image processor or background camera compositor runs. |
| Time Lapse Overdrive | The [official controller](https://github.com/AlphaPrism-dev/prism-mods/tree/main/mods/holy_grail) handles on, off, and configuration changes. The current camera UI consists of the switch and eight settings. The build also compiles the upstream web simulator from the same revision. Its separate sequence preview receives the camera settings through its own controls. Camera capture and metering are unavailable. |
| Hello A7M3 | Original diagnostic entry points log on and off to virtual memory. |
| Other mods | Original loader menu or switch previews. Menu Touch Full previews page gestures. Mods Tab Look uses the upstream icon. The associated hardware behavior has no implementation here. |
| Sony controls | Reconstructed housing, navigation, button hit areas and LCD. The six stock tabs show names only. The [Sony guide](https://helpguide.sony.net/ilc/1720/v1/en/contents/TP0001653096.html) describes the native controls. |

The worker uses the ARM distribution of [Unicorn.js 2.1.4](https://github.com/AlexAltea/unicorn.js). Guest calls run with a bounded instruction count and in-memory device fixtures. The site distributes no Sony firmware image, USB loader or installable mod pack. Its loader UI is shared by both channels. Menu order, external navigation and touch shortcuts are simulated.

## Versions and updates

**Stable** tracks the newest matching published, non-prerelease α7 III 4.04 ZIP found among the first 100 releases of prism-mods and prism-research. The [published v1 pack](https://github.com/AlphaPrism-dev/prism-research/releases/tag/a7m3-fw404-ram-test-v1) is experimental. The build checks the ZIP digest, body, firmware and each app against its manifest.

**Development** resolves main in [prism-mods](https://github.com/AlphaPrism-dev/prism-mods) and [prism-loader](https://github.com/AlphaPrism-dev/prism-loader) to exact revisions. The package preview uses the base mod archive and the [v4 recipe](https://github.com/AlphaPrism-dev/prism-mods/tree/main/mods/ilce_7m3/pack_v4) with the newer Menu Touch Full option. The public ZIP contains the matching MLV2.TAR but a different launcher from the required v3 input. The simulator derives membership without building or patching an installer. Some newer prototypes are described separately in prism-research. Research notes alone never replace code from prism-mods.

**All α7 III mods** uses individual builds from the target folders plus shared Film Post, WiFiSync and the official time-lapse preview. The set is for exploration. Concurrent compatibility on real hardware is unverified. **Hardware tested** is a conservative filter based on [E0843](https://github.com/AlphaPrism-dev/prism-research/blob/main/docs/evidence/0843-ilce-7m3-404-real-body-mlv2-and-mods-validation.md) and [E0867](https://github.com/AlphaPrism-dev/prism-research/blob/main/docs/evidence/0867-ilce-7m3-404-android-ram-loader-colour-folder-exclusion-and-film-sims-3d-err22.md). The evidence applies to particular observations and may come from an earlier build. **All cameras** also lists other builds and source projects in the external report. Only the α7 III is emulated.

In the [standalone repository](https://github.com/jebagu/alphaprism-simulator), the [workflow](.github/workflows/simulator.yml) runs on pushes to main, pull requests, manual dispatch and every six hours at minute 23 UTC. Each run downloads fresh revisions, builds, tests and archives the static site, compatibility report, screenshots and source. Failed tests block deployment. The last successful site stays in place. No write permissions are needed for the build. Pull requests cannot deploy.

When this directory lives inside another website repository, the nested workflow is inactive. To preview it there, build from this directory and serve the contents of `dist/` at any subpath such as `/simulator/`. The site needs no changes to its homepage. All URLs used by the app are relative to its own directory.

For GitHub Pages on the standalone repository, select GitHub Actions as the Pages source and set the repository variable **PUBLISH_SIMULATOR** to **true**. Only successful main builds with this opt-in can publish. An existing website can instead consume dist/ as a static directory. Serve .wasm as application/wasm and enable same-origin workers. The website needs no GitHub credentials. See [GitHub's Pages workflow instructions](https://docs.github.com/en/pages/getting-started-with-github-pages/using-custom-workflows-with-github-pages) and [schedule behavior](https://docs.github.com/en/actions/reference/workflows-and-actions/events-that-trigger-workflows#schedule).

## Checks and extension points

```sh
python -m playwright install chromium webkit
python -m unittest discover -s tests -p 'test_*.py'
python tests/native.py
BROWSERS=chromium,webkit python tests/browser.py
```

With the shared local server already running, append `--existing` to the browser test. Set CHROME_CHANNEL=chrome to use a local Chrome installation. The native color tests enable VFP on the emulated CPU to match the compiled code. No upstream source file is edited.

- The body and firmware mapping, shared mod paths, evidence links and supported entry points are in tools/catalog.py. The α7 III build scripts are in build.py. A new model needs its own camera profile, control coordinates, matching SDK target and firmware-specific input services.
- Standard SMOD v2 files under an ilce_7m3 folder are discovered automatically. Updated binaries change labels and submenus on rebuild. New source-only projects, changed filenames, unsupported formats, new device services, new compatibility evidence and more than 16 simultaneous mods require maintenance. An unchanged prebuilt binary cannot pick up a changed source file by itself.
- Add ARM support by supplying a matching guest service fixture, identifying the actual entry points, and extending native and browser tests. Keep unverifiable hardware effects out of the preview.
- The source bundle contains version metadata, simulator code, notices, the loader source, the time-lapse source and both color mod sources. It excludes device packs and temporary build files. The normal build downloads the latest inputs.

## Credits

The simulator adapts the Time Lapse Overdrive web shell, controls and mountain scene. Simulator code is distributed under AGPL-3.0-only. Rear artwork adapted from [Sony Alpha7 III 20 apr 2018d by 昼落ち](https://commons.wikimedia.org/wiki/File:Sony_Alpha7_III_20_apr_2018d.jpg), [CC BY-SA 4.0](https://creativecommons.org/licenses/by-sa/4.0/). The previous project reconstructed the controls, perspective and lighting with ImageGen, cleared the LCD and removed the background. This project changes the menu, page layout and event bindings. The camera artwork retains its CC BY-SA license.

Upstream components retain their respective licenses, including the MIT loader, GPL-3.0 color ports, Inter glyphs, AGPL-3.0-only time-lapse controller and GPL-2.0 Unicorn.js. Read the notices included in source.zip. This is an independent development preview. No endorsement by Sony or AlphaPrism is implied.
