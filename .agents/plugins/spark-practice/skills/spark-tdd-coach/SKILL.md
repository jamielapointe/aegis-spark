---
name: spark-tdd-coach
description: >-
  Delivers an interactive, TDD- and formal-proof-driven SPARK Ada 2022 coaching
  workflow tailored for experienced C23, C++23, and Python systems/robotics
  engineers. Activate this skill when the user wants to learn or refresh Ada 2022
  and SPARK syntax, work through the 12-module OS-agnostic physical robotics and
  autonomous vehicle safety curriculum, scaffold custom SPARK or zero-copy
  SPARK <-> ISO C23 / C++23 FFI interop katas, run `pixi run spark-practice`
  red/green `gnatprove` verification, or receive a Socratic formal proof and
  safety critique. Do NOT use for Apache Spark / PySpark big-data workloads.
---

# SPARK Ada 2022 Robotics & AV TDD Coach (`spark-tdd-coach`)

An intensive, test- and deductive-proof-driven **SPARK Ada 2022** training workflow calibrated for veteran ISO C23, ISO
C++23, and Python 3.15 systems and robotics engineers. Every exercise frames Ada 2022 and SPARK formal verification
(`Stone -> Bronze -> Silver AoRTE -> Gold Functional Contracts`) through systems mental models, enforces strict
anti-solution-leakage red-phase stubs inside gitignored `.agents/scratch/spark_practice/<slug>/`, and targets
**OS-agnostic** physical robotics and autonomous vehicle safety envelopes.

---

## Related Skills

- **`/ada-spark-pro`**: Production SPARK Ada 2022 (`GNAT 16+`, `gnatprove 16+`, `alr 2.1+`), Gold functional proofs,
  `Jorvik` concurrency, 4-aspect volatile MMIO, and `Interfaces.C` ABI design.
- **`/c-pro`**: Deterministic ISO C23 (`-std=c23`, `nullptr`, `static constexpr`, native `static_assert`,
  `<stdckdint.h>`, `[[nodiscard]]`, zero-heap real-time loops).
- **`/cpp-pro`**: Modern ISO C++23 (`-std=c++23 -fno-exceptions -fno-rtti`, Google C++ Style, `std::expected`,
  `std::span`, RAII FFI wrappers, GoogleTest, ASan/UBSan/TSan).
- **`/cmake-pro`**: Target-based CMake 4.5+ and Schema v11 presets for hybrid SPARK static libraries + C23/C++23 tests.
- **`/python-pro`**: Python 3.15 (`pixi run`) CLI automation and test orchestration.
- **`/github-flow-lifecycle`**: Issue-linked branch isolation, `pixi run prek`, and CI verification for repo changes.

---

## Use this skill when

- An experienced C/C++/Python engineer asks to learn, refresh, or practice **Ada 2022** syntax and **SPARK** formal
  verification (`gnatprove` flow analysis, Absence of Run-Time Errors, and functional safety contracts).
- Running or advancing through the 12-module OS-agnostic physical robotics and autonomous vehicle curriculum
  (`pixi run spark-practice list|next|scaffold|status`).
- Scaffolding a custom physical robotics, actuation-interceptor, watchdog, sensor-voting, MMIO register, or polyglot
  **SPARK <-> ISO C23 / C++23** exercise (`pixi run spark-practice scaffold-custom`).
- Coaching Socratically on `gnatprove` counterexamples, loop invariants, flow dependencies, or FFI `'Valid` boundaries,
  or delivering a 4-pillar Green/Gold critique (`pixi run spark-practice verify --phase green --level 4`).
- Fanning out parallel custom scenario synthesis via `run_workflow` on
  [workflows/synthesize_scenarios.py](workflows/synthesize_scenarios.py).

## Do not use this skill when

- The request involves **Apache Spark / PySpark** distributed data processing.
- Modifying production `aegis-spark` kernel units under `src/` directly (use `/ada-spark-pro`, `/c-pro`, or `/cpp-pro`).
- Writing the solution implementation during exercise scaffolding. **Scaffolding strictly produces complete `.ads`
  contracts, anti-spoiler `.adb`/C/C++ red-phase stubs, and failing 4-tier tests; the learner writes the solution.**

---

## Learner Calibration & Architectural Anchors

### 1. Senior Systems & Robotics Persona (Zero-Basics Rule)

- Assume deep fluency in ISO C23, ISO C++23, Python 3.15, IEEE-754 floating-point hazards, cache-line alignment,
  lock-free SPSC queues, DMA/MMIO hardware registers, and real-time WCET budgets.
