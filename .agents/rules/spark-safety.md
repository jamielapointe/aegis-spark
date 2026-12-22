---
trigger: glob
description: Mode-gated ISO Ada 2022 (+ 2025 Amd. 1) and SPARK 2014 safety, style, Jorvik zero-heap, 5-property volatile MMIO, Ghost => Static, Potentially_Invalid FFI, and AUnit/ASan invariants.
globs: "src/**/*.ads, src/**/*.adb, target/**/*.ads, target/**/*.adb, tests/aunit/**/*.ads, tests/aunit/**/*.adb, **/*.gpr, **/*.adc, **/alire.toml"
---

# Rule: Mode-Gated ISO Ada 2022 & SPARK 2014 Safety & Idiom Standards

- **Applies to**: `src/**/*.ad{s,b}`, `target/qemu-virt-aarch64/**`, `tests/aunit/**`, `**/*.gpr`, `**/*.adc`,
  `**/alire.toml`
- **Skill & Verifier Routing**:
  - `SPARK_Mode => On` formal safety kernel (`src/`, `target/qemu-virt-aarch64/`): **`/ada-spark-pro`** +
    `spark-proof-verifier` (`audit_spark_proofs.py --strict`).
  - `SPARK_Mode => Off` outer shells, QNX Neutrino HAL body, & `AUnit` suites (`src/hal/qnx_aarch64/*.adb`,
    `tests/aunit/`): **`/ada-pro`** + `ada-idiom-verifier` (`audit_ada_quality.py --strict`).

---

## 1. Universal ISO Ada 2022 (+ 2025 Amd. 1) Invariants

1. **Portable ISO Ada 2022 Mode & Representation Integrity**:
   - Every `.ads` and `.adb` unit must begin with `pragma Ada_2022;` and compile under `-gnat2022`.
   - Omit non-portable `-gnatX` / `-gnatX0` (`Extensions_Allowed`) switches by default, and **never** pass `-gnatI`
     (*Ignore Representation Clauses* — silently disables `Size`, `Convention => C` bit offsets, and MMIO addresses).
2. **OS-Agnostic Alire (`alr 2.1.1+`), OS-Split GNAT FSF 16 & `.gpr` Hygiene**:
   - Keep `alire.toml` (`gnat = ">=16.1"`, `gnatprove = ">=16.2.0"`, `gnat_aarch64_elf = ">=16.1.0"`) and `.gpr` files
     100% OS-agnostic with zero hardcoded home/SDK paths.
   - Select host compilers by OS: **Linux (`x86_64`/`aarch64`)** uses
     `alr toolchain --select gnat_native=16.1.0 gprbuild=26.0.1` (`gnat-16.1.0-1+`), whereas
     **macOS `27.0+` Apple Silicon (`aarch64`)** requires
     `alr toolchain --select gnat_native=16.2.0-pre0 gprbuild=26.0.1` (`gnat-16.2.0-pre0+`).
   - Bind `.adc` files exclusively via `Compiler'Local_Configuration_Pragmas` (never
     `Builder'Global_Configuration_Pragmas` or `-gnatec=...`).
3. **AdaCore GNAT Coding Standard (`gnatformat`), Stack (`.su`) & ABI JSON (`-gnatR2jms`)**:
   - Format all Ada units via `gnatformat --no-subprojects --check` (`Width => "100"`, `Indentation => "3"` in
     `package Format`, `pixi run ada-format-check`) paired with `-gnaty3aAbBcefhiIklnOprStux -gnatyM100` (no `-gnaty-d`)
     and `-gnatwa -gnatwe -gnatVa`.
   - Emit static stack and ABI layout artifacts via `-fstack-usage` (`-Wstack-usage=4096` on hot/kernel paths;
     `-Wstack-usage=16384` on cold/test harnesses) and `-gnatR2jms` (verifying zero unintended bit-padding holes on
     `Convention => C` records).
4. **C23 ABI Types & Escape-Hatch `--  SAFETY:` Comments**:
   - Use `Interfaces.C.C_bool` (never raw Ada `Boolean`) inside `Convention => C` structs/profiles, explicit enum/record
     `Size` & representation clauses, and Ada 2022 `Volatile, Full_Access_Only` (`RM-C-6.html`) on MMIO registers.
   - Place an explicit `--  SAFETY: <rationale>` comment **within 3 lines above** every `Ada.Unchecked_Conversion`,
     `Ada.Unchecked_Deallocation`, `Ada.Unchecked_Deallocate_Subpool`, `Address_To_Access_Conversions`,
     `'Unchecked_Access`, `'Unrestricted_Access`, `Address` overlay, `Import => True`, `SPARK_Mode => Off`,
     `Potentially_Invalid`, `pragma Suppress`, or `pragma Warnings (..., Off, ...)`.
