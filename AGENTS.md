# Aegis-SPARK — Agent Invariants & Architecture Guardrails

This document establishes the non-negotiable architectural invariants, safety standards, and development protocols for
all autonomous and human contributors to `aegis-spark`.

---

## 1. System Architecture: NVIDIA Halos on IGX Thor FSI & 4-Platform Matrix

`aegis-spark` models the fundamental safety split of the **NVIDIA Halos** architecture on the **NVIDIA IGX Thor** SoC
across four supported execution platforms and bare-metal ARM64 PIL:

1. **Untrusted AI Compute Domain (CCPLEX + Blackwell GPU)**:
   - High-rate trajectory planners, foundation models (Isaac GR00T, VLA policies), and agent frameworks (Python 3.15
     `aegis_spark` package, `google-antigravity` SDK `v0.1.24`, ADK, and ISO C++23 `AegisSpark::aegis_spark_cpp`).
   - Cannot be formally certified to ASIL-D / SIL-3.
2. **Deterministic Safety Supervisor Domain (Functional Safety Island / FSI)**:
   - Physically isolated lockstep cores executing a **Gold-proved SPARK Ada 2022** safety kernel (`Halos_Safety_Gate`,
     `Halos_Watchdog`, `Halos_HSM`, `Halos_Kinematics`, `Halos_Mailbox`, `Uart0_Mmio`) behind an `alignas(128)` ISO C23
     lock-free SPSC mailbox (`include/aegis_spark/`).
   - Enforces zero heap allocation, bounded execution loops, monotonic watchdogs, `Potentially_Invalid` FFI ingress
     validation, `Ghost => Static` zero-footprint proof specs, and fail-safe latching (`State_Fault_Estop`).
3. **4-Platform & Bare-Metal HAL Matrix (`Aegis.HAL.Registers`)**:
   - **Linux `x86_64`** (`linux-64` host SIL `src/hal/host_sim/` + cross-build host).
   - **Linux `arm64 / aarch64`** (`linux-aarch64` native SIL + `cross-linux-aarch64` Clang 23 toolchain & `qemu-aarch64`
     user-mode CTest emulation).
   - **macOS Apple Silicon `arm64`** (`osx-arm64` native SIL + bare-metal/cross host, `128B` L2 cache-line alignment).
   - **QNX `arm64 / aarch64`** (`src/hal/qnx_aarch64/` Neutrino HAL overlay, `qnx-aarch64` Clang 23 / `qcc` SDP 8.0
     toolchain + `gnat_aarch64_elf` ZFP / GNAT Pro `aarch64-nto-qnx` hooks, and freestanding `qnx-aarch64-ci` gate).
   - **Bare-Metal ARM64 PIL** (`src/hal/qemu_virt/` @ `16#0900_0000#` under `qemu-arm64` & `src/hal/igx_thor/` @
     `16#4000_1000#`).

---

## 2. Non-Negotiable Core Invariants & Scoped Rules

Detailed per-domain rules live in flat `.agents/rules/*.md` files (progressive disclosure; do not create subfolder
`AGENTS.md` or `GEMINI.md` files below workspace root):

| Rule file | Trigger | Scope |
| :--- | :--- | :--- |
| `.agents/rules/spark-safety.md` | `glob` | Mode-gated SPARK (`/ada-spark-pro`) & Ada 2022 shells/AUnit (`/ada-pro`), Jorvik, Gold VCs, Zero-Trust FFI, `qnx_aarch64` HAL |
| `.agents/rules/c23-abi.md` | `glob` | ISO C23 (`/c-pro`), `include/aegis_spark/*.h`, `alignas(128)` SPSC atomics, SPARK ABI parity |
| `.agents/rules/cpp23.md` | `glob` | ISO C++23 (`/cpp-pro`), `aegis_spark.hpp` `std::expected` RAII facade, GoogleTest, Google Benchmark |
| `.agents/rules/cmake.md` | `glob` | Modern CMake 4.5+ (`/cmake-pro`), Schema v11 4-platform presets, pure-Ada GPR, CPS/SPDX 3.0.1 SBOM |
| `.agents/rules/python.md` | `glob` | Python 3.15 (`/python-pro`), `python/src/aegis_spark/`, 23-family Ruff, `basedpyright` + `ty` |

### 2.1 SPARK Ada 2022 Kernel & Ada 2022 Outer Shells (`/ada-spark-pro`, `/ada-pro`)

