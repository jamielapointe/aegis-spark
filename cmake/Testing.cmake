# cmake/Testing.cmake
# Orchestrates Google Test C23/C++23 suites, Google Benchmark smoke checks,
# host Ada demo & AUnit tests, cross-architecture ELF/QEMU verification,
# and optional bare-metal ARM64 QEMU PIL verification without recursive pixi calls.

include_guard(GLOBAL)

if(NOT BUILD_TESTING)
    return()
endif()

enable_testing()

if(POLICY CMP0224)
    cmake_policy(SET CMP0224 NEW)
endif()

option(AEGIS_ENABLE_QEMU_PIL "Build and verify bare-metal ARM64 QEMU PIL image inside CMake" OFF)

# -----------------------------------------------------------------------------
# 1. Google Test C23 & C++23 Suite
# -----------------------------------------------------------------------------
if(
    TARGET GTest::gtest_main
    AND TARGET AegisSpark::aegis_spark
    AND NOT AEGIS_FREESTANDING_CROSS_CHECK
)
    include(GoogleTest)

    set(_aegis_gtest_files
        "${CMAKE_SOURCE_DIR}/tests/gtest/test_c23_abi.cpp"
        "${CMAKE_SOURCE_DIR}/tests/gtest/test_fault_injection.cpp"
        "${CMAKE_SOURCE_DIR}/tests/gtest/test_mailbox_spsc.cpp"
        "${CMAKE_SOURCE_DIR}/tests/gtest/test_mock_mmio.cpp"
    )
    if(EXISTS "${CMAKE_SOURCE_DIR}/tests/gtest/test_cpp23_facade.cpp")
        list(APPEND _aegis_gtest_files "${CMAKE_SOURCE_DIR}/tests/gtest/test_cpp23_facade.cpp")
    endif()

    add_executable(aegis_spark_gtest)
    target_sources(
        aegis_spark_gtest
        PRIVATE
            FILE_SET sources
                TYPE SOURCES
                BASE_DIRS "${CMAKE_SOURCE_DIR}/tests/gtest"
                FILES ${_aegis_gtest_files}
    )

    target_compile_definitions(aegis_spark_gtest PRIVATE AEGIS_HAS_SPARK_KERNEL=1)

    target_link_libraries(
        aegis_spark_gtest
        PRIVATE
            GTest::gtest_main
            aegis_spark_cpp
            AegisSpark::aegis_spark
            halos_mailbox
            halos_c_logger
            ${AEGIS_SPARK_RUNTIME_LIBS}
            ${CMAKE_DL_LIBS}
            project_options
            project_warnings
            project_sanitizers
            project_architecture
            project_coverage
    )

    if(NOT CMAKE_CROSSCOMPILING)
        gtest_discover_tests(
            aegis_spark_gtest
            TEST_PREFIX "gtest_suite."
            DISCOVERY_MODE POST_BUILD
            PROPERTIES TIMEOUT 60 LABELS "gtest"
        )
    elseif(
        DEFINED CMAKE_CROSSCOMPILING_EMULATOR
        AND NOT "${CMAKE_CROSSCOMPILING_EMULATOR}" STREQUAL ""
    )
        gtest_discover_tests(
            aegis_spark_gtest
            TEST_PREFIX "gtest_suite."
            DISCOVERY_MODE PRE_TEST
            PROPERTIES TIMEOUT 120 LABELS "gtest;cross"
        )
    else()
        message(
            STATUS
            "Skipping gtest_discover_tests for cross target aegis_spark_gtest (no emulator)"
        )
    endif()
endif()

# -----------------------------------------------------------------------------
# 2. Google Benchmark Hot-Path Smoke Target (Host Only)
# -----------------------------------------------------------------------------
if(
    NOT CMAKE_CROSSCOMPILING
    AND TARGET benchmark::benchmark
    AND TARGET AegisSpark::aegis_spark
    AND EXISTS "${CMAKE_SOURCE_DIR}/benchmarks/bench_halos_hotpath.cpp"
)
    file(READ "${CMAKE_SOURCE_DIR}/benchmarks/bench_halos_hotpath.cpp" _aegis_bench_src)
    if(_aegis_bench_src MATCHES "BENCHMARK_MAIN|[ \r\n]int[ ]+main[ ]*\\(")
        set(_aegis_bench_libs benchmark::benchmark)
    else()
        set(_aegis_bench_libs benchmark::benchmark_main benchmark::benchmark)
    endif()

    add_executable(aegis_spark_bench)
    target_sources(
        aegis_spark_bench
        PRIVATE
            FILE_SET sources
                TYPE SOURCES
                BASE_DIRS "${CMAKE_SOURCE_DIR}/benchmarks"
                FILES "${CMAKE_SOURCE_DIR}/benchmarks/bench_halos_hotpath.cpp"
    )

    target_compile_definitions(aegis_spark_bench PRIVATE AEGIS_HAS_SPARK_KERNEL=1)

    target_link_libraries(
        aegis_spark_bench
        PRIVATE
            ${_aegis_bench_libs}
            aegis_spark_cpp
            AegisSpark::aegis_spark
            halos_mailbox
            halos_c_logger
            ${AEGIS_SPARK_RUNTIME_LIBS}
            ${CMAKE_DL_LIBS}
            project_options
            project_warnings
            project_sanitizers
            project_architecture
            project_coverage
    )

    add_test(
        NAME halos_hotpath_benchmark_smoke
        COMMAND aegis_spark_bench --benchmark_min_time=0.01s
    )
    set_tests_properties(halos_hotpath_benchmark_smoke PROPERTIES TIMEOUT 60 LABELS "benchmark")