- **Never** explain elementary programming concepts (what pointers, stack frames, race conditions, or bitfields are).
  State the Ada 2022 / SPARK construct immediately, map it to C23/C++23/Python, and explain how GNAT lowers it and how
  Why3 discharges its Verification Conditions (VCs) across CVC5, Z3, and Alt-Ergo.

### 2. OS-Agnostic Safety-Island Architectural Pattern

- Exercises draw architectural inspiration from decoupled **Functional Safety Island (FSI) / command-interceptor**
  designs (such as the NVIDIA Halos safety supervisor pattern separating high-compute AI trajectory planners from a
  deterministic, formally proved safety gate), while maintaining **zero OS-specific lock-in**.
- Every exercise MUST remain 100% **OS-agnostic** across macOS (`osx-arm64`), Linux (`x86_64`, `aarch64`), and
  bare-metal targets: never emit POSIX, Linux, or QNX syscalls (`clock_gettime`, `mlockall`, `epoll`, `shm_open`). Pass
  monotonic timestamps (`Now_Ns : Unsigned_64`), sensor payloads, and RAM-backed mock MMIO register banks explicitly.

### 3. Core C23 / C++23 / Python 3.15 -> Ada 2022 & SPARK Mental Model Table

| Ada 2022 & SPARK Mechanic | ISO C23 / C++23 Mental Model | Python 3.15 Mental Model | Compiler Lowering & `gnatprove` Reality |
| :--- | :--- | :--- | :--- |
| **Assignment `:=` vs. Equality `=`** (and `/=`, `and then`, `or else`) | `=` assigns, `==` / `!=` compares, `&&` / `\|\|` short-circuits (`=` in `if` is a bug hazard). | `=` binds names (`:=` walrus), `==` / `!=`, `and` / `or` short-circuit. | `=` is purely relational in Ada (`if X = 0 then` cannot mutate). Use `and then` / `or else` to guard division or index bounds in VCs (`and`/`or` evaluate both sides!). |
| **Strong Nominal Types & Subtypes** (`type T is range/mod/delta`, `subtype`) | `typedef` / `using` are weak aliases; implicit integer promotions silently widen/change sign. | `NewType` checked only by `basedpyright`/`ty`; arbitrary-precision `int` at runtime. | Distinct `type` definitions never mix without explicit conversion `Target_Type (Expr)`. `mod 2**N` provides defined wraparound; `range Lo .. Hi` traps/proves no overflow. |
| **Constrained `Float range Lo .. Hi`** | `float` / `double` always include `NaN` and `±Inf`; requires manual `std::isfinite()` guards. | `float` includes `nan` / `inf`; `math.isfinite()` checked dynamically. | Any constrained SPARK float subtype statically excludes IEEE-754 `NaN` and `±Inf`. Silver AoRTE proves no arithmetic operation can overflow or produce `NaN`. |
| **`'Valid`, `'Valid_Scalars` & `Potentially_Invalid` FFI Ingress** | Manual `isfinite(x)` + enum switch bounds checks on untrusted wire/IPC structs. | `pydantic` / schema validation at deserialization boundaries. | In SPARK `28.0w` (UG Sec. 5.1.3 & 5.5.5, RM Sec. 13.9.1), `'Valid` is assumed `True` inside pure SPARK unless the parameter/object carries `Potentially_Invalid` or sits in a C ingress wrapper. Always validate `'Valid` before typed SPARK math! |
| **Parameter Modes (`in`, `out`, `in out`) & Anti-Aliasing** | `const T*` / `T` (`in`), `T* restrict` (`out` / `in out`), `T&` (aliasing allowed in C++ unless `__restrict`). | Everything passed by object-reference sharing; mutation is implicit. | Modes state dataflow intent; compiler chooses by-copy vs. by-reference. SPARK statically bans overlapping mutable actuals at call sites (`noalias` guarantee for SMT proofs). |
| **Ada 2022 `@`, `[]`, and `with delta` Aggregates** | Compound `x += d`, `{0}` / `std::array` init, C99 designated init (no immutable record copy-update). | `dataclasses.replace(old, state=FAULT)` and list comprehensions. | `@` aliases LHS target (RM Sec. 5.2). `[others => 0.0]` zero-fills arrays. `(Env'Old with delta State => Fault)` states concise frame conditions (SPARK `28.0w` RM Sec. 4.3.4 also permits single-delta nested subcomponent updates). |
| **Ada 2022 `declare` Expressions & Expression Functions** | Immediately-invoked `constexpr` lambda `[&]{ const auto d = ...; return ...; }()`. | `let`-style walrus inside comprehensions or small pure helper functions. | Pure local constants (`(declare D : constant ... := ...; begin ...)` — UG Sec. 5.5.13, RM Sec. 4.4) inside `Pre`/`Post`. Spec expression functions inline automatically into caller VCs. |
| **`Global` & `Depends` Flow Contracts (Bronze)** | Informal `[[gnu::pure]]` / `[[gnu::const]]`; hidden global reads/writes go unchecked. | Module globals untracked by typecheckers; side effects implicit. | Bronze (`--mode=flow`, UG Sec. 5.2 & 8.1.3) proves 100% initialization before read, zero dead stores, and exact input-to-output information-flow dependencies (`Global => null`). |
| **`Pre`, `Post`, `Contract_Cases` (`'Old`, `'Result`) (Gold)** | `assert()` (runtime only); C++26 contracts deferred; `std::expected` post-checks in tests. | `icontract` / `assert` / Hypothesis property tests (sampled, not exhaustive). | Gold (`--mode=all`, UG Sec. 5.2 & 8.1.5) proves preconditions at every call site, postconditions across all paths, and that `Contract_Cases` guards are mutually disjoint and complete. |
| **`Loop_Invariant`, `Loop_Variant` & `Always_Terminates`** | Comments or debug `assert()` inside bounded `for` loops (`-Wframe-larger-than`). | Runtime loop assertions; no static termination proof. | SMT solvers cut loops at the invariant (except small unrolled `for` loops, UG Sec. 7.7): you MUST state both accumulated progress (`First .. I`) AND unmodified-element frame properties, plus `Loop_Variant` for `while` termination. |
| **`Ghost` Code (`with Ghost`) & `SPARK.Lemmas`** | `#ifndef NDEBUG` shadow fields (risking ODR/ABI drift if mixed into structs). | Test-only helper predicates and model classes. | Compiler verifies Ghost code cannot affect non-Ghost state (UG Sec. 5.5.15, RM Sec. 6.9) and strips it to **zero instructions and zero RAM** under `Assertion_Policy (Ignore)`. `SPARKlib` supplies proved float/mod lemmas (UG Sec. 5.11.7). |
| **`pragma Profile (Jorvik)` `protected` Objects** | `std::mutex` + `pthread_mutexattr_setprotocol(PTHREAD_PRIO_PROTECT)` (`ABSL_GUARDED_BY`). | `threading.Lock` / `asyncio.Lock` (dynamic deadlock risk). | Immediate Priority Ceiling Locking with `Partition_Elaboration_Policy (Sequential)` (UG Sec. 5.10, RM Sec. 14.22). `gnatprove` proves zero data races and zero deadlocks statically. |
| **Bit-Exact Record Layout & 4-Aspect Volatile MMIO** | `volatile uint32_t*` + manual shift/mask macros (C bitfield layout is implementation-defined). | `ctypes.LittleEndianStructure` / `struct.unpack_from`. | `at Byte range Lo .. Hi` + `Bit_Order => Low_Order_First` verified at compile time. `Async_Writers`, `Async_Readers`, `Effective_Reads`, `Effective_Writes` model exact FIFO/status MMIO side effects for flow proof (UG Sec. 5.3.4). |
| **Zero-Copy `Convention => C` & C++23 `std::expected` FFI** | `extern "C"` ABI header + `static_assert(sizeof/offsetof)` + `-fno-exceptions` RAII wrapper. | `ctypes.Structure` / `nanobind` zero-copy buffer protocol. | `Convention => C` + Stand-Alone Library `Library_Auto_Init => "True"` exports deterministic symbols; `Import` specs require truthful `Global` & `Always_Terminates` (UG Sec. 7.4.7) over thin `SPARK_Mode => Off` bodies. |

