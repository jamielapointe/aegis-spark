---
trigger: glob
description: SPARK Ada 2022 formal verification, Jorvik zero-heap restrictions, 4-overlay HAL MMIO volatility, Ghost => Static, and Potentially_Invalid FFI contracts.
globs: "src/**/*.ads, src/**/*.adb, target/**/*.ads, target/**/*.adb, tests/aunit/**/*.ads, tests/aunit/**/*.adb, **/*.gpr, **/*.adc, **/alire.toml"
---

# Rule: SPARK Ada 2022 Formal Verification & Safety Standards

- **Applies to**: `src/**/*.ad{s,b}`, `target/qemu-virt-aarch64/**`, `tests/aunit/**`, `**/*.gpr`, `**/*.adc`,
  `**/alire.toml`
- **Skill Reference**: `/ada-spark-pro`

---

## 1. Language Standard, Formatting & Pragma Rules

1. **Ada 2022 Enforced**: Every `.ads` and `.adb` unit (including AUnit suites and bare-metal targets) must begin with
   `pragma Ada_2022;` and pass `gnatformat --check` (`pixi run ada-format-check`).
2. **Explicit SPARK Mode**:
   - Every package specification (`.ads`) must declare `with SPARK_Mode => On;` or `pragma SPARK_Mode (On);`.
   - `SPARK_Mode => Off` is permitted **only** in thin FFI or OS/MMIO mapping package bodies (`.adb`) with an explicit
     inline safety rationale comment, test harnesses (`tests/aunit/`), or bare-metal startup hooks.
3. **Static Ghost Stripping (`with Ghost => Static`)**:
   - Declare pure deductive specification predicates (`Is_Zero_Torque`, `Heartbeat_Is_Fresh`, `Torques_Within_Envelope`,
     `In_Fault`, `Within_Kinematic_Envelope`) with `with Ghost => Static` so zero `____ghost_*` symbols ever enter
     `libaegis_spark.{a,so,dylib}` (enforced via `nm` in `scripts/ci/verify_spark_contracts.py`).
4. **No Unchecked Conversions Without Rationale**:
   - `Ada.Unchecked_Conversion` is forbidden on verified safety types; isolate hardware address overlays inside
     `src/hal/*` behind bit-exact record representation clauses.

---

## 2. Formal Verification Tiers (`gnatprove` ^16.2.0)

Both `aegis_spark_lib.gpr` and `aegis_spark.gpr` declare `package Prove` with `--mode=all`, `--prover=cvc5,z3,altergo`,
`--checks-as-errors=on`, `--proof-warnings=on`, `--warnings=error`, `--report=all`, `--no-subprojects`, and `-j0`.

1. **Silver Baseline (AoRTE)**: Prove 100% Absence of Run-Time Errors across all HAL overlays (`host_sim`, `qemu_virt`,
   `igx_thor`, `qnx_aarch64`).
2. **Gold Tier (Functional Safety Invariants)**:
   - Enforce complete functional contracts (`Pre`, `Post`, `Contract_Cases`, `Type_Invariant`, `Always_Terminates`)
     proving deterministic zero-torque fail-safe latching (`State_Fault_Estop`).
   - `pixi run verify-spark` runs **after** `prove-ci`, auditing multi-level `**/gnatprove/gnatprove.out` and SARIF
     v2.1.0 `gnatprove.sarif` reports across `obj/` and `build/*/spark/obj/`.
3. **Loop & Annotation Discipline**:
   - Every state-modifying or register-polling loop must declare `pragma Loop_Invariant` (plus `Loop_Variant` on `while`
     loops).
   - Never silence proof failures with `pragma Annotate (GNATprove, False_Positive | Intentional, ...)`; any justified
     hardware annotation requires a 4th physical-safety justification argument.

---

## 3. Deterministic Memory, Overflow & Pure-Ada Packaging (`gnat.adc`, `aegis_spark_lib.gpr`)

1. **Jorvik, Minimized Overflow & Zero Heap (`gnat.adc`)**:
   - Enforce `pragma Profile (Jorvik);`, `pragma Partition_Elaboration_Policy (Sequential);`,
     `pragma Overflow_Mode (General => Strict, Assertions => Minimized);` (paired with `-gnato11` so runtime assertions
     never pull `System.Bignums` onto the forbidden secondary stack), `No_Allocators`, `No_Local_Allocators`,
     `No_Anonymous_Allocators`, `No_Implicit_Heap_Allocations`, `No_Finalization`, `No_Secondary_Stack`,
     `No_Exception_Propagation`, and `No_Recursion`.
   - Compile with `-fcallgraph-info=su,da` and `-Wframe-larger-than=4096`, verified by `pixi run verify-stack` across
     `build/*/spark/obj` and `obj/`.
2. **Pure-Ada Stand-Alone Library & Cross Hooks (`aegis_spark_lib.gpr`)**:
   - Keep `for Languages use ("Ada");` and `Library_Auto_Init => "True"` (never compile C files inside
     `aegis_spark_lib.gpr`; CMake owns all C23/C++23 compilation).
   - Honor `AEGIS_BUILD_ROOT` (out-of-source CMake isolation under `build/<preset>/spark`), `AEGIS_ADA_TARGET`,
     `AEGIS_ADA_RTS`, and `AEGIS_PIC` for `gnat_aarch64_elf` ZFP and GNAT Pro `aarch64-nto-qnx` cross builds.

---

## 4. 4-Overlay HAL MMIO & `Potentially_Invalid` C23 FFI Ingress

1. **HAL Overlays (`AEGIS_TARGET_MODE`)**:
   - `host_sim` (`src/hal/host_sim/`): Mock RAM registers for Linux `x86_64`/`aarch64` and macOS `arm64` SIL.
   - `qnx_aarch64` (`src/hal/qnx_aarch64/`): QNX Neutrino `aarch64` virtual device register aperture tier.
   - `qemu_virt` (`src/hal/qemu_virt/`): Bare-metal ARM64 PL011 UART0 at `16#0900_0000#` (`target/qemu-virt-aarch64/`).
   - `igx_thor` (`src/hal/igx_thor/`): Target FSI peripheral map at `16#4000_1000#`.
   - All volatile MMIO register objects declare Ada 2022 `Full_Access_Only` alongside exact `Async_Writers`,
     `Async_Readers`, `Effective_Reads`, and `Effective_Writes` aspects.
2. **Non-Vacuous `Potentially_Invalid` C23 ABI Ingress**:
   - Decouple raw C23 FFI boundary float arrays (`array (Dof_Index) of Interfaces.C.C_float`) from constrained SPARK
     subtypes (`Safe_Torque_Scalar`) and annotate exported `Convention => C` subprograms with `Potentially_Invalid`
     (`SPARK RM 13.9.1`).
   - Check `'Valid` on raw C floats first (`NaN`/`±Inf` -> `Halos_Err_Non_Finite_Input` / `Fault_Non_Finite_Input`),
     then test finite domain bounds (`600.0` -> `Halos_Err_Torque_Limit_Exceeded` / `Fault_Kinematic_Torque`), without
     suppressing `"attribute ""Valid"" is assumed to return True"`.
   - Enforce `Alignment => 128` (`Size => 2304 * 8`) on `Aegis_Mailbox_Channel` and stateless Gold-proved
     `Halos_Mailbox.Validate_Message` over C23 `<stdatomic.h>` slot pops.
