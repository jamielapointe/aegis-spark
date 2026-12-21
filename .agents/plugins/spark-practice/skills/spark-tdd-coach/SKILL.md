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

An intensive, test- and deductive-proof-driven **SPARK Ada 2022** training workflow calibrated for experienced ISO C23,
ISO C++23, and Python 3.15 systems and robotics engineers. Every exercise maps Ada 2022 and SPARK formal verification
(`Stone -> Bronze -> Silver AoRTE -> Gold Functional Contracts`) onto systems hardware mental models, enforces strict
anti-solution-leakage red-phase stubs inside gitignored `.agents/scratch/spark_practice/<slug>/`, and targets
**OS-agnostic** physical robotics and autonomous vehicle safety envelopes.

---

## Related Skills

- **`/ada-spark-pro`**: Production SPARK Ada 2022 (`GNAT 16+`, `gnatprove 16+`, `alr 2.1+`), Gold functional proofs,
  `Jorvik` concurrency, `Full_Access_Only` 4-aspect volatile MMIO, `Ghost => Static`, and `Potentially_Invalid` FFI.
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

1. **Senior Systems & Robotics Persona (Zero-Basics Rule)**:
   - Assume deep fluency in ISO C23, ISO C++23, Python 3.15, IEEE-754 floating-point hazards, cache-line alignment,
     lock-free SPSC queues, DMA/MMIO hardware registers, and real-time WCET budgets.
   - Never explain elementary programming concepts. State the Ada 2022 / SPARK construct immediately, map it to
     C23/C++23/Python (load [references/ada2022_spark_syntax_delta.md](references/ada2022_spark_syntax_delta.md) for the
     side-by-side lowering matrix), and explain how Why3 discharges its Verification Conditions across CVC5, Z3, and
     Alt-Ergo.
2. **OS-Agnostic Safety-Island Pattern**:
   - Exercises model decoupled **Functional Safety Island (FSI) / command-interceptor** architectures separating
     untrusted AI planners from deterministic safety gates with **zero OS-specific lock-in**.
   - Never emit POSIX, Linux, or QNX syscalls (`clock_gettime`, `mlockall`, `epoll`, `shm_open`). Pass monotonic
     timestamps (`Now_Ns : Unsigned_64`), sensor payloads, and RAM-backed mock MMIO register banks explicitly so every
     kata compiles identically across macOS (`osx-arm64`), Linux (`x86_64`, `aarch64`), QNX, and bare-metal targets.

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

Guides the engineer from Ada 2022 scalar/type safety (`01_strong_types_nan_shield`, `02_flow_contracts_state_latch`)
through bounded-loop invariants, disjoint `Contract_Cases`, modular ring buffers with `Ghost => Static` models,
`SPARKlib` TMR voting, 4-aspect volatile MMIO, and `Jorvik` protected objects (`03`..`08`, track `spark`), culminating
in bidirectional ISO C23 / C++23 `std::expected` FFI safety pipelines
(`09_c23_to_spark_abi_gate`..`12_tri_language_zero_copy_pipeline`). Consult
[references/curriculum_robotics_av.md](references/curriculum_robotics_av.md) for the complete 12-module table.

**Curriculum Execution Protocol**:

1. Run `pixi run spark-practice status --json` and `pixi run spark-practice next [--track <track>] --json` to locate the
   learner's current module without dumping solutions.
2. Run `pixi run spark-practice scaffold <id-or-slug>` and confirm clean TDD-Red compilation + failure via
   `pixi run spark-practice verify <slug> --phase red` before yielding to the user.
3. Present a concise C23/C++23 -> Ada 2022 syntax briefing pointing to `SPEC.md`, `SYNTAX_PRIMER.md`, and `.ads`/`.adb`
   inside `.agents/scratch/spark_practice/<slug>/`.
4. When the user completes the module, run Mode 3 (`--phase green --level 4`) and unlock the next module.

### Mode 2: Custom Scenario & Polyglot FFI Mode

Synthesizes bespoke OS-agnostic physical robotics or autonomous vehicle katas (steer-by-wire rate limiters, battery
contactor thermal interlocks, quadrotor mixer saturation, or C23/C++23 zero-copy sensor gates):

1. **Extract Safety Envelope & Resolve Ambiguity Once**:
   - Identify actuation bounds, watchdog freshness budget, fault-latch semantics, concurrency/MMIO needs, and track
     (`spark`, `spark-c23`, `spark-cpp23`, or `spark-c23-cpp23`). Ask at most one clarifying question if genuinely
     ambiguous, recording remaining engineering defaults in `SPEC.md`.
2. **Scaffold Skeleton**:
   - Derive `<slug>` (`snake_case`) and `<PREFIX>` (`3..6` uppercase letters) and execute:
     `pixi run spark-practice scaffold-custom <slug> --track <track> --title "<Title>" --prefix <PREFIX>`
