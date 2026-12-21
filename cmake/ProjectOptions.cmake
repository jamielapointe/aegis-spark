# cmake/ProjectOptions.cmake
# Encapsulates core build options, <stdbit.h> availability probing, compiler launchers,
# out-of-source output paths, validated linker selection, IPO/LTO, C++ exceptions/RTTI
# controls, and optional CMake 4.5 build instrumentation.

include_guard(GLOBAL)

add_library(project_options INTERFACE)

# Prepend Pixi/Conda prefix when running natively inside an activated Pixi environment
# so non-cross presets inheriting `base` directly also resolve Pixi packages cleanly.
if(DEFINED ENV{CONDA_PREFIX} AND NOT CMAKE_CROSSCOMPILING)
    if(NOT "$ENV{CONDA_PREFIX}" STREQUAL "")
        list(PREPEND CMAKE_PREFIX_PATH "$ENV{CONDA_PREFIX}")
    endif()
endif()

# Probe ISO C23 <stdbit.h> availability (present on glibc 2.39+, shimmed on macOS/QNX)
block(SCOPE_FOR VARIABLES POLICIES DIAGNOSTICS PROPAGATE AEGIS_HAVE_STDBIT_H)
    include(CheckIncludeFile)
    check_include_file("stdbit.h" AEGIS_HAVE_STDBIT_H)
endblock()

if(AEGIS_HAVE_STDBIT_H)
    target_compile_definitions(project_options INTERFACE "$<BUILD_INTERFACE:AEGIS_HAVE_STDBIT_H=1>")
endif()

# Compiler launcher acceleration (ccache)
option(ENABLE_CCACHE "Enable ccache compiler caching" ON)
if(ENABLE_CCACHE AND NOT DEFINED CMAKE_C_COMPILER_LAUNCHER)
    find_program(CCACHE_PROGRAM ccache NO_CMAKE_FIND_ROOT_PATH)
    if(CCACHE_PROGRAM)
        message(STATUS "Compiler launcher found: ${CCACHE_PROGRAM}")
        set(CMAKE_C_COMPILER_LAUNCHER "${CCACHE_PROGRAM}")
        set(CMAKE_CXX_COMPILER_LAUNCHER "${CCACHE_PROGRAM}")
    endif()
endif()

# Optional inline clang-tidy integration
option(ENABLE_CLANG_TIDY "Enable clang-tidy static analysis during compilation" OFF)
if(ENABLE_CLANG_TIDY)
    find_program(CLANG_TIDY_PROGRAM clang-tidy NO_CMAKE_FIND_ROOT_PATH)
    if(CLANG_TIDY_PROGRAM)
        set(CMAKE_C_CLANG_TIDY "${CLANG_TIDY_PROGRAM}")
        set(CMAKE_CXX_CLANG_TIDY "${CLANG_TIDY_PROGRAM}")
    else()
        message(WARNING "ENABLE_CLANG_TIDY is ON but clang-tidy was not found")
    endif()
endif()

# Optional CMake 4.5 build instrumentation
option(ENABLE_BUILD_INSTRUMENTATION "Enable CMake 4.5 build telemetry and trace export" OFF)
if(ENABLE_BUILD_INSTRUMENTATION)
    cmake_instrumentation(
        API_VERSION 1
        DATA_VERSION 1.2
        HOOKS postGenerate postCMakeBuild postCMakeInstall postCMakeWorkflow postCTest
        OPTIONS
            staticSystemInformation
            dynamicSystemInformation
            captureOutput
            compileTrace
            processMetrics
            trace
        CUSTOM_CONTENT project_preset STRING "${CMAKE_BUILD_TYPE}"
    )
endif()

# Position Independent Code
set(CMAKE_POSITION_INDEPENDENT_CODE ON)

# Standardized out-of-source output directories
set(CMAKE_RUNTIME_OUTPUT_DIRECTORY "${CMAKE_BINARY_DIR}/bin")
set(CMAKE_LIBRARY_OUTPUT_DIRECTORY "${CMAKE_BINARY_DIR}/lib")
set(CMAKE_ARCHIVE_OUTPUT_DIRECTORY "${CMAKE_BINARY_DIR}/lib")

# Validated linker selection on native host builds
if(NOT DEFINED CMAKE_LINKER_TYPE AND NOT CMAKE_CROSSCOMPILING)
    block(SCOPE_FOR VARIABLES POLICIES DIAGNOSTICS)
        include(CheckLinkerFlag)
        if(CMAKE_SYSTEM_NAME STREQUAL "Linux")
            check_linker_flag(CXX "-fuse-ld=lld" _has_lld_linker)
            if(_has_lld_linker)
                set(CMAKE_LINKER_TYPE "LLD" CACHE STRING "CMake linker type")
                message(STATUS "Defaulting linker to LLD")
            else()
                check_linker_flag(CXX "-fuse-ld=mold" _has_mold_linker)
                if(_has_mold_linker)
                    set(CMAKE_LINKER_TYPE "MOLD" CACHE STRING "CMake linker type")
                    message(STATUS "Defaulting linker to MOLD")
                endif()
            endif()
        elseif(APPLE)
            set(CMAKE_LINKER_TYPE "SYSTEM" CACHE STRING "CMake linker type")
        endif()
    endblock()
endif()

# Interprocedural Optimization (IPO / LTO)
option(ENABLE_IPO "Enable Interprocedural Optimization (LTO)" OFF)
if(ENABLE_IPO AND NOT CMAKE_TRY_COMPILE_TARGET_TYPE STREQUAL "STATIC_LIBRARY")
    block(SCOPE_FOR VARIABLES POLICIES DIAGNOSTICS PROPAGATE CMAKE_INTERPROCEDURAL_OPTIMIZATION)
        include(CheckIPOSupported)
        check_ipo_supported(RESULT _ipo_supported OUTPUT _ipo_error)
        if(_ipo_supported)
            set(CMAKE_INTERPROCEDURAL_OPTIMIZATION ON)
            message(STATUS "Interprocedural Optimization (IPO/LTO) enabled")
        else()
            message(WARNING "IPO requested but not supported: ${_ipo_error}")
        endif()
    endblock()
endif()

# C++23 exceptions and RTTI controls (default OFF per /cpp-pro & /cmake-pro)
option(ENABLE_EXCEPTIONS "Enable C++ exceptions" OFF)
option(ENABLE_RTTI "Enable C++ RTTI" OFF)

if(NOT ENABLE_EXCEPTIONS)
    target_compile_options(
        project_options
        INTERFACE "$<BUILD_INTERFACE:$<$<COMPILE_LANGUAGE:CXX>:-fno-exceptions>>"
    )
endif()

if(NOT ENABLE_RTTI)
    target_compile_options(
        project_options
        INTERFACE "$<BUILD_INTERFACE:$<$<COMPILE_LANGUAGE:CXX>:-fno-rtti>>"
    )
endif()

target_compile_definitions(
    project_options
    INTERFACE "$<BUILD_INTERFACE:$<$<NOT:$<CONFIG:Debug>>:NDEBUG>>"
)
