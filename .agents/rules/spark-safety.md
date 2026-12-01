---
trigger: glob
description: SPARK Ada 2022 formal verification, Jorvik zero-heap restrictions, Dual-Tier HAL MMIO volatility, and C23 FFI ingress contracts.
globs: "src/**/*.ads, src/**/*.adb, target/**/*.ads, target/**/*.adb, tests/aunit/**/*.ads, tests/aunit/**/*.adb, *.gpr, target/**/*.gpr, tests/**/*.gpr, gnat.adc, alire.toml, target/**/alire.toml"
---

# Rule: SPARK Ada 2022 Formal Verification & Safety Standards

- **Applies to**: `src/**/*.ads`, `src/**/*.adb`, `target/qemu-virt-aarch64/**`, `tests/aunit/**`, `*.gpr`, `gnat.adc`,
  `alire.toml`
- **Skill Reference**: `/ada-spark-pro`

---

## 1. Language Standard & Pragma Rules

1. **Ada 2022 Enforced**: Every `.ads` and `.adb` unit must begin with:

   ```ada
   pragma Ada_2022;
   ```

2. **Explicit SPARK Mode**:
   - Every package specification (`.ads`) must declare `with SPARK_Mode => On;` or `pragma SPARK_Mode (On);`.
   - `SPARK_Mode => Off` is permitted **only** in thin FFI package bodies (`.adb`) interfacing directly with C23
     functions, test harnesses (`tests/aunit/`), or bare-metal startup hooks.

3. **No Unchecked Conversions Without Rationale**:
   - `Ada.Unchecked_Conversion` is forbidden on verified safety types.
   - Any raw hardware address overlay (`System.Storage_Elements.To_Address`) must be isolated behind an explicit record
     representation clause in `src/hal/*` and justified with a physical safety comment.

---

## 2. Formal Verification Tiers (`gnatprove` ^16.2.0)

All SPARK code must pass `gnatprove` (`pixi run prove-ci`) with zero unproved VCs and zero warnings:

```bash
alr --non-interactive gnatprove --level=4 --prover=cvc5,z3,altergo --warnings=error --report=all -j0
```

1. **Silver Baseline (AoRTE)**:
   - Prove Absence of Run-Time Errors across 100% of SPARK units: no buffer overflows, no divide-by-zero, no numeric or
     float overflow, no range violations, and no uninitialized reads.
2. **Gold Tier (Functional Safety Invariants)**:
   - Enforce complete functional contracts (`Pre`, `Post`, `Contract_Cases`, `Type_Invariant`, `Always_Terminates`).

   - Safety monitors (`Halos_Safety_Gate`, `Halos_Watchdog`, `Halos_HSM`, `Halos_Kinematics`) must prove fail-safe
     latching:

     ```ada
     Contract_Cases =>
       (State = State_Fault_Estop =>
          State'Result = State_Fault_Estop and
          (for all J in Dof_Index => Safe_Torque (J) = 0.0),
        others => ...);
     ```

3. **Loop Verification**:
   - Every loop modifying state or polling hardware registers must declare `pragma Loop_Invariant` and (for `while`
     loops) `pragma Loop_Variant (Increases/Decreases => ...)`.
4. **Annotation Discipline**:
   - Never silence a proof failure with `pragma Annotate (GNATprove, False_Positive/Intentional, ...)`.
   - Any permitted hardware MMIO annotation must provide a 4th argument explaining the physical safety rationale.

---

## 3. Deterministic Memory, Stack & Concurrency (`gnat.adc`)

1. **Jorvik Profile & Elaboration**:

   ```ada
   pragma Profile (Jorvik);
   pragma Partition_Elaboration_Policy (Sequential);
   ```

2. **Zero Heap & Bounded Stack**:

   ```ada
   pragma Restrictions (No_Allocators);
   pragma Restrictions (No_Implicit_Heap_Allocations);
   pragma Restrictions (No_Secondary_Stack);
   pragma Restrictions (No_Recursion);
   ```

   - Compile with `-fcallgraph-info=su,da` so `pixi run verify-stack` (`scripts/ci/verify_static_stack.py`) statically
     proves worst-case stack bounds and zero dynamic stack frames.

3. **Bounded Types on Hot Paths**:
   - Subprograms must not return unconstrained types (`String`, `array (Positive range <>)`). Use fixed-size constrained
     arrays or `out` parameters.

4. **Standalone Library Packaging (`aegis_spark_lib.gpr`)**:
   - Maintain `Library_Auto_Init => "True"` so foreign C23, C++23, and Python `ctypes` hosts elaborate Ada packages
     deterministically without manual `adainit` boilerplate.

---

## 4. Dual-Tier HAL MMIO & Volatile Modeling (`Aegis.HAL.Registers`)

1. **Backend Selection (`AEGIS_TARGET_MODE`)**:
   - `host_sim` (`src/hal/host_sim/`): Mock RAM registers for deterministic Host SIL execution.
   - `qemu_virt` (`src/hal/qemu_virt/`): Bare-metal ARM64 PL011 UART0 at `16#0900_0000#` (`target/qemu-virt-aarch64/`).
   - `igx_thor` (`src/hal/igx_thor/`): Target FSI peripheral map at `16#4000_1000#`.
2. **Record Representation & Fine-Grained SPARK Volatility**:
   - Map peripheral registers using bit-exact representation clauses (`Size => 32`, `at 0 range ...`).
   - Status/sensor registers: `Async_Writers => True`.
   - Command/TX registers: `Async_Readers => True`.
   - Read-side-effect FIFOs: `Effective_Reads => True`.
   - Action-triggering writes: `Effective_Writes => True`.

---

## 5. C23 ABI Boundary Ingress

- External C23/C++23/Python callers are untrusted by `gnatprove`.

- Every exported subprogram with `Convention => C` must validate all incoming scalar and array fields with `'Valid`
  before delegating to the Gold-proved SPARK kernel:

  ```ada
  if not Raw_Cmd.Timestamp_Ns'Valid or not (for all J in Dof_Index => Raw_Cmd.Torque (J)'Valid) then
     Status := Halos_Err_Non_Finite_Input;
     return;
  end if;
  ```
