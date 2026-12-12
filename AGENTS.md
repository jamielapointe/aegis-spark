# Aegis-SPARK — Agent Invariants & Architecture Guardrails

This document establishes the non-negotiable architectural invariants, safety standards, and development protocols for
all autonomous and human contributors to `aegis-spark`.

---

## 1. System Architecture: NVIDIA Halos on IGX Thor FSI Pattern

`aegis-spark` models the fundamental safety split of the **NVIDIA Halos** architecture on the **NVIDIA IGX Thor** SoC:

1. **Untrusted AI Compute Domain (CCPLEX + Blackwell GPU)**:
   - High-rate trajectory planners, foundation models (Isaac GR00T, VLA policies), and agent frameworks (Python 3.15,
     `google-antigravity` SDK, ADK, C++23).
   - Cannot be formally certified to ASIL-D / SIL-3.
2. **Deterministic Safety Supervisor Domain (Functional Safety Island / FSI)**:
   - Physically isolated lockstep cores executing a **Gold-proved SPARK Ada 2022** safety kernel (`Halos_Safety_Gate`,
     `Halos_Watchdog`, `Halos_HSM`, `Halos_Kinematics`, `Halos_Mailbox`, `Uart0_Mmio`).
   - Enforces zero heap allocation, bounded execution loops, monotonic watchdogs, and fail-safe latching
     (`State_Fault_Estop`).
3. **Dual-Tier Hardware Abstraction Layer (`Aegis.HAL.Registers`)**:
   - **Tier 1 (Host SIL — `src/hal/host_sim/`)**: Sub-second native simulator using mock RAM registers on macOS
     (`osx-arm64`) and Linux (`linux-64`, `linux-aarch64`).
   - **Tier 2 (Target PIL — `src/hal/qemu_virt/` & `target/qemu-virt-aarch64/`)**: Bare-metal QEMU ARM64 (`-M virt`,
     PL011 UART @ `16#0900_0000#`) verifying real MMIO and boot determinism alongside the `igx_thor` hardware layout
     (`16#4000_1000#`).

---

## 2. Non-Negotiable Core Invariants & Scoped Rules

Detailed per-domain rules live in flat `.agents/rules/*.md` files (Antigravity 2.34.0 progressive disclosure; do not
create subfolder `AGENTS.md` or `GEMINI.md` files below workspace root):

| Rule file | Trigger | Scope |
| :--- | :--- | :--- |
| `.agents/rules/spark-safety.md` | `glob` | SPARK Ada 2022 (`/ada-spark-pro`), Jorvik profile, Gold VCs (`gnatprove ^16.2.0`), MMIO & FFI |
| `.agents/rules/c23-abi.md` | `glob` | ISO C23 (`/c-pro`), zero-heap real-time determinism, SPSC atomics, SPARK ABI layout parity |
| `.agents/rules/cpp23.md` | `glob` | ISO C++23 (`/cpp-pro`), Google Test 1.18+, Google C++ Style, ASan/UBSan/TSan verification |
| `.agents/rules/cmake.md` | `glob` | Modern CMake 4.5+ (`/cmake-pro`), Schema v11 presets, `FILE_SET`, CPS/SBOM, `gersemi` |
| `.agents/rules/python.md` | `glob` | Python 3.15 (`/python-pro`), standalone `pixi.toml`, Ruff 23 families, `basedpyright` + `ty` |

### 2.1 SPARK Ada 2022 (`/ada-spark-pro`)

- **Ada Standard**: Explicit `pragma Ada_2022;` on all Ada units.
- **Assurance Tiers (`gnatprove ^16.2.0`)**:
  - **Silver Baseline**: 100% Absence of Run-Time Errors (AoRTE) mathematically proved across all units.
  - **Gold Safety Gates**: 100% Functional safety contracts (`Pre`, `Post`, `Contract_Cases`, `Always_Terminates`)
    mathematically proved (`--level=4 --prover=cvc5,z3,altergo --warnings=error`).
- **SPARK Mode**: Package specifications (`.ads`) must declare `SPARK_Mode => On`. `SPARK_Mode => Off` is strictly
  limited to thin FFI bodies (`.adb`).
- **Memory & Concurrency Model**: `pragma Profile (Jorvik)` and zero dynamic heap allocation via `gnat.adc`.

### 2.2 ISO C23 Leaf, ABI Boundary & C++23 Verification (`/c-pro`, `/cpp-pro`)

- **C23 Standard**: Pure ISO C23 (`-std=c23`, `__STDC_VERSION__ == 202311L`) compiled with LLVM Clang 23.1.6+ (Pixi) and
  Apple Clang 21.0+. Use `nullptr`, `static constexpr`, `static_assert`, `<stdckdint.h>`, `[[nodiscard]]`, and `= {}`
  zero initialization.
- **Zero Heap & ABI Parity**: `malloc`, `calloc`, `realloc`, and `free` are forbidden on real-time and safety paths.
  Every shared struct/enum must verify layout parity via `static_assert(sizeof(...) == ...)` and `offsetof(...)`.
- **C++23 Google Test Suite (`tests/gtest/`)**: Compiled under `-std=c++23` following the Google C++ Style Guide
  (`.clang-format` 80 columns, `PointerAlignment: Left`), `<cstdint>` fixed-width integer types,
  `-fno-exceptions -fno-rtti` project defaults in `cmake/ProjectOptions.cmake`, and zero warnings under
  `tests/gtest/.clang-tidy`.

### 2.3 Modern CMake 4.5+ Build Orchestration (`/cmake-pro`)

