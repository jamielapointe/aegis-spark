---
trigger: glob
description: ISO C23 systems programming, namespaced include/aegis_spark/ headers, zero-heap real-time determinism, alignas(128) SPSC atomics, and SPARK Ada ABI parity rules.
globs: "include/**/*.h, src/**/*.c, src/**/*.h, target/**/*.c, target/**/*.h, .clang-format, .clang-tidy, .clangd"
---

# Rule: ISO C23 Systems & Zero-Copy ABI Standards

- **Applies to**: `include/aegis_spark/**/*.h`, `src/*.{c,h}`, `target/qemu-virt-aarch64/src/*.{c,h}`, `.clang-format`,
  `.clang-tidy`, `.clangd`
- **Skill Reference**: `/c-pro`

---

## 1. ISO C23 Standard & 4-Platform Portability

1. **Standard & Toolchains**:
   - Compile strictly with `-std=c23` (`__STDC_VERSION__ == 202311L`, `CMAKE_C_EXTENSIONS OFF`) across LLVM Clang
     23.1.6+ (Linux `x86_64`, Linux `aarch64`, cross-Linux `aarch64`, QNX `aarch64`), Apple Clang 21.0+ (macOS `arm64`),
     QNX SDP 8.0 `qcc`, and `aarch64-elf-gcc` 16.1.0 (bare-metal QEMU support stubs).
2. **Mandatory Modern C23 Idioms**:
   - Use `nullptr`, `static constexpr` (via `AEGIS_CONSTEXPR` in dual-language headers), native `static_assert`,
     universal `= {}` zero-initialization (`-ftrivial-auto-var-init=zero`), `[[nodiscard]]` on all status-returning
     functions, and fixed-width enum underlying types (`enum halos_status : int32_t`).
   - Route `<stdckdint.h>` and `<stdbit.h>` bit/overflow primitives through
     `include/aegis_spark/detail/{abi_macros,stdbit_shim}.h` (`#if __has_include(...)` with compiler builtin fallbacks
     for macOS SDK and QNX `qcc`).

---

## 2. Public Header Architecture & Dual-Language Hygiene (`include/aegis_spark/`)

1. **Namespaced Public Headers**:
   - Author canonical C23 public headers under `include/aegis_spark/` (`aegis_spark.h`, `halos_mailbox.h`,
     `halos_c_logger.h`, `detail/abi_macros.h`, `detail/stdbit_shim.h`); keep `src/*.h` strictly as thin compatibility
     forwarding shims.
   - Never define unscoped `#define restrict __restrict` in headers included by C++23 translation units; use scoped
     `AEGIS_RESTRICT` and `AEGIS_STATIC_ARRAY(n)` macros from `detail/abi_macros.h`.
2. **Checked Convenience Wrappers**:
   - Pair void SPARK `Convention => C` procedures with `[[nodiscard]] static inline` status-returning C23 helpers
     (`halos_watchdog_arm_checked`, `halos_watchdog_pet_checked`, `halos_hsm_process_event_checked`,
     `halos_intercept_joint_cmd_checked`, `halos_composed_gate_intercept_checked`).

---

## 3. Real-Time Determinism, `alignas(128)` SPSC Mailbox & SPARK ABI Parity

1. **Zero Heap & Bounded Stack**:
   - `malloc`, `calloc`, `realloc`, `aligned_alloc`, `free`, recursion (`misc-no-recursion`), and VLAs (`-Werror=vla`)
     are strictly forbidden on real-time, mailbox, logging, and safety paths.
2. **Lock-Free `<stdatomic.h>` SPSC & `128`-Byte Cache-Line Alignment**:
   - `struct aegis_mailbox_channel` enforces `alignas(128)` (`AEGIS_CACHE_LINE_BYTES = 128U`, `sizeof == 2304U`),
     preventing false sharing across both 64B (`x86_64`/Cortex-A) and 128B (Apple Silicon) L2 cache lines.
   - Use `atomic_store_explicit` / `atomic_load_explicit` with `memory_order_acquire`, `memory_order_release`, and
     `memory_order_relaxed` (never deprecated `atomic_init()` and never `volatile` for inter-thread sync).
   - `aegis_mailbox_init` verifies 128-byte outer alignment (`((uintptr_t)chan % 128U) == 0U`); `aegis_mailbox_try_pop`
     performs atomic slot extraction followed by `isfinite()` and stateless Gold-proved SPARK
     `halos_mailbox_validate_message` checks.
3. **Compile-Time Layout Parity**:
   - Prove `sizeof`, `alignof`, and `offsetof` parity across every shared struct/enum, including explicit
     `uint8_t reserved_pad[3]` on `struct halos_safety_envelope` (`sizeof == 28U`, CERT C `EXP42-C`).

---

## 4. Formatting, LSP & Static Analysis

- **`.clang-format`**: Google Style (`ColumnLimit: 80`, `PointerAlignment: Left`, `IncludeBlocks: Regroup`) enforced
  across `include/`, `src/`, `target/qemu-virt-aarch64/src/`, `tests/gtest/`, and `benchmarks/` via
  `pixi run clang-format-check`.
- **`.clangd` & `clang-tidy`**: Resolve `CompilationDatabase: build/dev-debug` (fallback `build/ci-debug`) with zero
  warnings (`--warnings-as-errors=*`) under CERT C (`cert-*-c`), `clang-analyzer-*`, and `bugprone-*`.
