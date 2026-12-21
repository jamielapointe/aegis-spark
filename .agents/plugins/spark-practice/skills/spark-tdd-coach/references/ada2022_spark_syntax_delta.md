# Ada 2022 & SPARK 2014/2022 Syntax Re-Learning Guide for Systems Engineers

An authoritative language and verification delta reference for senior ISO C23, ISO C++23, and Python 3.15 systems
architects building deterministic physical robotics and autonomous vehicle (AV) safety supervisors. This guide omits
introductory programming material and maps modern Ada 2022 (`-gnat2022`,
[ACAA Consolidated Ada 2022 + 2025 Amd. 1 LRM](http://www.ada-auth.org/standards/22rm_w_amd1/html/RM-TOC.html)) and the
formally verifiable SPARK subset (aligned with the canonical AdaCore **SPARK 2014** User's Guide and Reference Manual
under the **GNAT FSF 16 `SPARK 25 + SPARK 26`** language boundary) directly to hardware semantics, SMT solver proof
obligations, and C23/C++23 mental models.

For cross-language binary layout parity see [c23_cpp23_ffi_interop.md](./c23_cpp23_ffi_interop.md); for the 12-module
syllabus see [curriculum_robotics_av.md](./curriculum_robotics_av.md); for the 4-phase proof protocol see
[tdd_proof_protocol_and_rubric.md](./tdd_proof_protocol_and_rubric.md).

---

## 1. High-Level Systems Comparison Matrix

| Systems Dimension | ISO C23 / ISO C++23 | Python 3.15 | SPARK Ada 2022 (`-gnat2022`, `SPARK_Mode => On`) |
| :--- | :--- | :--- | :--- |
| **Unit Separation** | `.h`/`.hpp` header (textual `#include`) + `.c`/`.cpp` TU | Single `.py` module evaluated at import | Semantic `.ads` package spec + `.adb` body; callers prove strictly against `.ads` contracts |
| **Assignment vs. Equality** | `x = y;` / `x == y` / `x != y` | `x = y` (rebinding) / `x == y` / `x != y` | `X := Y;` (assignment), `X = Y` (equality), `X /= Y` (inequality) |
| **Short-Circuit Logic** | `&&` and `\|\|` always short-circuit | `and` and `or` always short-circuit | `and` / `or` evaluate BOTH sides; `and then` / `or else` short-circuit |
| **Type Equivalence** | `typedef` / `using` are transparent structural aliases | Duck typing + static PEP 649 hints (`basedpyright` / `ty`) | Strict nominal types (`type Torque_Nm is new Float ...`); zero implicit cross-domain casts |
| **IEEE-754 `NaN` / `±Inf`** | Valid `float`/`double` bit patterns; silent propagation unless `isfinite()` checked | `float("nan")`, `float("inf")` propagate at runtime | Statically excluded from constrained `Float range L .. H`; proved finite at Silver AoRTE |
| **Parameter Passing & Aliasing** | `const T*`, `T* restrict`, `const T&`, `T&`; manual aliasing discipline | Mutable object reference sharing (`PyObject*`) | Logical modes `in`, `out`, `in out`; overlapping mutable arguments statically rejected |
| **Compile-Time Proofs** | `static_assert` on constant expressions and `sizeof`/`offsetof` | None at runtime; static type checking only | Deductive SMT proofs (`Why3` + `cvc5`, `z3`, `altergo`) over all reachable inputs |
| **Real-Time Concurrency** | `<stdatomic.h>`, `pthread_mutex_t`, `std::mutex` (manual lock-order auditing) | `asyncio` or free-threaded `3.15t` locks | `pragma Profile (Jorvik)` ceiling-priority `protected` objects; static race/deadlock proof |
| **Hardware MMIO** | `volatile uint32_t*` (conflates async R/W and side effects) | `mmap` / `ctypes` wrappers | Bit-exact record representation clauses + SPARK's 5 volatile properties (`Async_*`, `Effective_*`, `No_Caching`) + `Full_Access_Only` |

### 1.1 Compiler Lowering & `gnatprove` Mechanic Quick-Lookup

| Ada 2022 & SPARK Mechanic | ISO C23 / C++23 Mental Model | Python 3.15 Mental Model | Compiler Lowering & `gnatprove` Reality |
| :--- | :--- | :--- | :--- |
| **Assignment `:=` vs. Equality `=`** (`/=`, `and then`, `or else`) | `=` assigns, `==`/`!=` compares, `&&`/`\|\|` short-circuits. | `=` binds (`:=` walrus), `==`/`!=`, `and`/`or` short-circuit. | `=` is purely relational. Use `and then` / `or else` to guard division or index bounds in VCs (`and`/`or` evaluate both sides!). |
| **Strong Nominal Types & Subtypes** (`range`/`mod`/`delta`, `subtype`) | `typedef` / `using` are weak aliases; implicit promotions widen/change sign. | `NewType` checked statically only; arbitrary-precision `int` at runtime. | Distinct `type` definitions never mix without explicit `Target_Type (Expr)`. `mod 2**N` wraps; `range Lo .. Hi` proves no overflow. |
| **Constrained `Float range Lo .. Hi`** | `float` / `double` include `NaN` and `±Inf`; requires manual `isfinite()`. | `float` includes `nan` / `inf`; `math.isfinite()` checked dynamically. | Any constrained SPARK float subtype statically excludes IEEE-754 `NaN` and `±Inf`. Silver AoRTE proves no op overflows or yields `NaN`. |
| **`'Valid`, `'Valid_Scalars` & `Potentially_Invalid` FFI Ingress** | Manual `isfinite(x)` + enum switch bounds checks on untrusted wire structs. | `pydantic` / schema validation at deserialization boundaries. | In SPARK 26 / FSF 16 (UG 5.1.3 & 5.5.5, RM 13.9.1), `'Valid` is assumed `True` unless carrying `Potentially_Invalid` on raw FFI ingress. |
| **Parameter Modes (`in`, `out`, `in out`) & Anti-Aliasing** | `const T*` / `T` (`in`), `T* restrict` (`out`/`in out`), `T&` (aliasing legal). | Object-reference sharing; mutation is implicit. | Modes state dataflow intent; compiler selects by-copy vs. by-reference. SPARK statically bans overlapping mutable actuals at call sites. |
| **Ada 2022 `@`, `[]`, and `with delta` Aggregates** | Compound `x += d`, `{}` / `std::array` init, C99 designated init. | `dataclasses.replace(old, state=FAULT)` and comprehensions. | `@` aliases LHS target (RM 5.2). `[others => 0.0]` zero-fills arrays. `(Env'Old with delta State => Fault)` states frame conditions. |
| **Ada 2022 `declare` Expressions & Expression Functions** | Immediately-invoked `constexpr` lambda `[&]{ const auto d = ...; return ...; }()`. | Walrus bindings or pure helper functions. | Pure local constants (`(declare D : constant ... := ...; begin ...)` — UG 5.5.13) in `Pre`/`Post`. Spec expression functions inline in VCs. |
| **`Global` & `Depends` Flow Contracts (Bronze)** | Informal `[[gnu::pure]]` / `[[gnu::const]]`; hidden globals unchecked. | Module globals untracked by typecheckers; side effects implicit. | Bronze (`--mode=flow`, UG 5.2 & 8.1.3) proves 100% initialization before read, zero dead stores, and exact I/O dataflow (`Global => null`). |
| **`Pre`, `Post`, `Contract_Cases` (`'Old`, `'Result`) (Gold)** | `assert()` (runtime); `std::expected` post-checks in unit tests. | `assert` / Hypothesis property tests (sampled, not exhaustive). | Gold (`--mode=all`, UG 5.2 & 8.1.5) proves preconditions at call sites, postconditions on all paths, and disjoint/complete `Contract_Cases`. |
| **`Loop_Invariant`, `Loop_Variant` & `Always_Terminates`** | Comments or debug `assert()` inside bounded `for` loops. | Runtime loop assertions; no static termination proof. | SMT solvers cut loops at the invariant (UG 7.7): state both progress (`First .. I`) AND unmodified suffix frame properties + `Loop_Variant`. |
| **`Ghost` Code (`with Ghost => Static`) & `SPARK.Lemmas`** | `#ifndef NDEBUG` shadow fields (risking ODR/ABI drift in structs). | Test-only helper predicates and reference model classes. | `Ghost => Static` proves non-interference (UG 5.5.15, RM 6.9) and strips to **zero symbols, instructions, and RAM** in compiled archives. |
| **`pragma Profile (Jorvik)` `protected` Objects** | `std::mutex` + `PTHREAD_PRIO_PROTECT` (`ABSL_GUARDED_BY`). | `threading.Lock` / `asyncio.Lock` (dynamic deadlock risk). | Immediate Priority Ceiling Locking + `Partition_Elaboration_Policy (Sequential)` (UG 5.10, RM 14.22) proves zero data races and deadlocks. |
| **Bit-Exact Record Layout & 5-Property Volatile MMIO** | `volatile uint32_t*` + shift/mask macros (C bitfields impl-defined). | `ctypes.LittleEndianStructure` / `struct.unpack_from`. | `at Byte range Lo .. Hi` + `Low_Order_First` + `Full_Access_Only`. 5 properties (`Async_*`, `Effective_*`, `No_Caching`; 9 legal combos) model exact MMIO/glitch semantics. |
| **Zero-Copy `Convention => C` & C++23 `std::expected` FFI** | `extern "C"` ABI header + `static_assert(sizeof/offsetof)` + RAII wrapper. | `ctypes.Structure` / `nanobind` zero-copy buffer protocol. | `Convention => C` + `Library_Auto_Init => "True"` exports deterministic symbols; `Import` specs pair truthful `Global` over thin FFI bodies. |

---

## 2. Compilation Units, Operators & Short-Circuit Control Flow

### 2.1 Package `.ads` Specification vs. `.adb` Body Separation

Unlike C23/C++23 headers—which are textually pasted via `#include`—an Ada package specification (`.ads`) is a
first-class semantic contract boundary
([SPARK RM 7.1](https://docs.adacore.com/spark2014-docs/html/lrm/packages.html#package-specifications-and-declarations),
[SPARK UG 4.1](https://docs.adacore.com/spark2014-docs/html/ug/en/spark_mode.html#mixing-spark-code-and-ada-code)).
When `gnatprove` verifies a caller, it reads **only** the callee's `.ads` specification (`Global`, `Depends`, `Pre`,
`Post`, `Contract_Cases`, and expression functions) without inspecting the `.adb` implementation body.

```c
// ISO C23: Header (.h) + Translation Unit (.c)
#pragma once
#include <stdint.h>

[[nodiscard]] bool clamp_steer_rad(float raw_rad, float limit_rad, float* out_rad);
```

```ada
--  SPARK Ada 2022 Specification (steer_limiter.ads)
pragma Ada_2022;

package Steer_Limiter
   with SPARK_Mode => On
is
   Max_Mechanical_Steer : constant := 0.85;
   subtype Steer_Angle_Rad is Float range -Max_Mechanical_Steer .. Max_Mechanical_Steer;
   subtype Positive_Limit_Rad is Float range 0.01 .. Max_Mechanical_Steer;

   procedure Clamp_Steer
     (Desired_Rad :     Steer_Angle_Rad;
      Limit_Rad   :     Positive_Limit_Rad;
      Clamped_Rad : out Steer_Angle_Rad)
      with Global => null,
           Depends => (Clamped_Rad => (Desired_Rad, Limit_Rad)),
           Always_Terminates,
           Post => abs (Clamped_Rad) <= Limit_Rad;
end Steer_Limiter;
```

```ada
--  SPARK Ada 2022 Body (steer_limiter.adb)
pragma Ada_2022;

package body Steer_Limiter
   with SPARK_Mode => On
is
   procedure Clamp_Steer
     (Desired_Rad :     Steer_Angle_Rad;
      Limit_Rad   :     Positive_Limit_Rad;
      Clamped_Rad : out Steer_Angle_Rad)
   is
   begin
      if Desired_Rad > Limit_Rad then
         Clamped_Rad := Limit_Rad;
      elsif Desired_Rad < -Limit_Rad then
         Clamped_Rad := -Limit_Rad;
      else
         Clamped_Rad := Desired_Rad;
      end if;
   end Clamp_Steer;
end Steer_Limiter;
```

### 2.2 `:=` vs. `=`, `/=` Inequality, and the `and then` / `or else` Proof Trap

Ada strictly separates state mutation from logical propositions and distinguishes eager boolean operators from
short-circuit control forms
([SPARK RM 4.5](https://docs.adacore.com/spark2014-docs/html/lrm/names-and-expressions.html#operators-and-expression-evaluation)):

- **Assignment vs. Equality**: `State := State_Active;` mutates `State`. `State = State_Active` is a pure boolean test
  (making accidental `if (state = ACTIVE)` bugs a compile-time syntax error).
- **Inequality**: Written `/=` (never `!=`). Membership over discrete sets uses `in` and `not in`:
  `if Mode in Mode_Armed | Mode_Active then ... end if;`.
- **Short-Circuit Mandatory Guarding (`and then` / `or else`)**: In Ada, `A and B` and `A or B` are eager boolean
  operators permitted to evaluate **both** operands in arbitrary order. Consequently, `gnatprove` generates run-time
  check Verification Conditions (VCs) for `B` **without** assuming `A` holds! Whenever the right-hand operand relies on
  the left-hand guard (array bounds, division by non-zero, or subtraction non-underflow), you **must** write `and then`
  or `or else`.

```c
// ISO C23: && and || always short-circuit left-to-right
if (idx < len && wheel_rps[idx] > max_rps) { /* safe */ }
if (dt_ns == 0ULL || (dist_mm / dt_ns) > limit) { /* safe */ }
```

```ada
--  WRONG in SPARK: Eager `and` causes an unprovable array index check on Wheel_Rps (Idx)!
--  if Idx in Wheel_Rps'Range and Wheel_Rps (Idx) > Max_Rps then ...

--  CORRECT in SPARK: `and then` injects `Idx in Wheel_Rps'Range` as a hypothesis for RHS
if Idx in Wheel_Rps'Range and then Wheel_Rps (Idx) > Max_Rps then
   Fault_Latched := True;
end if;

--  CORRECT in SPARK: `or else` proves `Dt_Ns /= 0` before evaluating `Dist_Mm / Dt_Ns`
if Dt_Ns = 0 or else (Dist_Mm / Dt_Ns) > Speed_Limit then
   Fault_Latched := True;
end if;
```

---

## 3. Strong Nominal Types & Static IEEE-754 `NaN`/`±Inf` Elimination

### 3.1 Nominal Scalar, Range, Modular (`mod 2**N`), and Fixed-Point Types

In C23 and C++23, `typedef float torque_nm_t;` and `using VelocityRadPerSec = float;` create type aliases that remain
implicitly interchangeable—allowing an engineer to pass radians per second into a Newton-meter parameter silently. Ada
2022 enforces **nominal typing**
([SPARK UG 5.4.1](https://docs.adacore.com/spark2014-docs/html/ug/en/source/type_contracts.html#scalar-ranges),
[SPARK RM 3.5](https://docs.adacore.com/spark2014-docs/html/lrm/declarations-and-types.html#scalar-types)):

```cpp
// ISO C++23: Aliases do NOT prevent unit-mixing bugs unless wrapped in custom structs
using JointTorqueNm = float;
using JointVelRadS  = float;
```

```ada
--  1. Signed Range Integer Type (distinct nominal domain, bounds proved on every op)
type Joint_Id is range 0 .. 5;

--  2. Modular Unsigned Type (well-defined mod 2**N wrap-around + bitwise masks/shifts)
type Frame_Seq_Id is mod 2**32;
type Ring_Slot_Idx is mod 16;  --  `Slot + 1` wraps 15 -> 0 without overflow!

--  3. Binary / Ordinary Fixed-Point Type (exact deterministic resolution without FPU drift)
--     Represents [-0.80 .. 0.80] rad with exact 2**(-14) rad (~6.1e-5 rad) quantization
type Fixed_Steer_Rad is delta 2.0**(-14) range -0.80 .. 0.80
   with Small => 2.0**(-14);

--  4. Distinct Nominal Floating-Point Types (passing Vel to Torque is a compile error!)
type Torque_Nm is new Float range -500.0 .. 500.0;
type Velocity_Rad_S is new Float range -12.0 .. 12.0;

--  5. Subtype (compatible with base type Torque_Nm, narrower Silver range check)
subtype Safe_Hold_Torque_Nm is Torque_Nm range -25.0 .. 25.0;

--  Explicit Conversion (never implicit across distinct types; range-checked by gnatprove!)
Raw_Val   : constant Float := 42.5;
Validated : constant Torque_Nm := Torque_Nm (Raw_Val);
```

### 3.2 Constrained `Float range` Statically Banning IEEE-754 `NaN` and `±Inf`

In IEEE-754 C23/C++23 arithmetic, `0.0F / 0.0F` silently yields `NaN` and `1.0e38F * 100.0F` yields `+Inf`, poisoning
downstream PID controllers because `NaN == NaN` is `false` and clamping `fminf(fmaxf(nan, -lim), lim)` can pass or
platform-vary unless explicit `isfinite()` checks guard every stage.

In SPARK
([SPARK UG Appendix I](https://docs.adacore.com/spark2014-docs/html/ug/en/appendix/semantics_of_floating_point_operations.html)),
**every constrained floating-point type or subtype statically excludes `NaN`, `+Inf`, and `-Inf`**. Even the full finite
subtype `subtype Finite_Float is Float range Float'First .. Float'Last;` contains only finite IEEE-754 numbers:

1. **Silver AoRTE Proof**: On every `+`, `-`, `*`, `/`, or type conversion producing a `Float` subtype, `gnatprove`
   emits `float_overflow_check`, `division_check`, and `range_check` VCs.
2. **Compile-Time Guarantee**: If your unit passes Silver verification, `gnatprove` has mathematically proved that
   **no reachable execution path can ever generate `NaN` or `±Inf`**.
3. **Caveat on Floating-Point Associativity**: Because IEEE-754 rounding is non-associative and magnitudes vary across
   orders of magnitude, SMT bit-vector float reasoning (`cvc5`, `z3`) requires tight physical domain bounds (e.g.,
   `-500.0 .. 500.0` rather than `-1.0e38 .. 1.0e38`) so sum/product bounds cannot overflow.

---

## 4. Essential SPARK & Ada 2022 Attributes

Attributes query static type bounds, runtime representation validity, or pre-call proof snapshots via the `'Attribute`
tick syntax
([SPARK RM 4.1.4](https://docs.adacore.com/spark2014-docs/html/lrm/names-and-expressions.html#attributes),
[SPARK UG 5.5](https://docs.adacore.com/spark2014-docs/html/ug/en/source/specification_features.html)):

| Attribute | Context | Systems & Proof Semantics | Live Documentation Citation |
| :--- | :--- | :--- | :--- |
| `X'Valid` / `R'Valid_Scalars` | Runtime FFI / DMA ingress | Returns `True` iff scalar `X` (or every scalar subcomponent of composite `R`) holds finite, in-range representation bits (rejects `NaN`, `±Inf`, and corrupt enum bits). | [SPARK UG 5.1.3](https://docs.adacore.com/spark2014-docs/html/ug/en/source/language_restrictions.html#data-validity), [UG 5.5.5](https://docs.adacore.com/spark2014-docs/html/ug/en/source/specification_features.html#aspect-potentially-invalid), [RM 13.9.1](https://docs.adacore.com/spark2014-docs/html/lrm/representation-issues.html#data-validity) |
| `X'Old` | `Post`, `Contract_Cases` | Snapshot of `in out` or global variable `X` upon subprogram entry. Cannot be evaluated conditionally on potentially invalid prefixes unless guarded. | [SPARK UG 5.5.7](https://docs.adacore.com/spark2014-docs/html/ug/en/source/specification_features.html#attribute-old) |
| `X'Loop_Entry` | `Loop_Invariant`, assertions inside loop | Snapshot of `X` at the moment execution entered the enclosing loop (before iteration 1). | [SPARK UG 5.5.6](https://docs.adacore.com/spark2014-docs/html/ug/en/source/specification_features.html#attribute-loop-entry) |
| `Fn'Result` | Function `Post` / `Contract_Cases` | Refers to the value returned by function `Fn`. | [SPARK UG 5.5.9](https://docs.adacore.com/spark2014-docs/html/ug/en/source/specification_features.html#attribute-result) |
| `A'First`, `A'Last` | Arrays & scalar types | Lower and upper index bounds (or minimum/maximum representable scalar values). | [SPARK RM 3.5](https://docs.adacore.com/spark2014-docs/html/lrm/declarations-and-types.html#scalar-types), [RM 3.6](https://docs.adacore.com/spark2014-docs/html/lrm/declarations-and-types.html#array-types) |
| `A'Range`, `A'Length` | Arrays | `A'First .. A'Last` iteration range (`for I in A'Range loop`) and element count (`A'Length`). | [SPARK RM 3.6](https://docs.adacore.com/spark2014-docs/html/lrm/declarations-and-types.html#array-types) |

> [!IMPORTANT]
> In SPARK 26 (`gnatprove >= 16.2.0`), all initialized pure-SPARK objects are statically assumed valid, so `gnatprove`
> folds `X'Valid` to `True` (emitting `attribute "Valid" is assumed to return True`) **unless** the object or composite
> formal parameter explicitly carries aspect **`with Potentially_Invalid`** (preceded within 3 lines by `--  SAFETY:`;
> on subprogram formal parameters GNAT 16 requires composite types, so pass raw C scalar enums via fixed-width
> `Unsigned_32` wrappers or composite ingress records)
> ([SPARK UG 5.5.5](https://docs.adacore.com/spark2014-docs/html/ug/en/source/specification_features.html#aspect-potentially-invalid),
> [RM 13.9.1](https://docs.adacore.com/spark2014-docs/html/lrm/representation-issues.html#data-validity))
> or resides in a C23/DMA ingress wrapper (see [c23_cpp23_ffi_interop.md](./c23_cpp23_ffi_interop.md)).

---

## 5. Parameter Modes (`in`, `out`, `in out`) & Strict Anti-Aliasing

### 5.1 Logical Parameter Modes vs. C23/C++23 Pointers and References

In C23/C++23, engineers manually choose pass-by-value (`T`), read-only pointer/reference (`const T*` / `const T&`), or
mutable pointer/reference (`T*` / `T&`), mixing data-flow intent with ABI calling convention. In Ada 2022, parameter
modes express **pure data-flow direction**
([SPARK RM 6.2](https://docs.adacore.com/spark2014-docs/html/lrm/subprograms.html#formal-parameter-modes)),
while the compiler chooses register copy vs. hidden reference automatically (scalars by copy; large records/arrays by
reference):

- **`in`** (default when omitted): Read-only constant inside the subprogram (`const T` / `const T&`).
- **`out`**: Write-only output (`T* restrict out`). At **Bronze** flow level (`--mode=flow`), `gnatprove` requires every
  reachable return path to initialize **100% of fields/elements** of every `out` parameter (unless annotated with
  `Relaxed_Initialization`).
- **`in out`**: Read-modify-write state (`T&` / `T* restrict inout`). Caller must pass a fully initialized variable.

> [!NOTE]
> In SPARK, `function` subprograms are mathematically pure observers (`in` parameters only unless explicitly marked with
> `Side_Effects`, which is avoided in verified kernels). Any operation that mutates state or returns both a result and a
> status flag is written as a `procedure`.

### 5.2 SPARK's Strict Anti-Aliasing Rule

In C and C++, nothing stops a caller from passing overlapping pointers `filter_joints(&buf, &buf)`, silently breaking
invariants unless `restrict` is manually obeyed. SPARK enforces **compile-time anti-aliasing** on all procedure calls
([SPARK RM 6.4.2](https://docs.adacore.com/spark2014-docs/html/lrm/subprograms.html#anti-aliasing),
[SPARK UG 5.1.6](https://docs.adacore.com/spark2014-docs/html/ug/en/source/language_restrictions.html#absence-of-interferences)):

1. Two mutable (`out` or `in out`) parameters may **never** refer to overlapping objects or subcomponents.
2. A mutable (`out` or `in out`) parameter may **never** overlap an `in` parameter passed by reference or a global
   variable read/written by the callee's `Global` contract.

```ada
--  REJECTED BY GNATPROVE (RM 6.4.2 Anti-Aliasing):
--  Normalize_Vector (Src => Pose_Vec, Dst => Pose_Vec);
--  error: formal parameters "Src" and "Dst" might be aliased

--  IDIOMATIC SPARK: Design in-place mutation explicitly with a single `in out` parameter!
procedure Normalize_In_Place (Vec : in out Pose_Array)
   with Global => null;
```

Why this matters to SMT provers: Because aliasing is statically impossible, Why3 models every procedure call as a clean,
interference-free mathematical substitution without memory-heap separation-logic overhead.

---

## 6. Modern Ada 2022 Expressive Syntax in SPARK

Ada 2022 (`pragma Ada_2022;`) removes historical verbosity while preserving 100% formal verifiability:

### 6.1 Target-Name Symbol (`@`) and Square-Bracket Aggregates (`[...]`)

- **Target Name `@`**: Inside an assignment statement, `@` stands for the evaluated left-hand side target with zero
  additional SPARK restrictions
  ([SPARK RM 5.2](https://docs.adacore.com/spark2014-docs/html/lrm/statements.html#assignment-statements)), eliminating
  duplicate index bounds checks and visual clutter (analogous to compound `+=` or `clamp` updates in C++23).
- **Square-Bracket Aggregates**: Ada 2022 adopts `[...]` for array and container initialization (`[]` for empty
  container aggregates, `[others => 0.0]` for uniform zeroing, and `[for I in Dof_Index => ...]` for iterated component
  associations;
  [SPARK UG 5.5.11.3](https://docs.adacore.com/spark2014-docs/html/ug/en/source/specification_features.html#iterated-component-associations),
  [RM 4.3.3–4.3.5](https://docs.adacore.com/spark2014-docs/html/lrm/names-and-expressions.html#array-aggregates)).

```cpp
// ISO C++23
env.joints[j].cmd_torque_nm = std::clamp(env.joints[j].cmd_torque_nm + delta, -limit, limit);
std::array<float, 6> zero_torques{};
```

```ada
--  SPARK Ada 2022
Env.Joints (J).Cmd_Torque_Nm := Torque_Nm'Min (Limit, Torque_Nm'Max (-Limit, @ + Delta_T));
Safe_Torque_Out := [others => 0.0];
Ramp_Profile    := [for J in Dof_Index => Torque_Nm (J) * 0.5];
```

### 6.2 Delta Aggregates (`with delta`), `declare` Expressions & Expression Functions

- **Delta Aggregates (`(Base with delta ...)` / `[Arr with delta ...]`)**: Specify functional record or array updates—
  essential in `Post` contracts to state **frame conditions** ("field `State` changed to `State_Fault_Estop`, and
  *every other field in the record remained identical to `Env'Old`*";
  [SPARK UG 5.5.11.5](https://docs.adacore.com/spark2014-docs/html/ug/en/source/specification_features.html#delta-aggregates),
  [RM 4.3.4](https://docs.adacore.com/spark2014-docs/html/lrm/names-and-expressions.html#delta-aggregates)). Note that
  SPARK 2014 (`FSF 16: SPARK 25 + 26`) extends standard Ada 2022 delta aggregates in ghost/specification contexts to
  allow concise single-delta nested subcomponent updates (e.g., `(Gate'Old with delta HSM.State => State_Fault_Estop)`).
- **`declare` Expressions**: Bind local immutable constants (`constant`) or object renamings directly inside a contract
  expression
  ([SPARK UG 5.5.13](https://docs.adacore.com/spark2014-docs/html/ug/en/source/specification_features.html#declare-expressions)).
- **Expression Functions**: Single-expression pure functions placed directly in `.ads` specs. `gnatprove` automatically
  inlines their defining expression (`Fn'Result = <expr>`) as an implicit postcondition at every call site
  ([SPARK UG 5.5.14](https://docs.adacore.com/spark2014-docs/html/ug/en/source/specification_features.html#expression-functions),
  [RM 6.8](https://docs.adacore.com/spark2014-docs/html/lrm/subprograms.html#expression-functions)).

```ada
pragma Ada_2022;
with Interfaces; use Interfaces;

package Av_Braking_Spec
   with SPARK_Mode => On
is
   type Brake_State is (State_Nominal, State_Emergency_Brake, State_Fault_Estop);

   type Supervisor_Ctx is record
      Max_Decel_Mps2  : Float range 1.0 .. 12.0;
      Last_Cmd_Ns     : Unsigned_64;
      Fault_Counter   : Unsigned_32;
      State           : Brake_State;
   end record;

   --  Expression function: automatically unfolded in caller proofs
   function Is_Latched (Ctx : Supervisor_Ctx) return Boolean is
     (Ctx.State = State_Fault_Estop);

   procedure Latch_Estop (Ctx : in out Supervisor_Ctx)
      with Global => null,
           Pre    => Ctx.Fault_Counter < Unsigned_32'Last,
           --  Delta aggregate + declare expression inside Post contract:
           Post   =>
             (declare
                Next_Count : constant Unsigned_32 := Ctx'Old.Fault_Counter + 1;
              begin
                Ctx = (Ctx'Old with delta
                         Fault_Counter => Next_Count,
                         State         => State_Fault_Estop));
end Av_Braking_Spec;
```

---

## 7. Flow Contracts (`Global`, `Depends`) & Functional Contracts (`Pre`, `Post`, `Contract_Cases`)

### 7.1 Bronze Flow Analysis: `Global` and `Depends`

At the **Bronze** tier (`--mode=flow`), `gnatprove` verifies complete initialization, absence of dead stores, and exact
information-flow coupling
([SPARK UG 5.2.4–5.2.5](https://docs.adacore.com/spark2014-docs/html/ug/en/source/subprogram_contracts.html#data-dependencies),
[RM 6.1.4–6.1.5](https://docs.adacore.com/spark2014-docs/html/lrm/subprograms.html#global-aspects)):

- **`Global => null`**: Certifies the subprogram touches zero package/module-level state.
- **`Global => (Input => Config, In_Out => Latch, Output => Tx_Reg, Proof_In => Ghost_Log)`**: Partitioned access modes
  for non-local state (`Proof_In` marks variables referenced exclusively inside assertions/contracts).
- **`Depends => (Safe_Out => (Cmd_In, Config, Latch), Latch =>+ Cmd_In)`**: Exact bipartite dependency matrix from
  inputs to outputs. Note the shorthand `Latch =>+ Cmd_In`, meaning `Latch => (Latch, Cmd_In)` (`Latch` depends on
  itself plus `Cmd_In`). Inputs intentionally unused in an output calculation (or discarded) map to `null => Unused_In`.

### 7.2 Silver & Gold Functional Contracts: `Pre`, `Post`, and `Contract_Cases`

While `Pre` and `Post` mirror Hoare triples $\{P\}\ C\ \{Q\}$, safety supervisors with distinct operational regimes
(e.g., already latched in E-Stop, stale heartbeat, out-of-envelope command, or nominal pass-through) should use
**`Contract_Cases`**
([SPARK UG 5.2.3](https://docs.adacore.com/spark2014-docs/html/ug/en/source/subprogram_contracts.html#contract-cases),
[RM 6.1.3](https://docs.adacore.com/spark2014-docs/html/lrm/subprograms.html#contract-cases)):

```ada
   procedure Evaluate_Ttc_Gate
     (State          : in out Brake_State;
      Distance_M     :         Valid_Distance_M;
      Closing_Mps    :         Valid_Speed_Mps;
      Min_Ttc_Sec    :         Positive_Seconds;
      Brake_Cmd_Mps2 :    out Decel_Command_Mps2)
      with Global => null,
           Always_Terminates,
           Contract_Cases =>
             --  Case 1: Already in E-Stop -> remain latched & apply maximum decel
             (State = State_Fault_Estop =>
                State = State_Fault_Estop
                and then Brake_Cmd_Mps2 = Decel_Command_Mps2'Last,

              --  Case 2: Active collision threat (Distance < Closing_Mps * Min_Ttc_Sec)
              State /= State_Fault_Estop
              and then Distance_M < Closing_Mps * Min_Ttc_Sec =>
                State = State_Emergency_Brake
                and then Brake_Cmd_Mps2 = Decel_Command_Mps2'Last,

              --  Case 3: Safe separation and non-faulted
              State /= State_Fault_Estop
              and then Distance_M >= Closing_Mps * Min_Ttc_Sec =>
                State = State_Nominal
                and then Brake_Cmd_Mps2 = 0.0);
```

`gnatprove` automatically proves **two meta-properties** over your `Contract_Cases` guards (under `Pre`):

1. **Disjointness (`disjoint contract cases`)**: No input state can satisfy two case guards simultaneously.
2. **Completeness (`complete contract cases`)**: Every input satisfying `Pre` matches at least one guard (if using
   `others => ...`, `others` covers the strict complement of all preceding guards).

---

## 8. Loop Verification (`Loop_Invariant`, `Loop_Variant`) & Termination

### 8.1 Why SMT Solvers Do Not Unroll General Loops

C/C++ engineers accustomed to bounded model checkers (CBMC) or compiler auto-vectorizers often assume `gnatprove`
unrolls every loop. Aside from a narrow optimization for small static `for` loops with no `Loop_Invariant` and simple
control flow
([SPARK UG 7.7.1](https://docs.adacore.com/spark2014-docs/html/ug/en/source/how_to_write_loop_invariants.html#automatic-unrolling-of-simple-for-loops)),
**`gnatprove` cuts loops inductively using Hoare logic**
([SPARK UG 7.7](https://docs.adacore.com/spark2014-docs/html/ug/en/source/how_to_write_loop_invariants.html),
[UG 5.6.3](https://docs.adacore.com/spark2014-docs/html/ug/en/source/assertion_pragmas.html#loop-invariants),
[RM 5.5.3](https://docs.adacore.com/spark2014-docs/html/lrm/statements.html#loop-invariants-variants-and-entry-values)):

```text
SMT Solver View of an Arbitrary Iteration k:
1. HAVOC: Forget all prior values of EVERY variable modified anywhere inside the loop body!
2. ASSUME: Only loop bounds (I in Arr'Range), unmodified inputs, and `pragma Loop_Invariant (P)`!
3. PROVE 4 Properties (UG 7.7.3):
   - Initialization : Entry state implies P(1) on iteration 1.
   - Preservation   : Assuming P(I), executing one iteration body implies P(I + 1).
   - Loop Safety    : Assuming P(I), zero run-time errors (AoRTE) occur inside the body.
   - Sufficiency    : Assuming P(Arr'Last) on loop exit, the subprogram `Post` holds!
```

### 8.2 The Unmodified-Element Frame Condition Trap

Because Step 1 **havocs the entire array object** whenever `Arr (I) := ...` appears in the loop body, the solver forgets
what happened to elements `Arr (I + 1 .. Arr'Last)` that have not yet been visited—or elements outside a conditional
update! You **must** state frame conditions for unmodified elements inside `pragma Loop_Invariant`:

```ada
   --  In-place clamping of a 6-DOF joint torque vector
   procedure Clamp_All_Joints
     (Torques : in out Joint_Torque_Array;
      Limit   :        Positive_Torque_Nm)
      with Global => null,
           Always_Terminates,
           Post   =>
             (for all J in Dof_Index =>
                abs (Torques (J)) <= Limit
                and then (if abs (Torques'Old (J)) <= Limit
                          then Torques (J) = Torques'Old (J)))
   is
   begin
      for I in Dof_Index loop
         if Torques (I) > Limit then
            Torques (I) := Limit;
         elsif Torques (I) < -Limit then
            Torques (I) := -Limit;
         end if;

         pragma Loop_Invariant
           --  1. Progress property for already-processed prefix [First .. I]:
           ((for all K in Dof_Index'First .. I =>
               abs (Torques (K)) <= Limit
               and then (if abs (Torques'Loop_Entry (K)) <= Limit
                         then Torques (K) = Torques'Loop_Entry (K)))
            and then
            --  2. CRITICAL FRAME CONDITION for unvisited suffix [I + 1 .. Last]:
            --     Without this clause, gnatprove CANNOT know Torques (I + 1) still
            --     equals Torques'Loop_Entry (I + 1) on the next iteration!
            (for all K in Dof_Index =>
               (if K > I then Torques (K) = Torques'Loop_Entry (K))));
      end loop;
   end Clamp_All_Joints;
```

### 8.3 `Loop_Variant`, `Always_Terminates`, and `Subprogram_Variant`

Safety supervisors on real-time Functional Safety Islands must guarantee **total correctness** (functional correctness +
guaranteed termination, preventing infinite loops that starve hardware watchdogs):

- **`for` Loops**: Terminate automatically over finite discrete ranges in Ada.
- **`while` Loops**: Must carry `pragma Loop_Variant (Increases => Cursor);` or
  `pragma Loop_Variant (Decreases => Remaining_Bytes);` proving a bounded scalar quantity strictly progresses toward an
  endpoint on every iteration
  ([SPARK UG 5.6.4](https://docs.adacore.com/spark2014-docs/html/ug/en/source/assertion_pragmas.html#loop-variants)).
- **Subprogram Termination**: Annotate every safety procedure with `Always_Terminates`
  ([SPARK UG 5.2.10](https://docs.adacore.com/spark2014-docs/html/ug/en/source/subprogram_contracts.html#contracts-for-termination),
  [RM 6.1.12](https://docs.adacore.com/spark2014-docs/html/lrm/subprograms.html#always-terminates-aspects)). (While
  `aegis-spark` forbids recursion on real-time paths via `pragma Restrictions (No_Recursion);`, SPARK also supports
  `Subprogram_Variant => (Decreases => Depth)` for terminating recursive specification functions;
  [SPARK UG 5.2.11](https://docs.adacore.com/spark2014-docs/html/ug/en/source/subprogram_contracts.html#subprogram-variant)).

---

## 9. `Ghost` Code, `Type_Invariant` & `SPARK.Lemmas`

### 9.1 Zero-Overhead `Ghost` Specifications & Proof Instrumentation

Entities marked `with Ghost => Static` (types, variables, expression functions, and lemma procedures) exist exclusively
for formal specification and deductive guidance
([SPARK UG 5.5.15](https://docs.adacore.com/spark2014-docs/html/ug/en/source/specification_features.html#ghost-code),
[RM 6.9](https://docs.adacore.com/spark2014-docs/html/lrm/subprograms.html#ghost-entities)):

- **Non-Interference Proof**: `gnatprove` statically enforces that `Ghost` state can **never** influence non-ghost
  program variables or control flow.
- **Zero Production & Validation Footprint (`Ghost => Static`)**: Declaring pure deductive specification predicates
  `with Ghost => Static` (`SPARK 26` multi-level `Assertion_Level`) instructs the GNAT frontend to erase all static
  Ghost declarations, assignments, and lemma calls before code generation in **both** `-gnata` validation and release
  builds—emitting **zero machine instructions, zero bytes of RAM, and zero `_*___ghost_*` symbols** in `.o`/`.a`
  archives
  ([SPARK UG 5.5.15.10](https://docs.adacore.com/spark2014-docs/html/ug/en/source/specification_features.html#removal-of-ghost-code)).

### 9.2 `Type_Invariant` & `SPARKlib` Arithmetic Lemmas

- **`Type_Invariant`**: Attached to a `private` type declaration in a package spec (e.g., asserting a ring buffer's
  `Count <= Capacity` and `(Head + Modular_Idx (Count)) = Tail`), verified at package boundary exit points while
  temporarily relaxable inside private package helper routines
  ([SPARK UG 5.4.4](https://docs.adacore.com/spark2014-docs/html/ug/en/source/type_contracts.html#type-invariants),
  [RM 7.3.2](https://docs.adacore.com/spark2014-docs/html/lrm/packages.html#type-invariants)).
- **`SPARK.Lemmas` (`sparklib`)**: SMT solvers are fast on linear arithmetic but can time out on non-linear
  floating-point monotonicity (`A <= B and C >= 0.0 ==> A * C <= B * C`) or modular division/multiplication properties.
  Instead of silencing checks, call pre-proved `Ghost` lemma procedures from `SPARK.Lemmas.Float_Arithmetic`,
  `SPARK.Lemmas.Integer_Arithmetic`, or `SPARK.Lemmas.Mod_Arithmetic`
  ([SPARK UG 5.11.7](https://docs.adacore.com/spark2014-docs/html/ug/en/source/spark_libraries.html#spark-lemma-library)),
  injecting the exact algebraic theorem into the Why3 proof context at zero runtime cost.

---

## 10. `Jorvik` Protected Objects, `Full_Access_Only` & 5-Property Volatile MMIO

### 10.1 Deterministic Real-Time Concurrency (`pragma Profile (Jorvik)`)

In C23/C++23 real-time robotics (`std::mutex` or `pthread_mutex_t`), lock-ordering deadlocks, forgotten locks, and
unbounded priority inversion must be policed via discipline, Clang Thread-Safety annotations, and runtime TSan runs.
Under Ada 2022's **`Jorvik`** profile
([SPARK UG 5.10](https://docs.adacore.com/spark2014-docs/html/ug/en/source/concurrency.html),
[RM 9](https://docs.adacore.com/spark2014-docs/html/lrm/tasks-and-synchronization.html),
[RM 14.22 Annex D](https://docs.adacore.com/spark2014-docs/html/lrm/the-standard-library.html#real-time-systems-annex-d)):

```ada
pragma Ada_2022;
pragma Profile (Jorvik);
pragma Partition_Elaboration_Policy (Sequential);
```

All inter-task shared data resides inside ceiling-priority **`protected`** objects (`with Priority => Ceiling`).
`gnatprove` proves **at compile time** (Bronze/Silver):

1. **Zero Data Races**: No unsynchronized global variable is shared across tasks.
2. **Zero Deadlocks**: Immediate Ceiling Priority Locking forbids nested blocking calls and cyclic lock acquisition.
3. **Bounded Priority Inversion**: No task with active priority exceeding a `protected` object's static `Priority`
   ceiling may invoke it.

### 10.2 Bit-Exact Record Layout, `Full_Access_Only` & 5-Property Volatile MMIO Modeling

C's `volatile uint32_t*` treats every volatile access identically, unable to distinguish a read-only status register
from a FIFO pop register whose read has destructive hardware side effects. SPARK separates physical bit layout
([SPARK RM 13.5](https://docs.adacore.com/spark2014-docs/html/lrm/representation-issues.html#record-layout),
[ACAA LRM C.6](http://www.ada-auth.org/standards/22rm_w_amd1/html/RM-C-6.html)) from external hardware causality using
**five Boolean volatile properties** with **exactly nine legal combinations**
([SPARK UG 5.3.4](https://docs.adacore.com/spark2014-docs/html/ug/en/source/package_contracts.html#interfaces-to-the-physical-world),
[RM 7.1.2–7.1.3](https://docs.adacore.com/spark2014-docs/html/lrm/packages.html#external-state-variables-and-types)):

| SPARK Volatile Property | Hardware / Security Register Semantics | `gnatprove` Flow & Proof Consequence |
| :--- | :--- | :--- |
| `Async_Writers => True` | Hardware/DMA updates bits asynchronously between CPU reads (e.g., fault/status register). | Two consecutive reads may yield different values; cannot assume `Reg = Reg` across reads! |
| `Async_Readers => True` | Hardware/DMA observes values written by CPU asynchronously (e.g., actuator enable/TX reg). | Writes are externally observable outputs; never flagged as unused variables at exit. |
| `Effective_Reads => True` | Reading mutates hardware state (e.g., RX FIFO pop or clear-on-read interrupt latch; requires `Async_Writers => True`). | Must be read into a local variable via a statement; forbidden inside pure expressions/functions; modeled as `In_Out` state! |
| `Effective_Writes => True` | Every write triggers a distinct hardware action (e.g., watchdog pet strobe `16#5AFE_F00D#`; requires `Async_Readers => True`). | Two consecutive writes (`Reg := A; Reg := B;`) are both preserved and never flagged as a dead store! |
| `No_Caching => True` | Glitch / fault-injection hardening (`Async_* => False`, `Effective_* => False` — the 9th legal combination). | Treated as a normal non-volatile variable in SPARK contracts/proofs while forcing GNAT not to cache values in CPU registers across double-check reads! |

> [!WARNING]
> Writing bare `with Volatile;` without specifying any of the five properties defaults the four external I/O properties
> (`Async_Readers`, `Async_Writers`, `Effective_Reads`, `Effective_Writes`) to `True` (`No_Caching => False`)! Always
> declare one of the **9 legal combinations** matching your peripheral datasheet (8 external I/O combinations over
> `Async_*`/`Effective_*` with `No_Caching => False`, plus the 9th combination `No_Caching => True` with the other four
> `False`; omitted properties default to `False` once at least one is explicitly named) and pair MMIO objects with Ada
> 2022 **`Full_Access_Only`** (`LRM C.6(6.5/5)`).

```ada
   type UInt29 is mod 2**29 with Size => 29;

   type Brake_Hw_Status_Reg is record
      Ready         : Boolean;
      Overtemp_Trip : Boolean;
      Watchdog_Trip : Boolean;
      Reserved      : UInt29;
   end record
      with Size        => 32,
           Object_Size => 32,
           Alignment   => 4,
           Bit_Order   => System.Low_Order_First;

   for Brake_Hw_Status_Reg use record
      Ready         at 0 range 0 .. 0;
      Overtemp_Trip at 0 range 1 .. 1;
      Watchdog_Trip at 0 range 2 .. 2;
      Reserved      at 0 range 3 .. 31;
   end record;

   Hw_Brake_Status : Brake_Hw_Status_Reg
      with Volatile,
           Full_Access_Only,
           Async_Writers    => True,
           Async_Readers    => False,
           Effective_Reads  => False,
           Effective_Writes => False;
```

---

## 11. Canonical AdaCore SPARK & Port-80 ACAA Ada 2022 Reference Index

Use these canonical anchors when investigating `gnatprove` counterexamples or language legality rules under the
**GNAT FSF 16 (`SPARK 25 + SPARK 26`)** language cutoff (post-FSF-16 `SPARK 27 / 28.0w` features are unsupported):

- **ACAA ISO/IEC 8652:2023 Ada 2022 + 2025 Amd. 1 (`http://` Port 80 Only)**:
  - [Ada 2022 + 2025 Amendment 1 Hub](http://www.ada-auth.org/standards/ada22_w_amd1.html) &
    [Consolidated LRM TOC](http://www.ada-auth.org/standards/22rm_w_amd1/html/RM-TOC.html) (`RM-<clause>.html`)
  - [Consolidated AARM TOC](http://www.ada-auth.org/standards/22aarm_w_amd1/html/AA-TOC.html),
    [Aspects (`RM-K-1`)](http://www.ada-auth.org/standards/22rm_w_amd1/html/RM-K-1.html),
    [Attributes (`RM-K-2`)](http://www.ada-auth.org/standards/22rm_w_amd1/html/RM-K-2.html),
    [Pragmas (`RM-L`)](http://www.ada-auth.org/standards/22rm_w_amd1/html/RM-L.html)
  - **Port-80 & Anti-Crawler Guardrail**: `www.ada-auth.org` serves plain HTTP on port `80` only (port `443` times out;
    **never** upgrade ACAA URLs to `https://`). Skip ~900 KB `RM-0-4.html` / `AA-0-4.html` master indexes and never
    follow hidden `class="Honey"` anti-crawler links.
- **SPARK 2014 User's Guide (`spark2014-docs/html/ug`)**:
  - [Root Index (`SPARK 2014 User's Guide`)](https://docs.adacore.com/spark2014-docs/html/ug/index.html)
  - [4.1. Mixing SPARK Code and Ada Code (`SPARK_Mode`)](https://docs.adacore.com/spark2014-docs/html/ug/en/spark_mode.html#mixing-spark-code-and-ada-code)
  - [5.1.3. Data Validity (`'Valid`, `'Valid_Scalars`) & 5.1.6. Absence of Interferences](https://docs.adacore.com/spark2014-docs/html/ug/en/source/language_restrictions.html#data-validity)
  - [5.2. Subprogram Contracts (`Pre`, `Post`, `Contract_Cases`, `Global`, `Depends`, `Always_Terminates`, `Subprogram_Variant`)](https://docs.adacore.com/spark2014-docs/html/ug/en/source/subprogram_contracts.html)
  - [5.3.4. Interfaces to the Physical World (Volatile MMIO)](https://docs.adacore.com/spark2014-docs/html/ug/en/source/package_contracts.html#interfaces-to-the-physical-world)
  - [5.4. Type Contracts (Scalar Ranges, Predicates, `Type_Invariant`)](https://docs.adacore.com/spark2014-docs/html/ug/en/source/type_contracts.html)
  - [5.5. Specification Features (`Potentially_Invalid`, `'Loop_Entry`, `'Old`, `'Result`, Delta Aggregates, `declare`, Expression Functions, `Ghost`)](https://docs.adacore.com/spark2014-docs/html/ug/en/source/specification_features.html)
  - [5.6.3. Loop Invariants & 5.6.4. Loop Variants](https://docs.adacore.com/spark2014-docs/html/ug/en/source/assertion_pragmas.html#loop-invariants)
  - [5.10. Concurrency (`Ravenscar` & Ada 2022 `Jorvik` Profile)](https://docs.adacore.com/spark2014-docs/html/ug/en/source/concurrency.html)
  - [5.11.7. SPARK Lemma Library (`SPARKlib`) & 5.11.12. C Strings Interface](https://docs.adacore.com/spark2014-docs/html/ug/en/source/spark_libraries.html#spark-lemma-library)
  - [7.4.7. Writing Contracts on Imported Subprograms](https://docs.adacore.com/spark2014-docs/html/ug/en/source/how_to_write_subprogram_contracts.html#writing-contracts-on-imported-subprograms)
  - [7.7. How to Write Loop Invariants (The Four Properties)](https://docs.adacore.com/spark2014-docs/html/ug/en/source/how_to_write_loop_invariants.html)
  - [8.1. Software Assurance Levels (Stone `8.1.2`, Bronze `8.1.3`, Silver `8.1.4`, Gold `8.1.5`, Platinum `8.1.6`)](https://docs.adacore.com/spark2014-docs/html/ug/en/usage_scenarios.html#software-assurance-with-spark)
  - [Appendix A. Command Line Invocation & Appendix I. Semantics of Floating Point Operations](https://docs.adacore.com/spark2014-docs/html/ug/en/appendix/command_line_invocation.html)
- **SPARK 2014 Reference Manual (`spark2014-docs/html/lrm`)**:
  - [Root Index (`SPARK 2014 Reference Manual`)](https://docs.adacore.com/spark2014-docs/html/lrm/index.html)
  - [4.3.3–4.3.5. Array, Delta, and Container Aggregates & 4.4. `declare` Expressions](https://docs.adacore.com/spark2014-docs/html/lrm/names-and-expressions.html#delta-aggregates)
  - [5.2. Assignment Statements (Target Name `@`) & 5.5.3. Loop Invariants, Variants and Entry Values](https://docs.adacore.com/spark2014-docs/html/lrm/statements.html#assignment-statements)
  - [6.1. Subprogram Contracts, 6.4.2. Anti-Aliasing, 6.9. Ghost Entities & 6.10. Relaxed Initialization](https://docs.adacore.com/spark2014-docs/html/lrm/subprograms.html)
  - [7.1.2–7.1.3. External State (`Async_Readers`, `Async_Writers`, `Effective_Reads`, `Effective_Writes`, `No_Caching`)](https://docs.adacore.com/spark2014-docs/html/lrm/packages.html#external-state-variables-and-types)
  - [9. Tasks and Synchronization](https://docs.adacore.com/spark2014-docs/html/lrm/tasks-and-synchronization.html)
  - [13.5. Record Layout, 13.9.1. Data Validity (`Potentially_Invalid`) & 13.12. Pragma Restrictions/Profile](https://docs.adacore.com/spark2014-docs/html/lrm/representation-issues.html#data-validity)
  - [14.20. Annex B (`Convention => C`), 14.21.2. Annex C.6 (Shared Variable Control) & 14.22. Annex D (`Jorvik`)](https://docs.adacore.com/spark2014-docs/html/lrm/the-standard-library.html#interface-to-other-languages-annex-b)
