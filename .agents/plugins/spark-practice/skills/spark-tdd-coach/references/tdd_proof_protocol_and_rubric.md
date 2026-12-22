# Strict 4-Phase Red-Green-Gold Proof Protocol & Safety Critique Rubric

The operational verification protocol, anti-solution-leakage standard, and principal-level safety review rubric
governing every `spark-tdd-coach` exercise across all four tracks (`spark`, `spark-c23`, `spark-cpp23`,
`spark-c23-cpp23`).

Unlike conventional unit-test TDD—which samples finite input points—this protocol fuses
**4-Tier Fault-Injection Testing** with **Deductive Formal Verification**
(`gnatprove --mode=all --level=4 --prover=cvc5,z3,altergo --checks-as-errors=on --proof-warnings=on --warnings=error --report=all`;
[SPARK UG 7.1](https://docs.adacore.com/spark2014-docs/html/ug/en/source/how_to_run_gnatprove.html),
[Appendix A](https://docs.adacore.com/spark2014-docs/html/ug/en/appendix/command_line_invocation.html))
to prove safety properties across **100% of reachable inputs** under the **GNAT FSF 16 (`SPARK 25 + SPARK 26`)**
language boundary.

---

## 1. The 4-Phase Red-Green-Gold Verification Lifecycle

```text
+----------------------------------------------------------------------------------------------------------+
|                            STRICT 4-PHASE RED-GREEN-GOLD PROOF LIFECYCLE                                 |
+----------------------------------------------------------------------------------------------------------+
| Phase 1: Spec & Contract First   --> Author SPEC.md (<PREFIX>-REQ-NNN), SYNTAX_PRIMER.md, practice.gpr,  |
|                                      gnat_practice.adc, complete `.ads` contracts, & 4-tier test suite.  |
| Phase 2: Anti-Spoiler Stubs      --> Author compiler-clean `.adb` / `.c` / `.hpp` stubs (`-gnatwa` /     |
|                                      `-Werror` clean) with ZERO algorithm or Loop_Invariant leakage.     |
| Phase 3: `--phase red` Oracle    --> `pixi run spark-practice verify <slug> --phase red`                 |
|                                      Confirms 0 compile warnings + deterministic stub failure. Hand off. |
| Phase 4: `--phase green` & Audit --> `pixi run spark-practice verify <slug> --phase green --level 4`     |
|                                      0 unproved VCs, 0 unjustified Annotate, 100% 4-tier tests + Rubric. |
+----------------------------------------------------------------------------------------------------------+
```

### 1.1 Scratch-Workspace Isolation Invariant

Root pre-commit (`pixi run prek`) and local CI (`pixi run ci`) enforce repository-wide SPARK Gold proofs, static stack
bounds, and C23/C++23 `clang-tidy` gates. To ensure active in-progress exercises never contaminate or break root CI:

1. **Gitignored Sandbox**: All curriculum and custom exercises scaffold by default into
   `.agents/scratch/spark_practice/<slug>/` (gitignored per workspace hygiene guardrails).
2. **Zero Network Fetch Overhead**: Generated `practice.gpr` projects reuse the repository's pre-configured Alire
   compiler/prover toolchain (`alr --non-interactive exec -- gprbuild ...` and `gnatprove ...`) and Pixi's Clang 23 /
   CMake 4.5+ environment without executing slow per-kata `alr get` downloads or modifying root `alire.toml`.

---

## 2. Phase 1: Specification & Formal Contract First

Every exercise begins at the specification boundary—never in the implementation body:

1. **Traceable Safety Requirements (`SPEC.md`)**: Enumerate concrete physical robotics or autonomous vehicle safety
   requirements tagged `<PREFIX>-REQ-001`, `<PREFIX>-REQ-002`, ..., stating nominal operational bounds, watchdog/TTC
   thresholds, and fail-safe zero-energy latching rules without OS-specific dependencies.
2. **Targeted Language Delta (`SYNTAX_PRIMER.md`)**: Provide a concise C23/C++23/Python -> Ada 2022 & SPARK cheat-sheet
   focused strictly on the constructs required by that exercise (linking to
   [ada2022_spark_syntax_delta.md](./ada2022_spark_syntax_delta.md) and
   [c23_cpp23_ffi_interop.md](./c23_cpp23_ffi_interop.md)).
3. **Complete `.ads` Formal Contract (`src/*.ads`)**:
   - Begin with `pragma Ada_2022;` and explicit `with SPARK_Mode => On`.
   - Define constrained nominal scalar/array/record types (`Float range ...`, `mod 2**N`, `delta ... range ...`, and
     `Convention => C` where FFI applies).
   - Express Bronze flow contracts (`Global`, `Depends`), termination (`Always_Terminates`), and Gold functional
     contracts (`Pre`, `Post`, `Contract_Cases`, and `Ghost` specification functions).

---

## 3. Phase 2: Anti-Solution-Leakage Stubs & Socratic Discipline

Unlike Rust's `todo!()` macro, high-integrity Ada 2022 compiled under `-gnat2022 -gnatwa -gnatwe -gnatw.X` and
`No_Exception_Propagation` / Jorvik restrictions forbids raising ad-hoc unimplemented exceptions and treats unreferenced
`in` parameters or uninitialized `out` parameters as **hard compilation errors**.

### 3.1 Compiler-Clean Anti-Spoiler Stub Patterns

Every generated red-phase stub **must** compile with zero errors and zero warnings while returning a deterministic
neutral/unimplemented sentinel that causes the 4-tier test suite (and Gold `Post`/`Contract_Cases` VCs) to fail cleanly:

```ada
--  Ada 2022 / SPARK Red-Phase Stub Pattern (src/safety_unit.adb)
pragma Ada_2022;

package body Safety_Unit
   with SPARK_Mode => On
is
   procedure Evaluate_Gate
     (Env      : in out Safety_Envelope;
      Cmd      :        Joint_Command;
      Now_Ns   :        Unsigned_64;
      Safe_Out :    out Safe_Torque_Array;
      Status   :    out Gate_Status)
   is
      pragma Unreferenced (Cmd, Now_Ns);
   begin
      --  TODO: Implement Evaluate_Gate to satisfy SPEC.md and Gold contracts.
      Env.State := State_Init;
      Safe_Out  := [others => 0.0];
      Status    := Gate_Err_Not_Implemented;
   end Evaluate_Gate;
end Safety_Unit;
```

```c
// ISO C23 Red-Phase Stub Pattern (src/c23_driver.c)
// Compiles cleanly under: -std=c23 -Wall -Wextra -Wpedantic -Werror
#include "c23_driver.h"

[[nodiscard]] uint32_t fsi_c23_crc32c_compute(
    [[maybe_unused]] const uint8_t* restrict buf,
    [[maybe_unused]] size_t len) {
  // TODO: Implement ISO C23 CRC-32C calculation per SPEC.md.
  return 0U;
}
```

```cpp
// ISO C++23 Red-Phase Stub Pattern (include/cpp23_bridge.hpp)
// Compiles cleanly under: -std=c++23 -fno-exceptions -fno-rtti -Wall -Wextra -Werror
[[nodiscard]] inline std::expected<ValidatedCommand, BridgeFault>
InterceptTrajectory(
    [[maybe_unused]] uint64_t timestamp_ns,
    [[maybe_unused]] std::span<const float, kDofCount> desired) noexcept {
  // TODO: Delegate through extern "C" SPARK safety gate and map faults.
  return std::unexpected(BridgeFault::kNotImplemented);
}
```

### 3.2 Prohibited Solution-Leakage Checklist

During scaffolding and Red-phase debugging, the coach **must never**:

- Include partial branching logic, watchdog subtraction formulas, or clamping expressions inside `.adb`, `.c`, or `.cpp`
  bodies.
- Leave pre-written `pragma Loop_Invariant (...)` or `SPARK.Lemmas` calls inside `.adb` bodies (synthesizing the loop
  invariant is a core part of the learner's exercise!).
- Embed step-by-step pseudocode comments that give away the implementation line-by-line.

### 3.3 Socratic Coaching Rules

When a learner encounters a `gnatprove` counterexample, flow error, or FFI layout failure:

1. **Explain the Formal / Hardware Mechanism**: Point out *why* Why3 havocked an unmodified array suffix, *why* eager
   `and` failed to guard an index check, or *why* an `Async_Writers => True` register cannot be read twice in an `if`
   condition—citing the exact canonical AdaCore SPARK 2014 section
   (`https://docs.adacore.com/spark2014-docs/html/{ug,lrm}/...`) and port-80 ACAA Ada 2022 + 2025 Amd. 1 LRM clause
   (`http://www.ada-auth.org/standards/22rm_w_amd1/html/RM-TOC.html` — plain `http://` port 80 only, never `https://`,
   skip `RM-0-4.html`/`AA-0-4.html`, never follow `class="Honey"` links).
2. **Never Paste Solution Code Unsolicited**: Guide the learner to write the invariant or contract fix themselves.
3. **Explicit Surrender Override Only**: Output a complete reference solution **only** when the learner explicitly
   states:
   - *"Show me the reference solution."*
   - *"I surrender, show me how to implement this."*

---

## 4. Phase 3: Automated `--phase red` Verification Oracle

Before handing an exercise to the learner, the coach runs:

```bash
pixi run spark-practice verify <slug-or-dir> --phase red
```

### 4.1 The Three Mandatory Red-Phase Oracle Checks

1. **Zero-Warning Build, Formatting & Ghost-Stripping Gate (`exit 0`)**:
   - `gnatformat --no-subprojects --check` passes on `practice.gpr` (and `practice_tests.gpr` on `spark` track).
   - `gprbuild` compiles all Ada/SPARK sources and the Ada 4-tier test harness under
     `-gnat2022 -gnatwa -gnatwe -gnato11` (`-gnato13 -gnateE` + `Initialize_Scalars` + `-Sin` in `practice_tests.gpr`)
     with zero errors, zero warnings, `.su` stack-usage and `-gnatR2jms` ABI JSON artifacts, and `0` leaked
     `_*___ghost_*` symbols in `.o`/`.a` binaries.
   - For FFI tracks (`spark-c23`, `spark-cpp23`, `spark-c23-cpp23`), Clang 23 / CMake 4.5+ compiles all C23/C++23 units
     and GoogleTest binaries under `-Wall -Wextra -Wpedantic -Werror` (verifying `static_assert` ABI parity upfront!).
2. **Deterministic Unimplemented Failure of Inner Test Binary**:
   - Executing the compiled 4-tier test binary **must fail** (non-zero inner test exit) strictly because the stub
     returns its unimplemented sentinel—never due to a harness segfault, linker error, or trivially passing vacuous test
     suite! When compilation succeeds cleanly *and* the inner test binary fails as expected, the
     `pixi run spark-practice verify <slug> --phase red` oracle command itself **exits `0`** (`RED STATE VERIFIED`).
3. **Autonomous Self-Correction**:
   - If compilation fails or all tests unexpectedly pass on the stub, the coach repairs the scaffold and re-runs
     `--phase red` before yielding control to the learner with the mission summary:

```text
===============================================================================
               SPARK TDD RED STATE VERIFIED: READY FOR IMPLEMENTATION
===============================================================================
Exercise:      <slug> (<track>)
Workspace:     .agents/scratch/spark_practice/<slug>/
Specification: .agents/scratch/spark_practice/<slug>/SPEC.md
Syntax Primer: .agents/scratch/spark_practice/<slug>/SYNTAX_PRIMER.md
Target Stubs:  .agents/scratch/spark_practice/<slug>/src/
Red Oracle:    Compilation CLEAN (0 warnings); 4-tier tests FAIL on stubs.

Your Mission:
Implement the bodies in `src/` (including any required Loop_Invariant / Ghost
lemmas) so both 4-tier dynamic tests and Gold `gnatprove --level=4` pass!

Verify Green Gate:
pixi run spark-practice verify <slug> --phase green --level 4
===============================================================================
```

---

## 5. Phase 4: `--phase green` Gold Proof & 4-Tier Dynamic Verification

When the learner completes their implementation, verification executes two complementary gates via:

```bash
pixi run spark-practice verify <slug-or-dir> --phase green --level 4
```

### 5.1 Gate A: Deductive Formal Verification (`gnatprove --level=4`)

Executes multi-prover verification across Stone, Bronze, Silver, and Gold tiers
([SPARK UG Appendix A](https://docs.adacore.com/spark2014-docs/html/ug/en/appendix/command_line_invocation.html)):

```bash
alr --non-interactive exec -- gnatprove -P practice.gpr \
  --mode=all --level=4 --prover=cvc5,z3,altergo \
  --checks-as-errors=on --proof-warnings=on --warnings=error --report=all -j0
```

- **Required Outcome**: **0 unproved VCs** and **0 warnings** across both `gnatprove.sarif` (SARIF v2.1.0) and
  `gnatprove.out`, **0 leaked `_*___ghost_*` symbols**, and **0 unjustified annotations**.

### 5.2 Gate B: The Mandatory 4-Tier Dynamic Test Suite (`AUnit` / Ada Harness & `GoogleTest`)

Formal proof is only as strong as the specification model. Dynamic execution under `-gnata -gnatVa` (and ASan/UBSan on
FFI tracks) validates that contracts match concrete physical robotics scenarios across four tiers:

| Tier | Verification Scope | Concrete Robotics / AV Test Cases Required |
| :--- | :--- | :--- |
| **Tier 1: Canonical Nominal** | Standard operational envelope | Fresh heartbeats, nominal wheel speeds/joint torques, valid CRCs, consensus TMR sensors. |
| **Tier 2: Physical & Numeric Boundaries** | Exact range & arithmetic limits | `-Max_Torque`, `+Max_Torque`, `Age_Ns = Max_Age_Ns`, `0.0` closing speed, `Unsigned_64'Last` timestamp boundary, full/empty ring wraparound. |
| **Tier 3: Safety State & Fault Latching** | Monotonic E-Stop & frame invariants | Verifies `State_Fault_Estop` forces all outputs to `0.0`, rejects subsequent nominal commands while latched, and recovers only with valid reset magic at rest. |
| **Tier 4: FFI Fault Injection / MMIO / Tasks** | Untrusted bitstreams & hardware semantics | Raw C23/C++23 `quiet_NaN()`, `±infinity()`, invalid enum bit casts (`'Valid`), clock rollback (`Now_Ns < Cmd_Ns`), single-bit CRC flips, clear-on-read volatile FIFOs. |

---

## 6. Strict Ban on Unjustified `pragma Annotate` & `pragma Assume`

A formal proof silenced with an unchecked assumption is worse than no proof at all—it creates false certification
confidence
([SPARK UG 7.3.4](https://docs.adacore.com/spark2014-docs/html/ug/en/source/how_to_use_gnatprove_in_a_team.html#justifying-check-messages),
[Appendix E](https://docs.adacore.com/spark2014-docs/html/ug/en/appendix/additional_annotate_pragmas.html)):

1. **Strictly Forbidden**:
   - Suppressing any unproved overflow, division, array index, range, loop invariant, or postcondition check with
     `pragma Annotate (GNATprove, False_Positive, ...)` or `pragma Annotate (GNATprove, Intentional, ...)`.
   - Injecting unproven `pragma Assume (...);` statements to force a Green proof!
2. **Sole Permitted Exception**:
   - Hardware/mock MMIO register `Address` overlays (`"object is unsuitable for aliasing via address clause"`) inside
     dedicated HAL register packages, which **must** include the 4th rationale string documenting non-overlapping
     register layout.
3. **Automated Audit**: `spark-practice verify --phase green` scans learner sources for forbidden `pragma Annotate` and
   `pragma Assume` directives and fails the Green gate if any unapproved suppression is present.

---

## 7. The 4-Pillar Robotics & AV Safety Critique Rubric

Once `--phase green --level 4` passes, the coach delivers a senior-architect code & proof critique scored across four
pillars:

```text
+----------------------------------------------------------------------------------------------------------+
|                         4-PILLAR ROBOTICS & AV SAFETY CRITIQUE RUBRIC                                    |
+----------------------------------------------------------------------------------------------------------+
| Pillar 1: Ada 2022 Type Safety & Idioms    | Nominal subtypes, static NaN ban, `@`, `[]`, `with delta`.  |
| Pillar 2: Silver AoRTE & Gold Completeness | Disjoint Contract_Cases, frame conditions, Loop_Invariant.  |
| Pillar 3: Zero-Heap, Stack & WCET          | gnat.adc Jorvik, no secondary stack, bounded iterations.    |
| Pillar 4: Cross-Language FFI Integrity     | Potentially_Invalid + 'Valid, static_assert, -fno-exceptions.|
+----------------------------------------------------------------------------------------------------------+
```

### Pillar 1: Ada 2022 Type Safety & Idiomatic Expressiveness

- Replaces raw `Float` / `Integer` parameters with constrained nominal domain types (`Torque_Nm`, `Wheel_Speed_Mps`,
  `mod 2**N`, fixed-point `delta`) so unit-mixing and IEEE-754 `NaN`/`±Inf` are statically impossible inside the core.
- Uses idiomatic Ada 2022 constructs: target-name `@`
  ([SPARK RM 5.2](https://docs.adacore.com/spark2014-docs/html/lrm/statements.html#assignment-statements),
  [ACAA LRM 5.2.1](http://www.ada-auth.org/standards/22rm_w_amd1/html/RM-5-2-1.html)), square-bracket aggregates
  `[others => 0.0]`, delta aggregates `(Env'Old with delta ...)`
  ([SPARK RM 4.3.4](https://docs.adacore.com/spark2014-docs/html/lrm/names-and-expressions.html#delta-aggregates),
  [ACAA LRM 4.3.4](http://www.ada-auth.org/standards/22rm_w_amd1/html/RM-4-3-4.html)), `declare` expressions, and `.ads`
  expression functions.
- Uses `and then` / `or else` consistently wherever short-circuit proof hypotheses are required.

### Pillar 2: Silver AoRTE & Gold Functional Completeness

- Achieves 100% proved VCs across Silver AoRTE and Gold contracts without redundant runtime defensive branches inside
  already-constrained pure-SPARK kernels.
- Uses mutually exclusive, domain-complete `Contract_Cases` for multi-regime safety state machines and explicitly
  specifies **frame conditions** (proving unmodified configuration limits or unvisited array elements remain equal to
  `'Old` / `'Loop_Entry`).
- Supplies inductive `pragma Loop_Invariant` (including accumulator upper bounds scaled by iteration count and suffix
  frame clauses), `pragma Loop_Variant` on `while` loops, `Always_Terminates`, and `Ghost` / `SPARK.Lemmas` guidance for
  non-linear math.

### Pillar 3: Zero-Heap, Bounded-Stack & WCET Determinism

- Complies strictly with `gnat_practice.adc` (`pragma Profile (Jorvik)`, `No_Allocators`, `No_Local_Allocators`,
  `No_Anonymous_Allocators`, `No_Implicit_Heap_Allocations`, `No_Secondary_Stack`, `No_Finalization` — paired with Ada
  2022 `with No_Controlled_Parts` type aspects where needed — `No_Exception_Propagation`, `No_Recursion`, `-gnato11` +
  `Assertions => Minimized`) and C23/C++23 zero-malloc rules (`cppcoreguidelines-no-malloc`, `-Werror=vla`).
- Never returns unconstrained arrays (`String`, `array (Positive range <>)`) that trigger secondary-stack frames; uses
  fixed-size constrained array types or `out` parameters so `-fcallgraph-info=su,da` proves static worst-case stack
  size.
- Maintains deterministic $O(1)$ or statically bounded $O(N_{\text{fixed}})$ Worst-Case Execution Time (WCET) suitable
  for 1 kHz+ FSI control loops.

### Pillar 4: Cross-Language C23 / C++23 FFI Boundary Integrity

- Implements the **2-Layer Zero-Trust Ingress Pattern** on exported `Convention => C` gates: marks foreign inputs and
  untrusted `in out` state structs `Potentially_Invalid` (with `--  SAFETY:` within 3 lines above)
  ([SPARK UG 5.5.5](https://docs.adacore.com/spark2014-docs/html/ug/en/source/specification_features.html#aspect-potentially-invalid)),
  validates `'Valid` / `'Valid_Scalars` on raw `C_float` / fixed-width enum values and `nullptr` before entering the
  Gold SPARK core, and isolates imported C23 leaf calls inside thin `SPARK_Mode => Off` `.adb` bodies (documented with
  `--  SAFETY:`) behind `SPARK_Mode => On` `.ads` contracts
  ([UG 7.4.7](https://docs.adacore.com/spark2014-docs/html/ug/en/source/how_to_write_subprogram_contracts.html#writing-contracts-on-imported-subprograms)).
- Verifies binary layout parity (`sizeof`, `alignof`, `offsetof`, fixed-width C23 enums `enum ... : int32_t`) via
  compile-time `static_assert`s.
- Enforces `-fno-exceptions -fno-rtti`, Google C++ Style `<cstdint>` types, `std::expected<T, E>` without throwing
  `.value()`, `<stdckdint.h>` checked C23 math, and clean ASan/UBSan/TSan execution.

---

## 8. Standardized Critique Output Schema & Calibrated Example

Deliver every Phase 4 Green review using this exact four-section structure:

````markdown
### 1. Formal Proof & Architectural Strengths
[Highlight 2-3 specific proof or systems achievements: e.g., airtight `with delta` frame conditions, clean 2-layer
`Potentially_Invalid` ingress separation, tight scaled `Loop_Invariant` eliminating float overflow VCs.]

### 2. Safety Hazards & Contract Gaps
[Pinpoint any weak postconditions (missing frame clauses), over-wide scalar ranges, missing C23 `offsetof` assertions,
or suboptimal volatile snapshot handling.]

### 3. Robotics / FSI Trade-offs & WCET Deep Dive
[Analyze real-time execution trade-offs: e.g., fixed-point vs IEEE-754 float determinism, Jorvik ceiling-priority
locking vs lock-free SPSC rings, static stack frame footprint under `-fcallgraph-info=su,da`.]

### 4. Idiomatic Ada 2022 / C23 / C++23 Refactoring Diffs
[Provide concise, copy-ready diffs tightening a contract, simplifying an update with `@` / `with delta`, or hardening an
FFI wrapper.]
````

### Calibrated Reference Critique Excerpt (Module 09: `09_c23_to_spark_abi_gate`)

````markdown
### 1. Formal Proof & Architectural Strengths
- **2-Layer Ingress Isolation**: Excellent separation between `C_Intercept_Joint_Cmd` (`with Potentially_Invalid`) and
  `Intercept_Core`. Checking `Raw_Cmd'Valid_Scalars` before delegating kept all 6-DOF `Contract_Cases` proofs at
  `--level=4` completely free of validity noise while catching injected C23 `NAN` and `INFINITY` payloads in Tier 4.
- **Overflow-Safe Watchdog Ordering**: Guarding `Now_Ns < Cmd.Timestamp_Ns` with `or else` prior to
  `Now_Ns - Cmd.Timestamp_Ns > Max_Cmd_Age_Ns` eliminated unsigned wrap-around on clock rollback in a single branch.

### 2. Safety Hazards & Contract Gaps
- **Incomplete Envelope Frame Condition**: Your `Post` contract proves `Env.State = State_Fault_Estop` on fault, but
  does not assert `Env.Max_Abs_Torque = Env'Old.Max_Abs_Torque`. Without that frame condition, a buggy body that
  accidentally zeroed or mutated `Env.Max_Abs_Torque` would still satisfy the Gold postcondition!

### 3. Robotics / FSI Trade-offs & WCET Deep Dive
- **Early Fault Exit vs. Constant-Time Loop**: Your joint-validation loop returns immediately on the first out-of-limit
  joint (`0 .. 5`). On a 6-DOF manipulator (`6` iterations), constant-time accumulation exhibits negligible jitter
  difference (< 15 ns), whereas for larger actuator buses (32+ axes) deterministic worst-case timing analysis bounds
  WCET at all `N` iterations regardless of early exit.

### 4. Idiomatic Ada 2022 / C23 / C++23 Refactoring Diffs

```diff
-            Post =>
-              (if Status /= Gate_Ok then
-                 Is_Zero_Torque (Safe_Out) and then Env.State = State_Fault_Estop);
+            Post =>
+              (if Status /= Gate_Ok then
+                 Is_Zero_Torque (Safe_Out)
+                 and then Env = (Env'Old with delta State => State_Fault_Estop));
```
````
