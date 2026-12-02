cmake_minimum_required(VERSION 4.5)

# Deletion safety guard: ensure CCACHE_DIR resolves to an absolute path without `~`
# before project() compiler checks run.
if(
    NOT DEFINED ENV{CCACHE_DIR}
    OR "$ENV{CCACHE_DIR}" MATCHES "^~"
    OR NOT IS_ABSOLUTE "$ENV{CCACHE_DIR}"
)
    set(ENV{CCACHE_DIR} "${CMAKE_CURRENT_BINARY_DIR}/.ccache")
endif()

project(
    AegisSpark
    VERSION 0.1.0
    COMPAT_VERSION 0.1.0
    SPDX_LICENSE "MIT"
    DESCRIPTION
        "Formally verified SPARK Ada 2022 & ISO C23 robotics safety platform (NVIDIA Halos pattern)"
    LANGUAGES C CXX
)

# Guard against in-source builds
if(PROJECT_SOURCE_DIR STREQUAL PROJECT_BINARY_DIR)
    message(
        FATAL_ERROR
        "In-source builds are forbidden. Configure using CMakePresets (e.g., `cmake --preset host-sim-debug`)."
    )
endif()

# Enforce strict CMake 4.5+ target-based diagnostics while keeping CMakePresets.json on Schema v11
cmake_diagnostic(PROMOTE CMD_STRICT WARN)
cmake_diagnostic(SET CMD_NON_TARGET_DIRECTIVE SEND_ERROR)
cmake_diagnostic(SET CMD_INSTALL_ABSOLUTE_DESTINATION WARN)

# Default C++20/23 module scanning OFF so ccache, clang-tidy, and misc-include-cleaner stay deterministic
option(ENABLE_CXX_MODULES "Enable C++20/23 module scanning and GA import std" OFF)
if(ENABLE_CXX_MODULES)
    set(CMAKE_CXX_SCAN_FOR_MODULES ON)
else()
    set(CMAKE_CXX_SCAN_FOR_MODULES OFF)
endif()

set(CMAKE_C_STANDARD 23)
set(CMAKE_C_STANDARD_REQUIRED ON)
set(CMAKE_C_EXTENSIONS OFF)

set(CMAKE_CXX_STANDARD 23)
set(CMAKE_CXX_STANDARD_REQUIRED ON)
set(CMAKE_CXX_EXTENSIONS OFF)

# Export compilation database natively out-of-source for clangd and clang-tidy
set(CMAKE_EXPORT_COMPILE_COMMANDS ON)

# Dual-Tier HAL Target Hardware Mode (host_sim, qemu_virt, igx_thor)
set(AEGIS_TARGET_MODE
    "host_sim"
    CACHE STRING
    "Target hardware execution mode (host_sim, qemu_virt, igx_thor)"
)

# Register modular cmake/ directory and include isolated configuration modules
list(APPEND CMAKE_MODULE_PATH "${CMAKE_CURRENT_SOURCE_DIR}/cmake")

block(SCOPE_FOR POLICIES DIAGNOSTICS)
    include(ProjectOptions)
    include(CompilerWarnings)
    include(Sanitizers)
endblock()

include(GNUInstallDirs)
include(CTest)
find_package(Alire)

# -----------------------------------------------------------------------------
# SPARK Ada 2022 Core Packaging via Alire / GPRbuild
# -----------------------------------------------------------------------------
if(CMAKE_GENERATOR MATCHES "Ninja")
    set_property(GLOBAL APPEND PROPERTY JOB_POOLS alire_gprbuild_pool=1)
    set(_alire_job_pool JOB_POOL alire_gprbuild_pool)
else()
    set(_alire_job_pool "")
endif()

