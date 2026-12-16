"""Derive an α7 III catalog from the release, the package recipe and SMOD files."""

import ast
from base64 import b64encode
import hashlib
import io
import json
from pathlib import Path
import re
import struct
import tarfile
import zipfile
from elftools.elf.elffile import ELFFile

CAMERA = "ilce_7m3"
MODEL = "ILCE-7M3"
FW = "4.04"
EXTRA = ("film_sims/film_post_mod/FilmPost.mod", "wifisync/WiFiSync.mod")
RECEIPTS = {
    "0843-ilce-7m3-404-real-body-mlv2-and-mods-validation": [
        "HelloA7M3",
        "RearLcd60fps",
        "SLog3Ext",
        "MovieNR",
        "BitrateBoost",
        "MenuTouchFull",
    ],
    "0867-ilce-7m3-404-android-ram-loader-colour-folder-exclusion-and-film-sims-3d-err22": [
        "RecipeLab",
        "FilmSims3D",
    ],
}
ARM = {
    "GRAIL": "hg_get",
    "FilmSims3D": "fs3d_event_filter",
    "RecipeLab": "rl_event_push",
    "HelloA7M3": None,
}


def project_title(folder, binaries=()):
    """Read source-only project names from upstream documentation when available."""
    readme = folder / "README.md"
    if readme.is_file():
        heading = re.search(r"^# (.+)$", readme.read_text(), re.MULTILINE)
        if heading:
            if any(filename in heading[1] for filename in binaries):
                return None
            return heading[1].split(" (", 1)[0].strip()
    return folder.name.replace("_", " ").title()


def sha(data):
    return hashlib.sha256(data).hexdigest()


def encode(data):
    return b64encode(data).decode()


def fnv(blob):
    h = 2166136261
    for x in blob:
        h = ((h ^ x) * 16777619) & 0xFFFFFFFF
    return h


def unpack(data):
    magic, v, flags, name, size, digest, bss, on, off, hooks = struct.unpack_from(
        "<4sII32s6I", data
    )
    start = 68 + 40 * hooks
    code = data[start : start + size]
    if (
        magic != b"SMOD"
        or v != 2
        or hooks > 8
        or size != len(code)
        or size + bss > 0xFF000
        or fnv(code) != digest
        or any(x and (x >= size or not x & 1) for x in (on, off))
    ):
        raise ValueError("Unsupported or corrupt SMOD v2")
    pos = start + size
    if flags & 4:
        tag, nlib, nrel = struct.unpack_from("<4sHH", data, pos)
        end = pos + 8 + nlib * 32 + nrel * 4
        if tag != b"RLC1" or fnv(data[pos:end]) != struct.unpack_from("<I", data, end)[0]:
            raise ValueError("Bad relocation table")
        pos = end + 4
    sub = b""
    if flags & 32:
        tag, n, cfg, kind, change = struct.unpack_from("<4sBBHI", data, pos)
        sub = data[pos : pos + 16 + 136 * n]
        if tag != b"SMNU" or not 1 <= n <= 8 or fnv(sub[:-4]) != int.from_bytes(sub[-4:], "little"):
            raise ValueError("Bad submenu")
    return name.split(b"\0")[0].decode(), code, sub, on, off


def symbol(path, name):
    with path.open("rb") as f:
        s = ELFFile(f).get_section_by_name(".symtab").get_symbol_by_name(name)
        if not s or len(s) != 1:
            raise ValueError(f"Missing symbol {name}")
        return s[0].entry.st_value


def film_fixture(test):
    # Only the synthetic initial data from the upstream offline Unicorn test.
    tree = ast.parse(test.read_text())
    arrays = {}
    for node in ast.walk(tree):
        if not isinstance(node, ast.Call) or getattr(node.func, "attr", "") != "mem_write":
            continue
        addr, arg = node.args[:2]
        if getattr(addr, "value", None) in [0x04725618, 0x04725638, 0x047293A0] and isinstance(
            arg, ast.Call
        ):
            arrays.setdefault(addr.value, [ast.literal_eval(x) for x in arg.args[1:]])
    if len(arrays) != 3:
        raise ValueError("Missing offline film fixture")
    return list(arrays.items())


def released(archive):
    with zipfile.ZipFile(archive) as z:

        def read(name):
            (path,) = [s for s in z.namelist() if s.split("/")[-1] == name]
            return z.read(path)

        manifest = json.loads(read("manifest.json"))
        payload = read("MLV2.TAR")
    if (manifest["target"], manifest["firmware"]) != (MODEL, FW):
        raise ValueError("Wrong camera or firmware")

    def verify(name, data):
        desc = manifest["files"][name]
        if desc["sha256"] != sha(data) or desc["bytes"] != len(data):
            raise ValueError("Digest mismatch for " + name)

    verify("MLV2.TAR", payload)
    apps = {}
    with tarfile.open(fileobj=io.BytesIO(payload)) as t:
        for item in t:
            if item.name.endswith(".mod") and item.isfile():
                data = t.extractfile(item).read()
                verify(item.name, data)
                apps[item.name] = data
    if not apps or set(apps) != {n for n in manifest["files"] if n.endswith(".mod")}:
        raise ValueError("Release does not match its manifest")
    return apps, sha(payload)