3. **Tailor Artifacts & 4-Tier Tests (Zero Solution Leakage)**:
   - Using [templates/](templates/) and [references/c23_cpp23_ffi_interop.md](references/c23_cpp23_ffi_interop.md),
     tailor `SPEC.md` (`<PREFIX>-REQ-001..N`), `SYNTAX_PRIMER.md`, `.ads` Silver/Gold contracts, `.adb` anti-spoiler
     sentinel stubs (`pragma Unreferenced` for `-gnatwa -gnatwe` cleanliness), C23/C++23 FFI headers (`static_assert`
     size/align/offset checks, `-fno-exceptions` `std::expected`), and a **4-tier test suite**:
     - **Tier 1 (Nominal)**: Valid in-envelope actuation commands and fresh timestamps.
     - **Tier 2 (Boundary & Saturation)**: Exact range endpoints, zero/max intervals, modular wraparound, clock skew.
     - **Tier 3 (State & Fault Latching)**: Monotonic E-Stop permanence and unmodified configuration frame invariants.
     - **Tier 4 (FFI Ingress / Corrupt Bitstreams)**: Raw C `NaN`/`±Inf`, out-of-range enum bit patterns, `nullptr`.
4. **Red-Verify & Yield (or Parallel Fan-Out)**:
   - Run `pixi run spark-practice verify <slug> --phase red` and confirm exit code `0` before handing off.
   - When the user asks for **2 or more custom scenarios** at once, run
     [workflows/synthesize_scenarios.py](workflows/synthesize_scenarios.py) via `run_workflow` (`workspace="share"`).

### Mode 3: Strict Red-Green-Gold Proof Protocol & Socratic Critique

Enforces formal verification rigor and anti-spoiler coaching (detailed in
[references/tdd_proof_protocol_and_rubric.md](references/tdd_proof_protocol_and_rubric.md)):

1. **Red-Phase Anti-Solution-Leakage Gate (`--phase red`)**:
   - Red-phase `.adb` stubs initialize all `out` parameters to deterministic fail-safe sentinels without algorithm
     branches or `Loop_Invariant` clauses, and must pass `pixi run spark-practice verify <slug> --phase red`.
2. **Socratic Hints Citing Live AdaCore `28.0w` Docs**:
   - Ask targeted Socratic questions on flow errors or unproved VCs and cite exact sections in the
     **[SPARK User's Guide (`28.0w`)](https://docs.adacore.com/live/wave/spark2014/html/spark2014_ug/index.html)** and
     **[SPARK Reference Manual (`28.0w`)](https://docs.adacore.com/live/wave/spark2014/html/spark2014_rm/index.html)**.
   - **Never** dump the working solution unless the user explicitly says: **`"Show me the reference solution"`**.
3. **Green & Gold Formal Verification (`--phase green --level 4`)**:
   - Run `pixi run spark-practice verify <slug> --phase green --level 4` to enforce 100% 4-tier test pass PLUS
     `gnatprove --level=4 --prover=cvc5,z3,altergo --warnings=error` with zero unproved VCs and zero unjustified
     `pragma Annotate (GNATprove, ...)` suppressions.
4. **4-Pillar Robotics & AV Safety Critique**:
   - **Pillar 1 — Ada 2022 Type Safety & Expressiveness**: Nominal ranges, `@`, `[]`, `with delta`, `declare`.
   - **Pillar 2 — Silver AoRTE & Gold Functional Completeness**: `Global`/`Depends`, disjoint `Contract_Cases`, frame
     postconditions, inductive `Loop_Invariant`s, and `Always_Terminates`.
   - **Pillar 3 — Zero-Heap, Bounded-Stack & WCET Determinism**: `gnat_practice.adc`, bounded callgraph frames,
     `Jorvik`.
   - **Pillar 4 — Cross-Language C23 / C++23 FFI Boundary Integrity**: `Potentially_Invalid` / `'Valid` ingress guards,
     C23 `static_assert(sizeof/alignof/offsetof)` parity, `<stdckdint.h>`, and `-fno-exceptions` `std::expected`.

---

## Progressive-Disclosure References, Templates & Workflows

- **References (`references/`)**:
  - [references/ada2022_spark_syntax_delta.md](references/ada2022_spark_syntax_delta.md): Side-by-side C23/C++23/Python
    to Ada 2022 & SPARK lowering matrix, 14-mechanic quick lookup, and live `28.0w` UG/RM anchors.
  - [references/curriculum_robotics_av.md](references/curriculum_robotics_av.md): Complete 12-module OS-agnostic
    robotics and autonomous vehicle syllabus, invariants, and common traps.
  - [references/c23_cpp23_ffi_interop.md](references/c23_cpp23_ffi_interop.md): Zero-copy `Interfaces.C` layout parity,
    2-layer `Potentially_Invalid` / `'Valid` ingress, `SPARK_Mode => Off` C23 imports, and C++23 `std::expected` RAII.
  - [references/tdd_proof_protocol_and_rubric.md](references/tdd_proof_protocol_and_rubric.md): 4-phase Red-Green-Gold
    verification oracle, `pragma Annotate` audit rules, and 4-pillar safety critique rubric.
- **Templates (`templates/`)**: [practice.gpr.template](templates/practice.gpr.template),
  [gnat_practice.adc.template](templates/gnat_practice.adc.template),
  [safety_unit.ads.template](templates/safety_unit.ads.template),
  [safety_unit.adb.template](templates/safety_unit.adb.template),
  [c23_ffi_bridge.h.template](templates/c23_ffi_bridge.h.template),
  [cpp23_expected_facade.hpp.template](templates/cpp23_expected_facade.hpp.template).
- **Workflow (`workflows/`)**: [workflows/synthesize_scenarios.py](workflows/synthesize_scenarios.py) for parallel
  multi-scenario synthesis and `--phase red` verification via `run_workflow`.
