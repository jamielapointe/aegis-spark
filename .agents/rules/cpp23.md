---
trigger: glob
description: Modern ISO C++23 Google Test harness, ABI/fault-injection/SPSC verification, Clang 23.1+ diagnostics, and sanitizer standards.
globs: "tests/gtest/**/*.cpp, tests/gtest/**/*.hpp, tests/gtest/**/*.h, tests/gtest/.clang-tidy, .clang-format, .clangd"
---

# Rule: Modern ISO C++23 Verification & Google Test Standards

- **Applies to**: `tests/gtest/*.cpp`, `tests/gtest/.clang-tidy`, `.clang-format`, `.clangd`
- **Skill Reference**: `/cpp-pro`

---

## 1. C++23 Standard, Toolchain & Style Hierarchy

1. **ISO C++23 Mandate**:
   - Compile strictly under `-std=c++23` (`CMAKE_CXX_STANDARD 23`, `CMAKE_CXX_EXTENSIONS OFF`,
     `CMAKE_CXX_SCAN_FOR_MODULES OFF`) using LLVM Clang 23.1.6+ (`clang++` + `lld` in Pixi) and Apple Clang 21.0+ on
     macOS.
2. **Style Authority**:
   - **[Google C++ Style Guide](https://google.github.io/styleguide/cppguide.html)** is **Priority #1** style authority,
     paired with Modern ISO C++23 embedded/robotics engineering practices (`/cpp-pro` v3) as Priority #2.
   - Never use the C++ Core Guidelines as a style authority and never introduce `Microsoft.GSL` (`gsl::*`).
3. **Exceptions & RTTI Policy**:
   - `cmake/ProjectOptions.cmake` defaults `ENABLE_EXCEPTIONS` and `ENABLE_RTTI` to `OFF` (`-fno-exceptions -fno-rtti`)
     for production/systems C++23 targets; only isolated Google Test harnesses opt in where GTest macros require them.
   - Never write `throw`, `try`, `catch`, or `dynamic_cast` in `aegis-spark` C++23 code.

---

## 2. Types, Headers, Memory & Concurrency Verification

1. **Google Integer Types & `<c*>` Headers**:
   - Allow `int`, `<cstdint>` fixed-width integer types (`int8_t`–`uint64_t`, `intptr_t`, `uintptr_t`), and `<cstddef>`
     (`size_t`, `ptrdiff_t`) per `google-runtime-int`. Never use raw `short`, `long`, `long long`, or `unsigned`.
   - Always include C++ `<c*>` headers (`<cstdint>`, `<cstddef>`, `<cmath>`, `<cstring>`, `<atomic>`) rather than
     deprecated `<*.h>` C standard headers (`modernize-deprecated-headers`), while including project C23 ABI headers
     (`"aegis_spark.h"`, `"halos_mailbox.h"`) directly.
2. **RAII, Views & Zero Naked Ownership**:
   - Never use naked owning `new` or `delete`. Prefer stack allocation, `std::array`, `std::span` (passed by value), and
     RAII fixtures for deterministic test setup/teardown.
   - Prefer C++23 `<format>` / `<print>` over `<iostream>` streams outside Google Test assertion message streaming.
3. **ABI Parity, Fault Injection & Lock-Free SPSC Testing**:
   - `test_c23_abi.cpp`: Cross-checks C++23 `sizeof`, `alignof`, and `offsetof` against C23 and SPARK Ada
     `Convention => C` records so C++23 robotics planners can zero-copy bind to the FSI boundary.
   - `test_fault_injection.cpp` & `test_mock_mmio.cpp`: Exercise NaN/Inf ingress rejection, stale watchdog heartbeats,
     clock rollback, torque limits, and Dual-Tier `host_sim` MMIO registers.
   - `test_mailbox_spsc.cpp`: Exercises multi-threaded producer/consumer contention on `halos_mailbox` with
     `std::jthread` and `std::atomic` barriers —
     **must pass cleanly under both ASan/UBSan (`host-sim-asan`) and ThreadSanitizer (`ci-tsan`)**!

---

## 3. CMake Integration, Formatting & Static Analysis

1. **Test Discovery**:
   - Register Google Test binaries with `gtest_discover_tests(aegis_spark_gtest)` so CTest tracks individual test cases
     and emits JUnit XML reports in CI presets.
2. **Formatting & Static Analysis**:
   - Format all `.cpp` files with `.clang-format` (`ColumnLimit: 80`, `PointerAlignment: Left`,
     `IncludeBlocks: Regroup`):

     ```bash
     pixi run clang-format-check
     ```

   - Pass `tests/gtest/.clang-tidy` with zero warnings (`WarningsAsErrors: "*"`) via `pixi run clang-tidy` against
     `build/host-sim-debug/compile_commands.json` (ensure `alr` is on `PATH` so `Alire_FOUND` enables
     `aegis_spark_gtest`).

   - Run sanitizer workflows before concluding C23/C++23 or mailbox changes:

     ```bash
     pixi run test-gtest-asan
     pixi run test-tsan
     ```
