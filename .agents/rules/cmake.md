---
trigger: glob
description: Modern CMake 4.5+ target-based build orchestration, Schema v11 presets, CPS/SBOM packaging, and gersemi formatting rules.
globs: "CMakeLists.txt, CMakePresets.json, cmake/**/*.cmake, .gersemirc"
---

# Rule: Modern CMake 4.5+ Build Orchestration Standards

- **Applies to**: `CMakeLists.txt`, `CMakePresets.json`, `cmake/*.cmake`, `.gersemirc`
- **Skill Reference**: `/cmake-pro`

---

## 1. Core Principles, Diagnostics & Version Requirements

1. **CMake 4.5+ Baseline & Guards**:
   - Require `cmake_minimum_required(VERSION 4.5)`, declare `SPDX_LICENSE "MIT"` and `COMPAT_VERSION` on `project()`,
     forbid in-source builds, and set `CMAKE_CXX_SCAN_FOR_MODULES OFF`.

   - Enforce strict CMake 4.5 diagnostics at configure time:

     ```cmake
     cmake_diagnostic(PROMOTE CMD_STRICT WARN)
     cmake_diagnostic(SET CMD_NON_TARGET_DIRECTIVE SEND_ERROR)
     cmake_diagnostic(SET CMD_INSTALL_ABSOLUTE_DESTINATION WARN)
     ```

2. **Target-Based CMake Only**:
   - Directory-wide commands (`include_directories`, `link_libraries`, `add_definitions`, `add_compile_options`) are
     strictly forbidden.
   - Use `target_sources(... FILE_SET HEADERS)`, `target_include_directories()`, `target_link_libraries()`,
     `target_compile_features(... c_std_23 / cxx_std_23)`, and `$<BUILD_INTERFACE:...>` generator expressions on warning
     flags.
3. **No Network Downloads**:
   - Never use `FetchContent` or `ExternalProject_Add` to download dependencies during configure/build; resolve packages
     strictly from the hermetic Pixi (`$CONDA_PREFIX`) and Alire (`alr`) environments via `find_package()`.

---

## 2. Modular Architecture (`cmake/`) & Packaging

1. **Scoped Helper Modules (`block()`)**:
   - Wrap module internals in `block(SCOPE_FOR VARIABLES POLICIES DIAGNOSTICS)` and propagate only explicit outputs:
     - `cmake/FindAlire.cmake`: Discovers `alr` (including `$ENV{HOME}/.local/bin`) and integrates GPRbuild static/QEMU
       artifacts with complete source `DEPENDS` lists.
     - `cmake/ProjectOptions.cmake`: Configures `ccache`, `LLD` linker detection, PIC/IPO, and
       `-fno-exceptions -fno-rtti` (`ENABLE_EXCEPTIONS` / `ENABLE_RTTI` default `OFF` on C++).
     - `cmake/CompilerWarnings.cmake`: Language-scoped C23 and C++23 warning sets under `$<BUILD_INTERFACE:...>`.
     - `cmake/Sanitizers.cmake`: Configures AddressSanitizer, UndefinedBehaviorSanitizer, and ThreadSanitizer
       (`ENABLE_SANITIZER_ADDRESS`, `ENABLE_SANITIZER_UNDEFINED`, `ENABLE_SANITIZER_THREAD`, `ENABLE_TSAN`).
2. **CPS & SPDX 3.0.1 SBOM Export**:
   - Export Common Package Specification metadata via `install(PACKAGE_INFO ... LOWER_CASE_FILE)` and Software Bill of
     Materials via `install(SBOM ... FORMAT spdx-3.0.1+json)` (wrapped in `# gersemi: off` / `# gersemi: on` if needed).

---

## 3. `CMakePresets.json` (Schema v11) Workflows

1. **Schema v11 Pin & Sole Interface**:
   - `CMakePresets.json` uses `"version": 11` and `"cmakeMinimumRequired": 4.5.0` (pinned at v11, the maximum schema
     supported by VS Code / Antigravity `ms-vscode.cmake-tools`), inheriting from hidden `base` and `pixi-base`
     (`$env{CONDA_PREFIX}`, `clang`/`clang++`, Ninja, `CMAKE_EXPORT_COMPILE_COMMANDS=ON`,
     `CMAKE_VERIFY_INTERFACE_HEADER_SETS=ON`).

   - Always configure, build, and test via presets (`${sourceDir}/build/${presetName}`):

     ```bash
     pixi run cmake --workflow --preset host-sim-debug
     ```

2. **Standard Presets**:
   - **Halos Dual-Tier Presets**:
     - `host-sim-debug`: Debug Host SIL build (`AEGIS_TARGET_MODE=host_sim`) + CTest (`aunit`, `gtest`, `python`, `qemu`
       smoke). Does **not** enable sanitizers.
     - `host-sim-asan`: Host SIL build + tests instrumented with **ASan + UBSan**.
     - `host-release`: Optimized (`RelWithDebInfo`/`Release`) Host SIL build.
     - `qemu-arm64`: Bare-metal ARM64 (`AEGIS_TARGET_MODE=qemu_virt`) ELF build + QEMU PL011 smoke verification.
   - **Standardized Developer & CI Presets**:
     - `dev-debug`, `ci-debug`, `dev-release`: Standardized debug/CI/release workflows aligned across sibling repos.
     - `ci-tsan`: Host SIL build + GoogleTest suite instrumented with **ThreadSanitizer (TSan)** (`pixi run test-tsan`).

---

## 4. Formatting & Code Style (`gersemi`)

- Format and check all CMake files via `.gersemirc` (`indent: 4`, `line_length: 100`,
  `list_expansion: favour-inlining`), executed through the isolated `cmake-fmt` Pixi feature environment:

  ```bash
  pixi run cmake-format
  pixi run cmake-format-check
  ```

- Commands are lowercase (`add_library`, `target_sources`); keywords and cache variables are UPPERCASE (`PUBLIC`,
  `PRIVATE`, `FILE_SET`, `HEADERS`).
