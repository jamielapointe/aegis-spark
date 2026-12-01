---
trigger: glob
description: ISO C23 systems programming, zero-heap real-time determinism, lock-free SPSC atomics, and SPARK Ada ABI parity rules.
globs: "src/**/*.c, src/**/*.h, target/**/*.c, target/**/*.h, .clang-format, .clang-tidy, .clangd"
---

# Rule: ISO C23 Systems & Zero-Copy ABI Standards

- **Applies to**: `src/*.c`, `src/*.h`, `target/qemu-virt-aarch64/src/*.c`, `target/qemu-virt-aarch64/src/*.h`,
  `.clang-format`, `.clang-tidy`, `.clangd`
- **Skill Reference**: `/c-pro`

---

## 1. ISO C23 Standard Compliance

1. **Standard & Compilers**:
   - Compile strictly with `-std=c23` (`__STDC_VERSION__ == 202311L`) and C extensions disabled
     (`CMAKE_C_EXTENSIONS OFF`).
   - Target LLVM Clang 23.1.6+ (Pixi) and Apple Clang 21.0+ (macOS), plus `aarch64-elf-gcc` 16.1.0 for bare-metal QEMU
     support stubs (`target/qemu-virt-aarch64/src/`).
2. **Mandatory Modern C23 Features**:
   - Use `nullptr` for all pointer initialization and null checks (never `NULL` or `0`).
   - Use `static constexpr` for file-scope compile-time constants.
   - Use `static_assert` directly as a native C23 keyword (do not include `<assert.h>` for compile-time assertions).
   - Use `<stdckdint.h>` (`ckd_add`, `ckd_sub`, `ckd_mul`) for integer arithmetic subject to overflow or wraparound
     (including timestamp deltas in `halos_mailbox.c`).
   - Use deterministic universal zero-initialization (`struct aegis_joint_cmd cmd = {};`) paired with compiler hardening
     (`-ftrivial-auto-var-init=zero`).
   - Mark all status-returning and fallible functions with `[[nodiscard]]`.
   - Specify explicit fixed-width underlying types for C23 enums: `enum halos_status : int32_t`.

---

## 2. Real-Time Determinism & Safety Invariants

1. **Zero Dynamic Allocation**:
   - `malloc`, `calloc`, `realloc`, `aligned_alloc`, and `free` are strictly forbidden on real-time, mailbox, logging,
     and safety paths (`cppcoreguidelines-no-malloc`).
   - Allocate all state statically or in caller-owned fixed-size structures.
2. **Bounded Stack & WCET**:
   - Direct or indirect recursion is strictly prohibited (`misc-no-recursion`).
   - Variable-Length Arrays (VLAs) and `alloca()` are forbidden (`-Wvla -Werror=vla`).
   - Every loop on real-time paths must have statically verifiable upper bounds.
3. **Lock-Free Concurrency & Cache Alignment (`halos_mailbox.{h,c}`)**:
   - Isolate producer and consumer atomic indices onto separate cache lines (`alignas(64)`) to prevent false sharing.
   - Use explicit `<stdatomic.h>` memory orderings (`memory_order_acquire`, `memory_order_release`,
     `memory_order_relaxed`) — avoid implicit `memory_order_seq_cst` unless required and documented.
   - Never use `volatile` for inter-thread synchronization (`volatile` is reserved exclusively for hardware MMIO such as
     `target/qemu-virt-aarch64/src/qemu_exit.c`).

---

## 3. SPARK Ada ABI Interoperability (`Convention => C`)

1. **Compile-Time Layout Parity**:
   - Every C23 struct and enum shared across the SPARK Ada FFI boundary (`aegis_spark.h`, `halos_mailbox.h`) must prove
     exact size, alignment, and field-offset parity at compile time:

     ```c
     static_assert(sizeof(struct aegis_joint_cmd) == 32, "ABI size mismatch with SPARK");
     static_assert(alignof(struct aegis_joint_cmd) == 8, "ABI alignment mismatch with SPARK");
     static_assert(offsetof(struct aegis_joint_cmd, timestamp_ns) == 0, "Offset mismatch");
     ```

2. **Header Hygiene & C++23 Test Interoperability**:
   - All headers must begin with `#pragma once`, be self-contained (`CMAKE_VERIFY_INTERFACE_HEADER_SETS`), and wrap
     declarations in `#ifdef __cplusplus extern "C" { ... } #endif` so C++23 Google Test suites (`tests/gtest/*.cpp`)
     include them directly without linkage mismatches.

---

## 4. Formatting, LSP & Static Analysis

1. **Formatting (`.clang-format`)**:
   - Google Style (`ColumnLimit: 80`, `PointerAlignment: Left`, `IncludeBlocks: Regroup`, `SortIncludes: CaseSensitive`)
     enforced across `src/`, `target/qemu-virt-aarch64/src/`, and `tests/gtest/` via `pixi run clang-format-check` and
     `prek`.
2. **Language Server (`.clangd`)**:
   - Reads `CompilationDatabase: build/host-sim-debug` and scopes `-xc` / `-std=c23` strictly to `.*\.[ch]$` so C++23
     files (`tests/gtest/*.cpp`) resolve under `-std=c++23`.
3. **Static Analysis (`.clang-tidy`)**:
   - Zero warnings (`WarningsAsErrors: "*"`) under `pixi run clang-tidy`, enforcing CERT C (`cert-*-c`), Clang Static
     Analyzer (`clang-analyzer-*`), `bugprone-*`, and `misc-no-recursion`.
