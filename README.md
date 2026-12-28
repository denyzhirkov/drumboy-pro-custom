# Drumboy Pro Custom

Experimental firmware changes for the open-source Randomwaves Drumboy Pro, based on official V1.11 (STM32H723, board Ver 09).

- Upstream: https://github.com/Randomwaves/Drumboy-Pro
- Locked upstream revision: `aaf8878038dd2c760a29ae05de654d56a07f6e08`
- First change: **Pad Flash** — the physical instrument pad briefly highlights its own layer label, then restores its original appearance.

This repository intentionally stores patches, tests and build scripts, not the factory sound library or bootloader images.

## Continuous integration

GitHub Actions → **Build Drumboy Pro V1.11** → select a run. The workflow builds an untouched upstream application first, verifies its update package, then applies the custom patches, tests UI state on the host and compiles the modified application. The custom artifact contains the official-format SD update file, SHA-256 and a build report. Artifacts are experimental until tested on hardware.

Uses the upstream debug configuration's Cortex-M7/hard-float/Ofast settings and an independent Ubuntu ARM GNU toolchain. A successful build does not imply bit-identical output to the vendor's build.

## Installation and recovery

**Do not flash a raw application binary or an unverified build.** Keep the official V1.11 SD update file and the working SD backup on a computer. Once the experimental build is reviewed, put only the packaged `Drumboy_Pro_Fw_01_11.bin` in the root of a working FAT32 SD card with the device off. Use stable power and do not interrupt the update. Keep the bootloader unchanged. The upstream bootloader supports reflashing an equal-version application; the official V1.11 package is the intended rollback path. Never put both custom and original update files in the SD root at once.

The new application preserves the same official firmware version and the existing project and drumkit formats. No hardware testing has been performed yet.

MIT license; upstream copyright Randomwaves.