def development(src, base):
    # Read the recipe as data. Never build or distribute an installer.
    pack = src / CAMERA / "pack_v4"
    recipe = ast.parse((pack / "build_pack_v4.py").read_text())
    defs = {
        a.targets[0].id: a.value
        for a in recipe.body
        if isinstance(a, ast.Assign) and isinstance(a.targets[0], ast.Name)
    }
    apps, digest = base
    if ast.literal_eval(defs["V3_TAR_SHA"]) != digest:
        raise ValueError("Wrong base app archive")
    drop = ast.literal_eval(defs["DROP"])
    dev = {k: v for k, v in apps.items() if k not in drop}
    for key, path in zip(defs["ADD"].keys, defs["ADD"].values, strict=True):
        p = ast.literal_eval(path.right)
        if not p.startswith("mods/") or ".." in Path(p).parts:
            raise ValueError(p)
        dev[ast.literal_eval(key)] = (src.parent / p).read_bytes()
    # Documented --mtf option. Use the matching build from the development tree.
    dev["MenuTouchFull.mod"] = (src / CAMERA / "MenuTouchFull.mod").read_bytes()
    (colors,) = re.findall(
        r'case "\$item" in ([\w.|]+)\) d=\$mods/Color',
        (pack / "patch_launcher_color.py").read_text(),
    )
    return dev, colors.split("|")


def catalog(root, versions, release):
    src = root / "mods"
    stable = released(release)
    dev, colors = development(src, released(root / "base.zip"))
    loader = (root / "loader/tools/native_camera/mlv2/ram_launch_ilce7m3_usb.sh").read_text()
    (extended,) = re.findall(r'case "\$item" in ([\w.|]+)\) d=\$mods/Color', loader)
    paths = sorted(src.rglob("*.mod"))
    target = {
        p.name: p for p in paths if CAMERA in p.parts or p.relative_to(src).as_posix() in EXTRA
    }
    target["GRAIL.mod"] = src / "holy_grail/build/GRAIL.mod"
    allmods = {**dev, **{k: p.read_bytes() for k, p in target.items()}}
    receipts = {
        key: f"https://github.com/AlphaPrism-dev/prism-research/blob/main/docs/evidence/{path}.md"
        for path, keys in RECEIPTS.items()
        for key in keys
    }
    tree = f"https://github.com/AlphaPrism-dev/prism-mods/tree/{versions['mods']}/mods/"

    def entry(filename, data, folders, stable=False):
        key = Path(filename).stem
        name, code, sub, on, off = unpack(data)
        folder = b"Color" if filename in folders else b""
        path = target.get(filename)
        parent = path.parent if path else src / CAMERA
        if parent.name == "build":
            parent = parent.parent
        url = versions["releaseUrl"] if stable else tree + parent.relative_to(src).as_posix()
        if not stable and path and path.read_bytes() != data:
            url = tree + CAMERA + "/pack_v4"
        app = dict(
            id=key,
            name=name,
            hash=sha(data),
            source=url,
            evidence=receipts.get(key),
            menu=encode(data[:68] + folder.ljust(24, b"\0") + sub),
            action=bool(data[8] & 16),
            level="menu" if sub else "switch",
        )
        if key in ("MenuTouchFull", "ModsTabLook"):
            app["level"] = "controls"
        if key in ARM and (not stable or key == "HelloA7M3"):
            guest = dict(on=on, off=off, code=encode(code))
            if sub:
                _, guest["n"], guest["cfg"], _, guest["change"] = struct.unpack_from("<4sBBHI", sub)
            if ARM[key]:
                (elf,) = path.parent.glob("*.elf")
                guest["get" if key == "GRAIL" else "keys"] = symbol(elf, ARM[key])
            if key == "FilmSims3D":
                guest["fixture"] = film_fixture(parent / "test_film_sims_3d_unicorn.py")
                looks = (
                    (parent / "film_sims_3d.c")
                    .read_text()
                    .split("k_look[FS3D_TOTAL_SLOTS] = {")[1]
                    .split("};")[0]
                )
                app["looks"] = re.findall(r'"([^"]+)"', looks)
            if key == "RecipeLab":
                recipes = (
                    (parent / "recipe_lab_data.h")
                    .read_text()
                    .split("RL_RECIPES[RL_NUM_RECIPES] = {")[1]
                    .split("};")[0]
                )
                app["looks"] = re.findall(r'"([^"]+)"', recipes)
            app.update(guest=guest, level="arm")
        return app

    def rows(files, folders, released=False):
        return [entry(k, v, folders, released) for k, v in files.items()]

    entries = rows(allmods, extended.split("|"))
    # Non-target builds remain visible only in the external report.
    other = {}
    known = {a["id"] for a in entries}
    for p in paths:
        if p.stem in known:
            continue
        data = p.read_bytes()
        if data[:4] != b"SMOD":
            continue
        name = data[12:44].split(b"\0")[0].decode(errors="replace")
        other.setdefault(name, tree + p.parent.relative_to(src).as_posix())
    binaries = {p.name for p in paths}
    for p in src.iterdir():
        if (
            not p.is_dir()
            or p.name.startswith(("ilce_", "zv_"))
            or p.name in ("a6000", "arri_isp", "holy_grail")
        ):
            continue
        if not any(p.rglob("*.mod")):
            # A source directory may document a binary already listed for another body.
            if label := project_title(p, binaries):
                other.setdefault(label, tree + p.name)
    for name in {a["name"] for a in entries}:
        other.pop(name, None)
    for folder in (src / "a6000").iterdir():
        if folder.is_dir():
            other["α6000 · " + project_title(folder)] = (
                tree + "a6000/" + folder.name
            )
    if len(entries) > 16:
        raise ValueError("More apps than MLV2 can show at once")
    return dict(
        camera="α7 III",
        firmware=FW,
        versions=versions,
        stable=rows(stable[0], [], True),
        package=rows(dev, colors),
        all=entries,
        other=dict(sorted(other.items())),
    )
