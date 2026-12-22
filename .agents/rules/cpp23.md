---
trigger: glob
description: Modern ISO C++23 zero-heap std::expected RAII facade, Google Test suite, Google Benchmark hot-path metrics, and sanitizer standards.
globs: "include/**/*.hpp, tests/gtest/**/*.cpp, tests/gtest/**/*.hpp, tests/gtest/**/*.h, tests/gtest/.clang-tidy, benchmarks/**/*.cpp, benchmarks/.clang-tidy, .clang-format, .clangd"
---

# Rule: Modern ISO C++23 Facade, Verification & Benchmark Standards

- **Applies to**: `include/aegis_spark/*.hpp`, `tests/gtest/**`, `benchmarks/*.cpp`, `.clang-format`, `.clangd`
- **Skill Reference**: `/cpp-pro`

---

## 1. C++23 Standard, Toolchain & Style Hierarchy

1. **ISO C++23 Mandate**:
   - Compile strictly under `-std=c++23` (`CMAKE_CXX_STANDARD 23`, `CMAKE_CXX_EXTENSIONS OFF`,
     `CMAKE_CXX_SCAN_FOR_MODULES OFF`) using LLVM Clang 23.1.6+ (`clang++` + `lld`), Apple Clang 21.0+, and QNX SDP 8.0
     `q++` / Clang 23.
2. **Style Authority**:
   - **[Google C++ Style Guide](https://google.github.io/styleguide/cppguide.html)** is **Priority #1** style authority
     (`ColumnLimit: 80`, `PointerAlignment: Left`, `0uz` size literals), paired with `/cpp-pro` v3 embedded/robotics
     practices as Priority #2. Never introduce `Microsoft.GSL` (`gsl::*`).
3. **Zero-Exception & Zero-RTTI Production Policy**:
   - `cmake/ProjectOptions.cmake` defaults `ENABLE_EXCEPTIONS` and `ENABLE_RTTI` to `OFF` (`-fno-exceptions -fno-rtti`).
   - Never write `throw`, `try`, `catch`, `dynamic_cast`, or throwing `std::expected::value()` in `include/` or
     `benchmarks/` (use `has_value()`, `*res`, and `.error()`).

---

## 2. Header-Only C++23 RAII + `std::expected` Facade (`include/aegis_spark/aegis_spark.hpp`)

- Exported via CMake interface target `AegisSpark::aegis_spark_cpp` in `namespace aegis_spark` with zero dynamic heap
  allocation:
  - **`RuntimeGuard`**: Thread-safe, idempotent Stand-Alone SPARK Ada elaboration (`aegis_sparkinit()` via
    `std::call_once`).
  - **Domain Wrappers**: `Watchdog`, `SafetyHsm`, `KinematicsGate`, `ComposedSafetyGate`, and `alignas(128)`
    `MailboxChannel` accepting `std::span<const float, kDofCount>` / `std::array<float, kDofCount>` and returning
    `[[nodiscard]] std::expected<T, E> noexcept`.

---

## 3. Google Test Verification (`tests/gtest/`) & Google Benchmark (`benchmarks/`)

1. **Strict-Aliasing, Thread Safety & Elaboration**:
   - Ensure `RuntimeGuard` elaborates Ada before invoking SPARK FFI symbols.
   - Never inspect mock MMIO registers via `const_cast` + `reinterpret_cast` type-punning UB; use integer bitmasks or
     `std::bit_cast`.
   - Synchronize multi-threaded `MailboxChannel` / `halos_mailbox` tests (`test_mailbox_spsc.cpp`) with `std::jthread`
     and `std::latch`, asserting `EXPECT_*` on the main test thread post-join.
2. **Test & Benchmark Coverage**:
   - Verify ABI layout parity (`test_c23_abi.cpp`), NaN/Inf vs. finite over-torque fault latching
     (`test_fault_injection.cpp`), mock MMIO (`test_mock_mmio.cpp`), SPSC contention (`test_mailbox_spsc.cpp`), and the
     C++23 `std::expected` facade (`test_cpp23_facade.cpp`).
   - Benchmark hot-path WCET/throughput of `ComposedSafetyGate` and `MailboxChannel` in
     `benchmarks/bench_halos_hotpath.cpp` (`benchmark >=1.10.0`).
3. **Formatting, Static Analysis & Sanitizers**:
   - Pass `pixi run clang-format-check` and `pixi run clang-tidy` against `build/dev-debug/compile_commands.json` with
     zero warnings, plus ASan/UBSan (`pixi run test-gtest-asan` -> `ci-debug`) and TSan (`pixi run test-tsan` ->
     `ci-tsan`).
