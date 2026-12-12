# Aegis-SPARK (`aegis-spark`)

[![Continuous Integration][ci-badge]][ci]
[![OpenSSF Scorecard][scorecard-badge]][scorecard]
[![License: MIT][license-badge]][license]
[![SPARK Ada 2022: Gold Proof][spark-badge]][spark]
[![ISO C23][c23-badge]][c23]
[![C++23][cpp23-badge]][cpp23]
[![Python 3.15][python-badge]][python]
[![CMake 4.5+][cmake-badge]][cmake]
[![Alire 2.1.1][alire-badge]][alire]
[![Pixi][pixi-badge]][pixi]
[![clang-tidy: CERT C | C++23][clang-tidy-badge]][clang-tidy]
[![Code style: clang-format (Google)][clang-format-badge]][clang-format]
[![Ruff][ruff-badge]][ruff]
[![basedpyright: strict][basedpyright-badge]][basedpyright]
[![Platforms][platforms-badge]][ci]
[![prek][prek-badge]][prek]
[![Renovate][renovate-badge]][renovate]

Formally verified **SPARK Ada 2022** and **ISO C23** real-time robotics safety kernel and command interceptor, modeled
on the **NVIDIA Halos** / **IGX Thor Functional Safety Island (FSI)** architecture, with **C++23** Google Test
verification and **Python 3.15** (`pixi`) simulation and CI orchestration.

## Architecture Overview

- **Gold-Proved SPARK Ada 2022 Safety Kernel (`src/halos_safety_gate.*`, `src/halos_watchdog.*`, `src/halos_hsm.*`,
  `src/halos_kinematics.*`, `src/halos_mailbox.*`)**:
  - Mathematically proves **Absence of Run-Time Errors (Silver AoRTE)** and **Functional Correctness (Gold contracts)**
    across all inputs using `gnatprove` (`^16.2.0` with `cvc5`, `z3`, and `altergo`).
  - Guarantees deterministic transitions to `State_Fault_Estop` and zeroed actuator torques across all 6 DOFs whenever
    an unarmed state, stale watchdog heartbeat ($> 5\text{ ms}$), clock rollback, non-finite IEEE-754 float (`NaN` /
    `Inf`), or torque/kinematics envelope violation occurs.
  - Enforces `pragma Profile (Jorvik)`, zero dynamic heap/secondary-stack allocation (`gnat.adc`), and verified static
    stack bounds (`scripts/ci/verify_static_stack.py`).
- **ISO C23 Zero-Copy ABI, SPSC Mailbox & Logging Boundary (`src/aegis_spark.h`, `src/aegis_spark_ffi.c`,
  `src/halos_mailbox.{h,c}`, `src/halos_c_logger.{h,c}`)**:
  - Cache-line-aligned (`alignas(64)`) lock-free Single-Producer Single-Consumer (SPSC) mailbox and `Convention => C`
    FFI boundary verified by compile-time `static_assert` layout parity checks, `<stdckdint.h>` checked arithmetic,
    ASan/UBSan (`host-sim-asan`), TSan (`ci-tsan`), and strict CERT C / C++23 `clang-tidy` analysis against CMake's
    out-of-source `compile_commands.json`.
- **Dual-Tier Hardware Abstraction Layer (`src/aegis-hal.ads`, `src/uart0_mmio.*`, `src/hal/*`)**:
  - **`host_sim` (`src/hal/host_sim/`)**: Deterministic Host SIL simulator backed by mock RAM registers on Linux
    (`x86_64`, `aarch64`) and macOS (`osx-arm64`).
  - **`qemu_virt` (`src/hal/qemu_virt/`, `target/qemu-virt-aarch64/`)**: Bare-metal ARMv8-A Cortex-A72 ELF image
    (`boot.S`, `virt.ld`, minimal GNAT runtime `rts/`) driving PL011 UART0 MMIO at `16#0900_0000#` under
    `qemu-system-aarch64 -M virt`.
  - **`igx_thor` (`src/hal/igx_thor/`)**: Target FSI peripheral overlay at `16#4000_1000#` using bit-exact record
    representation clauses (`Size => 32`), fine-grained SPARK volatility aspects (`Async_Writers`, `Async_Readers`,
    `Effective_Reads`, `Effective_Writes`), and bounded polling (`Always_Terminates`).
