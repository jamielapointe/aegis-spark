# Physical Robotics & Autonomous Vehicle SPARK Safety Curriculum (12 Modules)

An intensive, OS-agnostic 12-module progression designed for experienced C23, C++23, and Python 3.15 robotics and
autonomous vehicle (AV) systems engineers mastering Ada 2022 and formal deductive verification (`gnatprove` across
Stone, Bronze, Silver, and Gold assurance tiers;
[SPARK UG 8.1](https://docs.adacore.com/spark2014-docs/html/ug/en/usage_scenarios.html#software-assurance-with-spark),
[ACAA Ada 2022 + 2025 Amd. 1 LRM](http://www.ada-auth.org/standards/22rm_w_amd1/html/RM-TOC.html) — plain `http://` port
80 only, never `https://`).

Every module models a deterministic **Functional Safety Island (FSI) supervisor** component (inspired by the NVIDIA
Halos / IGX Thor safety-split architecture) without any OS-specific system calls (`shm_open`, `epoll`, `kqueue`, or
`clock_gettime`), guaranteeing identical compilation, formal proof, and test execution across macOS (`osx-arm64`), Linux
(`x86_64`, `aarch64`), and bare-metal targets.

---

## 1. Curriculum Architecture, Tracks & CLI Workflow

```text
                       PURE SPARK ADA 2022 SAFETY KERNEL TRACK (`spark`)
  [01: Strong Types & NaN Shield] -> [02: Flow & E-Stop Latch] -> [03: Arrays & Loop Invariants]
                 |                                                              |
                 v                                                              v
  [04: Contract_Cases Watchdog/TTC] -> [05: Ring Buffer & Ghost] -> [06: TMR Voter & SPARKlib]
                 |                                                              |
                 v                                                              v
  [07: 5-Property Volatile MMIO HAL] -----------------------------> [08: Jorvik Protected Bus]
                                                                                |
                       ZERO-COPY POLYGLOT FFI TRACKS (`spark-c23` / `spark-cpp23`)
                                                                                v
  [09: C23 -> SPARK ABI Gate (`spark-c23`)] -----> [10: SPARK -> C23 CRC Driver (`spark-c23`)]
                                                                                |
                                                                                v
  [11: C++23 RAII & std::expected Bridge (`spark-cpp23`)] -> [12: Tri-Language Pipeline (`spark-c23-cpp23`)]
```

| ID | Module Slug | Track | Target Tier | Physical Robotics / AV Safety Supervisor Focus |
| :-- | :--- | :--- | :--- | :--- |
| **01** | `01_strong_types_nan_shield` | `spark` | Silver + Gold | AV wheel-speed & steering-angle ingress sanitizer banning `NaN`/`±Inf` |
| **02** | `02_flow_contracts_state_latch` | `spark` | Bronze + Gold | Monotonic E-Stop fault latch with `Global`, `Depends`, `@`, and `with delta` |
| **03** | `03_bounded_arrays_loop_invariants` | `spark` | Silver + Gold | 6-DOF manipulator joint torque clamping & total power-budget limiter |
| **04** | `04_contract_cases_watchdog_ttc` | `spark` | Gold | Windowed 64-bit heartbeat watchdog & Time-To-Collision (TTC) brake gate |
| **05** | `05_ring_buffer_modular_ghost` | `spark` | Gold | Fixed-capacity LiDAR/IMU telemetry ring buffer with `mod 2**N` & `Ghost => Static` model |
| **06** | `06_redundant_sensor_voter_sparklib` | `spark` | Gold | Triple-Modular Redundancy (TMR) odometry voter using `SPARK.Lemmas` |
| **07** | `07_mmio_volatile_register_hal` | `spark` | Bronze + Silver | Bit-exact 32-bit FSI brake actuator MMIO HAL with `Full_Access_Only` & 5 SPARK volatile properties |
| **08** | `08_jorvik_protected_command_bus` | `spark` | Bronze + Silver | Ceiling-priority `Jorvik` `protected` actuator mailbox proving zero data races |
| **09** | `09_c23_to_spark_abi_gate` | `spark-c23` | Gold + C23 ABI | ISO C23 planner calling exported SPARK actuation interceptor with `'Valid` guard |
| **10** | `10_spark_calling_c23_crc_driver` | `spark-c23` | Gold + C23 Leaf | Contract-checked `SPARK_Mode => On` spec wrapping an ISO C23 CRC-32C leaf body |
| **11** | `11_cpp23_raii_expected_spark_bridge` | `spark-cpp23` | Gold + C++23 | `-fno-exceptions` C++23 `std::expected` & `std::span` controller over SPARK SAL |
| **12** | `12_tri_language_zero_copy_pipeline` | `spark-c23-cpp23` | Gold + ASan/UBSan | `alignas(64)` C23 telemetry frame -> Gold SPARK supervisor -> C++23 GTest executive |

### CLI Commands (`pixi run spark-practice`)

```bash
# Inspect all 12 modules or filter by track (spark, spark-c23, spark-cpp23, spark-c23-cpp23)
pixi run spark-practice list
pixi run spark-practice list --track spark-c23

# Query the next uncompleted module and scaffold into .agents/scratch/spark_practice/<slug>/
pixi run spark-practice next
pixi run spark-practice scaffold 01_strong_types_nan_shield

# Verify clean Red-phase anti-spoiler compilation & expected failure before coding
pixi run spark-practice verify 01_strong_types_nan_shield --phase red

# Verify Green-phase Gold proof (--level 4) + 4-tier dynamic test suite
pixi run spark-practice verify 01_strong_types_nan_shield --phase green --level 4

# Check curriculum completion progress
pixi run spark-practice status
```

---

## 2. Detailed Module Specifications

### Module 01: Strong Nominal Types & IEEE-754 `NaN` Shield (`01_strong_types_nan_shield`)

- **Track**: `spark`

- **Robotics / AV Safety Scenario**: An autonomous vehicle drive-by-wire ingress stage receives raw single-precision
  wheel angular speed, steering angle, and sequence counter readings from an untrusted perception/CAN decoder. Before
  the lateral controller computes Ackerman curvature, the FSI sanitizer must reject `NaN`, `±Inf`, and physically
  impossible wheel speeds while quantizing steering command angles into a deterministic fixed-point representation.

- **Ada/SPARK Syntax & Proof Focus**:
  - `.ads` vs. `.adb` separation, `pragma Ada_2022;`, `with SPARK_Mode => On`, `:=` vs. `=`, `/=`, `and then` /
    `or else`.
  - Nominal `range`, `mod 2**32`, binary fixed-point (`delta ... range ...`), and constrained `Float range` types
    ([SPARK UG 5.4.1](https://docs.adacore.com/spark2014-docs/html/ug/en/source/type_contracts.html#scalar-ranges),
    [UG Appendix I](https://docs.adacore.com/spark2014-docs/html/ug/en/appendix/semantics_of_floating_point_operations.html)).
  - Explicit type conversions and `Potentially_Invalid` + `'Valid` ingress sanitization
    ([SPARK UG 5.5.5](https://docs.adacore.com/spark2014-docs/html/ug/en/source/specification_features.html#aspect-potentially-invalid),
    [RM 13.9.1](https://docs.adacore.com/spark2014-docs/html/lrm/representation-issues.html#data-validity),
    [ACAA LRM 13.9.2](http://www.ada-auth.org/standards/22rm_w_amd1/html/RM-13-9-2.html)).

- **Required Assurance Tier**: **Silver** (100% AoRTE: zero `float_overflow_check`, `division_check`, or `range_check`
  failures) + **Gold** (`Post` proving invalid inputs zero all outputs and flag a sensor fault).

- **Signature Anchor**:

  ```ada
  subtype Wheel_Speed_Mps is Float range -15.0 .. 75.0;
  type Brake_Pressure_Bar is delta 0.01 range 0.0 .. 250.0 with Small => 0.01;
  type Raw_Sensor_Packet is record
     Raw_Speed_Mps  : Float := 0.0;
     Raw_Steer_Rad  : Float := 0.0;
     Raw_Brake_Cbar : Integer := 0;
  end record;

  procedure Sanitize_Packet
    (Pkt        : Raw_Sensor_Packet;
     Safe_Speed : out Wheel_Speed_Mps;
     Safe_Brake : out Brake_Pressure_Bar;
     Is_Valid   : out Boolean)
  with
    --  SAFETY: Untrusted composite telemetry packet checked with 'Valid_Scalars before conversion.
    Potentially_Invalid => Pkt,
    Global              => null,
    Always_Terminates;
  ```

- **Key Invariants to Prove**:
  1. Whenever `Is_Valid = False`, `Safe_Speed = 0.0` and `Safe_Steer = 0.0` (fail-safe zero-motion output).
  2. Explicit conversion `Steer_Fixed_Rad (Raw_Steer_Rad)` never triggers `range_check` even at exact IEEE-754 rounding
     boundaries near `±0.75`.

- **Common Trap / Failure Mode**: Checking `Raw_Speed_Mps >= -15.0 and Raw_Speed_Mps <= 75.0` **without** first guarding
  `Raw_Speed_Mps'Valid` on a `Potentially_Invalid` input (evaluating `<` on an invalid IEEE-754 `NaN` representation
  violates validity checks), or forgetting fixed-point quantization rounding at `±0.75`.

---

### Module 02: Flow Contracts & Monotonic E-Stop Fault Latch (`02_flow_contracts_state_latch`)

- **Track**: `spark`
- **Robotics / AV Safety Scenario**: A surgical/industrial robot arm safety state machine manages transitions across
  `State_Boot`, `State_Armed`, `State_Active`, `State_Degraded`, and `State_Fault_Estop`. Once any safety monitor raises
  a fault event, the supervisor must transition monotonically into `State_Fault_Estop` and reject all re-arming attempts
  unless an operator supplies an exact 32-bit hardware reset token while zero-velocity conditions hold.
- **Ada/SPARK Syntax & Proof Focus**:
  - Parameter modes (`in`, `out`, `in out`), SPARK anti-aliasing
    ([RM 6.4.2](https://docs.adacore.com/spark2014-docs/html/lrm/subprograms.html#anti-aliasing)), and Bronze
    information-flow contracts (`Global`, `Depends`;
    [SPARK UG 5.2.4–5.2.5](https://docs.adacore.com/spark2014-docs/html/ug/en/source/subprogram_contracts.html#data-dependencies)).
  - Ada 2022 target-name `@`
    ([RM 5.2](https://docs.adacore.com/spark2014-docs/html/lrm/statements.html#assignment-statements),
    [ACAA LRM 5.2.1](http://www.ada-auth.org/standards/22rm_w_amd1/html/RM-5-2-1.html)) and record delta aggregates
    `(Ctx'Old with delta ...)`
    ([RM 4.3.4](https://docs.adacore.com/spark2014-docs/html/lrm/names-and-expressions.html#delta-aggregates)).
- **Required Assurance Tier**: **Bronze** (100% accurate `Global` and `Depends` flow matrices, zero uninitialized `out`
  paths) + **Gold** (monotonic fault-latching postconditions and frame preservation).
- **Key Invariants to Prove**:
  1. **Latch Monotonicity**: From `Ctx'Old.State = State_Fault_Estop`, `Step_Event` can never exit `State_Fault_Estop`.
  2. **Authenticated Recovery**: `Trigger_Reset` exits `State_Fault_Estop` to `State_Boot` **if and only if**
     `Reset_Token = Expected_Reset_Magic and then Joints_At_Rest`.
  3. **Saturating Transition Counter**: `Transition_Count` increments via `@ + 1` up to `Unsigned_64'Last` without
     wrapping or failing `overflow_check`.
- **Common Trap / Failure Mode**: Omitting an input from a `Depends` clause when that input participates only in a
  branch condition (`if Joints_At_Rest then ...`), causing Bronze flow error `missing dependency` because control
  dependencies contribute to modified outputs.

---

### Module 03: Bounded Arrays & Inductive Loop Invariants (`03_bounded_arrays_loop_invariants`)

- **Track**: `spark`
- **Robotics / AV Safety Scenario**: A 6-DOF cobot actuation limiter clamps per-joint torque commands against joint
  structural limits and enforces an aggregate mechanical power budget
  $\sum_{i=0}^{5} |\tau_i \cdot \omega_i| \le P_{\max}$. If total requested power exceeds $P_{\max}$, all joints must
  drop immediately to zero holding torque.
- **Ada/SPARK Syntax & Proof Focus**:
  - Constrained array types (`array (Dof_Index) of Torque_Nm`), square-bracket aggregates `[others => 0.0]`, and
    quantified expressions (`for all J in Dof_Index => ...`;
    [SPARK UG 5.5.16](https://docs.adacore.com/spark2014-docs/html/ug/en/source/specification_features.html#quantified-expressions)).
  - Inductive `pragma Loop_Invariant`, `'Loop_Entry`, `pragma Loop_Variant`, and `Always_Terminates`
    ([SPARK UG 7.7](https://docs.adacore.com/spark2014-docs/html/ug/en/source/how_to_write_loop_invariants.html)).
- **Required Assurance Tier**: **Silver** (zero float accumulator overflow across 6 iterations) + **Gold** (full array
  postconditions relating every output element `Safe_Out (J)` to `Desired (J)` and `Limits (J)`).
- **Key Invariants to Prove**:
  1. Prefix bound inside loop:
     `0.0 <= Accum_Watts and then Accum_Watts <= Float (I - Dof_Index'First + 1) * Max_Joint_Watts` (essential so
     `Accum_Watts + Joint_Watts` cannot overflow `Float'Last` on iteration `I + 1`!).
  2. Unmodified suffix frame condition for in-place array updates (`for all K in Dof_Index => (if K > I then ...)`).
  3. Post-loop guarantee: `(for all J in Dof_Index => abs (Safe_Out (J)) <= Limits (J))`.
- **Common Trap / Failure Mode**: Writing `pragma Loop_Invariant (Accum_Watts >= 0.0);` without an upper bound scaled by
  the loop index `I`, causing `gnatprove` to report `float_overflow_check might fail` on
  `Accum_Watts := @ + Joint_Watts`, or omitting the unmodified-suffix frame condition on in-place array mutation.

---

### Module 04: `Contract_Cases`, Monotonic Watchdog & TTC Brake Gate (`04_contract_cases_watchdog_ttc`)

- **Track**: `spark`
- **Robotics / AV Safety Scenario**: An autonomous haul-truck longitudinal safety gate combines a windowed 64-bit
  nanosecond heartbeat watchdog (detecting clock rollback, too-early chatter, and stale planner starvation) with a
  forward radar/LiDAR Time-To-Collision (TTC) emergency braking override.
- **Ada/SPARK Syntax & Proof Focus**:
  - Partitioned, mutually exclusive `Contract_Cases`
    ([SPARK UG 5.2.3](https://docs.adacore.com/spark2014-docs/html/ug/en/source/subprogram_contracts.html#contract-cases)),
    expression functions
    ([UG 5.5.14](https://docs.adacore.com/spark2014-docs/html/ug/en/source/specification_features.html#expression-functions)),
    and `declare` expressions inside contracts
    ([UG 5.5.13](https://docs.adacore.com/spark2014-docs/html/ug/en/source/specification_features.html#declare-expressions)).
  - Multiplication-form TTC inequality (`Distance_M <= Closing_Speed_Mps * Min_Ttc_Sec`) avoiding divide-by-zero when
    `Closing_Speed_Mps = 0.0`.
- **Required Assurance Tier**: **Gold** (100% proved `disjoint contract cases`, `complete contract cases`, and case
  consequences at `--level=4`).
- **Key Invariants to Prove**:
  1. Clock rollback (`Now_Ns < Last_Heartbeat_Ns`) never underflows `Unsigned_64` subtraction and deterministically
     latches `WD_Fault_Clock` with full emergency deceleration.
  2. Stale planner commands (`Now_Ns - Cmd_Timestamp_Ns > Max_Age_Ns`) or TTC breach
     (`Closing_Speed_Mps > 0.0 and then Distance_M < Closing_Speed_Mps * Min_Ttc_Sec`) command maximum emergency braking
     and zero positive throttle.
  3. All `Contract_Cases` guards partition the input space cleanly with zero overlap.
- **Common Trap / Failure Mode**: Overlapping `Contract_Cases` guards (e.g., forgetting `State /= State_Fault_Estop` on
  the stale-heartbeat case when Case 1 already handles `State = State_Fault_Estop`), failing `disjoint contract cases`!

---

### Module 05: Modular Ring Buffer, `Type_Invariant` & `Ghost => Static` Model (`05_ring_buffer_modular_ghost`)

- **Track**: `spark`
- **Robotics / AV Safety Scenario**: A zero-allocation fixed-capacity (`Capacity = 16`) IMU inertial packet FIFO buffers
  high-rate gyroscope/accelerometer samples on the FSI without heap pointers, dynamic allocation, or modulo division.
- **Ada/SPARK Syntax & Proof Focus**:
  - `private` record types encapsulated behind `Type_Invariant`
    ([SPARK UG 5.4.4](https://docs.adacore.com/spark2014-docs/html/ug/en/source/type_contracts.html#type-invariants),
    [RM 7.3.2](https://docs.adacore.com/spark2014-docs/html/lrm/packages.html#type-invariants)).
  - Power-of-two `type Slot_Index is mod 16;` wrap-around arithmetic paired with a `Ghost => Static` logical
    sequence/length abstraction (`0` residual `_*___ghost_*` symbols in `.o`/`.a`)
    ([SPARK UG 5.5.15.7](https://docs.adacore.com/spark2014-docs/html/ug/en/source/specification_features.html#ghost-models)).
- **Required Assurance Tier**: **Gold** (`Push`, `Pop`, `Peek_Oldest`, and `Clear` proved against abstract FIFO queue
  contracts + `Type_Invariant` preservation across all public operations).
- **Key Invariants to Prove**:
  1. Representation invariant: `Tail = Head + Slot_Index (Count mod Capacity)` and `Count in 0 .. Capacity`.
  2. `Push` on a non-full ring increments `Length (Buf)` by `1`, preserves existing elements in FIFO order, and places
     `Item` at the newest logical position; `Push` on a full ring fails deterministically without corrupting queued
     data.
  3. `Pop` on a non-empty ring extracts the exact oldest element (`Peek_Oldest (Buf'Old)`) and decrements
     `Length (Buf)`.
- **Common Trap / Failure Mode**: Calling a public `Type_Invariant`-checked function from *inside* a private mutation
  step before both `Tail` and `Count` have been updated consistently (triggering `invariant check might fail`).

---

### Module 06: Redundant Sensor Voter & `SPARKlib` Arithmetic Lemmas (`06_redundant_sensor_voter_sparklib`)

- **Track**: `spark`
- **Robotics / AV Safety Scenario**: An autonomous mobile robot fuses three independent wheel/laser odometry channels
  using Triple-Modular Redundancy (TMR). When all three channels agree within tolerance $\Delta_{\max}$, the voter emits
  their overflow-safe midpoint/weighted consensus; if one channel diverges, the voter isolates the faulty channel and
  emits the healthy pair's average; if all three diverge, the voter latches a sensor-disagreement fault.
- **Ada/SPARK Syntax & Proof Focus**:
  - Overflow-free midpoint computation (`A + (B - A) / 2` or 64-bit widened intermediate arithmetic) and monotonic
    scaling proofs assisted by **`SPARK.Lemmas`** (`SPARK.Lemmas.Integer_Arithmetic` / `SPARK.Lemmas.Float_Arithmetic`;
    [SPARK UG 5.11.7](https://docs.adacore.com/spark2014-docs/html/ug/en/source/spark_libraries.html#spark-lemma-library)).
- **Required Assurance Tier**: **Gold** (consensus bounds `Min (Ch_A, Ch_B) <= Consensus <= Max (Ch_A, Ch_B)` and
  fault-channel identification proved with zero unproved VCs and zero `pragma Assume`).
- **Key Invariants to Prove**:
  1. When two or three channels lie within $\Delta_{\max}$, the voted output is mathematically bounded between the
     minimum and maximum healthy channel readings (never extrapolating outside healthy sensor measurements).
  2. Pairwise difference `abs (Ch_A - Ch_B)` never overflows signed range limits across full sensor extremes.
- **Common Trap / Failure Mode**: Computing `(Ch_A + Ch_B) / 2` directly in 32-bit signed or tight float subtypes where
  `Ch_A + Ch_B` overflows before the division by `2`, or writing non-linear float products without invoking
  `Lemma_Mult_Is_Monotonic`.

---

### Module 07: Bit-Exact Record Layout, `Full_Access_Only` & 5-Property Volatile MMIO HAL (`07_mmio_volatile_register_hal`)

- **Track**: `spark`
- **Robotics / AV Safety Scenario**: A hardware abstraction layer (HAL) drives a 32-bit memory-mapped electro-hydraulic
  brake controller peripheral (`CTRL`, `STATUS`, `PRESSURE_CMD`, and clear-on-read `FAULT_FIFO` registers). To stay 100%
  OS-agnostic across macOS and Linux, the peripheral register bank is backed by an aligned in-RAM mock register block
  exposing identical bit representation, `Full_Access_Only` bus semantics, and SPARK volatile properties to bare-metal
  ARM64/RISC-V MMIO.
- **Ada/SPARK Syntax & Proof Focus**:
  - Bit-exact record representation clauses (`Size => 32`, `Object_Size => 32`, `Bit_Order => System.Low_Order_First`,
    `at 0 range ...`, and Ada 2022 `Volatile, Full_Access_Only`;
    [SPARK RM 13.5](https://docs.adacore.com/spark2014-docs/html/lrm/representation-issues.html#record-layout),
    [ACAA LRM C.6](http://www.ada-auth.org/standards/22rm_w_amd1/html/RM-C-6.html)).
  - Fine-grained volatile external state across SPARK's **5 volatile properties** (`Async_Writers`, `Async_Readers`,
    `Effective_Reads`, `Effective_Writes`, `No_Caching` — 9 legal combinations;
    [SPARK UG 5.3.4](https://docs.adacore.com/spark2014-docs/html/ug/en/source/package_contracts.html#interfaces-to-the-physical-world),
    [RM 7.1.2–7.1.3](https://docs.adacore.com/spark2014-docs/html/lrm/packages.html#external-state-variables-and-types)).
- **Required Assurance Tier**: **Bronze** (accurate volatile `Global` / `Depends` flow contracts; zero volatile
  expression side-effect violations) + **Silver** (bounded polling loop with `Loop_Variant` timeout and AoRTE).
- **Key Invariants to Prove**:
  1. `FAULT_FIFO` (`Async_Writers => True, Effective_Reads => True`) is modeled as `In_Out` in `Global` and read
     strictly into a local snapshot variable once per poll step (never read twice inside a compound boolean condition!).
  2. Consecutive strobe writes to `CTRL` (`Async_Readers => True, Effective_Writes => True`) pass flow analysis without
     spurious dead-store warnings.
  3. Status-polling `while` loop terminates within `Max_Poll_Retries` iterations (`Always_Terminates`).
- **Common Trap / Failure Mode**: Reading an `Async_Writers => True` register inside
  `if Status_Reg.Ready and then not Status_Reg.Fault` (illegal in SPARK because two volatile reads could observe
  torn/inconsistent snapshots instead of capturing `Snap := Status_Reg;` once!).

---

### Module 08: `Jorvik` Ceiling-Priority Protected Command Bus (`08_jorvik_protected_command_bus`)

- **Track**: `spark`
- **Robotics / AV Safety Scenario**: On a multi-rate real-time safety island, a 200 Hz trajectory-envelope task
  publishes validated actuator setpoints and emergency-stop overrides to a 1 kHz servo-drive task through a shared
  command mailbox without locks that can deadlock or suffer unbounded priority inversion.
- **Ada/SPARK Syntax & Proof Focus**:
  - `pragma Profile (Jorvik);` and `pragma Partition_Elaboration_Policy (Sequential);`
    ([SPARK UG 5.10](https://docs.adacore.com/spark2014-docs/html/ug/en/source/concurrency.html),
    [RM 14.22 Annex D](https://docs.adacore.com/spark2014-docs/html/lrm/the-standard-library.html#real-time-systems-annex-d),
    [ACAA LRM D.13](http://www.ada-auth.org/standards/22rm_w_amd1/html/RM-D-13.html)).
  - Ceiling-priority `protected type` (`with Priority => Ceiling`), protected `procedure` / `function` / `entry` barrier
    rules, and monotonically sticky E-Stop override inside protected private state.
- **Required Assurance Tier**: **Bronze + Silver** (project-wide tasking race/deadlock/ceiling-priority proof) +
  **Gold** (contracts on protected operations guaranteeing E-Stop override wins over concurrent setpoint writes).
- **Key Invariants to Prove**:
  1. Static freedom from data races, deadlocks, and ceiling-priority violations across concurrent producer/consumer
     callers.
  2. Once `Trigger_Emergency_Stop` is invoked on the protected mailbox, `Read_Command` always returns zeroed actuator
     outputs and `Estop_Active = True` even if `Publish_Setpoint` is subsequently called before `Reset_Bus`.
- **Common Trap / Failure Mode**: Referencing non-protected package global variables inside a `protected` operation
  (violating Jorvik task-exclusivity rules) or writing complex non-boolean/external expressions in an `entry ... when`
  barrier.

---

### Module 09: ISO C23 Planner Calling Gold SPARK ABI Gate (`09_c23_to_spark_abi_gate`)

- **Track**: `spark-c23`
- **Robotics / AV Safety Scenario**: An untrusted ISO C23 trajectory planner (`-std=c23`) computes 6-DOF joint torque
  and velocity commands and submits them zero-copy across an `extern "C"` boundary into an exported Gold-proved SPARK
  safety interceptor (`Export => True, Convention => C`).
- **Ada/SPARK & C23 Syntax & Proof Focus**:
  - `Interfaces.C` (`C_float`, `unsigned_long`), fixed-width enums (`with Convention => C, Size => 32;` <-> C23
    `enum gate_status : int32_t`), and `Convention => C` record layout parity verified by C23
    `static_assert(sizeof(...))` and `offsetof(...)` ([c23_cpp23_ffi_interop.md](./c23_cpp23_ffi_interop.md)).
  - **2-Layer Ingress Pattern**: Raw C ABI boundary procedure validating `Potentially_Invalid` / `'Valid` scalars and
    null pointers before calling the pure Gold-proved SPARK core, paired with C23 `<stdckdint.h>`, `nullptr`,
    `[[nodiscard]]`, and `= {}` zero-initialization.
- **Required Assurance Tier**: **Gold** (`gnatprove --level=4` on SPARK core + boundary wrapper) +
  **C23 Strict Warnings** (`-std=c23 -Wall -Wextra -Wpedantic -Werror` + ABI parity `static_assert`s).
- **Key Invariants to Prove**:
  1. Exact byte-for-byte binary layout parity (`sizeof`, `alignof`, `offsetof`, and enum values) between SPARK `.ads`
     and ISO C23 `.h`.
  2. Injecting `NAN`, `INFINITY`, `-INFINITY`, stale timestamps, or out-of-range cast enum integers from C23 is caught
     deterministically by the SPARK ingress wrapper, latching E-Stop and zeroing all 6 output torques without raising an
     unhandled Ada `Constraint_Error` across C stack frames.
- **Common Trap / Failure Mode**: Declaring constrained `Safe_Torque_Scalar` directly on the raw `Export => True` C
  parameter *without* `Potentially_Invalid` + `'Valid` checking—causing `gnatprove` to assume C never passes `NaN` while
  runtime `-gnatVa` raises an unhandled exception across the C ABI!

---

### Module 10: SPARK Calling ISO C23 CRC-32C Leaf Driver (`10_spark_calling_c23_crc_driver`)

- **Track**: `spark-c23`
- **Robotics / AV Safety Scenario**: A Gold-proved SPARK safety telemetry verifier validates incoming 64-byte sensor
  command packets before actuation, delegating the inner table/bitwise CRC-32C calculation to a deterministic,
  zero-allocation ISO C23 leaf primitive (`crc32c_compute`).
- **Ada/SPARK & C23 Syntax & Proof Focus**:
  - Architectural FFI isolation: keeping `telemetry_crc.ads` in **`SPARK_Mode => On`** with explicit `Global => null`
    and `Always_Terminates` contracts
    ([SPARK UG 7.4.7](https://docs.adacore.com/spark2014-docs/html/ug/en/source/how_to_write_subprogram_contracts.html#writing-contracts-on-imported-subprograms)),
    while isolating `Import => True, Convention => C` inside a thin **`SPARK_Mode => Off`** `telemetry_crc.adb` body
    (with `--  SAFETY:` comments within 3 lines above both `SPARK_Mode => Off` and `Import => True`)!
  - Passing fixed-size `Convention => C` byte arrays (`array (0 .. 63) of Interfaces.Unsigned_8`) zero-copy to a C23
    `const uint8_t buf[restrict static 64]` parameter.
- **Required Assurance Tier**: **Gold** (SPARK packet verifier proves corrupt-CRC rejection and sequence monotonicity at
  `--level=4`, with the `SPARK_Mode => Off` boundary restricted solely to the 10-line C import body).
- **Key Invariants to Prove**:
  1. Zero heap allocation, zero global state mutation (`[[gnu::pure]]` / `Global => null`), and bounded 64-iteration
     execution in the C23 leaf driver.
  2. SPARK packet verifier accepts a packet and updates actuator state **if and only if** computed CRC matches header
     `Expected_Crc32c`, sequence ID strictly advances, and payload fields pass range checks.
- **Common Trap / Failure Mode**: Marking the `.ads` specification `SPARK_Mode => Off` instead of only the `.adb` body—
  which poisons every upstream SPARK caller and prevents `gnatprove` from verifying the safety packet state machine!

---

### Module 11: ISO C++23 RAII & `std::expected` SPARK Bridge (`11_cpp23_raii_expected_spark_bridge`)

- **Track**: `spark-cpp23`
- **Robotics / AV Safety Scenario**: An autonomous vehicle C++23 trajectory executive
  (`-std=c++23 -fno-exceptions -fno-rtti`) wraps a Stand-Alone SPARK Ada 2022 static safety library
  (`Library_Kind => "static"`, `Library_Auto_Init => "True"`) in a zero-overhead RAII controller facade returning
  `std::expected<ValidatedWaypoint, SafetyFault>` and accepting fixed-extent `std::span<const float, 4>` control
  vectors.
- **Ada/SPARK & C++23 Syntax & Proof Focus**:
  - Stand-Alone SPARK static library encapsulation (`Library_Interface`, `Library_Auto_Init`) linked into a C++23
    `GTest::gtest_main` executable.
  - Google C++ Style + `-fno-exceptions -fno-rtti` idioms: `<cstdint>` fixed-width integers, `extern "C"` ABI header,
    RAII lifecycle wrapper, `std::expected<T, E>` monadic handling (never calling throwing `.value()`), and `std::span`.
- **Required Assurance Tier**: **Gold** (`gnatprove --level=4` on SPARK waypoint curvature/speed-limit gate) +
  **C++23 GoogleTest** (`-Wall -Wextra -Wpedantic -Werror`, zero exceptions/RTTI in bridge library).
- **Key Invariants to Prove**:
  1. SPARK proves centripetal lateral acceleration bound $v^2 \cdot |\kappa| \le a_{\text{lat,max}}$ (preventing vehicle
     rollover/skid on tight curvature waypoints) and latches E-Stop on non-finite or excessive curvature commands.
  2. C++23 facade maps every SPARK status code deterministically to `std::unexpected(SafetyFault::...)` with zero
     exceptions, zero dynamic allocation, and full compile-time `static_assert` layout verification.
- **Common Trap / Failure Mode**: Calling `result.value()` on `std::expected` under `-fno-exceptions` (which aborts or
  fails compilation) instead of checking `if (result)` and dereferencing `*result`, or forgetting `extern "C"` linkage
  around SPARK symbols causing C++ name-mangling linker errors.

---

### Module 12: Tri-Language Zero-Copy Safety Pipeline (`12_tri_language_zero_copy_pipeline`)

- **Track**: `spark-c23-cpp23`
- **Robotics / AV Safety Scenario**: Capstone end-to-end Functional Safety Island pipeline:
  1. **ISO C23 Telemetry Ingress Layer**: Packs `alignas(64)` cache-line-aligned chassis & radar frames with
     `<stdckdint.h>` checked nanosecond timestamps and CRC-32C framing.
  2. **Gold-Proved SPARK Ada 2022 FSI Supervisor**: Validates `'Valid_Scalars` / `'Valid` ingress, verifies CRC via
     imported C23 leaf, runs windowed heartbeat watchdog + kinematic/TTC braking `Contract_Cases`, and enforces
     monotonic `State_Fault_Estop` latching.
  3. **ISO C++23 Executive & Fault-Injection Harness**: Drives the pipeline via an RAII `std::expected` controller and
     subjects all three layers to a 4-tier GoogleTest suite (nominal, boundary, fault-latch persistence, and bit-level
     `NaN`/`±Inf`/CRC/clock-rewind injection under ASan & UBSan).
- **Ada/SPARK, C23 & C++23 Focus**:
  - Full bidirectional `Convention => C` integration (C++23 -> SPARK -> C23 leaf and C23 frame producer -> SPARK),
    `alignas(64)` <-> `Alignment => 64` cache-line parity, `gnat.adc` zero-heap/Jorvik restrictions, and sanitizer-clean
    verification ([c23_cpp23_ffi_interop.md](./c23_cpp23_ffi_interop.md),
    [tdd_proof_protocol_and_rubric.md](./tdd_proof_protocol_and_rubric.md)).
- **Required Assurance Tier**: **Gold** (`gnatprove --level=4 --prover=cvc5,z3,altergo --warnings=error` with 0 unproved
  VCs) + **ASan/UBSan GoogleTest 4-Tier Pass**.
- **Key Invariants to Prove**:
  1. 64-byte cache-line alignment and exact field offset parity across C23, SPARK Ada 2022, and C++23 translation units.
  2. Total end-to-end fail-safe guarantee: **no combination** of corrupted C23 payload bits, IEEE-754 `NaN`/`±Inf`
     floats, clock rollback, CRC bit-flips, or kinematic exceedance can ever produce non-zero actuator torque/throttle
     or unproved run-time exceptions.
- **Common Trap / Failure Mode**: Implicit tail-padding mismatch on a `64`-byte `alignas(64)` struct in C23 vs. SPARK
  record without explicit padding fields / `Size` & `Alignment` clauses, caught immediately by
  `static_assert(sizeof(...) == 64U)`.
