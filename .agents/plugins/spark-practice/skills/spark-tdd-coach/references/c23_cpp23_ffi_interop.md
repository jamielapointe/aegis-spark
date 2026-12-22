# Zero-Copy SPARK Ada 2022 <-> ISO C23 & ISO C++23 Interoperability Guide

An authoritative binary-interface and formal-verification reference for linking Gold-proved SPARK Ada 2022 safety
supervisors directly with ISO C23 (`-std=c23`) real-time telemetry drivers and ISO C++23
(`-std=c++23 -fno-exceptions -fno-rtti`) robotics executives without serialization, heap allocation, or undefined
cross-language stack unwinding.

All rules align with the canonical AdaCore **SPARK 2014** Reference Manual and User's Guide under the
**GNAT FSF 16 (`SPARK 25 + SPARK 26`)** language cutoff and port-80 ACAA **ISO Ada 2022 + 2025 Amd. 1** LRM
([SPARK RM 14.20 Annex B](https://docs.adacore.com/spark2014-docs/html/lrm/the-standard-library.html#interface-to-other-languages-annex-b),
[SPARK UG 5.5.5](https://docs.adacore.com/spark2014-docs/html/ug/en/source/specification_features.html#aspect-potentially-invalid),
[SPARK UG 7.4.7](https://docs.adacore.com/spark2014-docs/html/ug/en/source/how_to_write_subprogram_contracts.html#writing-contracts-on-imported-subprograms),
[ACAA LRM B.3](http://www.ada-auth.org/standards/22rm_w_amd1/html/RM-B-3.html) — plain `http://` port 80 only; never
`https://`, skip `RM-0-4.html`/`AA-0-4.html`, never follow `class="Honey"` links).

---

## 1. Polyglot Functional Safety Island (FSI) ABI Architecture

In physical robotics and autonomous vehicle stacks (modeling the NVIDIA Halos / IGX Thor FSI split), high-throughput
C++23 trajectory planners and C23 DMA/CRC drivers communicate zero-copy across a flat `extern "C"` ABI boundary with a
Stand-Alone SPARK Ada 2022 static library (`lib...a`):

```text
+---------------------------------------------------------------------------------------+
| Untrusted Compute Complex (ISO C++23 Planner / GoogleTest & ISO C23 Telemetry Layer)  |
| - Compiled with `-std=c++23 -fno-exceptions -fno-rtti` and `-std=c23`                 |
| - `static_assert(sizeof / alignof / offsetof)` proves exact binary layout parity      |
| - `std::expected<T, E>` + `std::span<const float, N>` + `<stdckdint.h>`               |
+-------------------------------------------+-------------------------------------------+
                                            | Zero-Copy `extern "C"` ABI (`Convention => C`)
                                            v
+---------------------------------------------------------------------------------------+
| Layer 1: SPARK C ABI Ingress Wrapper (`Export => True, Convention => C`)              |
| - Marks untrusted inputs & `in out` state `Potentially_Invalid` (SPARK 26 RM 13.9.1)  |
| - Rejects `nullptr` (in C23 inline shim / address check) and checks `'Valid` /        |
|   `'Valid_Scalars` on all incoming IEEE-754 floats, integers, and fixed-width enums   |
+-------------------------------------------+-------------------------------------------+
                                            | Validated Constrained Nominal SPARK Types
                                            v
+---------------------------------------------------------------------------------------+
| Layer 2: Pure Gold-Proved SPARK Safety Core (`SPARK_Mode => On`, `--level=4`)         |
| - 100% Silver AoRTE + Gold `Contract_Cases` / `Post` / `Always_Terminates`            |
| - May call deterministic C23 leaf primitives (CRC-32C) isolated behind a              |
|   `SPARK_Mode => On` `.ads` spec and thin `SPARK_Mode => Off` `.adb` body (UG 7.4.7)  |
+---------------------------------------------------------------------------------------+
```

---

## 2. `Interfaces.C` Scalar, Array, Enum & Record Layout Parity

### 2.1 Canonical Scalar & Fixed-Width Type Mapping Table

Always import `Interfaces` and `Interfaces.C` on the SPARK side, `<stdint.h>` / `<stddef.h>` in ISO C23 headers, and
`<cstdint>` / `<cstddef>` in ISO C++23 wrappers (respecting `google-runtime-int`, which bans raw `long` / `unsigned` in
C++23 outside `int`):

| SPARK Ada 2022 Type | ISO C23 (`-std=c23`) | ISO C++23 (`-std=c++23`) | ABI Width & Portability Notes |
| :--- | :--- | :--- | :--- |
| `Interfaces.Unsigned_8` | `uint8_t` | `uint8_t` | Exact 8-bit unsigned byte (preferred for wire packets) |
| `Interfaces.Unsigned_32` | `uint32_t` | `uint32_t` | Exact 32-bit unsigned (preferred over `unsigned_long`!) |
| `Interfaces.Unsigned_64` | `uint64_t` | `uint64_t` | Exact 64-bit unsigned nanosecond timestamps & masks |
| `Interfaces.Integer_32` | `int32_t` | `int32_t` | Exact 32-bit two's-complement signed integer |
| `Interfaces.C.int` | `int` | `int` | LP64/LLP64 32-bit C `int` |
| `Interfaces.C.unsigned` | `unsigned int` | `uint32_t` (via ABI) | 32-bit unsigned C integer |
| `Interfaces.C.unsigned_long` | `unsigned long` | *(Avoid in portable ABIs)* | **64-bit on Linux/macOS LP64**, 32-bit on LLP64; prefer `Unsigned_64` / `uint64_t`! |
| `Interfaces.C.size_t` | `size_t` | `size_t` | Pointer-sized unsigned byte/element count (`0uz` in C++23) |
| `Interfaces.C.C_float` | `float` | `float` | IEEE-754 binary32 (constrain range in SPARK to ban `NaN`/`±Inf`) |
| `Interfaces.C.double` | `double` | `double` | IEEE-754 binary64 |
| `Interfaces.C.C_bool` | `bool` | `bool` | 1-byte C23/C++23 boolean (`0` or `1`; check `'Valid` on ingress!) |

> [!TIP]
> For read-only NUL-terminated C strings passed across diagnostic boundaries without heap copies, SPARK 2014 (`FSF 16`)
> provides `SPARK.C.Strings` in `SPARKlib`
> ([SPARK UG 5.11.12](https://docs.adacore.com/spark2014-docs/html/ug/en/source/spark_libraries.html#c-strings-interface)).
> On real-time 1 kHz control loops, avoid C strings altogether—use fixed-width numeric fault codes!

### 2.2 Fixed-Width Enumeration Parity

In C11/C17, `enum` underlying width was compiler-chosen. ISO C23 introduces explicit fixed-width enum underlying types
(`enum gate_status : int32_t`), which pair 1-to-1 with Ada enumeration representation clauses and explicit `'Size`
aspects
([SPARK RM 13.4](https://docs.adacore.com/spark2014-docs/html/lrm/representation-issues.html#enumeration-representation-clauses)):

```ada
--  SPARK Ada 2022: Exact 32-bit signed-compatible C enum representation
type Gate_Status is
  (Gate_Ok,
   Gate_Err_Null_Ptr,
   Gate_Err_Not_Active,
   Gate_Err_Stale_Heartbeat,
   Gate_Err_Non_Finite_Input,
   Gate_Err_Limit_Exceeded)
   with Convention => C;
for Gate_Status'Size use 32;

for Gate_Status use
  (Gate_Ok                   => 0,
   Gate_Err_Null_Ptr         => 1,
   Gate_Err_Not_Active       => 2,
   Gate_Err_Stale_Heartbeat  => 3,
   Gate_Err_Non_Finite_Input => 4,
   Gate_Err_Limit_Exceeded   => 5);
```

```c
// ISO C23: Matching fixed-width underlying integer type
enum gate_status : int32_t {
  GATE_OK = 0,
  GATE_ERR_NULL_PTR = 1,
  GATE_ERR_NOT_ACTIVE = 2,
  GATE_ERR_STALE_HEARTBEAT = 3,
  GATE_ERR_NON_FINITE_INPUT = 4,
  GATE_ERR_LIMIT_EXCEEDED = 5,
};
static_assert(sizeof(enum gate_status) == 4U, "ABI requires 32-bit gate_status");
```

*(Note: When binding an 8-bit enum `with Convention => C, Size => 8;`, precede
`pragma Warnings (Off, "the size of enums in C is implementation-defined");` with a `--  SAFETY:` rationale comment
within 3 lines above it and re-enable via `pragma Warnings (On, ...);` because legacy C99 enums defaulted to `int`,
whereas C23 `enum state : uint8_t` guarantees 1 byte.)*

### 2.3 Zero-Copy Array & Record Layout Parity (`Convention => C` + `static_assert`)

To share structs zero-copy between C23, SPARK, and C++23 without marshaling:

1. **Constrained 0-Based Arrays**: Declare fixed-bound arrays with `with Convention => C;` so Ada omits fat-pointer dope
   vectors (`First`/`Last` descriptors) and lays out contiguous elements identically to C `float torque_nm[6]`.
2. **Explicit Tail/Alignment Padding**: Never leave implicit tail padding to chance. Add explicit `Reserved_Pad` fields
   (and optional record representation clauses or `Alignment => 64` for cache-line-isolated DMA/SPSC frames) and prove
   `sizeof`, `alignof`, and `offsetof` at compile time in C23 and C++23!

```ada
--  SPARK Ada 2022 (fsi_abi_types.ads)
pragma Ada_2022;
with Interfaces;   use Interfaces;
with Interfaces.C; use Interfaces.C;

package Fsi_Abi_Types
   with SPARK_Mode => On
is
   Dof_Count : constant := 6;
   type Dof_Index is range 0 .. Dof_Count - 1;

   type Raw_Float_Array is array (Dof_Index) of C_float
      with Convention => C, Size => 192, Component_Size => 32;

   type Raw_Joint_Cmd is record
      Timestamp_Ns      : Unsigned_64;
      Desired_Torque_Nm : Raw_Float_Array;
      Sequence_Id       : Unsigned_32;
      Reserved_Pad      : Unsigned_32;
   end record
      with Convention => C,
           Size       => 40 * 8,
           Alignment  => 8;

   for Raw_Joint_Cmd use record
      Timestamp_Ns      at 0  range 0 .. 63;
      Desired_Torque_Nm at 8  range 0 .. 191;
      Sequence_Id       at 32 range 0 .. 31;
      Reserved_Pad      at 36 range 0 .. 31;
   end record;
end Fsi_Abi_Types;
```

```c
// ISO C23 (fsi_abi_types.h)
#pragma once
#include <stddef.h>
#include <stdint.h>

#ifdef __cplusplus
extern "C" {
#endif

static constexpr size_t FSI_DOF_COUNT = 6U;

struct fsi_joint_cmd {
  uint64_t timestamp_ns;
  float desired_torque_nm[FSI_DOF_COUNT];
  uint32_t sequence_id;
  uint32_t reserved_pad;
};

static_assert(sizeof(struct fsi_joint_cmd) == 40U, "ABI size mismatch with SPARK");
static_assert(alignof(struct fsi_joint_cmd) == 8U, "ABI alignment mismatch with SPARK");
static_assert(offsetof(struct fsi_joint_cmd, timestamp_ns) == 0U, "Offset mismatch");
static_assert(offsetof(struct fsi_joint_cmd, desired_torque_nm) == 8U, "Offset mismatch");
static_assert(offsetof(struct fsi_joint_cmd, sequence_id) == 32U, "Offset mismatch");

#ifdef __cplusplus
}  // extern "C"
#endif
```

---

## 3. Exporting SPARK Safety Gates to C23/C++23: The 2-Layer Ingress Pattern

### 3.1 Why `gnatprove` Cannot Trust Foreign C23 / C++23 Callers

Inside a pure SPARK call graph, `gnatprove` proves every caller satisfies the callee's `Pre` contract and passes only
initialized, in-range, finite scalar values. Across an `Export => True, Convention => C` boundary,
**neither guarantee holds**:

1. A buggy C23/C++23 planner or corrupted DMA buffer can pass IEEE-754 `NaN`, `+Inf`, `-Inf`, `-9999.0F` (violating
   `range -500.0 .. 500.0`), an invalid enum bit pattern (`99` cast to `enum gate_state`), or `nullptr`.
2. In SPARK 2014 (`SPARK 26` / FSF 16), if a parameter does **not** carry `Potentially_Invalid`, `gnatprove` assumes its
   bits already satisfy its subtype constraint—meaning an unguarded read of `NaN` from C causes undefined reasoning or
   raises a runtime `Constraint_Error` under `-gnatVa` across the C stack!

### 3.2 Complete 2-Layer Ingress Implementation (`Potentially_Invalid` + `'Valid`)

Separate the **Pure Gold-Proved SPARK Core** (which enjoys clean, assumption-free constrained types and rich
`Contract_Cases`) from the **Zero-Trust C ABI Ingress Wrapper** (which types untrusted C float arrays as raw
`Interfaces.C.C_float`, marks both untrusted `in out` state structs and ingress packets `with Potentially_Invalid` per
[SPARK UG 5.5.5](https://docs.adacore.com/spark2014-docs/html/ug/en/source/specification_features.html#aspect-potentially-invalid),
[SPARK RM 13.9.1](https://docs.adacore.com/spark2014-docs/html/lrm/representation-issues.html#data-validity), and
[ACAA LRM 13.9.2](http://www.ada-auth.org/standards/22rm_w_amd1/html/RM-13-9-2.html), checks `'Valid` / `'Valid_Scalars`
**before** finite range checks so `600.0F` reports `Gate_Err_Limit_Exceeded` rather than `Gate_Err_Non_Finite_Input`,
and fails closed on corrupt bits):

```ada
--  Specification (fsi_torque_gate.ads)
pragma Ada_2022;
with Interfaces;   use Interfaces;
with Interfaces.C; use Interfaces.C;

package Fsi_Torque_Gate
   with SPARK_Mode => On
is
   Dof_Count      : constant := 6;
   Max_Torque_Nm  : constant := 500.0;
   Max_Cmd_Age_Ns : constant Unsigned_64 := 5_000_000;

   type Dof_Index is range 0 .. Dof_Count - 1;

   subtype Safe_Torque_Nm is C_float range -Max_Torque_Nm .. Max_Torque_Nm;
   subtype Limit_Torque_Nm is C_float range 0.0 .. Max_Torque_Nm;

   --  Raw unconstrained C23 FFI float array so 'Valid tests IEEE-754 finiteness only
   type Raw_Torque_Array is array (Dof_Index) of C_float
      with Convention => C, Size => 192, Component_Size => 32;
   type Safe_Torque_Array is array (Dof_Index) of Safe_Torque_Nm
      with Convention => C, Size => 192, Component_Size => 32;
   type Limit_Torque_Array is array (Dof_Index) of Limit_Torque_Nm
      with Convention => C, Size => 192, Component_Size => 32;

   type Gate_State is (State_Init, State_Active, State_Fault_Estop)
      with Convention => C, Size => 32;
   for Gate_State use (State_Init => 0, State_Active => 1, State_Fault_Estop => 2);

   type Gate_Status is
     (Gate_Ok,
      Gate_Err_Null_Ptr,
      Gate_Err_Not_Active,
      Gate_Err_Stale_Heartbeat,
      Gate_Err_Non_Finite_Input,
      Gate_Err_Limit_Exceeded)
      with Convention => C, Size => 32;
   for Gate_Status use
     (Gate_Ok                   => 0,
      Gate_Err_Null_Ptr         => 1,
      Gate_Err_Not_Active       => 2,
      Gate_Err_Stale_Heartbeat  => 3,
      Gate_Err_Non_Finite_Input => 4,
      Gate_Err_Limit_Exceeded   => 5);

   type Safety_Envelope is record
      Max_Abs_Torque : Limit_Torque_Array;
      State          : Gate_State;
   end record
      with Convention => C, Size => 224, Alignment => 4;

   for Safety_Envelope use record
      Max_Abs_Torque at 0  range 0 .. 191;
      State          at 24 range 0 .. 31;
   end record;

   type Raw_Joint_Cmd is record
      Timestamp_Ns   : Unsigned_64;
      Desired_Torque : Raw_Torque_Array;
   end record
      with Convention => C, Size => 256, Alignment => 8;

   for Raw_Joint_Cmd use record
      Timestamp_Ns   at 0 range 0 .. 63;
      Desired_Torque at 8 range 0 .. 191;
   end record;

   type Joint_Cmd is record
      Timestamp_Ns   : Unsigned_64;
      Desired_Torque : Safe_Torque_Array;
   end record;

   function Is_Zero_Torque (Arr : Safe_Torque_Array) return Boolean is
     (for all J in Dof_Index => Arr (J) = 0.0)
      with Ghost => Static;

   --  LAYER 2: Pure Gold-Proved SPARK Core (called only with validated SPARK types)
   procedure Intercept_Core
     (Env      : in out Safety_Envelope;
      Cmd      :        Joint_Cmd;
      Now_Ns   :        Unsigned_64;
      Safe_Out :    out Safe_Torque_Array;
      Status   :    out Gate_Status)
      with Global => null,
           Always_Terminates,
           Post   =>
             Env.Max_Abs_Torque = Env'Old.Max_Abs_Torque
             and then (if Status = Gate_Ok then
                         Env.State = State_Active
                         and then Safe_Out = Cmd.Desired_Torque
                       else
                         Is_Zero_Torque (Safe_Out));

   --  LAYER 1: Exported Zero-Trust C ABI Ingress Wrapper (untrusted foreign bit patterns!)
   procedure C_Intercept_Joint_Cmd
     (Env      : in out Safety_Envelope;
      Raw_Cmd  :        Raw_Joint_Cmd;
      Now_Ns   :        Unsigned_64;
      Safe_Out :    out Safe_Torque_Array;
      Status   :    out Gate_Status)
      with Export              => True,
           Convention          => C,
           External_Name       => "fsi_spark_intercept_joint_cmd",
           --  SAFETY: Zero-Trust C23 FFI ingress; both Env and Raw_Cmd reside in caller
           --  memory and are checked with 'Valid_Scalars / 'Valid before domain conversion.
           Potentially_Invalid => (Env, Raw_Cmd),
           Global              => null,
           Always_Terminates,
           Post                =>
             (if Status /= Gate_Ok then Is_Zero_Torque (Safe_Out));
end Fsi_Torque_Gate;
```

```ada
--  Body excerpt for Layer 1 (fsi_torque_gate.adb)
   procedure C_Intercept_Joint_Cmd
     (Env      : in out Safety_Envelope;
      Raw_Cmd  :        Raw_Joint_Cmd;
      Now_Ns   :        Unsigned_64;
      Safe_Out :    out Safe_Torque_Array;
      Status   :    out Gate_Status)
   is
      Clean_Torque : Safe_Torque_Array := [others => 0.0];
   begin
      Safe_Out := [others => 0.0];

      --  1. Validate untrusted C memory representations BEFORE reading values!
      if not Env'Valid_Scalars then
         Env    := (Max_Abs_Torque => [others => 0.0], State => State_Fault_Estop);
         Status := Gate_Err_Non_Finite_Input;
         return;
      end if;

      if not Raw_Cmd'Valid_Scalars then
         if Env.State = State_Active then
            Env.State := State_Fault_Estop;
         end if;
         Status := Gate_Err_Non_Finite_Input;
         return;
      end if;

      --  2. Finite range check on raw C_float (maps 600.0F -> Gate_Err_Limit_Exceeded!)
      for J in Dof_Index loop
         if Raw_Cmd.Desired_Torque (J) not in Safe_Torque_Nm then
            if Env.State = State_Active then
               Env.State := State_Fault_Estop;
            end if;
            Status := Gate_Err_Limit_Exceeded;
            return;
         end if;
         Clean_Torque (J) := Raw_Cmd.Desired_Torque (J);
      end loop;

      --  3. Both Env and Clean_Cmd are proved 100% valid; delegate to Gold Core!
      Intercept_Core
        (Env      => Env,
         Cmd      =>
           (Timestamp_Ns   => Raw_Cmd.Timestamp_Ns,
            Desired_Torque => Clean_Torque),
         Now_Ns   => Now_Ns,
         Safe_Out => Safe_Out,
         Status   => Status);
   end C_Intercept_Joint_Cmd;
```

And on the ISO C23 header side, wrap the raw symbol in a `[[nodiscard]] static inline` guard that catches `nullptr`
before dereferencing pointers across the Ada record-by-reference ABI:

```c
// ISO C23 Null-Safe Inline Ingress Shim (fsi_torque_gate.h)
extern void fsi_spark_intercept_joint_cmd(
    struct fsi_safety_envelope* env, const struct fsi_joint_cmd* raw_cmd,
    uint64_t now_ns, float safe_out[FSI_DOF_COUNT], enum gate_status* status);

[[nodiscard]] static inline enum gate_status fsi_intercept_joint_cmd(
    struct fsi_safety_envelope* restrict env,
    const struct fsi_joint_cmd* restrict raw_cmd, uint64_t now_ns,
    float safe_out[restrict static FSI_DOF_COUNT]) {
  if (env == nullptr || raw_cmd == nullptr || safe_out == nullptr) {
    return GATE_ERR_NULL_PTR;
  }
  enum gate_status status = GATE_ERR_NON_FINITE_INPUT;
  fsi_spark_intercept_joint_cmd(env, raw_cmd, now_ns, safe_out, &status);
  return status;
}
```

---

## 4. Importing ISO C23 Leaf Drivers & Checksums into SPARK

When a Gold-proved SPARK package needs an ISO C23 leaf primitive (such as a deterministic CRC-32C frame checksum or a
hardware crypto/PMU register sequence), **never mark the `.ads` specification `SPARK_Mode => Off`**. Doing so blinds
`gnatprove` to every SPARK unit that `with`s that package!

Instead, follow
[SPARK UG 7.4.7](https://docs.adacore.com/spark2014-docs/html/ug/en/source/how_to_write_subprogram_contracts.html#writing-contracts-on-imported-subprograms):

1. **Specification (`.ads`)**: Keep **`with SPARK_Mode => On`**. Declare truthful `Global`, `Depends`,
   `Always_Terminates`, and `Post` contracts describing the C23 function's exact side-effect boundary.
2. **Body (`.adb`)**: Mark **`with SPARK_Mode => Off`**. Place the `with Import => True, Convention => C` binding inside
   this minimal body and forward parameters cleanly.
3. **Verification Obligation**: Because `gnatprove` trusts the `.ads` contract of a `SPARK_Mode => Off` body as an
   axiom, you **must** verify the C23 implementation under `-std=c23 -Wall -Wextra -Wpedantic -Werror`, `clang-tidy`,
   and ASan/UBSan unit tests to confirm zero global mutation, bounded loops, and total termination!

```ada
--  1. Contract-Checked SPARK Specification (fsi_crc32c.ads) — SPARK_Mode => On!
pragma Ada_2022;
with Interfaces; use Interfaces;

package Fsi_Crc32c
   with SPARK_Mode => On
is
   Frame_Byte_Len : constant := 64;
   type Byte_Index is range 0 .. Frame_Byte_Len - 1;
   type Frame_Byte_Array is array (Byte_Index) of Unsigned_8
      with Convention => C;

   function Compute_Crc32c (Payload : Frame_Byte_Array) return Unsigned_32
      with Global => null,
           Always_Terminates;
end Fsi_Crc32c;
```

```ada
--  2. Thin FFI Body Isolating C23 Import (fsi_crc32c.adb) — SPARK_Mode => Off!
pragma Ada_2022;
with Interfaces.C; use Interfaces.C;

package body Fsi_Crc32c
--  SAFETY: Minimal FFI wrapper isolating pure, zero-heap ISO C23 CRC-32C leaf call
--  verified under Clang -std=c23 -Werror, clang-tidy, and ASan/UBSan.
  with SPARK_Mode => Off
is
   --  SAFETY: Pure bounded-loop C23 leaf function reading exactly Len bytes with no globals.
   function C_Crc32c_Compute
     (Buf : Frame_Byte_Array;
      Len : size_t) return Unsigned_32
      with Import        => True,
           Convention    => C,
           External_Name => "fsi_c23_crc32c_compute";

   function Compute_Crc32c (Payload : Frame_Byte_Array) return Unsigned_32 is
   begin
      return C_Crc32c_Compute (Payload, size_t (Frame_Byte_Len));
   end Compute_Crc32c;
end Fsi_Crc32c;
```

```c
// 3. Pure, Zero-Heap, Bounded-Loop ISO C23 Leaf (fsi_crc32c.c)
#include "fsi_crc32c.h"

[[nodiscard, gnu::pure]] uint32_t fsi_c23_crc32c_compute(
    const uint8_t* restrict buf, size_t len) {
  if (buf == nullptr) {
    return 0U;
  }
  uint32_t crc = 0xFFFF'FFFFU;
  for (size_t i = 0U; i < len; ++i) {
    crc ^= (uint32_t)buf[i];
    for (uint32_t bit = 0U; bit < 8U; ++bit) {
      const uint32_t mask = -(crc & 1U);
      crc = (crc >> 1U) ^ (0x82F6'3B78U & mask);
    }
  }
  return ~crc;
}
```

---

## 5. Stand-Alone SPARK Libraries & Modern CMake 4.5+ Integration

### 5.1 Stand-Alone Library `.gpr` Configuration & Elaboration Lifecycle

When `main()` lives in C23 or C++23 (such as a robotics executive or `GTest::gtest_main`), `gnatbind` must emit package
elaboration code inside a **Stand-Alone Library (SAL)**:

```ada
library project Practice_Spark_Lib is
   for Languages use ("Ada", "C");
   for Source_Dirs use ("src");
   for Object_Dir use "obj";
   for Library_Name use "practice_spark";
   for Library_Kind use "static";
   for Library_Dir use "lib";
   for Library_Ali_Dir use "lib";
   for Library_Interface use ("Fsi_Torque_Gate", "Fsi_Crc32c");

   --  Option A (Default for Host SIL & GoogleTest): Automatic constructor init
   for Library_Auto_Init use "True";
end Practice_Spark_Lib;
```

- **`Library_Auto_Init => "True"`**: Generates a `.init_array` / `__mod_init_func` constructor that automatically runs
  `<Library_Name>init()` before `main()` starts—ideal for C++23 GoogleTest executables and Python `ctypes` harnesses.
- **`Library_Auto_Init => "False"` (Explicit Deterministic RT Boot)**: On bare-metal or hard-real-time targets where
  initialization order relative to `mlockall` and hardware clock setup must be explicitly sequenced, set `"False"` and
  invoke `extern "C" void practice_sparkinit(void);` once during cold boot (and `practice_sparkfinal(void);` at orderly
  shutdown). Always pair with `pragma Partition_Elaboration_Policy (Sequential);` in `gnat.adc`.

### 5.2 Target-Based CMake 4.5+ Integration

Never hardcode machine-specific GNAT archive paths in `CMakeLists.txt`. Query the active Alire/GNAT toolchain
(`libgnat.a`) dynamically or link the generated static archive into target-scoped CMake 4.5+ consumers:

```cmake
cmake_minimum_required(VERSION 4.5)
project(SparkFfiKata VERSION 0.1.0 LANGUAGES C CXX)

add_library(practice_spark STATIC IMPORTED)
set_target_properties(
    practice_spark
    PROPERTIES
        IMPORTED_LOCATION "${CMAKE_CURRENT_SOURCE_DIR}/lib/libpractice_spark.a"
)

add_library(fsi_bridge INTERFACE)
target_sources(
    fsi_bridge
    PUBLIC
        FILE_SET HEADERS
        BASE_DIRS "${CMAKE_CURRENT_SOURCE_DIR}/include"
        FILES
            "${CMAKE_CURRENT_SOURCE_DIR}/include/fsi_torque_gate.h"
            "${CMAKE_CURRENT_SOURCE_DIR}/include/fsi_expected_facade.hpp"
)
target_compile_features(fsi_bridge INTERFACE cxx_std_23)
target_link_libraries(fsi_bridge INTERFACE practice_spark)
```

---

## 6. ISO C++23 Safety Wrappers, Zero-Exception Boundaries & Sanitizers

### 6.1 Zero-Unwind Boundary Invariant (`-fno-exceptions -fno-rtti`)

Unwinding a C++ exception across an `extern "C"` SPARK frame—or propagating an Ada exception into a `-fno-exceptions`
C++23 frame—causes immediate undefined behavior or abnormal termination:

1. **SPARK Side**: Enforce zero exception propagation via `gnat.adc` + Silver AoRTE proof + Layer-1 `'Valid_Scalars`
   guards so exported `Convention => C` procedures **never** raise an exception.
2. **C++23 Side**: Compile production wrappers with `-std=c++23 -fno-exceptions -fno-rtti`. Mark `extern "C"` prototypes
   `noexcept` in C++ translation units, never write `throw` / `try` / `catch`, and surface all domain faults via
   **`std::expected<T, E>`**!

### 6.2 Idiomatic C++23 RAII, `std::expected`, and `std::span` Facade

Follow the **Google C++ Style Guide** (Priority #1) and `/cpp-pro`: use `<cstdint>` fixed-width types (`uint64_t`,
`int32_t`, `uint32_t`) and `<cstddef>` (`size_t`, `0uz`), pass fixed-extent `std::span<const float, kDofCount>` by
value, and **never call throwing `.value()` on `std::expected`** (check `if (res)` and dereference `*res`, or compose
with `.transform()` / `.and_then()` / `.value_or()`):

```cpp
// include/fsi_expected_facade.hpp
#pragma once

#include <array>
#include <cstddef>
#include <cstdint>
#include <expected>
#include <span>

#include "fsi_torque_gate.h"

namespace fsi {

inline constexpr size_t kDofCount = FSI_DOF_COUNT;
using TorqueVector = std::array<float, kDofCount>;

enum class GateFault : int32_t {
  kNullPtr = GATE_ERR_NULL_PTR,
  kNotActive = GATE_ERR_NOT_ACTIVE,
  kStaleHeartbeat = GATE_ERR_STALE_HEARTBEAT,
  kNonFiniteInput = GATE_ERR_NON_FINITE_INPUT,
  kLimitExceeded = GATE_ERR_LIMIT_EXCEEDED,
};

class TorqueSafetySupervisor {
 public:
  explicit TorqueSafetySupervisor(
      std::span<const float, kDofCount> max_abs_torque_nm) noexcept {
    for (size_t i = 0uz; i < kDofCount; ++i) {
      env_.max_abs_torque[i] = max_abs_torque_nm[i];
    }
    env_.state = STATE_ACTIVE;
  }

  TorqueSafetySupervisor(const TorqueSafetySupervisor&) = delete;
  TorqueSafetySupervisor& operator=(const TorqueSafetySupervisor&) = delete;
  TorqueSafetySupervisor(TorqueSafetySupervisor&&) noexcept = default;
  TorqueSafetySupervisor& operator=(TorqueSafetySupervisor&&) noexcept = default;
  ~TorqueSafetySupervisor() = default;

  [[nodiscard]] std::expected<TorqueVector, GateFault> Intercept(
      uint64_t cmd_timestamp_ns,
      std::span<const float, kDofCount> desired_torque_nm,
      uint64_t now_ns) noexcept {
    struct fsi_joint_cmd raw_cmd = {};
    raw_cmd.timestamp_ns = cmd_timestamp_ns;
    for (size_t i = 0uz; i < kDofCount; ++i) {
      raw_cmd.desired_torque[i] = desired_torque_nm[i];
    }

    TorqueVector safe_out{};
    const enum gate_status st =
        fsi_intercept_joint_cmd(&env_, &raw_cmd, now_ns, safe_out.data());
    if (st != GATE_OK) {
      return std::unexpected(static_cast<GateFault>(st));
    }
    return safe_out;
  }

  [[nodiscard]] bool IsFaultLatched() const noexcept {
    return env_.state == STATE_FAULT_ESTOP;
  }

 private:
  struct fsi_safety_envelope env_{};
};

}  // namespace fsi
```

### 6.3 Multi-Sanitizer GoogleTest Verification Matrix

Every `spark-c23`, `spark-cpp23`, and `spark-c23-cpp23` exercise must complement `gnatprove --level=4` with dynamic
GoogleTest (`GTest::gtest_main`) verification across four safety dimensions:

1. **Compile-Time & Runtime ABI Parity**: `static_assert` on every shared struct (`sizeof`, `alignof`, `offsetof`) plus
   `EXPECT_EQ` checks on every shared enum enumerator constant.
2. **IEEE-754 & Bit-Pattern Fault Injection**: Pass `std::numeric_limits<float>::quiet_NaN()`,
   `std::numeric_limits<float>::signaling_NaN()`, `±std::numeric_limits<float>::infinity()`, `std::bit_cast` corrupt
   enum bytes, and clock-rollback timestamps (`now_ns < cmd_timestamp_ns`), asserting `std::unexpected(...)` and latched
   `IsFaultLatched() == true`.
3. **AddressSanitizer & UndefinedBehaviorSanitizer (`-fsanitize=address,undefined`)**: Detects buffer overruns, strict
   aliasing violations, signed C23 integer overflow, and misaligned pointer loads across the C/C++ wrapper layer.
4. **ThreadSanitizer (`-fsanitize=thread`)**: Mandatory whenever lock-free C23 `<stdatomic.h>` or C++23 `std::atomic`
   SPSC mailboxes feed a SPARK safety supervisor across concurrent producer/consumer threads (`std::jthread`).
