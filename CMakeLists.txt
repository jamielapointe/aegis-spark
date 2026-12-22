cmake_minimum_required(VERSION 4.5)

# Deletion safety guard: ensure CCACHE_DIR resolves to an absolute path without `~`
# before project() compiler checks run.
set(_aegis_has_valid_ccache_dir FALSE)
if(DEFINED ENV{CCACHE_DIR})
    if(NOT "$ENV{CCACHE_DIR}" MATCHES "^~" AND IS_ABSOLUTE "$ENV{CCACHE_DIR}")
        set(_aegis_has_valid_ccache_dir TRUE)
    endif()
endif()
if(NOT _aegis_has_valid_ccache_dir)
    set(ENV{CCACHE_DIR} "${CMAKE_CURRENT_BINARY_DIR}/.ccache")
endif()
unset(_aegis_has_valid_ccache_dir)

project(
    AegisSpark
    VERSION 0.1.0
    COMPAT_VERSION 0.1.0
    SPDX_LICENSE "MIT"
    DESCRIPTION
        "Formally verified SPARK Ada 2022, ISO C23 & C++23 robotics safety platform (NVIDIA Halos pattern)"
    LANGUAGES C CXX
)

# Guard against in-source builds
if(PROJECT_SOURCE_DIR STREQUAL PROJECT_BINARY_DIR)
    message(
        FATAL_ERROR
        "In-source builds are forbidden. Configure using CMakePresets (e.g., `cmake --preset dev-debug`)."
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

# 4-Platform HAL Target Hardware Mode (host_sim, qemu_virt, igx_thor, qnx_aarch64)
set(AEGIS_TARGET_MODE
    "host_sim"
    CACHE STRING
    "Target hardware execution mode (host_sim, qemu_virt, igx_thor, qnx_aarch64)"
)
set_property(
    CACHE AEGIS_TARGET_MODE
    PROPERTY STRINGS "host_sim" "qemu_virt" "igx_thor" "qnx_aarch64"
)

include(GNUInstallDirs)
include(CTest)

list(APPEND CMAKE_MODULE_PATH "${CMAKE_CURRENT_SOURCE_DIR}/cmake")

block(SCOPE_FOR POLICIES DIAGNOSTICS)
    include(ProjectOptions)
    include(CompilerWarnings)
    include(Sanitizers)
    include(Architecture)
    include(Coverage)
endblock()

include(Dependencies)
include(SparkTargets)

# -----------------------------------------------------------------------------
# ISO C23 Leaf & SPSC Mailbox Libraries (FILE_SET HEADERS & SOURCES)
# -----------------------------------------------------------------------------
add_library(halos_c_logger STATIC)
add_library(AegisSpark::halos_c_logger ALIAS halos_c_logger)

target_compile_features(halos_c_logger PUBLIC c_std_23)
target_sources(
    halos_c_logger
    PUBLIC
        FILE_SET HEADERS
            BASE_DIRS "${CMAKE_CURRENT_SOURCE_DIR}/include"
            FILES
                "${CMAKE_CURRENT_SOURCE_DIR}/include/aegis_spark/detail/abi_macros.h"
                "${CMAKE_CURRENT_SOURCE_DIR}/include/aegis_spark/detail/stdbit_shim.h"
                "${CMAKE_CURRENT_SOURCE_DIR}/include/aegis_spark/halos_c_logger.h"
    PRIVATE
        FILE_SET sources
            TYPE SOURCES
            BASE_DIRS "${CMAKE_CURRENT_SOURCE_DIR}/src"
            FILES
                "${CMAKE_CURRENT_SOURCE_DIR}/src/aegis_spark_ffi.c"
                "${CMAKE_CURRENT_SOURCE_DIR}/src/halos_c_logger.c"
)
target_include_directories(
    halos_c_logger
    PUBLIC "$<BUILD_INTERFACE:${CMAKE_CURRENT_SOURCE_DIR}/src>"
)
target_link_libraries(
    halos_c_logger
    PRIVATE
        "$<BUILD_LOCAL_INTERFACE:project_options;project_warnings;project_sanitizers;project_architecture;project_coverage>"
)

add_library(halos_mailbox STATIC)
add_library(AegisSpark::halos_mailbox ALIAS halos_mailbox)

target_compile_features(halos_mailbox PUBLIC c_std_23)
target_sources(
    halos_mailbox
    PUBLIC
        FILE_SET HEADERS
            BASE_DIRS "${CMAKE_CURRENT_SOURCE_DIR}/include"
            FILES "${CMAKE_CURRENT_SOURCE_DIR}/include/aegis_spark/halos_mailbox.h"
    PRIVATE
        FILE_SET sources
            TYPE SOURCES
            BASE_DIRS "${CMAKE_CURRENT_SOURCE_DIR}/src"
            FILES "${CMAKE_CURRENT_SOURCE_DIR}/src/halos_mailbox.c"
)
target_include_directories(
    halos_mailbox
    PUBLIC "$<BUILD_INTERFACE:${CMAKE_CURRENT_SOURCE_DIR}/src>"
)
target_link_libraries(
    halos_mailbox
    PUBLIC halos_c_logger
    PRIVATE
        "$<BUILD_LOCAL_INTERFACE:project_options;project_warnings;project_sanitizers;project_architecture;project_coverage>"
)

if(TARGET AegisSpark::aegis_spark)
    target_compile_definitions(halos_mailbox PRIVATE AEGIS_HAS_SPARK_KERNEL=1)
    target_link_libraries(halos_mailbox PUBLIC "$<BUILD_LOCAL_INTERFACE:AegisSpark::aegis_spark>")
endif()

# -----------------------------------------------------------------------------
# Header-Only ISO C++23 RAII + std::expected Facade (AegisSpark::aegis_spark_cpp)
# -----------------------------------------------------------------------------
add_library(aegis_spark_cpp INTERFACE)
add_library(AegisSpark::aegis_spark_cpp ALIAS aegis_spark_cpp)

target_compile_features(aegis_spark_cpp INTERFACE cxx_std_23)
target_sources(
    aegis_spark_cpp
    INTERFACE
        FILE_SET HEADERS
            BASE_DIRS "${CMAKE_CURRENT_SOURCE_DIR}/include"
            FILES
                "${CMAKE_CURRENT_SOURCE_DIR}/include/aegis_spark/aegis_spark.h"
                "${CMAKE_CURRENT_SOURCE_DIR}/include/aegis_spark/aegis_spark.hpp"
)
target_include_directories(
    aegis_spark_cpp
    INTERFACE "$<BUILD_INTERFACE:${CMAKE_CURRENT_SOURCE_DIR}/src>"
)
target_link_libraries(
    aegis_spark_cpp
    INTERFACE
        halos_mailbox
        halos_c_logger
        "$<BUILD_LOCAL_INTERFACE:project_options;project_warnings;project_sanitizers;project_architecture;project_coverage>"
)

if(TARGET AegisSpark::aegis_spark)
    target_compile_definitions(
        aegis_spark_cpp
        INTERFACE "$<BUILD_INTERFACE:AEGIS_HAS_SPARK_KERNEL=1>"
    )
    target_link_libraries(
        aegis_spark_cpp
        INTERFACE "$<BUILD_LOCAL_INTERFACE:AegisSpark::aegis_spark>"
    )
endif()

if(AEGIS_FREESTANDING_CROSS_CHECK)
    set_target_properties(aegis_spark_cpp PROPERTIES VERIFY_INTERFACE_HEADER_SETS OFF)
endif()

# -----------------------------------------------------------------------------
# Out-of-Source Shared Library Packaging for Python ctypes FFI (Host Only)
# -----------------------------------------------------------------------------
if(
    NOT CMAKE_CROSSCOMPILING
    AND TARGET AegisSpark::aegis_spark
    AND AEGIS_TARGET_MODE STREQUAL "host_sim"
)
    file(
        CONFIGURE
        OUTPUT "${CMAKE_CURRENT_BINARY_DIR}/aegis_spark_shared_anchor.c"
        CONTENT "typedef int aegis_spark_shared_iso_c_anchor_t;\n"
        NEWLINE_STYLE LF
    )
    add_library(aegis_spark_shared SHARED "${CMAKE_CURRENT_BINARY_DIR}/aegis_spark_shared_anchor.c")
    add_library(AegisSpark::aegis_spark_shared ALIAS aegis_spark_shared)

    target_compile_features(aegis_spark_shared PUBLIC c_std_23)
    target_include_directories(
        aegis_spark_shared
        PUBLIC
            "$<BUILD_INTERFACE:${CMAKE_CURRENT_SOURCE_DIR}/include>"
            "$<BUILD_INTERFACE:${CMAKE_CURRENT_SOURCE_DIR}/src>"
            "$<INSTALL_INTERFACE:${CMAKE_INSTALL_INCLUDEDIR}>"
    )
    target_compile_definitions(aegis_spark_shared PRIVATE AEGIS_HAS_SPARK_KERNEL=1)
    target_link_libraries(
        aegis_spark_shared
        PRIVATE
            "$<BUILD_LOCAL_INTERFACE:$<LINK_LIBRARY:WHOLE_ARCHIVE,AegisSpark::aegis_spark>;$<LINK_LIBRARY:WHOLE_ARCHIVE,halos_mailbox>;$<LINK_LIBRARY:WHOLE_ARCHIVE,halos_c_logger>;${AEGIS_SPARK_RUNTIME_LIBS};${CMAKE_DL_LIBS};project_options;project_warnings;project_sanitizers;project_architecture;project_coverage>"
    )
    set_target_properties(
        aegis_spark_shared
        PROPERTIES
            OUTPUT_NAME "aegis_spark"
            LIBRARY_OUTPUT_DIRECTORY "${CMAKE_BINARY_DIR}/lib"
            SPDX_LICENSE "${PROJECT_SPDX_LICENSE}"
    )
endif()

# -----------------------------------------------------------------------------
# GA CPS (PACKAGE_INFO) & SPDX 3.0.1 JSON-LD SBOM Packaging (CMake 4.5+)
# -----------------------------------------------------------------------------
set(_aegis_export_targets halos_c_logger halos_mailbox aegis_spark_cpp)
set(_aegis_default_targets halos_mailbox halos_c_logger aegis_spark_cpp)

if(TARGET aegis_spark_shared)
    list(APPEND _aegis_export_targets aegis_spark_shared)
    list(PREPEND _aegis_default_targets aegis_spark_shared)
endif()

set_target_properties(${_aegis_export_targets} PROPERTIES SPDX_LICENSE "${PROJECT_SPDX_LICENSE}")

install(
    TARGETS ${_aegis_export_targets}
    EXPORT AegisSparkTargets
    ARCHIVE DESTINATION "${CMAKE_INSTALL_LIBDIR}"
    LIBRARY DESTINATION "${CMAKE_INSTALL_LIBDIR}"
    RUNTIME DESTINATION "${CMAKE_INSTALL_BINDIR}"
    FILE_SET HEADERS DESTINATION "${CMAKE_INSTALL_INCLUDEDIR}"
)

if(TARGET aegis_spark_core)
    install(FILES "${AEGIS_SPARK_LIB_ARCHIVE}" TYPE LIB BUILD_DEPENDS aegis_spark_core)
endif()

install(
    PACKAGE_INFO aegis_spark
    EXPORT AegisSparkTargets
    LOWER_CASE_FILE
    DEFAULT_TARGETS ${_aegis_default_targets}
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

include(Testing)
