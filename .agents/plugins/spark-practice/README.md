# `spark-practice` — SPARK Ada 2022 Robotics & AV TDD Practice Plugin

`spark-practice` is an Antigravity workspace plugin for `aegis-spark` (also registered via `.agents/skills.json` for
Antigravity CLI, Remote Agents, App, and IDE discovery) providing an interactive, test- and proof-driven crash course in
**SPARK Ada 2022** formal verification and zero-copy **ISO C23 / ISO C++23** FFI interoperability.

Manage this plugin in Antigravity Customizations via `[spark-practice](customization://spark-practice)` and invoke its
bundled coaching skill with `/spark-tdd-coach`.

---

## Key Capabilities

- **Calibrated for Experienced Systems Engineers**: Bridges ISO C23, ISO C++23, and Python 3.15 mental models directly
  into Ada 2022 syntax (`:=`, nominal range/modular/fixed-point types, `@`, `[]`, `with delta`, `declare` expressions,
  `Jorvik` protected objects) and deductive `gnatprove` verification (`Stone -> Bronze -> Silver AoRTE -> Gold`).
- **OS-Agnostic Physical Robotics & Autonomous Vehicle Domain**: Models decoupled safety-island supervisors, actuation
  command interceptors, Time-To-Collision (TTC) braking gates, Triple-Modular Redundancy (TMR) sensor voters, and
  4-aspect volatile MMIO hardware abstractions portable across macOS (`osx-arm64`), Linux (`x86_64`, `aarch64`), and
  bare-metal targets with zero OS-specific syscalls.
- **Four Practice Tracks**:
  - `spark`: Pure SPARK Ada 2022 (`pragma Ada_2022;`, `SPARK_Mode => On`, `pragma Profile (Jorvik)`).
  - `spark-c23`: Bidirectional zero-copy SPARK Ada 2022 <-> ISO C23 (`-std=c23`, `static_assert`, `<stdckdint.h>`).
  - `spark-cpp23`: Stand-Alone SPARK static libraries wrapped by `-std=c++23 -fno-exceptions -fno-rtti` RAII facades
    using `std::expected<T, E>`, `std::span`, and GoogleTest.
  - `spark-c23-cpp23`: Tri-language `alignas(128)` C23 telemetry frames -> Gold-proved SPARK safety kernel -> C++23
    `std::expected` executive and fault-injection test harness.
- **Strict Red-Green-Gold Anti-Spoiler Protocol**: Exercises scaffold into gitignored
  `.agents/scratch/spark_practice/<slug>/` with complete contracts and clean red-phase stubs so active katas never
  pollute `src/` or break repository CI.

---

## Quick Start

### 1. Interactive Coaching with `/spark-tdd-coach`

- **Autonomous 12-Module Curriculum**: `"Start the autonomous SPARK Ada 2022 curriculum with /spark-tdd-coach"`
- **Custom Robotics / AV Safety Scenario**:
  `"Scaffold a custom OS-agnostic autonomous vehicle TTC emergency brake gate in SPARK Ada 2022 with /spark-tdd-coach"`
- **Zero-Copy C23 / C++23 FFI Kata**:
  `"Set up a zero-copy SPARK Ada 2022 + ISO C23 and C++23 std::expected command-interceptor kata with /spark-tdd-coach"`

### 2. CLI Commands (`pixi run spark-practice`)

```bash
# List all 12 built-in robotics & AV curriculum modules (optionally filtered by track)
pixi run spark-practice list [--track spark|spark-c23|spark-cpp23|spark-c23-cpp23] [--json]

# Show the next recommended curriculum module based on scratch progress
pixi run spark-practice next [--track <track>] [--json]

# Scaffold a built-in module into .agents/scratch/spark_practice/<slug>/
pixi run spark-practice scaffold <id-or-slug> [--output-dir <dir>] [--force] [--json]

# Scaffold a custom OS-agnostic robotics/AV scenario on any of the 4 tracks
pixi run spark-practice scaffold-custom <slug> --track <track> [--title "<Title>"] [--prefix <PREFIX>] [--output-dir <dir>] [--force] [--json]

# Verify strict TDD Red state (clean compile + anti-spoiler test failure)
pixi run spark-practice verify <slug-or-dir> --phase red [--json]

# Verify TDD Green + Silver/Gold gnatprove formal proof (--level 2 or --level 4)
pixi run spark-practice verify <slug-or-dir> --phase green [--level 2|4] [--json]

# Inspect completion and proof status across scaffolded exercises
pixi run spark-practice status [--output-dir <dir>] [--json]
```

---

## 12-Module Physical Robotics & Autonomous Vehicle Curriculum