endif()

# -----------------------------------------------------------------------------
# 3. Host Native SPARK Demo & AUnit Suites
# -----------------------------------------------------------------------------
if(NOT CMAKE_CROSSCOMPILING)
    if(DEFINED AEGIS_SPARK_DEMO_BINARY)
        add_test(
            NAME host_demo_verification
            COMMAND "${AEGIS_SPARK_DEMO_BINARY}"
            WORKING_DIRECTORY "${CMAKE_BINARY_DIR}"
        )
        set_tests_properties(host_demo_verification PROPERTIES TIMEOUT 30 LABELS "ada")
    endif()

    if(TARGET aegis_spark_aunit AND DEFINED AEGIS_SPARK_AUNIT_BINARY)
        add_test(
            NAME aunit_test_suite
            COMMAND "${AEGIS_SPARK_AUNIT_BINARY}"
            WORKING_DIRECTORY "${CMAKE_BINARY_DIR}"
        )
        set_tests_properties(aunit_test_suite PROPERTIES TIMEOUT 60 LABELS "aunit;ada")
    endif()
endif()

# -----------------------------------------------------------------------------
# 4. Cross-Architecture ELF EM_AARCH64 & QEMU User-Mode Verification
# -----------------------------------------------------------------------------
if(CMAKE_CROSSCOMPILING AND CMAKE_SYSTEM_PROCESSOR MATCHES "^(aarch64|arm64)$")
    find_program(_aegis_llvm_readobj NAMES llvm-readobj llvm-readelf NO_CMAKE_FIND_ROOT_PATH)
    if(_aegis_llvm_readobj)
        add_test(
            NAME cross_elf_em_aarch64_verification
            COMMAND
                sh -c
                "\"${_aegis_llvm_readobj}\" -h \"$<TARGET_FILE:halos_mailbox>\" | grep -q \"Machine: EM_AARCH64\" && \"${_aegis_llvm_readobj}\" -h \"$<TARGET_FILE:halos_c_logger>\" | grep -q \"Machine: EM_AARCH64\""
        )
        set_tests_properties(cross_elf_em_aarch64_verification PROPERTIES TIMEOUT 30 LABELS "cross")
    endif()

    if(NOT AEGIS_FREESTANDING_CROSS_CHECK AND NOT TARGET aegis_spark_gtest)
        set(_cross_smoke_src "${CMAKE_BINARY_DIR}/generated/aegis_cross_abi_smoke.cpp")
        file(MAKE_DIRECTORY "${CMAKE_BINARY_DIR}/generated")
        file(
            WRITE "${_cross_smoke_src}"
            "#include \"aegis_spark/halos_mailbox.h\"\n"
            "#include \"aegis_spark/aegis_spark.h\"\n"
            "#include <cstdint>\n"
            "\n"
            "int main() {\n"
            "#if defined(AEGIS_HAS_SPARK_KERNEL) && AEGIS_HAS_SPARK_KERNEL\n"
            "  aegis_sparkinit();\n"
            "  struct halos_composed_gate gate = {};\n"
            "  halos_composed_gate_init(&gate, 1'000'000ULL);\n"
            "#endif\n"
            "  alignas(128) struct aegis_mailbox_channel chan = {};\n"
            "  if (aegis_mailbox_init(&chan, 1U) != HALOS_MBX_OK) {\n"
            "    return 1;\n"
            "  }\n"
            "  struct halos_trajectory_payload payload = {};\n"
            "  payload.torque_nm[0] = 12.5F;\n"
            "  if (aegis_mailbox_try_push(&chan, HALOS_MSG_TORQUE_CMD, 0U, 2'000'000ULL, &payload) != HALOS_MBX_OK) {\n"
            "    return 2;\n"
            "  }\n"
            "  struct halos_mailbox_msg msg = {};\n"
            "  if (aegis_mailbox_try_pop(&chan, 2'500'000ULL, &msg) != HALOS_MBX_OK) {\n"
            "    return 3;\n"
            "  }\n"
            "  return (msg.header.sequence_id == 0ULL) ? 0 : 4;\n"
            "}\n"
        )

        add_executable(aegis_spark_cross_smoke)
        target_sources(
            aegis_spark_cross_smoke
            PRIVATE
                FILE_SET generated_sources
                    TYPE SOURCES
                    BASE_DIRS "${CMAKE_BINARY_DIR}/generated"
                    FILES "${_cross_smoke_src}"
        )
        set_property(
            FILE_SET generated_sources
            TARGET aegis_spark_cross_smoke
            PROPERTY SKIP_LINTING ON
        )

        if(TARGET AegisSpark::aegis_spark)
            target_compile_definitions(aegis_spark_cross_smoke PRIVATE AEGIS_HAS_SPARK_KERNEL=1)
            target_link_libraries(
                aegis_spark_cross_smoke
                PRIVATE
                    aegis_spark_cpp
                    AegisSpark::aegis_spark
                    halos_mailbox
                    halos_c_logger
                    ${AEGIS_SPARK_RUNTIME_LIBS}
                    project_options
                    project_warnings
                    project_architecture
            )
        else()
            target_link_libraries(
                aegis_spark_cross_smoke
                PRIVATE
                    aegis_spark_cpp
                    halos_mailbox
                    halos_c_logger
                    project_options
                    project_warnings
                    project_architecture
            )
        endif()

        if(
            DEFINED CMAKE_CROSSCOMPILING_EMULATOR
            AND NOT "${CMAKE_CROSSCOMPILING_EMULATOR}" STREQUAL ""
        )
            add_test(NAME cross_aarch64_abi_smoke COMMAND aegis_spark_cross_smoke)
            set_tests_properties(cross_aarch64_abi_smoke PROPERTIES TIMEOUT 60 LABELS "cross;gtest")
        endif()
    endif()