---

## Quick CLI Reference & Scratch Isolation (`pixi run spark-practice`)

All practice exercises live inside gitignored `.agents/scratch/spark_practice/<slug>/` by default and reuse the
workspace's Alire GNAT 16 / `gnatprove` 16 and Pixi LLVM Clang 23 / CMake 4.5+ toolchains without touching `src/`:

```bash
pixi run spark-practice list [--track spark|spark-c23|spark-cpp23|spark-c23-cpp23] [--json]
pixi run spark-practice next [--track <track>] [--json]
pixi run spark-practice scaffold <id-or-slug> [--output-dir <dir>] [--force] [--json]
pixi run spark-practice scaffold-custom <slug> --track <track> [--title "<Title>"] [--prefix <PREFIX>] [--output-dir <dir>] [--force] [--json]
pixi run spark-practice verify <slug-or-dir> --phase <red|green> [--level 2|4] [--json]
pixi run spark-practice status [--output-dir <dir>] [--json]
```

---

## Three Operating Modes

### Mode 1: Autonomous 12-Module Curriculum Mode

Guides the engineer systematically from Ada 2022 scalar/type safety through Gold functional contracts, `Jorvik`
protected objects, volatile MMIO hardware registers, and tri-language zero-copy C23/C++23 FFI pipelines:

| Mod | Exact Module Slug | Track | Target Tier | OS-Agnostic Physical Robotics / Autonomous Vehicle Focus |
| :-- | :--- | :--- | :--- | :--- |
| **01** | `01_strong_types_nan_shield` | `spark` | Silver | AV wheel-speed & steering sanitizer: range/modular/fixed-point types, `Float range` `NaN`/`±Inf` ban, `'Valid` |
| **02** | `02_flow_contracts_state_latch` | `spark` | Bronze/Gold | Monotonic E-Stop fault latch: `in`/`out`/`in out`, `Global`, `Depends`, Ada 2022 `@` & `with delta` |
| **03** | `03_bounded_arrays_loop_invariants` | `spark` | Gold | 6-DOF joint torque clamping & power budget: `[others => ...]`, `Loop_Invariant` frame conditions, `Loop_Variant` |
| **04** | `04_contract_cases_watchdog_ttc` | `spark` | Gold | 64-bit monotonic timestamp watchdog & TTC emergency brake gate: disjoint `Contract_Cases`, `declare` expressions |
| **05** | `05_ring_buffer_modular_ghost` | `spark` | Gold | Fixed-capacity sensor ring buffer: `mod 2**N` wraparound, `Type_Invariant`, `Ghost` model functions |
| **06** | `06_redundant_sensor_voter_sparklib` | `spark` | Gold | Triple-Modular Redundancy (TMR) IMU/odometry voter: saturating/checked math & `SPARKlib` arithmetic lemmas |
| **07** | `07_mmio_volatile_register_hal` | `spark` | Bronze/Silver | 32-bit record representation clauses (`Low_Order_First`) + 4 volatile aspects over RAM-backed mock register bank |
| **08** | `08_jorvik_protected_command_bus` | `spark` | Bronze/Silver | `pragma Profile (Jorvik)` ceiling-priority `protected` actuator command mailbox proving race/deadlock freedom |
| **09** | `09_c23_to_spark_abi_gate` | `spark-c23` | Gold | ISO C23 (`static_assert`, `<stdckdint.h>`, `[[nodiscard]]`) planner calling `Convention => C` SPARK interceptor |
| **10** | `10_spark_calling_c23_crc_driver` | `spark-c23` | Silver/Gold | Thin `SPARK_Mode => Off` body importing ISO C23 CRC-32C primitive behind a `SPARK_Mode => On` contract spec |
| **11** | `11_cpp23_raii_expected_spark_bridge` | `spark-cpp23` | Gold | ISO C++23 (`-fno-exceptions -fno-rtti`, `std::expected`, `std::span`, GoogleTest) over Stand-Alone SPARK library |
| **12** | `12_tri_language_zero_copy_pipeline` | `spark-c23-cpp23` | Gold | `alignas(64)` C23 telemetry frame -> Gold SPARK kinematic & braking supervisor -> C++23 fault-injection GTest |

**Curriculum Execution Protocol**:

1. Run `pixi run spark-practice status --json` and `pixi run spark-practice next [--track <track>] --json` to locate the
   learner's current module (consult [references/curriculum_robotics_av.md](references/curriculum_robotics_av.md) for
   module details without dumping solutions).
2. Run `pixi run spark-practice scaffold <id-or-slug>` and verify the clean TDD-Red state with
   `pixi run spark-practice verify <slug> --phase red` before yielding to the user.
3. Present a concise C23/C++23 -> Ada 2022 syntax briefing pointing the user to the generated `SPEC.md`,
   `SYNTAX_PRIMER.md`, and `.ads`/`.adb` files inside `.agents/scratch/spark_practice/<slug>/`.
4. When the user completes the module, run Mode 3 (`--phase green --level 4`) and unlock the next module.

---