- **Target-Based CMake 4.5+**: Enforce `cmake_diagnostic(SET CMD_NON_TARGET_DIRECTIVE SEND_ERROR)`,
  `block(SCOPE_FOR VARIABLES POLICIES DIAGNOSTICS)`, `FILE_SET HEADERS`, Common Package Specification (`PACKAGE_INFO`),
  and SPDX 3.0.1 `SBOM`. Never use `FetchContent` or global directory directives.
- **Presets Interface (`CMakePresets.json` Schema v11)**: Pinned at Schema v11 for VS Code / Antigravity
  `ms-vscode.cmake-tools` compatibility, built on `base` + `pixi-base`. Presets include `host-sim-debug`,
  `host-sim-asan`, `host-release`, `qemu-arm64`, `dev-debug`, `ci-debug`, `dev-release`, and `ci-tsan`.
- **Compilation Database & Formatting**: Exported out-of-source (`build/host-sim-debug/compile_commands.json`). Format
  CMake files via `pixi run cmake-format` (`gersemi` in isolated `cmake-fmt` env; `.gersemirc`: indent 4, width 100).

### 2.4 Python 3.15 Tooling & Simulation (`/python-pro`)

- **Manifest Split**: Workspace environments, native compilers, and tasks live in standalone `pixi.toml`
  (`requires-pixi = ">=0.84.2"`, default `python >=3.15.2,<3.16`, isolated `cmake-fmt` env on `python >=3.14.10,<3.15`
  for `gersemi`); PEP 621/735 (`uv_build`) and tool configs live in `pyproject.toml`. Run every command via `pixi run`.
- **Typing & Audits**: Use native PEP 649 deferred annotations (`TID251` bans `from __future__ import annotations`).
  Pass both `basedpyright` (`strict`) and `ty check` (`pixi run typecheck`), plus `deptry` and `pip-audit`
  (`pixi run audit`), without unapproved suppressions.
- **Formatting & Linting**: Google Python Style Guide via `ruff` (`target-version = "py315"`, `line-length = 88`,
  `quote-style = "double"`, 23 rule families, `RUF201` full rule names in ignores). Format TOML with `tombi`
  (`pixi run format-toml`) and Markdown with `rumdl` (`120` columns GFM).
- **SPARK & Polyglot TDD Practice Plugin (`.agents/plugins/spark-practice/`)**: Workspace Antigravity plugin exposing
  `/spark-tdd-coach` alongside `pixi run spark-practice` (`scripts/tools/spark_practice.py`) to scaffold and verify
  OS-agnostic physical robotics and autonomous vehicle katas across `spark`, `spark-c23`, `spark-cpp23`, and
  `spark-c23-cpp23` inside gitignored `.agents/scratch/spark_practice/`.

---

## 3. Collaboration & Lifecycle Protocol (`/github-flow-lifecycle`)

All modifications must follow the GitHub Flow lifecycle:

1. **GitHub Issue**: Every task must be linked to an open GitHub issue.
2. **Branch Isolation**: Work on a dedicated branch (`feat/<issue>-<slug>`, `fix/<issue>-<slug>`, or
   `chore/<issue>-<slug>`), never directly on `main`.
3. **Local Pre-Commit & CI Verification**: Run `pixi run prek` (`prek run --all-files --show-diff-on-failure`),
   `pixi run audit`, and `pixi run ci` locally before pushing.
4. **Pull Request**: Open a PR referencing the issue (`Closes #<issue>`) with reproducible verification logs.
5. **Remote CI Gate**: Required status checks `Lint, Hygiene & C23 Clang-Tidy` (`ubuntu-latest`) and
   `SPARK Gold Proof & Verification (${{ matrix.os }})` (`ubuntu-latest`, `ubuntu-24.04-arm`, `macos-latest`) must pass
   before merge. Pin all GitHub Actions and remote pre-commit hooks to 40-char commit SHAs.

---

## 4. Workspace Hygiene & Security Guardrails

- **Cross-Platform Portability**: Never commit `alire/` (including `alire/alire.lock`), `config/`, `obj/`, `bin/`,
  `lib/`, `build/`, `.pixi/`, or `.als-alire`. `alire/alire.lock` pins host-specific binary tarballs (`aarch64-darwin`
  vs. `x86_64-linux` vs. `aarch64-linux`).
- **Zero Hardcoded Paths**: Never commit machine-specific paths (`/Users/...`, `/Library/Developer/...`, `/home/...`).
- **Deletion Safety**: Never create files or folders named `~` or containing `~` or `$` (including `CCACHE_DIR`).
  Automated scripts must not run unconstrained `rm -rf`.
- **Secret Hygiene**: Zero hardcoded credentials, tokens, or Google API keys (`AIza...`), enforced by `gitleaks` and
  `agent_ci_hygiene.py`.
- **Antigravity 2.34.0 Rule Hygiene**: Ephemeral agent directories and scratch files (`.agents/teamwork/`,
  `.agents/scratch/`, `.agents/swarm/`, `.gemini/`, `.antigravity/`, `/TEST_INFRA.md`, `/TEST_READY.md`,
  `/ORIGINAL_REQUEST.md`, `/PROJECT.md`, `/AGENT.md`, `/GEMINI.md`, `/CLAUDE.md`) are gitignored and must never be
  tracked. Keep `AGENTS.md` and every flat `.agents/rules/*.md` file strictly under `24,000` bytes inside the
  `20,000`-token `defaultRulesBudget`.
