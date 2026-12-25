# Aegis-SPARK (`aegis-spark`)

> [!WARNING]
> **Repository Archived — Portfolio Consolidation**
>
> `jamielapointe/aegis-spark` is being archived under the 4-to-2 portfolio consolidation and is preserved in read-only
> form for historical reference. Active development and migrated components continue across its three successor
> repositories:
>
> - [`jamielapointe/lc_dsa_practice`](https://github.com/jamielapointe/lc_dsa_practice) — 14-module SPARK Ada 2022 katas
>   & bare-metal ARM64 PL011 MMIO
> - [`Panoptic-Huginn/talos-robotics`](https://github.com/Panoptic-Huginn/talos-robotics) — SPARK 2014 Gold Simplex CBF
>   safety kernel & robotics simulation platform
> - [`Panoptic-Huginn/mimir-agent-kit`](https://github.com/Panoptic-Huginn/mimir-agent-kit) — `pdf-notebook-splitter`
>   skill & utility script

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

Formally verified **SPARK Ada 2022** and **ISO C23** real-time robotics safety kernel and command interceptor modeled on
the **NVIDIA Halos** / **IGX Thor Functional Safety Island (FSI)** architecture, featuring a zero-heap **ISO C++23**
`std::expected` RAII facade, an installable **Python 3.15** (`google-antigravity` SDK `v0.1.24`) planner and Hypothesis
fuzzing package, and out-of-source **CMake 4.5+** orchestration across **Linux `x86_64`**, **Linux `arm64/aarch64`**,
**macOS Apple Silicon `arm64`**, **QNX `arm64/aarch64`**, and **bare-metal ARM64 QEMU**.

## Architecture & 4-Platform Support Matrix

| Target Platform | CMake Preset(s) | HAL Overlay (`AEGIS_TARGET_MODE`) | Verification & Execution Mode |
| :--- | :--- | :--- | :--- |
| **Linux `x86_64`** | `dev-debug`, `ci-debug`, `dev-release`, `ci-tsan`, `sysroot-release` | `host_sim` (`src/hal/host_sim/`) | Native Host SIL, Gold `gnatprove`, AUnit, GTest (ASan/UBSan/TSan), GBench, `pytest`/Hypothesis |
| **Linux `arm64 / aarch64`** | Native presets + `cross-linux-aarch64` | `host_sim` (`src/hal/host_sim/`) | Native `linux-aarch64` SIL + Clang 23 cross-sysroot build (`gnat_aarch64_elf` ZFP PIC) & `qemu-aarch64` CTest |
| **macOS Apple Silicon (`arm64`)** | `dev-debug`, `ci-debug`, `dev-release`, `ci-tsan` | `host_sim` (`src/hal/host_sim/`) | Native `osx-arm64` SIL (`alignas(128)` Apple Silicon L2 cache-line SPSC parity) + cross/PIL host |
| **QNX `arm64 / aarch64`** | `qnx-aarch64`, `qnx-aarch64-ci` | `qnx_aarch64` (`src/hal/qnx_aarch64/`) | QNX SDP 8.0 Clang 23 / `qcc` + GNAT Pro `aarch64-nto-qnx` or `gnat_aarch64_elf` ZFP + freestanding ELF `EM_AARCH64` CI |
| **Bare-Metal ARM64 PIL** | `qemu-arm64` | `qemu_virt` (`16#0900_0000#`) & `igx_thor` (`16#4000_1000#`) | Cortex-A72 ELF (`target/qemu-virt-aarch64/`) under `qemu-system-aarch64 -M virt -icount` semihosting smoke test |

### Core Subsystems

- **Gold-Proved SPARK Ada 2022 Safety Kernel & Ada 2022 Verification Suites (`src/*.ad{s,b}`, `tests/aunit/`)**:
  - Proves **Silver Absence of Run-Time Errors (AoRTE)** and **Gold Functional Contracts** (`gnatprove >= 16.2.0` with
    `cvc5`, `z3`, `altergo`, `--checks-as-errors=on --proof-warnings=on`, SARIF v2.1.0 audit, `/ada-spark-pro` +
    `spark-proof-verifier`, and `Ghost => Static` zero-`___ghost_` symbol stripping across ELF and Mach-O archives).
  - Enforces Zero-Trust `Potentially_Invalid` C23 FFI ingress over raw `Interfaces.C.C_float` arrays, `C_bool`, and
    fixed-width C enums so IEEE-754 `NaN`/`Inf`, corrupt enum bits, and finite envelope breaches (`600.0 Nm`)
    deterministically latch `State_Fault_Estop` with zeroed 6-DOF outputs.
  - Enforces `pragma Profile (Jorvik)`, `Full_Access_Only` 5-property volatile MMIO (`Async_Readers`, `Async_Writers`,
    `Effective_Reads`, `Effective_Writes`, `No_Caching`), `No_Finalization` + zero heap/secondary stack (`gnat.adc`),
    bounded `<= 4096 B` `.su` / callgraph stack frames, and `/ada-pro` + `ada-idiom-verifier` AUnit suites
    (`GNAT.Debug_Pools` + standalone OS-aware GCC ASan/UBSan `pixi run test-aunit-asan`).
- **ISO C23 SPSC Transport & C++23 `std::expected` Facade (`include/aegis_spark/`, `src/*.c`)**:
  - Namespaced public headers (`aegis_spark.h`, `halos_mailbox.h`, `halos_c_logger.h`) providing an `alignas(128)`
    lock-free `<stdatomic.h>` SPSC ring mailbox (`sizeof == 2304`), `[[nodiscard]] static inline` `*_checked` C23
    wrappers, and compile-time `static_assert(sizeof/alignof/offsetof)` parity.
  - Header-only ISO C++23 (`-fno-exceptions -fno-rtti`) RAII facade (`include/aegis_spark/aegis_spark.hpp`, target
    `AegisSpark::aegis_spark_cpp`) exposing `RuntimeGuard`, `Watchdog`, `SafetyHsm`, `KinematicsGate`,
    `ComposedSafetyGate`, and `MailboxChannel` returning `std::expected<T, E> noexcept`, benchmarked via Google
    Benchmark (`benchmarks/bench_halos_hotpath.cpp`).
- **Installable Python 3.15 Package & Antigravity SDK v0.1.24 Planner (`python/src/aegis_spark/`)**:
  - PEP 561 `uv_build` package providing `aegis_spark.ffi` (`allocate_aligned_mailbox()` 128B alignment and
    sanitizer-safe `locate_shared_library()`) and `aegis_spark.planner` (`aegis-planner-demo`), featuring deterministic
    zero-credential `--backend offline` synthesis alongside opt-in live `google-antigravity` `v0.1.24` backends
    (`--backend gemini | litert | local-openai`) and Rich TUI telemetry.

## Quick Start

### 1. Provision Toolchains (`pixi` + `alr`)

```bash
pixi install --all
# Linux (x86_64 / aarch64):
alr toolchain --select gnat_native=16.1.0 gprbuild=26.0.1
# macOS 27.0+ Apple Silicon (aarch64):
alr toolchain --select gnat_native=16.2.0-pre0 gprbuild=26.0.1
# Optional cross/PIL toolchains: gnat_aarch64_elf>=16.1.0 (via Alire), qemu-system-aarch64 (or Docker), QNX SDP 8.0
```

### 2. Formal Proofs, 4-Platform Builds & Verification

```bash
# 1. Gold SPARK formal proofs, SARIF/Ghost audit, Ada formatting, static stack bounds & standalone GCC AUnit ASan/UBSan
pixi run prove-ci
pixi run verify-spark
pixi run verify-stack
pixi run ada-format-check
pixi run test-aunit-asan

# 2. CMake 4.5+ Host Workflows (dev-debug, ASan/UBSan ci-debug, TSan ci-tsan, Release CPS + SPDX 3.0.1 SBOM)
pixi run cmake-workflow
pixi run test-gtest-asan
pixi run test-tsan
pixi run cmake --workflow --preset dev-release
pixi run cmake --install build/dev-release --prefix build/dev-release/stage

# 3. Cross-Compilation & Bare-Metal ARM64 PIL Gates (Linux aarch64, QNX aarch64, QEMU Cortex-A72)
pixi run check-cross-linux-aarch64
pixi run check-cross-qnx
pixi run test-qemu

# 4. Python 3.15 Wheel Build, pytest 9.2 + Hypothesis Stateful Fuzzing & Trajectory Planner Demo
pixi run test-python
pixi run aegis-planner-demo --steps 100 --mode all --backend offline
# Live Antigravity SDK v0.1.24 backends (opt-in):
# GEMINI_API_KEY=... pixi run aegis-planner-demo --backend gemini --model gemini-2.5-flash
# pixi run aegis-planner-demo --backend local-openai --base-url http://127.0.0.1:11434/v1 --model gemma3:4b
# pixi run aegis-planner-demo --backend litert --litert-model-path /path/to/model.litertlm

# 5. SPARK/C23/C++23 TDD Practice Katas (/spark-tdd-coach), PDF Splitter & Full Local CI Gate
pixi run spark-practice list
pixi run split-pdf --pdf /path/to/manual.pdf --split-for-notebook --out-dir /tmp/notebook_parts
pixi run prek
pixi run audit
pixi run ci
```

## CMake 4.5+ C23 & C++23 Consumer Integration

Installed `dev-release` / `sysroot-release` prefixes export both CMake config packages and Common Package Specification
(`aegis_spark.cps`) + SPDX 3.0.1 SBOM (`aegis_spark.spdx.json`) artifacts:

```cmake
find_package(AegisSpark CONFIG REQUIRED)

# Link C23 leaf libraries + shared SPARK safety kernel or header-only C++23 std::expected facade:
target_link_libraries(my_controller PRIVATE AegisSpark::aegis_spark_cpp AegisSpark::aegis_spark_shared)
```

```cpp
#include <array>
#include "aegis_spark/aegis_spark.hpp"

auto RunCycle(aegis_spark::ComposedSafetyGate& gate, uint64_t now_ns) noexcept {
  const std::array<float, aegis_spark::kDofCount> pos{};
  const std::array<float, aegis_spark::kDofCount> vel{0.5F, 0.5F, 0.5F, 0.5F, 0.5F, 0.5F};
  const std::array<float, aegis_spark::kDofCount> tau{12.0F, 10.0F, 8.0F, 6.0F, 4.0F, 2.0F};
  return gate.Intercept(now_ns, pos, vel, tau);  // std::expected<InterceptOutput, HalosHsmStatus>
}
```

## Repository Structure

```text
aegis-spark/
├── pixi.toml                       # Hermetic Pixi workspace, LLVM 23.1+, CMake 4.5+, GBench, Python 3.15 & tasks
├── pyproject.toml                  # PEP 621/735 (uv_build -> python/src/aegis_spark), Ruff, basedpyright, ty, pytest
├── alire.toml                      # Root Alire crate manifest (gnat >=16.1, gnatprove >=16.2.0, gnatformat ^26.0.0)
├── aegis_spark_lib.gpr             # Pure-Ada standalone static library GPRbuild + gnatprove project
├── aegis_spark.gpr                 # Standalone host validation executable GPRbuild project
├── gnat.adc                        # High-integrity Jorvik, Minimized overflow & zero-heap restriction pragmas
├── CMakeLists.txt                  # Declarative CMake 4.5+ build, CPS PACKAGE_INFO & SPDX 3.0.1 SBOM export
├── CMakePresets.json               # Schema v11 presets (dev-*, ci-*, sysroot-release, qemu-arm64, cross-*, qnx-*)
├── cmake/                          # Modular CMake helpers & cross toolchains (aarch64-linux-gnu, qnx-aarch64)
├── include/aegis_spark/            # Public C23 headers (aegis_spark.h, halos_mailbox.h) & C++23 facade (.hpp)
├── src/                            # SPARK Ada 2022 (.ads/.adb), ISO C23 (.c) & 4-Overlay HAL (host_sim, qnx, qemu, thor)
├── python/src/aegis_spark/         # Installable Python 3.15 package (ffi.py 128B ctypes + planner/ Antigravity SDK)
├── target/qemu-virt-aarch64/       # Bare-metal ARM64 QEMU virt crate, boot.S, virt.ld & minimal GNAT RTS
├── tests/                          # Verification suites: AUnit (Ada), GoogleTest (C++23), pytest + Hypothesis
├── benchmarks/                     # C++23 Google Benchmark hot-path WCET & SPSC throughput suite
├── scripts/ci/                     # CI gates (clang-tidy, clang-format, SPARK SARIF/Ghost, stack, QEMU, hygiene)
├── scripts/tools/                  # Utility CLIs (SPARK/C23/C++23 TDD practice coach & Gemini Notebook PDF splitter)
├── AGENTS.md                       # Root architectural invariants & progressive-disclosure rule index (< 24 KB)
├── SECURITY.md                     # Coordinated vulnerability disclosure policy (OpenSSF Scorecard compliant)
├── CONTRIBUTING.md                 # 4-platform toolchain setup & GitHub Flow contribution lifecycle
└── .agents/                        # skills.json, scoped rules/*.md, spark-practice plugin & pdf-notebook-splitter
```

[ci]: https://github.com/jamielapointe/aegis-spark/actions/workflows/ci.yml
[ci-badge]: https://github.com/jamielapointe/aegis-spark/actions/workflows/ci.yml/badge.svg?branch=main
[scorecard]: https://github.com/jamielapointe/aegis-spark/actions/workflows/scorecard.yml
[scorecard-badge]: https://github.com/jamielapointe/aegis-spark/actions/workflows/scorecard.yml/badge.svg?branch=main
[license]: LICENSE
[license-badge]: https://img.shields.io/github/license/jamielapointe/aegis-spark
[spark]: https://docs.adacore.com/spark2014-docs/html/ug/index.html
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
[platforms-badge]: https://img.shields.io/badge/platforms-linux--x86__64%20%7C%20linux--aarch64%20%7C%20macos--arm64%20%7C%20qnx--aarch64%20%7C%20qemu--arm64-lightgrey
[prek]: https://github.com/j178/prek
[prek-badge]: https://img.shields.io/badge/prek-enabled-brightgreen
[renovate]: https://docs.renovatebot.com/
[renovate-badge]: https://img.shields.io/badge/renovate-enabled-brightgreen?logo=renovate
