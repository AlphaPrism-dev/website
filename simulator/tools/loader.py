"""Compile the official, hardware-independent loader functions as WebAssembly."""

from pathlib import Path
import subprocess
import sys


def compile_menu(sdk, out, work):
    src = sdk / "tools/native_camera/mlv2"
    core = (src / "core.c").read_text()
    sys_h = (src / "mlv2_sys.h").read_text()

    def section(start, end, text=core):
        a = text.index(start)
        return text[a : text.index(end, a)] + "\n"

    # Take whole functions, never rewrite their bodies. A changed boundary fails the build.
    (work / "types.inc").write_text(section("#define CTX_MAGIC", "#define CTX_BYTES"))
    (work / "utility.inc").write_text(
        section("static inline uint32_t ml_fnv1a_more", "/* Write one", sys_h)
    )
    (work / "menu.inc").write_text(
        "".join(
            [
                section("static int submenu_parse(", "static uint32_t maps_lib_base("),
                section("static int is_action(", "static void preserve_sub_vals("),
                section("static void rebuild_view(", "static void toggle(Mod *m);"),
                section("static const char *state_text(", "/* Post the MENU key"),
                section("static void refresh_rows(", "static void core_after_refresh("),
                section("static void menu_switch_view(", "/* ---------------- UI extension"),
            ]
        )
    )
    zig = [sys.executable, "-m", "ziglang"]
    obj = work / "menu.o"
    subprocess.run(
        [
            *zig,
            "cc",
            "-target",
            "wasm32-freestanding",
            "-ffreestanding",
            "-fno-builtin",
            "-Os",
            "-DMLV2_TARGET_ILCE7M3",
            "-I",
            src,
            "-I",
            work,
            "-c",
            Path(__file__).with_name("menu.c"),
            "-o",
            obj,
        ],
        check=True,
    )
    subprocess.run(
        [
            *zig,
            "wasm-ld",
            "--no-entry",
            "--export-all",
            "--strip-all",
            obj,
            "-o",
            out / "menu.wasm",
        ],
        check=True,
    )