- **Untrusted AI Compute Simulation (`simulation/agent_planner_demo/`)**:
  - Python 3.15 trajectory planner demo built with `google-antigravity` and `rich`, streaming candidate commands across
    the `ctypes` C23 FFI bridge into the SPARK safety gate to demonstrate live fault injection and fail-safe latching.

## Quick Start

### 1. Install Pixi Environments & Select Alire Toolchain

```bash
pixi install --all
alr toolchain --select gnat_native=16.1.0 gprbuild=26.0.1
```

### 2. Build, Prove, and Verify via Pixi Tasks

```bash
# Run Gold-level SPARK formal verification (Silver AoRTE + Gold contracts) & static stack check
pixi run prove-ci
pixi run verify-stack

# Configure, build, and run CMake v11 presets (Ada + C23 + AUnit + C++23 GoogleTest + CTest)
pixi run cmake-workflow
pixi run test-gtest-asan
pixi run test-tsan

# Run standalone Python 3.15 pytest + Hypothesis fuzz suite & bare-metal QEMU ARM64 smoke test
pixi run test-python
pixi run test-qemu

# Launch interactive Untrusted AI Planner -> SPARK Safety Gate demo
pixi run demo-agent

# Scaffold and verify SPARK Ada 2022 + ISO C23/C++23 robotics & AV TDD practice katas
pixi run spark-practice list
pixi run spark-practice scaffold 01_strong_types_nan_shield
pixi run spark-practice verify 01_strong_types_nan_shield --phase red

# Split large reference PDFs into upload-ready chunks below Gemini Notebook limits
pixi run split-pdf --pdf /path/to/manual.pdf --split-for-notebook --out-dir /tmp/notebook_parts

# Run fast Rust-based prek hooks, dependency/CVE audits, and complete local CI gate
pixi run prek
pixi run audit
pixi run ci
```

## Repository Structure

```text
aegis-spark/
├── pixi.toml                   # Hermetic Pixi workspace, LLVM 23.1+, CMake 4.5+, Python 3.15 & tasks
├── pyproject.toml              # PEP 621/735 (uv_build), Ruff, basedpyright, ty, pytest, deptry & rumdl
├── alire.toml                  # Root Alire crate manifest (gnatprove ^16.2.0, sparklib ^16.1.0, aunit ^26.0.0)
├── aegis_spark_lib.gpr         # Standalone SPARK Ada 2022 + ISO C23 static library GPRbuild project
├── aegis_spark.gpr             # Host validation executable GPRbuild project
├── gnat.adc                    # High-integrity Jorvik & zero-heap restriction pragmas
├── CMakeLists.txt              # Modern CMake 4.5 target-based build, CPS PACKAGE_INFO & SPDX 3.0.1 SBOM
├── CMakePresets.json           # CMake Presets Schema v11 (host-sim-*, dev-*, ci-debug, ci-tsan, qemu-arm64)
├── cmake/                      # Modular CMake helpers (FindAlire, CompilerWarnings, ProjectOptions, Sanitizers)
├── AGENTS.md                   # Root architectural invariants & Antigravity 2.34.0 rule index
├── .agents/rules/              # Scoped rules (spark-safety, c23-abi, cpp23, cmake, python)
├── .agents/plugins/spark-practice/ # Antigravity workspace TDD coach plugin (/spark-tdd-coach)
├── .agents/skills/             # Project Antigravity skills (pdf-notebook-splitter)
├── src/                        # SPARK Ada 2022 (.ads/.adb), ISO C23 (.c/.h) & Dual-Tier HAL (src/hal/*)
├── simulation/                 # Python 3.15 AI trajectory planner demo (agent_planner_demo)
├── target/qemu-virt-aarch64/   # Bare-metal ARM64 QEMU virt crate, linker script, startup ASM & minimal RTS
├── tests/                      # Multi-tier verification: AUnit (Ada), GoogleTest (C++23), pytest/Hypothesis
├── scripts/ci/                 # CI verifiers (clang-tidy, clang-format, SPARK contracts, stack, QEMU, hygiene)
├── scripts/tools/              # Utility CLIs (SPARK/C23/C++23 TDD practice coach & Gemini Notebook PDF splitter)
├── .devcontainer/              # Digest-pinned Ubuntu 24.04 DevContainer with Alire 2.1.1 & Pixi v0.86.0
├── .github/workflows/          # SHA-pinned GitHub Actions CI & OpenSSF Scorecard workflows
└── renovate.jsonc              # Renovate v45 dependency automation & lockstep toolchain grouping
```