if(Alire_FOUND AND AEGIS_TARGET_MODE STREQUAL "host_sim")
    set(AEGIS_SPARK_LIB_ARCHIVE "${CMAKE_CURRENT_SOURCE_DIR}/lib/libaegis_spark.a")
    set(AEGIS_SPARK_DEMO_BINARY "${CMAKE_CURRENT_SOURCE_DIR}/bin/aegis_spark")
    set(AEGIS_SPARK_AUNIT_BINARY "${CMAKE_CURRENT_SOURCE_DIR}/bin/aunit_runner")

    add_custom_command(
        OUTPUT "${AEGIS_SPARK_LIB_ARCHIVE}" "${AEGIS_SPARK_DEMO_BINARY}"
        COMMAND
            "${Alire_EXECUTABLE}" --non-interactive exec -- gprbuild -P aegis_spark_lib.gpr
            -XAEGIS_TARGET_MODE=${AEGIS_TARGET_MODE}
        COMMAND
            "${Alire_EXECUTABLE}" --non-interactive exec -- gprbuild -P aegis_spark.gpr
            -XAEGIS_TARGET_MODE=${AEGIS_TARGET_MODE}
        WORKING_DIRECTORY "${CMAKE_CURRENT_SOURCE_DIR}"
        DEPENDS
            "${CMAKE_CURRENT_SOURCE_DIR}/alire.toml"
            "${CMAKE_CURRENT_SOURCE_DIR}/aegis_spark_lib.gpr"
            "${CMAKE_CURRENT_SOURCE_DIR}/aegis_spark.gpr"
            "${CMAKE_CURRENT_SOURCE_DIR}/gnat.adc"
            "${CMAKE_CURRENT_SOURCE_DIR}/src/aegis.ads"
            "${CMAKE_CURRENT_SOURCE_DIR}/src/aegis-hal.ads"
            "${CMAKE_CURRENT_SOURCE_DIR}/src/hal/host_sim/aegis-hal-registers.ads"
            "${CMAKE_CURRENT_SOURCE_DIR}/src/hal/host_sim/aegis-hal-registers.adb"
            "${CMAKE_CURRENT_SOURCE_DIR}/src/hal/qemu_virt/aegis-hal-registers.ads"
            "${CMAKE_CURRENT_SOURCE_DIR}/src/hal/igx_thor/aegis-hal-registers.ads"
            "${CMAKE_CURRENT_SOURCE_DIR}/src/halos_safety_gate.ads"
            "${CMAKE_CURRENT_SOURCE_DIR}/src/halos_safety_gate.adb"
            "${CMAKE_CURRENT_SOURCE_DIR}/src/halos_watchdog.ads"
            "${CMAKE_CURRENT_SOURCE_DIR}/src/halos_watchdog.adb"
            "${CMAKE_CURRENT_SOURCE_DIR}/src/halos_hsm.ads"
            "${CMAKE_CURRENT_SOURCE_DIR}/src/halos_hsm.adb"
            "${CMAKE_CURRENT_SOURCE_DIR}/src/halos_kinematics.ads"
            "${CMAKE_CURRENT_SOURCE_DIR}/src/halos_kinematics.adb"
            "${CMAKE_CURRENT_SOURCE_DIR}/src/halos_mailbox.ads"
            "${CMAKE_CURRENT_SOURCE_DIR}/src/halos_mailbox.adb"
            "${CMAKE_CURRENT_SOURCE_DIR}/src/halos_mailbox.h"
            "${CMAKE_CURRENT_SOURCE_DIR}/src/halos_mailbox.c"
            "${CMAKE_CURRENT_SOURCE_DIR}/src/halos_logger.ads"
            "${CMAKE_CURRENT_SOURCE_DIR}/src/halos_logger.adb"
            "${CMAKE_CURRENT_SOURCE_DIR}/src/halos_c_logger.h"
            "${CMAKE_CURRENT_SOURCE_DIR}/src/halos_c_logger.c"
            "${CMAKE_CURRENT_SOURCE_DIR}/src/uart0_mmio.ads"
            "${CMAKE_CURRENT_SOURCE_DIR}/src/uart0_mmio.adb"
            "${CMAKE_CURRENT_SOURCE_DIR}/src/aegis_spark.adb"
        COMMENT
            "Building SPARK Ada 2022 standalone static library and host demo via Alire / GPRbuild"
        ${_alire_job_pool}
        VERBATIM
    )

    add_custom_target(
        aegis_spark_core
        ALL
        DEPENDS "${AEGIS_SPARK_LIB_ARCHIVE}" "${AEGIS_SPARK_DEMO_BINARY}"
    )

    add_library(AegisSpark::aegis_spark STATIC IMPORTED GLOBAL)
    set_target_properties(
        AegisSpark::aegis_spark
        PROPERTIES
            IMPORTED_LOCATION "${AEGIS_SPARK_LIB_ARCHIVE}"
            INTERFACE_INCLUDE_DIRECTORIES "${CMAKE_CURRENT_SOURCE_DIR}/src"
    )
    add_dependencies(AegisSpark::aegis_spark aegis_spark_core)

    # AUnit Native Test Runner (Host SIL only)
    if(AEGIS_TARGET_MODE STREQUAL "host_sim")
        add_custom_command(
            OUTPUT "${AEGIS_SPARK_AUNIT_BINARY}"
            COMMAND
                "${Alire_EXECUTABLE}" --non-interactive exec -- gprbuild -P
                tests/aunit/aegis_spark_tests.gpr -XAEGIS_TARGET_MODE=${AEGIS_TARGET_MODE}
            WORKING_DIRECTORY "${CMAKE_CURRENT_SOURCE_DIR}"
            DEPENDS
                "${AEGIS_SPARK_LIB_ARCHIVE}"
                "${CMAKE_CURRENT_SOURCE_DIR}/tests/aunit/aegis_spark_tests.gpr"
                "${CMAKE_CURRENT_SOURCE_DIR}/tests/aunit/gnat_test.adc"
                "${CMAKE_CURRENT_SOURCE_DIR}/tests/aunit/src/aunit_runner.adb"
                "${CMAKE_CURRENT_SOURCE_DIR}/tests/aunit/src/aegis_spark_suite.ads"
                "${CMAKE_CURRENT_SOURCE_DIR}/tests/aunit/src/aegis_spark_suite.adb"
                "${CMAKE_CURRENT_SOURCE_DIR}/tests/aunit/src/test_halos_hsm.ads"
                "${CMAKE_CURRENT_SOURCE_DIR}/tests/aunit/src/test_halos_hsm.adb"
                "${CMAKE_CURRENT_SOURCE_DIR}/tests/aunit/src/test_halos_kinematics.ads"
                "${CMAKE_CURRENT_SOURCE_DIR}/tests/aunit/src/test_halos_kinematics.adb"
                "${CMAKE_CURRENT_SOURCE_DIR}/tests/aunit/src/test_halos_mailbox.ads"
                "${CMAKE_CURRENT_SOURCE_DIR}/tests/aunit/src/test_halos_mailbox.adb"
                "${CMAKE_CURRENT_SOURCE_DIR}/tests/aunit/src/test_halos_mock_mmio.ads"
                "${CMAKE_CURRENT_SOURCE_DIR}/tests/aunit/src/test_halos_mock_mmio.adb"
                "${CMAKE_CURRENT_SOURCE_DIR}/tests/aunit/src/test_halos_safety_gate.ads"
                "${CMAKE_CURRENT_SOURCE_DIR}/tests/aunit/src/test_halos_safety_gate.adb"
                "${CMAKE_CURRENT_SOURCE_DIR}/tests/aunit/src/test_halos_watchdog.ads"
                "${CMAKE_CURRENT_SOURCE_DIR}/tests/aunit/src/test_halos_watchdog.adb"
            COMMENT "Building AUnit native test runner via Alire / GPRbuild"
            ${_alire_job_pool}
            VERBATIM
        )

        add_custom_target(aegis_spark_aunit ALL DEPENDS "${AEGIS_SPARK_AUNIT_BINARY}")
        add_dependencies(aegis_spark_aunit aegis_spark_core)
    endif()