- **Ada Standard & OS-Split GNAT FSF 16**: Explicit `pragma Ada_2022;` (`-gnat2022`, never `-gnatI` or `-gnatX*`,
  `Compiler'Local_Configuration_Pragmas`, `-fstack-usage`, `-gnatR2jms`) on all Ada units (`src/`, `target/`,
  `tests/aunit/`), formatted via `gnatformat --no-subprojects --check` (`pixi run ada-format-check`). Linux
  (`x86_64`/`aarch64`) selects `gnat_native=16.1.0 gprbuild=26.0.1` (`gnat-16.1.0-1+`); macOS `27.0+` `aarch64` requires
  `gnat_native=16.2.0-pre0 gprbuild=26.0.1` (`gnat-16.2.0-pre0+`), paired with `gnatprove >= 16.2.0` and
  `gnat_aarch64_elf >= 16.1.0` (`SPARK 25 + 26` cutoff; port-80 `http://www.ada-auth.org/...` LRM + canonical
  `https://docs.adacore.com/spark2014-docs/html/{lrm,ug}/index.html`).
- **Assurance Tiers (`gnatprove >= 16.2.0` + `spark-proof-verifier`)**:
  - **Silver Baseline**: 100% Absence of Run-Time Errors (AoRTE) proved across all 4 HAL overlays.
  - **Gold Safety Gates**: 100% Functional contracts (`Pre`, `Post`, `Contract_Cases`, `Always_Terminates`) proved under
    `--mode=all --level=4 --prover=cvc5,z3,altergo --checks-as-errors=on --proof-warnings=on --warnings=error` and
    audited via multi-level `gnatprove.out` + SARIF v2.1.0 (`verify_spark_contracts.py` / `audit_spark_proofs.py`).
- **Zero-Trust FFI Ingress, `--  SAFETY:` & 3-Underscore Ghost Stripping**: Exported `Convention => C` entrypoints use
  `Interfaces.C.C_bool`, explicit-width C enums, and raw `Interfaces.C.C_float` arrays with `Potentially_Invalid`
  (including untrusted `in out` state structs where host callers hold memory), checking `'Valid` / `'Valid_Scalars`
  before finite domain bounds, with `--  SAFETY:` within 3 lines above every escape hatch. All proof functions use
  `with Ghost => Static` (zero `_*___ghost_*` / `___ghost_` symbols across ELF and Mach-O archives).
- **Memory, 5-Property MMIO & Outer AUnit Sanitizers (`ada-idiom-verifier`)**: Kernel enforces
  `pragma Profile (Jorvik)`, `Overflow_Mode (General => Strict, Assertions => Minimized)` (`-gnato11`),
  `No_Finalization` + zero dynamic heap/secondary stack (`gnat.adc`), and `Full_Access_Only` MMIO registers using
  SPARK's 5 volatile properties (`Async_Readers`, `Async_Writers`, `Effective_Reads`, `Effective_Writes`, `No_Caching`).
  Outer `SPARK_Mode => Off` shells & `tests/aunit/` run under `/ada-pro` (`-gnata -gnateE -gnato13 -gnatVa`,
  `Initialize_Scalars` + `-Sin`, `GNAT.Debug_Pools`, and standalone GCC `pixi run test-aunit-asan` with OS-aware
  `detect_leaks=0` on macOS vs `1` on Linux).

### 2.2 ISO C23 Leaf, Public Headers & C++23 `std::expected` Facade (`/c-pro`, `/cpp-pro`)

- **Public Headers (`include/aegis_spark/`)**: Namespaced dual-language headers (`aegis_spark.h`, `halos_mailbox.h`,
  `halos_c_logger.h`, `detail/{abi_macros,stdbit_shim}.h`) with thin `src/*.h` shims and `[[nodiscard]] static inline`
  `*_checked` C23 wrappers (never define `#define restrict __restrict` in C++).
- **Zero Heap & `alignas(128)` ABI Parity**: Dynamic allocation (`malloc`/`free`) is forbidden on real-time paths.
  `struct aegis_mailbox_channel` enforces `alignas(128)` (`sizeof == 2304`), and `struct halos_safety_envelope` carries
  explicit `uint8_t reserved_pad[3]` (`sizeof == 28`).
- **C++23 Facade, GTest & Benchmarks**: `include/aegis_spark/aegis_spark.hpp` (`AegisSpark::aegis_spark_cpp`) exposes
  zero-heap `-fno-exceptions -fno-rtti` RAII + `std::expected<T, E>` wrappers (`RuntimeGuard`, `Watchdog`, `SafetyHsm`,
  `KinematicsGate`, `ComposedSafetyGate`, `MailboxChannel`), verified by `tests/gtest/` and
  `benchmarks/bench_halos_hotpath.cpp` under Google C++ Style (`.clang-format` 80 cols) and zero `clang-tidy` warnings.

