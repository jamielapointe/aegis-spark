---
trigger: glob
description: Modern CMake 4.5+ target-based orchestration, Schema v11 4-platform presets, out-of-source pure-Ada GPR integration, CPS/SBOM packaging, and gersemi formatting.
globs: "**/CMakeLists.txt, CMakePresets.json, cmake/**/*.cmake, .gersemirc"
---

# Rule: Modern CMake 4.5+ & 4-Platform Build Orchestration Standards

- **Applies to**: `**/CMakeLists.txt`, `CMakePresets.json`, `cmake/**/*.cmake`, `.gersemirc`
- **Skill Reference**: `/cmake-pro`

---

## 1. Core Principles, Diagnostics & Out-of-Source Isolation

1. **CMake 4.5+ Baseline**:
   - Require `cmake_minimum_required(VERSION 4.5)`, declare `SPDX_LICENSE "MIT"` and `COMPAT_VERSION` on `project()`,
     forbid in-source builds, set `CMAKE_CXX_SCAN_FOR_MODULES OFF`, and enforce
     `cmake_diagnostic(SET CMD_NON_TARGET_DIRECTIVE SEND_ERROR)`.
2. **Target-Based Only & Zero Network Downloads**:
   - Directory-wide directives (`include_directories`, `link_libraries`, `add_definitions`, `add_compile_options`),
     `FetchContent`, and `ExternalProject_Add` are forbidden. Use `target_sources(... FILE_SET HEADERS)` and resolve
     packages strictly from Pixi, system sysroots, and Alire (`find_package()` without hardcoded user paths).
3. **100% Out-of-Source Artifact Ownership**:
   - CMake compiles 100% of ISO C23 and C++23 targets (`halos_c_logger`, `halos_mailbox`, `aegis_spark_cpp`,
     `aegis_spark_shared`, `aegis_spark_gtest`, `bench_halos_hotpath`) under `${CMAKE_BINARY_DIR}` (`build/<preset>/`).
   - `cmake/SparkTargets.cmake` invokes Alire/GPRbuild on pure-Ada `aegis_spark_lib.gpr` with
     `-XAEGIS_BUILD_ROOT=${CMAKE_CURRENT_BINARY_DIR}/spark` so concurrent preset builds never clobber source-tree
     `obj/`, `lib/`, or `bin/`.

---

## 2. Modular `cmake/` Architecture, Cross Toolchains & CPS/SBOM Export

1. **Scoped Modules (`block(SCOPE_FOR VARIABLES POLICIES DIAGNOSTICS)`)**:
   - Keep root `CMakeLists.txt` declarative, delegating to
     `cmake/{ProjectOptions,CompilerWarnings,Sanitizers,Architecture,Dependencies,SparkTargets,Coverage,Testing,FindAlire}.cmake`.
   - Guard compiler warning flags across `Clang`, `AppleClang`, `GNU`, and `QCC`, and probe `<stdbit.h>` via
     `check_include_file`.
   - Avoid recursive `pixi run` invocations inside CTest; use `POST_BUILD` GTest discovery natively and `PRE_TEST` only
     when `CMAKE_CROSSCOMPILING_EMULATOR` is active.
2. **Cross-Compilation Toolchains (`cmake/toolchains/`)**:
   - `aarch64-linux-gnu.cmake`: Clang 23 `--target=aarch64-linux-gnu -fuse-ld=lld`, sysroot + `gnat_aarch64_elf` ZFP PIC
     SPARK archive, and `qemu-aarch64` `CMAKE_CROSSCOMPILING_EMULATOR`.
   - `qnx-aarch64.cmake`: `CMAKE_SYSTEM_NAME QNX` (`8.0`), `aarch64`, `_POSIX_C_SOURCE=200809L`, `_QNX_SOURCE=1`,
     supporting Clang 23 (`--target=aarch64-unknown-nto-qnx8.0.0`) or `qcc`/`q++` (`-Vgcc_ntoaarch64le`) with
     `$QNX_TARGET`, plus freestanding `-DAEGIS_QNX_FREESTANDING_CHECK=ON` CI verification when QNX SDP 8.0 is absent.
3. **Clean CPS & SPDX 3.0.1 SBOM Export**:
   - Link internal flag targets via
     `$<BUILD_LOCAL_INTERFACE:project_options;project_warnings;project_sanitizers;project_architecture>` so
     `install(PACKAGE_INFO ... LOWER_CASE_FILE)` (`.cps`) and `install(SBOM ... FORMAT spdx-3.0.1+json)` export
     `AegisSpark::*` (`halos_c_logger`, `halos_mailbox`, `aegis_spark_cpp`, `aegis_spark_shared`) without leaking
     internal `project_*` targets.

---

## 3. Canonical `CMakePresets.json` (Schema v11) & Formatting (`gersemi`)

1. **Single Canonical Preset Hierarchy (`"version": 11`)**:
   - Built on compiler-agnostic `base` and Pixi-toolchain `pixi-base` (legacy duplicate `host-sim-*` and `host-release`
     presets are retired):
     - `dev-debug`: Non-sanitizer Host SIL debug build + CTest (`compile_commands.json` primary source for `.clangd`).
     - `ci-debug`: Host SIL build + CTest instrumented with **ASan + UBSan** (`pixi run test-gtest-asan`).
     - `dev-release`: Optimized Host SIL build + CPS/SPDX 3.0.1 SBOM install verification.
     - `ci-tsan`: Host SIL build + CTest instrumented with **ThreadSanitizer** (`pixi run test-tsan`).
     - `sysroot-release`: Compiler/Pixi-agnostic system-toolchain release preset.
     - `qemu-arm64`: Bare-metal ARM64 (`AEGIS_TARGET_MODE=qemu_virt`) ELF + QEMU PL011 smoke verification.
     - `cross-linux-aarch64`: Cross-compiled Linux `aarch64` build + `qemu-aarch64` user-mode CTest.
     - `qnx-aarch64` & `qnx-aarch64-ci`: Full QNX SDP 8.0 `aarch64le` build and always-on freestanding ELF `EM_AARCH64`
       CI gate.
2. **Formatting**: Format and verify all CMake files via `.gersemirc` (`indent: 4`, `line_length: 100`) using
   `pixi run cmake-format` / `pixi run cmake-format-check` in the isolated `cmake-fmt` environment.