elseif(NOT Alire_FOUND)
    message(STATUS "Alire (alr) not found; skipping SPARK Ada targets")
endif()

# -----------------------------------------------------------------------------
# ISO C23 Translation Units (Native FILE_SET HEADERS & SOURCES)
# -----------------------------------------------------------------------------
add_library(halos_c_logger STATIC)
add_library(AegisSpark::halos_c_logger ALIAS halos_c_logger)

target_sources(
    halos_c_logger
    PUBLIC
        FILE_SET HEADERS
            BASE_DIRS "${CMAKE_CURRENT_SOURCE_DIR}/src"
            FILES "${CMAKE_CURRENT_SOURCE_DIR}/src/halos_c_logger.h"
    PRIVATE
        FILE_SET sources
            TYPE SOURCES
            BASE_DIRS "${CMAKE_CURRENT_SOURCE_DIR}/src"
            FILES "${CMAKE_CURRENT_SOURCE_DIR}/src/halos_c_logger.c"
)

target_link_libraries(halos_c_logger PRIVATE project_options project_warnings project_sanitizers)

add_library(halos_mailbox STATIC)
add_library(AegisSpark::halos_mailbox ALIAS halos_mailbox)

target_sources(
    halos_mailbox
    PUBLIC
        FILE_SET HEADERS
            BASE_DIRS "${CMAKE_CURRENT_SOURCE_DIR}/src"
            FILES "${CMAKE_CURRENT_SOURCE_DIR}/src/halos_mailbox.h"
    PRIVATE
        FILE_SET sources
            TYPE SOURCES
            BASE_DIRS "${CMAKE_CURRENT_SOURCE_DIR}/src"
            FILES "${CMAKE_CURRENT_SOURCE_DIR}/src/halos_mailbox.c"
)