| # | Slug | Track | Target Tier | Safety Scenario & Formal Verification Focus |
| :--- | :--- | :--- | :--- | :--- |
| 01 | `01_strong_types_nan_shield` | `spark` | Silver | AV wheel-speed & steering sanitizer; nominal ranges, `Float range` `NaN`/`±Inf` ban, `'Valid` ingress |
| 02 | `02_flow_contracts_state_latch` | `spark` | Bronze/Gold | Monotonic E-Stop fault latch; `in`/`out`/`in out`, `Global`, `Depends`, Ada 2022 `@` & `with delta` |
| 03 | `03_bounded_arrays_loop_invariants` | `spark` | Gold | 6-DOF joint torque clamping & power budget; `[others => ...]`, `Loop_Invariant` frame clauses, `Loop_Variant` |
| 04 | `04_contract_cases_watchdog_ttc` | `spark` | Gold | 64-bit monotonic watchdog & TTC brake gate; disjoint `Contract_Cases`, expression functions, `declare` |
| 05 | `05_ring_buffer_modular_ghost` | `spark` | Gold | Fixed-capacity sensor ring buffer; `mod 2**N`, `Type_Invariant`, `Ghost` model functions |
| 06 | `06_redundant_sensor_voter_sparklib` | `spark` | Gold | Triple-Modular Redundancy (TMR) IMU/odometry voter; saturating math & `SPARKlib` arithmetic lemmas |
| 07 | `07_mmio_volatile_register_hal` | `spark` | Bronze/Silver | 32-bit record representation clauses (`Low_Order_First`) + 4 volatile MMIO aspects over mock RAM registers |
| 08 | `08_jorvik_protected_command_bus` | `spark` | Bronze/Silver | `pragma Profile (Jorvik)` ceiling-priority `protected` actuator mailbox proving race/deadlock freedom |
| 09 | `09_c23_to_spark_abi_gate` | `spark-c23` | Gold | ISO C23 planner -> `Convention => C` SPARK actuation gate with `Potentially_Invalid` / `'Valid` ingress |
| 10 | `10_spark_calling_c23_crc_driver` | `spark-c23` | Silver/Gold | Thin `SPARK_Mode => Off` body importing ISO C23 CRC-32C primitive behind a `SPARK_Mode => On` contract spec |
| 11 | `11_cpp23_raii_expected_spark_bridge` | `spark-cpp23` | Gold | C++23 (`-fno-exceptions -fno-rtti`, `std::expected`, `std::span`) controller over Stand-Alone SPARK library |
| 12 | `12_tri_language_zero_copy_pipeline` | `spark-c23-cpp23` | Gold | `alignas(64)` C23 telemetry frame -> Gold SPARK kinematic/braking supervisor -> C++23 GoogleTest harness |

---

## Parallel Multi-Scenario Synthesis (`run_workflow`)

To synthesize and red-verify multiple custom robotics/AV katas in parallel using Antigravity's `run_workflow` tool, run
[synthesize_scenarios.py](skills/spark-tdd-coach/workflows/synthesize_scenarios.py) with optional `Args` specifying
`topics`, `tracks`, `max_scenarios`, and `output_root`.

---

## Official AdaCore SPARK Documentation (`28.0w` Live Wave)

- **[SPARK User's Guide (`28.0w`)](https://docs.adacore.com/live/wave/spark2014/html/spark2014_ug/index.html)** — Covers
  [SPARK_Mode](https://docs.adacore.com/live/wave/spark2014/html/spark2014_ug/en/spark_mode.html),
  [Data Validity & `Potentially_Invalid`](https://docs.adacore.com/live/wave/spark2014/html/spark2014_ug/en/source/language_restrictions.html#data-validity),
  [Subprogram Contracts](https://docs.adacore.com/live/wave/spark2014/html/spark2014_ug/en/source/subprogram_contracts.html),
  [How to Write Loop Invariants](https://docs.adacore.com/live/wave/spark2014/html/spark2014_ug/en/source/how_to_write_loop_invariants.html),
  [Jorvik Concurrency](https://docs.adacore.com/live/wave/spark2014/html/spark2014_ug/en/source/concurrency.html), and
  [Stone-to-Platinum Assurance Levels](https://docs.adacore.com/live/wave/spark2014/html/spark2014_ug/en/usage_scenarios.html#software-assurance-with-spark).
- **[SPARK Reference Manual (`28.0w`)](https://docs.adacore.com/live/wave/spark2014/html/spark2014_rm/index.html)** —
  Formal language rules for
  [Delta Aggregates & `declare` Expressions](https://docs.adacore.com/live/wave/spark2014/html/spark2014_rm/names-and-expressions.html),
  [Target-Name `@` Assignments](https://docs.adacore.com/live/wave/spark2014/html/spark2014_rm/statements.html#assignment-statements),
  [Subprogram & Ghost Contracts](https://docs.adacore.com/live/wave/spark2014/html/spark2014_rm/subprograms.html),
  [External State & Volatility](https://docs.adacore.com/live/wave/spark2014/html/spark2014_rm/packages.html#external-state),
  and
  [Annex B C Interfacing](https://docs.adacore.com/live/wave/spark2014/html/spark2014_rm/the-standard-library.html#interface-to-other-languages-annex-b).

---

## Plugin Bundle Structure

```text
.agents/plugins/spark-practice/
├── plugin.json
├── README.md
├── assets/
│   └── logo.svg
└── skills/
    └── spark-tdd-coach/
        ├── SKILL.md
        ├── references/
        │   ├── ada2022_spark_syntax_delta.md
        │   ├── curriculum_robotics_av.md
        │   ├── c23_cpp23_ffi_interop.md
        │   └── tdd_proof_protocol_and_rubric.md
        ├── templates/
        │   ├── practice.gpr.template
        │   ├── gnat_practice.adc.template
        │   ├── safety_unit.ads.template
        │   ├── safety_unit.adb.template
        │   ├── c23_ffi_bridge.h.template
        │   └── cpp23_expected_facade.hpp.template
        └── workflows/
            └── synthesize_scenarios.py
```
