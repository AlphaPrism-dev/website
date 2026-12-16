"""Build from official sources only. Use --offline with a previously populated cache."""

import argparse
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import zipfile
from tools.catalog import catalog, sha
from tools.loader import compile_menu
from tools.report import generate
from tools.sources import refresh

ROOT = Path(__file__).resolve().parent
WORK = ROOT / ".work"
CACHE = WORK / "upstream"
DIST = ROOT / "dist"


def source_bundle(out, src):
    with zipfile.ZipFile(out / "source.zip", "w", zipfile.ZIP_DEFLATED) as z:

        def add(root, folder, prefix=""):
            for p in sorted(folder.rglob("*")) if folder.is_dir() else [folder]:
                if not p.is_file() or p.is_symlink():
                    continue
                rel = p.relative_to(root)
                if {"build", "__pycache__", ".git", ".DS_Store"} & set(rel.parts):
                    continue
                if p.suffix in (
                    ".mod",
                    ".pyc",
                    ".elf",
                    ".o",
                    ".so",
                    ".log",
                    ".zip",
                    ".tar",
                    ".js.map",
                ):
                    continue
                z.write(p, prefix + rel.as_posix())

        for name in [
            ".gitignore",
            "AGENTS.md",
            "docs",
            "web",
            "tools",
            "tests",
            "build.py",
            "requirements.txt",
            "LICENSE",
            "README.md",
            "serve.py",
            ".github/workflows",
        ]:
            p = ROOT / name
            if p.exists():
                add(ROOT, p)
        for name in [
            "versions.json",
            "LICENSE",
            "mods/holy_grail",
            "mods/ilce_7m3/color",
            "mods/ilce_7m3/pack_v4",
            "mods/mods_tab_look",
            "loader/LICENSE",
            "loader/tools/research/pack_mod.py",
            "loader/tools/research/pack_mod_v2.py",
            "loader/tools/native_camera/mlv2/core.c",
            "loader/tools/native_camera/mlv2/hello_mod.c",
            "loader/tools/native_camera/mlv2/mlv2.h",
            "loader/tools/native_camera/mlv2/mlv2_sys.h",
            "loader/tools/native_camera/mlv2/mod_v2.ld",
            "loader/tools/native_camera/mlv2/ram_launch_ilce7m3_usb.sh",
            "engine/LICENSE",
            "engine/README.md",
            "engine/package.json",
        ]:
            add(src, src / name, "upstream/")
        z.writestr(
            "SOURCES.txt",
            "See README.md for input versions and build instructions. Upstream source and notices are in upstream/. Unicorn.js 2.1.4 ARM build distributed as a separate worker dependency. https://github.com/AlexAltea/unicorn.js\n",
        )


def build(out):
    v = json.loads((CACHE / "versions.json").read_text())
    if sha((CACHE / "release.zip").read_bytes()) != v["digest"]:
        raise ValueError("Release digest mismatch")
    mods = CACHE / "mods"
    sdk = CACHE / "loader"
    os.environ.update(
        PRISM_LOADER=str(sdk),
        BIONZ_ROOT=str(sdk),
        PYTHONDONTWRITEBYTECODE="1",
        ZIG_GLOBAL_CACHE_DIR=str(WORK / "zig"),
        ZIG_LOCAL_CACHE_DIR=str(WORK / "local"),
    )
    for name in (
        "holy_grail/tools/build.py",
        "ilce_7m3/color/recipe_lab/build_recipe_lab.py",
        "ilce_7m3/color/film_sims_3d/build_film_sims_3d.py",
    ):
        script = mods / name
        args = ["arm", "web"] if name.startswith("holy_grail/") else []
        subprocess.run([sys.executable, script, *args], cwd=CACHE, check=True)
    shutil.copytree(ROOT / "web", out)
    shutil.copyfile(mods / "holy_grail/build/Time-Lapse-Overdrive.html", out / "time-lapse.html")
    compile_menu(sdk, out, WORK)
    db = catalog(CACHE, v, CACHE / "release.zip")
    shutil.copyfile(mods / "mods_tab_look/mods_tab_icon.png", out / "assets/mods.png")
    shutil.copyfile(CACHE / "engine/dist/unicorn_arm.js", out / "unicorn_arm.js")
    (out / "catalog.json").write_text(json.dumps(db, separators=(",", ":")))
    (out / "compatibility.html").write_text(generate(db))
    source_bundle(out, CACHE)
    print("Built", v["mods"], {k: len(db[k]) for k in ["stable", "package", "all", "other"]})


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--offline", action="store_true")
    if not parser.parse_args().offline:
        refresh(CACHE)
    with tempfile.TemporaryDirectory(dir=WORK) as folder:
        site = Path(folder) / "site"
        build(site)
        if DIST.exists():
            shutil.rmtree(DIST)
        site.rename(DIST)