target_link_libraries(halos_mailbox PRIVATE project_options project_warnings project_sanitizers)

# -----------------------------------------------------------------------------
# Shared Library Packaging for Python FFI (libaegis_spark.dylib / .so)
# -----------------------------------------------------------------------------
if(Alire_FOUND AND AEGIS_TARGET_MODE STREQUAL "host_sim")
    add_library(aegis_spark_shared SHARED)
    add_library(AegisSpark::aegis_spark_shared ALIAS aegis_spark_shared)

    target_sources(
        aegis_spark_shared
        PUBLIC
            FILE_SET HEADERS
                BASE_DIRS "${CMAKE_CURRENT_SOURCE_DIR}/src"
                FILES "${CMAKE_CURRENT_SOURCE_DIR}/src/aegis_spark.h"
        PRIVATE
            FILE_SET sources
                TYPE SOURCES
                BASE_DIRS "${CMAKE_CURRENT_SOURCE_DIR}/src"
                FILES "${CMAKE_CURRENT_SOURCE_DIR}/src/aegis_spark_ffi.c"
    )

    target_link_libraries(
        aegis_spark_shared
        PRIVATE
            "$<LINK_LIBRARY:WHOLE_ARCHIVE,AegisSpark::aegis_spark>"
            "$<LINK_LIBRARY:WHOLE_ARCHIVE,halos_mailbox>"
            "${Alire_GNAT_RUNTIME_LIBRARY}"
            ${CMAKE_DL_LIBS}
            project_options
            project_warnings
            project_sanitizers
    )

    set_target_properties(
        aegis_spark_shared
        PROPERTIES OUTPUT_NAME "aegis_spark" SPDX_LICENSE "${PROJECT_SPDX_LICENSE}"
    )

    # Emit uninstrumented shared library to ${CMAKE_CURRENT_SOURCE_DIR}/lib for Python ctypes FFI;
    # keep sanitizer-instrumented builds isolated in ${CMAKE_BINARY_DIR}/lib so Python dlopen()
    # never collides with ASan/TSan initial-exec TLS requirements.
    if(
        NOT ENABLE_SANITIZER_ADDRESS
        AND NOT ENABLE_SANITIZER_UNDEFINED
        AND NOT ENABLE_SANITIZER_THREAD
        AND NOT ENABLE_TSAN
        AND NOT ENABLE_SANITIZER_MEMORY
        AND NOT ENABLE_SANITIZER_LEAK
    )
        set_target_properties(
            aegis_spark_shared
            PROPERTIES LIBRARY_OUTPUT_DIRECTORY "${CMAKE_CURRENT_SOURCE_DIR}/lib"
        )
    endif()
