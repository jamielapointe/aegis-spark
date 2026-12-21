# Contributing to `aegis-spark`

Thank you for contributing to `aegis-spark`. Because this repository implements a formally verified **SPARK Ada 2022**,
**ISO C23**, **ISO C++23**, and **Python 3.15** safety supervisor modeled on the NVIDIA Halos / IGX Thor Functional
Safety Island (FSI) architecture, every change must satisfy deterministic build, proof, sanitizer, and hygiene gates.

## 1. Prerequisites & Toolchain Setup

1. **Pixi (`>= 0.84.2`)**: Provisions LLVM/Clang 23.1.6+, CMake 4.5+, Ninja, GoogleTest, Google Benchmark, Python
   3.15.2+, Ruff, `basedpyright`, `ty`, `pytest`, Hypothesis, `deptry`, `pip-audit`, `tombi`, `rumdl`, `prek`, and the
   isolated `cmake-fmt` (`gersemi`) environment:

   ```bash
   pixi install --all
   ```

2. **Alire (`alr 2.1.1+`)**: Provisions OS-split GNAT FSF 16 (`gnat_native=16.1.0` / `gnat-16.1.0-1+` on Linux
   `x86_64`/`aarch64`; `gnat_native=16.2.0-pre0` / `gnat-16.2.0-pre0+` required on macOS `27.0+` `aarch64`),
   `gprbuild=26.0.1`, `gnatprove >= 16.2.0`, `gnatformat`, and `gnat_aarch64_elf >= 16.1.0` (for bare-metal `qemu-arm64`
   PIL and `cross-linux-aarch64` / `qnx-aarch64` ZFP static archives):

   ```bash
   # Linux (x86_64 / aarch64):
   alr toolchain --select gnat_native=16.1.0 gprbuild=26.0.1

   # macOS 27.0+ Apple Silicon (aarch64):
   alr toolchain --select gnat_native=16.2.0-pre0 gprbuild=26.0.1
   ```

3. **Optional Cross & PIL Targets**:
   - **Bare-Metal ARM64 PIL (`qemu-arm64`)**: Install `qemu-system-aarch64` natively or run Docker Desktop / Engine for
     automatic containerized QEMU fallback (`pixi run test-qemu`).
   - **QNX Neutrino `aarch64` (`qnx-aarch64`)**: Source `~/qnx800/qnxsdp-env.sh` when QNX SDP 8.0 is installed, or run
     the freestanding `qnx-aarch64-ci` ELF `EM_AARCH64` verification preset without proprietary SDKs.

## 2. GitHub Flow Contribution Lifecycle

All changes must follow the repository's GitHub Flow lifecycle (never push directly to `main`):

1. **Open or Link a GitHub Issue**: Describe the bug, formal contract enhancement, or platform feature.

2. **Create an Isolated Branch**: Use `feat/<issue>-<slug>`, `fix/<issue>-<slug>`, or `chore/<issue>-<slug>`.

3. **Follow Scoped Architectural Rules**: Review [AGENTS.md](AGENTS.md) and `.agents/rules/*.md`:
   - **SPARK Ada 2022 & Ada 2022 Shells** (`.agents/rules/spark-safety.md`, `/ada-spark-pro` + `spark-proof-verifier`,
     `/ada-pro` + `ada-idiom-verifier`): `pragma Ada_2022;` (`-gnat2022`, never `-gnatI` or `-gnatX*`), mode-gated
     `SPARK_Mode => On` kernel specs (`Zero-Trust Potentially_Invalid` C23 FFI ingress, `Ghost => Static`
     zero-`___ghost_` stripping across ELF/Mach-O, `Full_Access_Only` 5-property volatile MMIO, `Profile (Jorvik)`,
     `No_Finalization`, zero heap, and 4-overlay
     `--level=4 --prover=cvc5,z3,altergo --checks-as-errors=on --proof-warnings=on --warnings=error` Gold VCs) paired
     with `/ada-pro` outer shells & `AUnit` suites (`-gnata -gnateE -gnato13 -gnatVa`, `Initialize_Scalars` + `-Sin`,
     `--  SAFETY:` comments, `GNAT.Debug_Pools`, and standalone GCC `pixi run test-aunit-asan`).
   - **ISO C23 & C++23** (`.agents/rules/c23-abi.md`, `.agents/rules/cpp23.md`): Namespaced headers under
     `include/aegis_spark/`, `alignas(128)` SPSC mailbox parity, `-fno-exceptions -fno-rtti` `std::expected` RAII
     facade, Google C++ Style (`.clang-format` 80 cols), and zero `clang-tidy` warnings.
   - **Modern CMake 4.5+** (`.agents/rules/cmake.md`): Out-of-source Schema v11 presets (`dev-debug`, `ci-debug`,
     `dev-release`, `ci-tsan`, `sysroot-release`, `qemu-arm64`, `cross-linux-aarch64`, `qnx-aarch64`, `qnx-aarch64-ci`),
     CPS `PACKAGE_INFO`, SPDX 3.0.1 `SBOM`, and `pixi run cmake-format-check`.
   - **Python 3.15** (`.agents/rules/python.md`): Installable `python/src/aegis_spark/` package (`uv_build`), PEP 649
     native annotations (no `from __future__ import annotations`), 23-family Ruff (`RUF201` full rule names), strict
     `basedpyright` + `ty check`, and `pytest` + Hypothesis stateful fuzzing.

4. **Run Mandatory Local Verification Gates** (never pass `--no-verify` to `git commit`):

   ```bash
   pixi run prek
   pixi run audit
   pixi run ci
   ```

5. **Open a Pull Request**: Reference the tracking issue (`Closes #<issue>`) and include verification summary logs. All
   GitHub Actions checks must pass before merge.

## 3. Security & Hygiene Guardrails

- Never commit build/toolchain outputs (`build/`, `obj/`, `bin/`, `lib/`, `alire/`, `config/`, `.pixi/`, `*.sarif`),
  machine-specific paths (`/Users/...`, `/home/...`), literal `~` or `$` filenames, or secrets/API keys.
- Report security or safety-gate vulnerabilities privately per [SECURITY.md](SECURITY.md).
