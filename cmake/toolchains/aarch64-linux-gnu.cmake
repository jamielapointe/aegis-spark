# cmake/toolchains/aarch64-linux-gnu.cmake
# Cross-compilation toolchain for Linux aarch64 (NVIDIA IGX Thor / Orin) using
# LLVM Clang 23, LLD, auto-discovered Conda/Ubuntu sysroot + qemu-aarch64 emulator,
# and freestanding static-library verification fallback when cross libc is absent.

if(POLICY CMP0210)
    cmake_policy(SET CMP0210 NEW)
endif()

list(APPEND CMAKE_TRY_COMPILE_PLATFORM_VARIABLES AEGIS_LINUX_AARCH64_FREESTANDING_CHECK)

set(CMAKE_SYSTEM_NAME Linux)
set(CMAKE_SYSTEM_PROCESSOR aarch64)

set(CMAKE_C_COMPILER clang)
set(CMAKE_CXX_COMPILER clang++)
set(CMAKE_C_COMPILER_TARGET aarch64-linux-gnu)
set(CMAKE_CXX_COMPILER_TARGET aarch64-linux-gnu)

find_program(_aegis_llvm_ar NAMES llvm-ar NO_CMAKE_FIND_ROOT_PATH)
find_program(_aegis_llvm_ranlib NAMES llvm-ranlib NO_CMAKE_FIND_ROOT_PATH)
if(_aegis_llvm_ar)
    set(CMAKE_AR "${_aegis_llvm_ar}" CACHE FILEPATH "LLVM archiver for ELF aarch64")
endif()
if(_aegis_llvm_ranlib)
    set(CMAKE_RANLIB "${_aegis_llvm_ranlib}" CACHE FILEPATH "LLVM ranlib for ELF aarch64")
endif()

set(_aegis_cross_common_flags "--no-default-config")
set(_aegis_qemu_ld_prefix "")
set(_aegis_found_sysroot FALSE)

if(NOT AEGIS_LINUX_AARCH64_FREESTANDING_CHECK)
    if(DEFINED ENV{SYSROOT_AARCH64})
        if(EXISTS "$ENV{SYSROOT_AARCH64}")
            set(CMAKE_SYSROOT "$ENV{SYSROOT_AARCH64}")
            set(CMAKE_FIND_ROOT_PATH "$ENV{SYSROOT_AARCH64}")
            set(_aegis_qemu_ld_prefix "$ENV{SYSROOT_AARCH64}")
            set(_aegis_found_sysroot TRUE)
        endif()
    endif()

    if(NOT _aegis_found_sysroot AND DEFINED ENV{CONDA_PREFIX})
        if(EXISTS "$ENV{CONDA_PREFIX}/aarch64-conda-linux-gnu/sysroot/usr/include/stdlib.h")
            set(CMAKE_SYSROOT "$ENV{CONDA_PREFIX}/aarch64-conda-linux-gnu/sysroot")
            set(CMAKE_FIND_ROOT_PATH "$ENV{CONDA_PREFIX}/aarch64-conda-linux-gnu/sysroot")
            string(APPEND _aegis_cross_common_flags " --gcc-toolchain=$ENV{CONDA_PREFIX}")
            set(_aegis_qemu_ld_prefix "$ENV{CONDA_PREFIX}/aarch64-conda-linux-gnu/sysroot")
            set(_aegis_found_sysroot TRUE)
        endif()
    endif()

    if(NOT _aegis_found_sysroot AND EXISTS "/usr/aarch64-linux-gnu/include/stdlib.h")
        set(CMAKE_SYSROOT "/")
        set(CMAKE_FIND_ROOT_PATH "/usr/aarch64-linux-gnu")
        string(APPEND _aegis_cross_common_flags " --gcc-toolchain=/usr")
        set(_aegis_qemu_ld_prefix "/usr/aarch64-linux-gnu")
        set(_aegis_found_sysroot TRUE)
    endif()

    if(NOT _aegis_found_sysroot)
        set(AEGIS_LINUX_AARCH64_FREESTANDING_CHECK
            ON
            CACHE BOOL
            "Freestanding static-library verification when Linux aarch64 sysroot libc is absent"
            FORCE
        )
    endif()
endif()

if(DEFINED ENV{STAGING_PREFIX_AARCH64})
    set(CMAKE_STAGING_PREFIX "$ENV{STAGING_PREFIX_AARCH64}")
endif()

if(AEGIS_LINUX_AARCH64_FREESTANDING_CHECK)
    set(CMAKE_TRY_COMPILE_TARGET_TYPE STATIC_LIBRARY)
    set(AEGIS_FREESTANDING_CROSS_CHECK ON)
    include("${CMAKE_CURRENT_LIST_DIR}/../FreestandingSysroot.cmake")
    string(
        APPEND _aegis_cross_common_flags
        " -ffreestanding -isystem \"${AEGIS_FREESTANDING_INCLUDE_DIR}\""
    )
else()
    set(CMAKE_C_LINK_FLAGS "-fuse-ld=lld")
    set(CMAKE_CXX_LINK_FLAGS "-fuse-ld=lld")

    find_program(
        _qemu_aarch64
        NAMES qemu-aarch64 qemu-aarch64-static qemu-execve-aarch64
        NO_CMAKE_FIND_ROOT_PATH
    )
    if(_qemu_aarch64)
        if(NOT "${_aegis_qemu_ld_prefix}" STREQUAL "")
            set(CMAKE_CROSSCOMPILING_EMULATOR "${_qemu_aarch64};-L;${_aegis_qemu_ld_prefix}")
        else()
            set(CMAKE_CROSSCOMPILING_EMULATOR "${_qemu_aarch64}")
        endif()
    endif()
endif()

set(CMAKE_C_FLAGS_INIT "${_aegis_cross_common_flags}")
set(CMAKE_CXX_FLAGS_INIT "${_aegis_cross_common_flags}")

set(CMAKE_FIND_ROOT_PATH_MODE_PROGRAM NEVER)
set(CMAKE_FIND_ROOT_PATH_MODE_LIBRARY ONLY)
set(CMAKE_FIND_ROOT_PATH_MODE_INCLUDE ONLY)
set(CMAKE_FIND_ROOT_PATH_MODE_PACKAGE ONLY)