endif()

# -----------------------------------------------------------------------------
# GA CPS (PACKAGE_INFO) & SPDX 3.0.1 JSON-LD SBOM Packaging (CMake 4.5+)
# -----------------------------------------------------------------------------
set_target_properties(
    halos_c_logger
    halos_mailbox
    project_options
    project_warnings
    project_sanitizers
    PROPERTIES SPDX_LICENSE "${PROJECT_SPDX_LICENSE}"
)

install(
    TARGETS halos_c_logger halos_mailbox project_options project_warnings project_sanitizers
    EXPORT AegisSparkTargets
    ARCHIVE DESTINATION "${CMAKE_INSTALL_LIBDIR}"
    LIBRARY DESTINATION "${CMAKE_INSTALL_LIBDIR}"
    RUNTIME DESTINATION "${CMAKE_INSTALL_BINDIR}"
    FILE_SET HEADERS DESTINATION "${CMAKE_INSTALL_INCLUDEDIR}"
)

if(TARGET aegis_spark_core)
    install(FILES "${AEGIS_SPARK_LIB_ARCHIVE}" TYPE LIB BUILD_DEPENDS aegis_spark_core)
    if(TARGET aegis_spark_shared)
        install(
            TARGETS aegis_spark_shared
            LIBRARY DESTINATION "${CMAKE_INSTALL_LIBDIR}"
            FILE_SET HEADERS DESTINATION "${CMAKE_INSTALL_INCLUDEDIR}"
        )
    endif()
endif()

install(
    PACKAGE_INFO aegis_spark
    EXPORT AegisSparkTargets
    LOWER_CASE_FILE
    DEFAULT_TARGETS halos_mailbox halos_c_logger
)

# gersemi: off
install(
    SBOM aegis_spark
    EXPORTS AegisSparkTargets
    FORMAT spdx-3.0.1+json
    DATA_LICENSE "CC0-1.0"
    DEFAULT_LICENSE "${PROJECT_SPDX_LICENSE}"
    PACKAGE_URL "pkg:github/jamielapointe/aegis-spark@${PROJECT_VERSION}"
)
# gersemi: on

