# cmake/ProjectOptions.cmake
# Encapsulates core build options, compiler launchers, output paths,
# validated linker selection (LLD), IPO/LTO, and C++ exceptions/RTTI controls.

include_guard(GLOBAL)

add_library(project_options INTERFACE)

# Prepend Pixi/Conda prefix when running inside an activated Pixi environment
# so presets inheriting `base` directly also resolve Pixi packages cleanly.
if(DEFINED ENV{CONDA_PREFIX} AND NOT "$ENV{CONDA_PREFIX}" STREQUAL "" AND NOT CMAKE_CROSSCOMPILING)
    list(PREPEND CMAKE_PREFIX_PATH "$ENV{CONDA_PREFIX}")
endif()

# Compiler launcher acceleration (ccache)
option(ENABLE_CCACHE "Enable ccache compiler caching" ON)
if(ENABLE_CCACHE AND NOT DEFINED CMAKE_C_COMPILER_LAUNCHER)
    find_program(CCACHE_PROGRAM ccache)
    if(CCACHE_PROGRAM)
        message(STATUS "Compiler launcher found: ${CCACHE_PROGRAM}")
        set(CMAKE_C_COMPILER_LAUNCHER "${CCACHE_PROGRAM}")
        set(CMAKE_CXX_COMPILER_LAUNCHER "${CCACHE_PROGRAM}")
    endif()
endif()

# Position Independent Code
set(CMAKE_POSITION_INDEPENDENT_CODE ON)

# Standardized out-of-source output directories
set(CMAKE_RUNTIME_OUTPUT_DIRECTORY "${CMAKE_BINARY_DIR}/bin")
set(CMAKE_LIBRARY_OUTPUT_DIRECTORY "${CMAKE_BINARY_DIR}/lib")
set(CMAKE_ARCHIVE_OUTPUT_DIRECTORY "${CMAKE_BINARY_DIR}/lib")

# Validated linker selection (CMAKE_LINKER_TYPE also governs try_compile())
if(NOT DEFINED CMAKE_LINKER_TYPE)
    block(SCOPE_FOR VARIABLES POLICIES DIAGNOSTICS)
        include(CheckLinkerFlag)
        if(CMAKE_SYSTEM_NAME STREQUAL "Linux" AND NOT CMAKE_CROSSCOMPILING)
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
if(ENABLE_IPO)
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