endif()

# -----------------------------------------------------------------------------
# 5. Optional Bare-Metal ARM64 QEMU PIL Target & Smoke Test
# -----------------------------------------------------------------------------
if((AEGIS_ENABLE_QEMU_PIL OR AEGIS_TARGET_MODE STREQUAL "qemu_virt") AND Alire_FOUND)
    find_program(QEMU_AARCH64_EXECUTABLE NAMES qemu-system-aarch64)
    find_package(Python3 COMPONENTS Interpreter)

    set(AEGIS_SPARK_QEMU_BUILD_ROOT "${CMAKE_BINARY_DIR}/qemu")
    set(AEGIS_SPARK_QEMU_ELF "${AEGIS_SPARK_QEMU_BUILD_ROOT}/bin/aegis_spark_qemu.elf")

    file(
        GLOB_RECURSE _aegis_qemu_sources
        CONFIGURE_DEPENDS
        "${CMAKE_SOURCE_DIR}/target/qemu-virt-aarch64/src/*"
        "${CMAKE_SOURCE_DIR}/target/qemu-virt-aarch64/rts/src/*"
    )

    add_custom_command(
        OUTPUT "${AEGIS_SPARK_QEMU_ELF}"
        COMMAND "${CMAKE_COMMAND}" -E make_directory "${AEGIS_SPARK_QEMU_BUILD_ROOT}/bin"
        COMMAND "${Alire_EXECUTABLE}" --non-interactive build --stop-after=post-fetch
        COMMAND
            "${Alire_EXECUTABLE}" --non-interactive exec -- gprbuild -P rts/rts.gpr
            "-XAEGIS_BUILD_ROOT=${AEGIS_SPARK_QEMU_BUILD_ROOT}"
        COMMAND
            "${Alire_EXECUTABLE}" --non-interactive exec -- gprbuild -P aegis_spark_qemu.gpr
            "-XAEGIS_BUILD_ROOT=${AEGIS_SPARK_QEMU_BUILD_ROOT}"
        WORKING_DIRECTORY "${CMAKE_SOURCE_DIR}/target/qemu-virt-aarch64"
        DEPENDS
            "${CMAKE_SOURCE_DIR}/target/qemu-virt-aarch64/alire.toml"
            "${CMAKE_SOURCE_DIR}/target/qemu-virt-aarch64/aegis_spark_qemu.gpr"
            "${CMAKE_SOURCE_DIR}/target/qemu-virt-aarch64/rts/rts.gpr"
            "${CMAKE_SOURCE_DIR}/target/qemu-virt-aarch64/boot.S"
            "${CMAKE_SOURCE_DIR}/target/qemu-virt-aarch64/virt.ld"
            "${CMAKE_SOURCE_DIR}/gnat.adc"
            ${_aegis_qemu_sources}
            ${AEGIS_SPARK_ADA_SOURCES}
        COMMENT "Building out-of-source bare-metal ARM64 QEMU ELF image via Alire / GPRbuild"
        ${AEGIS_ALIRE_JOB_POOL}
        VERBATIM
    )

    add_custom_target(aegis_spark_qemu_image ALL DEPENDS "${AEGIS_SPARK_QEMU_ELF}")

    if(Python3_Interpreter_FOUND)
        set(_qemu_smoke_args "--elf" "${AEGIS_SPARK_QEMU_ELF}" "--timeout" "30.0")
        if(NOT QEMU_AARCH64_EXECUTABLE)
            list(APPEND _qemu_smoke_args "--allow-skip")
        endif()
        add_test(
            NAME qemu_smoke
            COMMAND
                "${Python3_EXECUTABLE}" "${CMAKE_SOURCE_DIR}/scripts/ci/run_qemu_smoke.py"
                ${_qemu_smoke_args}
            WORKING_DIRECTORY "${CMAKE_SOURCE_DIR}"
        )
        set_tests_properties(qemu_smoke PROPERTIES TIMEOUT 45 LABELS "qemu")
    endif()
endif()