# -----------------------------------------------------------------------------
# Google Test C23/C++23 Suite & Testing Orchestration (CTest)
# -----------------------------------------------------------------------------
if(BUILD_TESTING)
    enable_testing()

    if(POLICY CMP0224)
        cmake_policy(SET CMP0224 NEW)
    endif()

    if(Alire_FOUND AND AEGIS_TARGET_MODE STREQUAL "host_sim")
        find_package(GTest REQUIRED)
        include(GoogleTest)

        add_executable(aegis_spark_gtest)
        target_sources(
            aegis_spark_gtest
            PRIVATE
                FILE_SET sources
                    TYPE SOURCES
                    BASE_DIRS "${CMAKE_CURRENT_SOURCE_DIR}/tests/gtest"
                    FILES
                        "${CMAKE_CURRENT_SOURCE_DIR}/tests/gtest/test_c23_abi.cpp"
                        "${CMAKE_CURRENT_SOURCE_DIR}/tests/gtest/test_fault_injection.cpp"
                        "${CMAKE_CURRENT_SOURCE_DIR}/tests/gtest/test_mailbox_spsc.cpp"
                        "${CMAKE_CURRENT_SOURCE_DIR}/tests/gtest/test_mock_mmio.cpp"
        )

        target_include_directories(aegis_spark_gtest PRIVATE "${CMAKE_CURRENT_SOURCE_DIR}/src")

        target_link_libraries(
            aegis_spark_gtest
            PRIVATE
                GTest::gtest_main
                AegisSpark::aegis_spark
                halos_mailbox
                "${Alire_GNAT_RUNTIME_LIBRARY}"
                ${CMAKE_DL_LIBS}
                project_options
                project_warnings
                project_sanitizers
        )

        if(NOT CMAKE_CROSSCOMPILING)
            set(_gtest_discovery_mode POST_BUILD)
        else()
            set(_gtest_discovery_mode PRE_TEST)
        endif()

        gtest_discover_tests(
            aegis_spark_gtest
            TEST_PREFIX "gtest_suite."
            DISCOVERY_MODE ${_gtest_discovery_mode}
            PROPERTIES TIMEOUT 60 LABELS "gtest"
        )

        add_test(
            NAME host_demo_verification
            COMMAND "${AEGIS_SPARK_DEMO_BINARY}"
            WORKING_DIRECTORY "${CMAKE_CURRENT_SOURCE_DIR}"
        )

        add_test(
            NAME spark_formal_proof
            COMMAND "${Alire_EXECUTABLE}" --non-interactive gnatprove --level=2 -j0
            WORKING_DIRECTORY "${CMAKE_CURRENT_SOURCE_DIR}"
        )

        add_test(
            NAME aunit_test_suite
            COMMAND "${AEGIS_SPARK_AUNIT_BINARY}"
            WORKING_DIRECTORY "${CMAKE_CURRENT_SOURCE_DIR}"
        )
    endif()

    if(AEGIS_TARGET_MODE STREQUAL "host_sim")
        find_program(PIXI_EXECUTABLE NAMES pixi HINTS "$ENV{HOME}/.pixi/bin")
        if(PIXI_EXECUTABLE)
            add_test(
                NAME python_test_suite
                COMMAND "${PIXI_EXECUTABLE}" run test-python
                WORKING_DIRECTORY "${CMAKE_CURRENT_SOURCE_DIR}"
            )
            set_tests_properties(python_test_suite PROPERTIES ENVIRONMENT "AEGIS_INSIDE_CTEST=1")
        endif()
    endif()

    find_program(QEMU_AARCH64_EXECUTABLE NAMES qemu-system-aarch64)
    find_package(Python3 COMPONENTS Interpreter)
    set(AEGIS_SPARK_QEMU_ELF "${CMAKE_CURRENT_SOURCE_DIR}/bin/aegis_spark_qemu.elf")

    if(Alire_FOUND)
        add_custom_command(
            OUTPUT "${AEGIS_SPARK_QEMU_ELF}"
            COMMAND "${Alire_EXECUTABLE}" --non-interactive exec -- gprbuild -P rts/rts.gpr
            COMMAND "${Alire_EXECUTABLE}" --non-interactive build
            WORKING_DIRECTORY "${CMAKE_CURRENT_SOURCE_DIR}/target/qemu-virt-aarch64"
            DEPENDS
                "${CMAKE_CURRENT_SOURCE_DIR}/target/qemu-virt-aarch64/alire.toml"
                "${CMAKE_CURRENT_SOURCE_DIR}/target/qemu-virt-aarch64/aegis_spark_qemu.gpr"
                "${CMAKE_CURRENT_SOURCE_DIR}/target/qemu-virt-aarch64/rts/rts.gpr"
                "${CMAKE_CURRENT_SOURCE_DIR}/target/qemu-virt-aarch64/boot.S"
                "${CMAKE_CURRENT_SOURCE_DIR}/target/qemu-virt-aarch64/virt.ld"
                "${CMAKE_CURRENT_SOURCE_DIR}/target/qemu-virt-aarch64/src/aegis_spark_qemu.adb"
                "${CMAKE_CURRENT_SOURCE_DIR}/target/qemu-virt-aarch64/src/qemu_exit.c"
                "${CMAKE_CURRENT_SOURCE_DIR}/target/qemu-virt-aarch64/src/qemu_exit.h"
                "${CMAKE_CURRENT_SOURCE_DIR}/target/qemu-virt-aarch64/src/last_chance.c"
                "${CMAKE_CURRENT_SOURCE_DIR}/src/aegis.ads"
                "${CMAKE_CURRENT_SOURCE_DIR}/src/aegis-hal.ads"
                "${CMAKE_CURRENT_SOURCE_DIR}/src/hal/qemu_virt/aegis-hal-registers.ads"
                "${CMAKE_CURRENT_SOURCE_DIR}/src/aegis_spark.h"
                "${CMAKE_CURRENT_SOURCE_DIR}/src/aegis_spark_ffi.c"
                "${CMAKE_CURRENT_SOURCE_DIR}/src/uart0_mmio.ads"
                "${CMAKE_CURRENT_SOURCE_DIR}/src/uart0_mmio.adb"
                "${CMAKE_CURRENT_SOURCE_DIR}/src/halos_safety_gate.ads"
                "${CMAKE_CURRENT_SOURCE_DIR}/src/halos_safety_gate.adb"
                "${CMAKE_CURRENT_SOURCE_DIR}/src/halos_watchdog.ads"
                "${CMAKE_CURRENT_SOURCE_DIR}/src/halos_watchdog.adb"
                "${CMAKE_CURRENT_SOURCE_DIR}/src/halos_hsm.ads"
                "${CMAKE_CURRENT_SOURCE_DIR}/src/halos_hsm.adb"
                "${CMAKE_CURRENT_SOURCE_DIR}/src/halos_kinematics.ads"
                "${CMAKE_CURRENT_SOURCE_DIR}/src/halos_kinematics.adb"
                "${CMAKE_CURRENT_SOURCE_DIR}/src/halos_mailbox.ads"
                "${CMAKE_CURRENT_SOURCE_DIR}/src/halos_mailbox.adb"
                "${CMAKE_CURRENT_SOURCE_DIR}/src/halos_mailbox.h"
                "${CMAKE_CURRENT_SOURCE_DIR}/src/halos_logger.ads"
                "${CMAKE_CURRENT_SOURCE_DIR}/src/halos_logger.adb"
                "${CMAKE_CURRENT_SOURCE_DIR}/src/halos_c_logger.h"
                "${CMAKE_CURRENT_SOURCE_DIR}/src/halos_c_logger.c"
            COMMENT "Building bare-metal ARM64 QEMU ELF image via Alire / GPRbuild"
            ${_alire_job_pool}
            VERBATIM
        )

        add_custom_target(aegis_spark_qemu_image ALL DEPENDS "${AEGIS_SPARK_QEMU_ELF}")
    endif()

    if(Python3_Interpreter_FOUND)
        set(QEMU_SMOKE_ARGS "--elf" "${AEGIS_SPARK_QEMU_ELF}" "--timeout" "30.0")
        if(NOT QEMU_AARCH64_EXECUTABLE)
            list(APPEND QEMU_SMOKE_ARGS "--allow-skip")
        endif()
        add_test(
            NAME qemu_smoke
            COMMAND
                "${Python3_EXECUTABLE}" "${CMAKE_CURRENT_SOURCE_DIR}/scripts/ci/run_qemu_smoke.py"
                ${QEMU_SMOKE_ARGS}
            WORKING_DIRECTORY "${CMAKE_CURRENT_SOURCE_DIR}"
        )
        set_tests_properties(qemu_smoke PROPERTIES TIMEOUT 45)
    endif()
endif()