### 2.3 Modern CMake 4.5+ & 4-Platform Presets (`/cmake-pro`)

- **Pure-Ada GPR + Out-of-Source CMake**: `aegis_spark_lib.gpr` compiles pure Ada (`Languages => ("Ada")`) isolated per
  preset via `-XAEGIS_BUILD_ROOT=${CMAKE_CURRENT_BINARY_DIR}/spark`; CMake compiles 100% of C23 and C++23 and exports
  clean Common Package Specification (`PACKAGE_INFO`) and SPDX 3.0.1 `SBOM` metadata (`AegisSpark::*`).
- **Canonical Schema v11 Presets (`CMakePresets.json`)**: `dev-debug`, `ci-debug` (ASan+UBSan), `dev-release`, `ci-tsan`
  (TSan), `sysroot-release`, `qemu-arm64`, `cross-linux-aarch64`, `qnx-aarch64`, and `qnx-aarch64-ci`. `.clangd` and
  `run_clang_tidy.py` resolve `build/dev-debug/compile_commands.json` (fallback `build/ci-debug`).

### 2.4 Python 3.15 Package, Antigravity Customizations & Tooling (`/python-pro`)

- **Installable Package (`python/src/aegis_spark/`)**: Packaged via `uv_build` (`module-root = "python/src"`,
  `module-name = "aegis_spark"`, `py.typed`, CLI `aegis-planner-demo`), while standalone `pixi.toml` manages conda/PyPI
  lockfiles and `pixi run` tasks (`cmake-fmt` isolated on Python 3.14 for `gersemi`).
- **128B FFI & SDK v0.1.24 Planner**: `aegis_spark.ffi` allocates 128-byte aligned mailboxes via
  `allocate_aligned_mailbox()` and rejects sanitizer/cross binaries (`asan`, `tsan`, `ci-debug`, `ci-tsan`, `qnx`,
  `cross`, `qemu`) in `locate_shared_library()`. `aegis_spark.planner` defaults to zero-credential `--backend offline`
  and supports opt-in live `google-antigravity` `v0.1.24` (`--backend gemini | litert | local-openai`).
- **Quality & Customizations**: Enforce PEP 649 annotations (`TID251`), 23-family Ruff (`RUF201` full rule names),
  strict `basedpyright` + `ty check`, `deptry` + `pip-audit`, `tombi`, `rumdl` (120 cols), and `.agents/skills.json`
  exposing `/spark-tdd-coach` (`.agents/plugins/spark-practice/`).

---

## 3. Collaboration & Lifecycle Protocol (`/github-flow-lifecycle`)

1. **GitHub Issue & Branch Isolation**: Link every task to an open issue on `feat|fix|chore/<issue>-<slug>` (never push
   directly to `main`).
2. **Local Verification Gates**: Run `pixi run prek`, `pixi run audit`, and `pixi run ci` locally before pushing (never
   pass `--no-verify`).
3. **Pull Request & Remote CI**: Reference `Closes #<issue>` with reproducible verification logs; all SHA-pinned GitHub
   Actions checks (`Lint, Hygiene & C23 Clang-Tidy`, `SPARK Gold Proof & Verification`, `Cross-Compilation & Packaging`)
   must pass before merge.

---

## 4. Workspace Hygiene & Security Guardrails

- **Cross-Platform Portability**: Never commit `alire/`, `config/`, `obj/`, `bin/`, `lib/`, `build/`, `.pixi/`,
  `*.sarif`, or `.als-alire`, and never hardcode machine paths (`/Users/...`, `/Library/Developer/...`, `/home/...`).
- **Deletion & Secret Safety**: Never create paths containing `~` or `$` or run unconstrained `rm -rf`. Keep
  `[extend] useDefault = true` in `.gitleaks.toml` and zero credentials/keys (`AIza...`), enforced by `gitleaks` and
  `agent_ci_hygiene.py`.
- **Context Budget Hygiene**: Ephemeral agent scratch paths (`.agents/scratch/`, `.agents/swarm/`, `.agents/teamwork/`,
  `.gemini/`, `.antigravity/`, `/TEST_INFRA.md`, `/PROJECT.md`, `/AGENT.md`, `/GEMINI.md`, `/CLAUDE.md`) must stay
  gitignored. Keep `AGENTS.md`, every `.agents/rules/*.md`, and every `SKILL.md` strictly `< 24,000` bytes.