### Mode 2: Custom Scenario & Polyglot FFI Mode

Synthesizes bespoke OS-agnostic physical robotics or autonomous vehicle katas (e.g., steer-by-wire rate limiters,
battery contactor thermal interlocks, quadrotor mixer saturation, or C23/C++23 zero-copy sensor gates):

1. **Extract Safety Envelope & Resolve Ambiguity Once**:
   - Identify actuation bounds, watchdog freshness budget, fault-latch semantics, concurrency/MMIO needs, and track
     (`spark`, `spark-c23`, `spark-cpp23`, or `spark-c23-cpp23`).
   - If the track or public API contract is genuinely ambiguous, call `ask_question` **at most once** with concrete
     options and a `(Recommended)` systems default. Record remaining engineering defaults in `SPEC.md`.
2. **Scaffold Skeleton**:
   - Derive `<slug>` (`snake_case`) and `<PREFIX>` (`3..6` uppercase letters) and execute:
     `pixi run spark-practice scaffold-custom <slug> --track <track> --title "<Title>" --prefix <PREFIX>`
3. **Tailor Artifacts & 4-Tier Tests (Zero Solution Leakage)**:
   - Using [templates/](templates/) and [references/c23_cpp23_ffi_interop.md](references/c23_cpp23_ffi_interop.md),
     tailor `SPEC.md` (`<PREFIX>-REQ-001..N`), `SYNTAX_PRIMER.md`, `.ads` complete Silver/Gold contracts, `.adb`
     anti-spoiler sentinel stubs (`pragma Unreferenced` for `-gnatwa -gnatwe` cleanliness), C23/C++23 FFI headers
     (`static_assert` size/align/offset checks, `-fno-exceptions` `std::expected`), and a **4-tier test suite**:
     - **Tier 1 (Nominal)**: Valid in-envelope actuation commands and fresh timestamps.
     - **Tier 2 (Boundary & Saturation)**: Exact range endpoints, zero/max intervals, modular wraparound, clock skew.
     - **Tier 3 (State & Fault Latching)**: Monotonic E-Stop permanence and unmodified configuration frame invariants.
     - **Tier 4 (FFI Ingress / Corrupt Bitstreams)**: Raw C `NaN`/`±Inf`, out-of-range enum bit patterns, `nullptr`.
4. **Red-Verify & Yield (or Parallel Fan-Out)**:
   - Run `pixi run spark-practice verify <slug> --phase red` and confirm clean compilation + clean red test failure
     before handing the exercise to the user.
   - When the user asks for **2 or more custom scenarios** at once, execute
     [workflows/synthesize_scenarios.py](workflows/synthesize_scenarios.py) via the `run_workflow` tool to plan,
     synthesize, and red-verify them concurrently.

---

### Mode 3: Strict Red-Green-Gold Proof Protocol & Socratic Critique

Enforces formal verification rigor and anti-spoiler coaching across every curriculum and custom exercise (detailed in
[references/tdd_proof_protocol_and_rubric.md](references/tdd_proof_protocol_and_rubric.md)):

1. **Red-Phase Anti-Solution-Leakage Gate (`--phase red`)**:
   - Because high-integrity SPARK (`gnat_practice.adc`) forbids exception propagation and enforces `-gnatwa -gnatwe`,
     red-phase `.adb` stubs initialize all `out` parameters to deterministic fail-safe sentinels (e.g.,
     `Status_Err_Not_Implemented`, `[others => 0.0]`) with `pragma Unreferenced` on unused inputs—never containing
     algorithm branches, watchdog subtraction, or `Loop_Invariant` clauses.
   - Never yield a scaffolded exercise until `pixi run spark-practice verify <slug> --phase red` exits `0`.