5. **Authoritative Standards URLs & FSF 16 (`SPARK 25 + 26`) Cutoff**:
   - **ACAA Ada 2022 (`http://` Port 80 Only)**: Cite
     [Ada 2022 + 2025 Amd. 1](http://www.ada-auth.org/standards/ada22_w_amd1.html),
     [Consolidated LRM TOC](http://www.ada-auth.org/standards/22rm_w_amd1/html/RM-TOC.html) (`RM-<clause>.html`), and
     [Consolidated AARM TOC](http://www.ada-auth.org/standards/22aarm_w_amd1/html/AA-TOC.html). Port `443` TLS is closed
     on `www.ada-auth.org`: **never** rewrite ACAA links to `https://`, skip ~900 KB `RM-0-4.html` / `AA-0-4.html`
     master indexes, and never follow hidden `class="Honey"` anti-crawler trap links.
   - **AdaCore SPARK 2014 (`SPARK 25 + 26` FSF 16 Boundary)**: Cite canonical
     [SPARK 2014 RM](https://docs.adacore.com/spark2014-docs/html/lrm/index.html) and
     [SPARK 2014 UG](https://docs.adacore.com/spark2014-docs/html/ug/index.html) (never rolling `live/wave` `28.0w`
     URLs). GNAT FSF 16 + `gnatprove >= 16.2.0` support **SPARK 25 + SPARK 26** (`Potentially_Invalid`, multi-level
     `Ghost => Static`, `Program_Exit`, `Exit_Cases`, `Container_Aggregates`, `gnatprove.sarif`); reject unsupported
     post-FSF-16 `SPARK 27 / 28.0w` syntax.

---

## 2. `SPARK_Mode => On` Formal Safety Kernel (`/ada-spark-pro` + `spark-proof-verifier`)

1. **Monotonic `SPARK_Mode => On` & Pure-Ada Stand-Alone Library (`aegis_spark_lib.gpr`)**:
   - Every kernel package specification (`src/*.ads`, `target/**/*.ads`) must declare `with SPARK_Mode => On;` (and
     `Always_Terminates` where applicable). `SPARK_Mode => Off` is one-way (`On -> Off`) and restricted strictly to
     minimal FFI/OS/MMIO `.adb` bodies documented with `--  SAFETY:`.
   - Keep `for Languages use ("Ada");`, `Library_Standalone => "standard"`, and `Library_Auto_Init => "True"` in
     `aegis_spark_lib.gpr` (CMake owns all C23/C++23 compilation), honoring `AEGIS_BUILD_ROOT`, `AEGIS_ADA_TARGET`,
     `AEGIS_ADA_RTS`, and `AEGIS_PIC`.
2. **`Jorvik`, Zero-Heap & `-gnato11` Minimized Overflow (`gnat.adc`)**:
   - Enforce `pragma Profile (Jorvik);`, `pragma Partition_Elaboration_Policy (Sequential);`, and `-gnato11` paired with
     `pragma Overflow_Mode (General => Strict, Assertions => Minimized);` (`-gnato13` / `Assertions => Eliminated` pulls
     `System.Bignums` onto the forbidden secondary stack under `-gnata`).
   - Enforce `No_Allocators`, `No_Local_Allocators`, `No_Anonymous_Allocators`, `No_Implicit_Heap_Allocations`,
     `No_Secondary_Stack`, `No_Finalization` (note: in Ada 2022 LRM H.4.1 `No_Controlled_Parts` is a type/generic
     aspect, never a `pragma Restrictions` identifier), `No_Exception_Propagation`, `No_Recursion`,
     `No_Access_Subprograms`, `No_Unchecked_Deallocation`, `SPARKLIB_MODE = "light"`, and static frames `<= 4096` B.
3. **Zero-Trust `Potentially_Invalid` FFI Ingress & `Ghost => Static` Stripping**:
   - Type untrusted C23 boundary arrays/fields as raw C scalars (`array (Dof_Index) of Interfaces.C.C_float`) or
     explicit-width C enums, mark exported `Convention => C` entrypoints with `Potentially_Invalid` on composite
     untrusted inputs and `in out` state structs (`Env`/`Ctx`/`Sup`/`HSM`; pass raw scalar C enums as `Unsigned_32` in
     exported `_C` wrappers because GNAT 16 rejects scalar formals in `Potentially_Invalid`), and guard with `'Valid` /
     `'Valid_Scalars` (`RM-13-9-2.html`) **before** finite range checks. Keep `Alignment => 128` (`Size => 2304 * 8`) on
     `Aegis_Mailbox_Channel`.
   - Mark all deductive specification functions `with Ghost => Static` and verify `0` leaked `_*___ghost_*`
     (3-underscore `___ghost_` on ELF; 4-underscore `____ghost_` on macOS Mach-O) symbols in compiled `.o`/`.a`
     artifacts via `nm`.
4. **4-Overlay HAL, All 5 SPARK Volatile Properties & 4-Overlay Gold `gnatprove` Gate**:
   - Across `host_sim`, `qnx_aarch64`, `qemu_virt` (`16#0900_0000#`), and `igx_thor` (`16#4000_1000#`), pair
     `Size => 32`, `Object_Size => 32`, `Bit_Order => System.Low_Order_First`, and `Volatile, Full_Access_Only` with 1
     of the **9 legal combinations** of SPARK's **5 volatile properties** (`Async_Readers`, `Async_Writers`,
     `Effective_Reads`, `Effective_Writes`, `No_Caching`).
   - Prove 100% Silver AoRTE + Gold contracts (`Pre`, `Post`, disjoint/complete `Contract_Cases`, `Type_Invariant`,
     progress+frame `Loop_Invariant`, `Loop_Variant`, `Always_Terminates`) across all 4 `AEGIS_TARGET_MODE` overlays
     under
     `gnatprove --mode=all --level=4 --prover=cvc5,z3,altergo --checks-as-errors=on --proof-warnings=on --warnings=error --report=all`,
     audited via `gnatprove.sarif` + `gnatprove.out` with zero unproven `pragma Assume` and 4-arg `pragma Annotate` only
     for verified hardware facts.

---

## 3. `SPARK_Mode => Off` Outer Shells, QNX HAL Body & `AUnit` Suites (`/ada-pro` + `ada-idiom-verifier`)

1. **Runtime Contracts, Scalar Poisoning & Idiomatic Ada 2022**:
   - Never force `SPARK_Mode => On` or `No_Allocators` / `No_Secondary_Stack` onto `tests/aunit/**`.
   - Compile `AUnit` suites and non-SPARK host shells under `-gnata -gnateE -gnato13 -gnatVa`,
     `pragma Initialize_Scalars;` + binder `-Es -Sin` (with `-t` when linking restricted kernel `.ali` units),
     `-fstack-usage -Wstack-usage=16384`, and `-gnatR2jms`.
   - Prefer idiomatic Ada 2022 (`@`, `with delta`, `[]`, `'Image`, named parameter associations) and audit all
     `SPARK_Mode => Off` bodies (including `src/hal/qnx_aarch64/aegis-hal-registers.adb` virtual aperture guards) with
     deterministic unit tests and `--  SAFETY:` rationales.
2. **`GNAT.Debug_Pools` & Standalone OS-Aware GCC Sanitizer Gate (`pixi run test-aunit-asan`)**:
   - Exercise `GNAT.Debug_Pools` in `tests/aunit/` for cross-platform deterministic UAF, double-free, and leak
     detection.
   - Run `AUnit` under standalone GCC `SANITIZER_MODE=asan_ubsan`
     (`-fsanitize=address,undefined -fno-omit-frame-pointer`) with OS-aware
     `ASAN_OPTIONS=detect_leaks=0:halt_on_error=1` on macOS (`gnat_native 16.1` and `16.2.0-pre0+` omit
     `liblsan`/`libtsan` on Darwin) vs `ASAN_OPTIONS=detect_leaks=1:halt_on_error=1` (plus Linux TSan) on Linux.
   - **Single-ASan-Runtime Rule**: Keep GCC-sanitized Ada (`test-aunit-asan`) in a separate process from Clang-sanitized
     C23/C++23 (`ci-debug` / `ci-tsan` `aegis_spark_gtest`) to prevent dual GCC+Clang ASan shadow-memory corruption.
