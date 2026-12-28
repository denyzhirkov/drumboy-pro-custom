#!/usr/bin/env python3
"""Compile the pinned upstream Drumboy application with the CubeIDE debug optimization settings."""
from concurrent.futures import ThreadPoolExecutor
import argparse
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
from verify_update import verify

PIN = "aaf8878038dd2c760a29ae05de654d56a07f6e08"
APP_REL = "02 Software/Drumboy-Pro-App-H723"
FW_REL = "02 Software/Firmware"
HERE = Path(__file__).resolve().parent
SOURCE_ROOTS = ("Core", "FATFS", "Drivers", "Middlewares", "common")
INCLUDES = [
    "Core/Inc", "FATFS/Target", "FATFS/App",
    "Drivers/STM32H7xx_HAL_Driver/Inc", "Drivers/STM32H7xx_HAL_Driver/Inc/Legacy",
    "Middlewares/Third_Party/FatFs/src", "Drivers/CMSIS/Device/ST/STM32H7xx/Include",
    "Drivers/CMSIS/Include", "Core/Library/Global", "common",
    "Core/Library/Dac", "Core/Library/Controller", "Core/Library/Panel",
]
CPU = ["-mcpu=cortex-m7", "-mfpu=fpv5-d16", "-mfloat-abi=hard", "-mthumb"]
DEFINES = ["-DDEBUG", "-DUSE_PWR_LDO_SUPPLY", "-DUSE_HAL_DRIVER", "-DSTM32H723xx"]
CFLAGS = ["-Ofast", "-ffast-math", "-g3", "-ffunction-sections", "-fdata-sections", "-Wall", "--specs=nano.specs"]
CXXFLAGS = ["-std=gnu++17", "-fno-exceptions", "-fno-rtti", "-fno-use-cxa-atexit"]
SUFFIXES = {".c", ".cpp", ".cxx", ".s", ".S"}
APP_NAME = "Drumboy-Pro-App-H723"
UPDATE_NAME = "Drumboy_Pro_Fw_01_11.bin"

def run(cmd, cwd=None, log=None):
    cmd = list(map(str, cmd))
    if log is None:
        subprocess.run(cmd, cwd=cwd, check=True)
    else:
        result = subprocess.run(cmd, cwd=cwd, text=True, stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
        log.write_text(" ".join(map(str, cmd)) + "\n" + result.stdout, encoding="utf-8")
        if result.returncode:
            print(result.stdout, file=sys.stderr)
            raise subprocess.CalledProcessError(result.returncode, cmd)

def sources(app: Path) -> list[str]:
    expected = json.loads((HERE / "sources.json").read_text())
    actual = sorted(
        p.relative_to(app).as_posix()
        for folder in SOURCE_ROOTS for p in (app / folder).rglob("*")
        if p.is_file() and p.suffix in SUFFIXES
    )
    if expected != actual:
        raise RuntimeError(f"Pinned source manifest differs: missing={set(expected)-set(actual)}, extra={set(actual)-set(expected)}")
    return expected

def build(upstream: Path, out: Path, jobs: int, label: str):
    app = upstream / APP_REL
    fw = upstream / FW_REL
    if subprocess.check_output(["git", "-C", str(upstream), "rev-parse", "HEAD"], text=True).strip() != PIN:
        raise RuntimeError("Refusing an unexpected upstream commit")
    expected = sources(app)
    for inc in INCLUDES:
        if not (app / inc).is_dir():
            raise RuntimeError(f"Missing include directory: {inc}")
    out.mkdir(parents=True, exist_ok=True)
    includes = ["-I" + str(app / name) for name in INCLUDES]
    print(f"Compiling {len(expected)} source files ({label}) with {jobs} workers", flush=True)

    def compile_one(name):
        src = app / name
        obj = out / "obj" / (name + ".o")
        obj.parent.mkdir(parents=True, exist_ok=True)
        if src.suffix in {".s", ".S"}:
            cmd = ["arm-none-eabi-gcc", *CPU, "-x", "assembler-with-cpp", "-g3", *DEFINES, *includes]
        elif src.suffix == ".c":
            cmd = ["arm-none-eabi-gcc", *CPU, "-std=gnu11", *CFLAGS, *DEFINES, *includes]
        else:
            cmd = ["arm-none-eabi-g++", *CPU, *CXXFLAGS, *CFLAGS, *DEFINES, *includes]
        run([*cmd, "-c", src, "-o", obj], cwd=app, log=obj.with_suffix(".log"))
        print("OK", name, flush=True)
        return obj

    with ThreadPoolExecutor(max_workers=jobs) as pool:
        objects = list(pool.map(compile_one, expected))

    elf, map_file = out / (APP_NAME + ".elf"), out / (APP_NAME + ".map")
    raw_file = out / (APP_NAME + ".bin")
    run(["arm-none-eabi-g++", *CPU, "-T" + str(app / "STM32H723ZGTX_FLASH.ld"),
         "--specs=nosys.specs", "--specs=nano.specs", "-static",
         "-Wl,--gc-sections", "-Wl,--print-memory-usage", "-Wl,-Map," + str(map_file),
         "-o", elf, *objects, "-Wl,--start-group", "-lc", "-lm", "-lstdc++", "-lsupc++", "-Wl,--end-group"],
        cwd=app)
    run(["arm-none-eabi-size", elf])
    run(["arm-none-eabi-objcopy", "-O", "binary", elf, raw_file])
    # The project-supplied packer is the authority for header, size, CRC and vector table.
    packer = out / "firmware-builder"
    run(["g++", "-std=c++17", "-O2", fw / "Drumboy-Pro-Firmware-Builder.cpp", "-o", packer])
    run([packer], cwd=out)
    package_file = out / UPDATE_NAME
    report = verify(package_file.read_bytes(), raw_file.read_bytes())
    report.update({
        "upstream_commit": PIN,
        "variant": label,
        "configuration": "STM32CubeIDE Debug flags, GNU Arm Embedded toolchain",
        "compiler": subprocess.check_output(["arm-none-eabi-g++", "--version"], text=True).splitlines()[0],
        "hardware_tested": False,
        "raw_binary_bytes": raw_file.stat().st_size,
        "source_count": len(expected),
    })
    (out / "build-report.json").write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    (out / "SHA256SUMS.txt").write_text(report["sha256"] + "  " + UPDATE_NAME + "\n", encoding="ascii")
    print(json.dumps(report, indent=2), flush=True)

def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--upstream", type=Path, required=True)
    ap.add_argument("--out", type=Path, required=True)
    ap.add_argument("--label", choices=["baseline", "custom"], required=True)
    ap.add_argument("--jobs", type=int, default=min(4, os.cpu_count() or 1))
    ap.add_argument("--check-manifest", action="store_true")
    args = ap.parse_args()
    upstream, out = args.upstream.resolve(), args.out.resolve()
    if args.jobs < 1:
        ap.error("--jobs must be positive")
    if args.check_manifest:
        print(f"{len(sources(upstream / APP_REL))} source files match pinned manifest")
        return
    build(upstream, out, args.jobs, args.label)

if __name__ == "__main__":
    main()
