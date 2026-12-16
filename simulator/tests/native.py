"""Check the same ARM files with upstream tests in native Unicorn. No camera access."""

import os
from pathlib import Path
import runpy
import subprocess
import sys

import unicorn
from unicorn.arm_const import UC_ARM_REG_C1_C0_2, UC_ARM_REG_FPEXC

MODS = Path(__file__).resolve().parents[1] / ".work/upstream/mods"

unicorn_cpu = unicorn.Uc


def camera_cpu(*args, **kwargs):
    # Zig 0.13 emits floating point register moves for Thumb/Cortex-A5.
    # Enable VFP just as the browser worker and test_arm.py do.
    cpu = unicorn_cpu(*args, **kwargs)
    cpu.reg_write(UC_ARM_REG_C1_C0_2, cpu.reg_read(UC_ARM_REG_C1_C0_2) | (15 << 20))
    cpu.reg_write(UC_ARM_REG_FPEXC, 1 << 30)
    return cpu


def main():
    cwd = MODS / "holy_grail"
    subprocess.run([sys.executable, "tools/build.py", "host"], cwd=cwd, check=True)
    subprocess.run([sys.executable, "tests/test_arm.py"], cwd=cwd, check=True)
    unicorn.Uc = camera_cpu
    for folder, mod in [("film_sims_3d", "FilmSims3D"), ("recipe_lab", "RecipeLab")]:
        os.chdir(MODS / "ilce_7m3/color" / folder)
        os.environ["MOD_PATH"] = f"build/{mod}.mod"
        runpy.run_path(f"test_{folder}_unicorn.py", run_name="__main__")


if __name__ == "__main__":
    main()