[ci]: https://github.com/jamielapointe/aegis-spark/actions/workflows/ci.yml
[ci-badge]: https://github.com/jamielapointe/aegis-spark/actions/workflows/ci.yml/badge.svg?branch=main
[scorecard]: https://github.com/jamielapointe/aegis-spark/actions/workflows/scorecard.yml
[scorecard-badge]: https://github.com/jamielapointe/aegis-spark/actions/workflows/scorecard.yml/badge.svg?branch=main
[license]: LICENSE
[license-badge]: https://img.shields.io/github/license/jamielapointe/aegis-spark
[spark]: https://docs.adacore.com/spark2014-docs/html/ug/
[spark-badge]: https://img.shields.io/badge/SPARK%20Ada%202022-Gold%20Proof-02569B?logo=ada&logoColor=white
[c23]: https://en.cppreference.com/w/c/23
[c23-badge]: https://img.shields.io/badge/C-23-A8B9CC?logo=c&logoColor=white
[cpp23]: https://en.cppreference.com/w/cpp/23
[cpp23-badge]: https://img.shields.io/badge/C%2B%2B-23-00599C?logo=c%2B%2B&logoColor=white
[python]: https://docs.python.org/3.15/
[python-badge]: https://img.shields.io/badge/Python-3.15-3776AB?logo=python&logoColor=white
[cmake]: https://cmake.org
[cmake-badge]: https://img.shields.io/badge/CMake-4.5%2B-064F8C?logo=cmake&logoColor=white
[alire]: https://alire.ada.dev
[alire-badge]: https://img.shields.io/badge/Alire-2.1.1-02569B
[pixi]: https://pixi.sh
[pixi-badge]: https://img.shields.io/endpoint?url=https://raw.githubusercontent.com/prefix-dev/pixi/main/assets/badge/v0.json
[clang-tidy]: https://clang.llvm.org/extra/clang-tidy/
[clang-tidy-badge]: https://img.shields.io/badge/clang--tidy-CERT%20C%20%7C%20C%2B%2B23-262D3A?logo=llvm&logoColor=white
[clang-format]: https://clang.llvm.org/docs/ClangFormat.html
[clang-format-badge]: https://img.shields.io/badge/clang--format-Google-262D3A?logo=llvm&logoColor=white
[ruff]: https://github.com/astral-sh/ruff
[ruff-badge]: https://img.shields.io/endpoint?url=https://raw.githubusercontent.com/astral-sh/ruff/main/assets/badge/v2.json
[basedpyright]: https://docs.basedpyright.com/
[basedpyright-badge]: https://img.shields.io/badge/basedpyright-strict-2A6DB2?logo=python&logoColor=white
[platforms-badge]: https://img.shields.io/badge/platforms-linux--64%20%7C%20linux--aarch64%20%7C%20osx--arm64%20%7C%20qemu--arm64-lightgrey
[prek]: https://github.com/j178/prek
[prek-badge]: https://img.shields.io/badge/prek-enabled-brightgreen
[renovate]: https://docs.renovatebot.com/
[renovate-badge]: https://img.shields.io/badge/renovate-enabled-brightgreen?logo=renovate