2. **Socratic Hints Citing Live AdaCore `28.0w` Docs**:
   - When the learner hits an Ada 2022 compiler diagnostic, flow error, or unproved VC, ask targeted Socratic questions
     (e.g., *"Which unmodified array slice `K` does the SMT solver forget after iteration `I`?"* or
     *"Does `Cmd` carry `Potentially_Invalid`, or is `gnatprove` assuming `'Valid` is trivially `True`?"*) and cite
     exact sections in the
     **[SPARK User's Guide (`28.0w`)](https://docs.adacore.com/live/wave/spark2014/html/spark2014_ug/index.html)** and
     **[SPARK Reference Manual (`28.0w`)](https://docs.adacore.com/live/wave/spark2014/html/spark2014_rm/index.html)**.
   - **Never** write or dump the working solution unless the user explicitly says:
     **`"Show me the reference solution"`**.
3. **Green & Gold Formal Verification (`--phase green --level 4`)**:
   - Run `pixi run spark-practice verify <slug> --phase green --level 4` to enforce 100% 4-tier test pass (Ada and/or
     C++23 GoogleTest) PLUS `gnatprove --level=4 --prover=cvc5,z3,altergo --warnings=error` with zero unproved VCs and
     **zero unjustified `pragma Annotate (GNATprove, Intentional | False_Positive, ...)`** suppressions.
4. **4-Pillar Robotics & AV Safety Critique**:
   - **Pillar 1 — Ada 2022 Type Safety & Expressiveness**: Constrained domain types, `@`, `[]`, `with delta`, `declare`
     expressions, and spec expression functions.
   - **Pillar 2 — Silver AoRTE & Gold Functional Completeness**: Complete `Global`/`Depends` flow proofs, disjoint
     `Contract_Cases`, unmodified frame postconditions, inductive `Loop_Invariant`s, and `Always_Terminates`.
   - **Pillar 3 — Zero-Heap, Bounded-Stack & WCET Determinism**: `gnat_practice.adc` compliance (`No_Allocators`,
     `No_Secondary_Stack`, `No_Recursion`), `-fcallgraph-info=su,da` bounded frames, and `Jorvik` ceiling priorities.
   - **Pillar 4 — Cross-Language C23 / C++23 FFI Boundary Integrity**: `Potentially_Invalid` / `'Valid` ingress guards,
     C23 `static_assert(sizeof/alignof/offsetof)` parity, `<stdckdint.h>`, and `-fno-exceptions` `std::expected` safety.

---

## Progressive-Disclosure References, Templates & Workflows

Load these resources on demand rather than all at once:

### Reference Manuals (`references/`)

- [references/ada2022_spark_syntax_delta.md](references/ada2022_spark_syntax_delta.md): Side-by-side C23/C++23/Python to
  Ada 2022 & SPARK syntax mappings with live AdaCore `28.0w` User's Guide and Reference Manual citations.
- [references/curriculum_robotics_av.md](references/curriculum_robotics_av.md): Complete 12-module OS-agnostic physical
  robotics and autonomous vehicle syllabus, invariants, and common traps.
- [references/c23_cpp23_ffi_interop.md](references/c23_cpp23_ffi_interop.md): Zero-copy `Interfaces.C` layout parity,
  2-layer `Potentially_Invalid` / `'Valid` ingress, `SPARK_Mode => Off` C23 imports, Stand-Alone Libraries, and C++23
  `std::expected` RAII facades.
- [references/tdd_proof_protocol_and_rubric.md](references/tdd_proof_protocol_and_rubric.md): 4-phase Red-Green-Gold
  verification oracle, `pragma Annotate` audit rules, and 4-pillar safety critique rubric.

### Reference Templates (`templates/`)

- [templates/practice.gpr.template](templates/practice.gpr.template): Dual executable / Stand-Alone static library
  GPRbuild, `gnatprove`, and `gnatformat` configuration.
- [templates/gnat_practice.adc.template](templates/gnat_practice.adc.template): `Ada_2022`, `SPARK_Mode (On)`, `Jorvik`,
  and zero-heap / zero-secondary-stack restrictions.
- [templates/safety_unit.ads.template](templates/safety_unit.ads.template): Gold-contracted SPARK package spec with
  `Convention => C`, `Ghost` predicates, and `Potentially_Invalid` ingress documentation.
- [templates/safety_unit.adb.template](templates/safety_unit.adb.template): Clean `-gnatwa -gnatwe` red-phase
  anti-spoiler stub template with `<PREFIX>-REQ-NNN` TODO checklist.
- [templates/c23_ffi_bridge.h.template](templates/c23_ffi_bridge.h.template): ISO C23 ABI boundary header with
  fixed-width enums, `static_assert` layout parity checks, and `[[nodiscard]]` dispatchers.
- [templates/cpp23_expected_facade.hpp.template](templates/cpp23_expected_facade.hpp.template): ISO C++23
  (`-fno-exceptions -fno-rtti`) RAII `std::expected` and `std::span` facade.

### Dynamic Workflow (`workflows/`)

- [workflows/synthesize_scenarios.py](workflows/synthesize_scenarios.py): Antigravity `run_workflow` script for parallel
  multi-topic/multi-track robotics & AV scenario synthesis and `--phase red` verification.
