# cmake/toolchains/qnx-aarch64.cmake
# Cross-compilation toolchain for QNX Neutrino RTOS 8.0 (aarch64le).
# Supports LLVM Clang 23 (--target=aarch64-unknown-nto-qnx8.0.0 / aarch64-nto-qnx8.0.0)
# and QNX SDP 8.0 qcc/q++ (-Vgcc_ntoaarch64le) when QNX_TARGET is defined, plus
# freestanding static EM_AARCH64 verification (-DAEGIS_QNX_FREESTANDING_CHECK=ON)
# when QNX SDP 8.0 is absent on CI runners.

if(POLICY CMP0210)
    cmake_policy(SET CMP0210 NEW)
endif()

list(APPEND CMAKE_TRY_COMPILE_PLATFORM_VARIABLES AEGIS_QNX_FREESTANDING_CHECK AEGIS_QNX_USE_QCC)

set(CMAKE_SYSTEM_NAME QNX)
set(CMAKE_SYSTEM_VERSION 8.0)
set(CMAKE_SYSTEM_PROCESSOR aarch64)

set(AEGIS_TARGET_MODE
    "qnx_aarch64"
    CACHE STRING
    "Target hardware execution mode (host_sim, qemu_virt, igx_thor, qnx_aarch64)"
)

set(_qnx_defs "-D_POSIX_C_SOURCE=200809L -D_QNX_SOURCE=1")

if(AEGIS_QNX_USE_QCC)
    if(NOT DEFINED ENV{QNX_HOST} OR NOT DEFINED ENV{QNX_TARGET})
        message(
            FATAL_ERROR
            "AEGIS_QNX_USE_QCC=ON requires QNX_HOST and QNX_TARGET (source qnxsdp-env.sh)."
        )
    endif()
    set(CMAKE_C_COMPILER "$ENV{QNX_HOST}/usr/bin/qcc")
    set(CMAKE_CXX_COMPILER "$ENV{QNX_HOST}/usr/bin/q++")
    set(CMAKE_C_COMPILER_TARGET "gcc_ntoaarch64le")
    set(CMAKE_CXX_COMPILER_TARGET "gcc_ntoaarch64le")
    set(CMAKE_SYSROOT "$ENV{QNX_TARGET}")
    set(CMAKE_FIND_ROOT_PATH "$ENV{QNX_TARGET}/aarch64le" "$ENV{QNX_TARGET}")
    set(CMAKE_C_FLAGS_INIT "${_qnx_defs}")
    set(CMAKE_CXX_FLAGS_INIT "${_qnx_defs}")
else()
    set(CMAKE_C_COMPILER clang)
    set(CMAKE_CXX_COMPILER clang++)

    find_program(_qnx_probe_clang NAMES clang NO_CMAKE_FIND_ROOT_PATH)
    set(_qnx_clang_triple "aarch64-nto-qnx8.0.0")
    if(_qnx_probe_clang)
        execute_process(
            COMMAND
                "${_qnx_probe_clang}" --no-default-config --target=aarch64-unknown-nto-qnx8.0.0 -E
                -x c /dev/null
            RESULT_VARIABLE _qnx_4part_rc
            OUTPUT_QUIET
            ERROR_QUIET
        )
        if(_qnx_4part_rc EQUAL 0)
            set(_qnx_clang_triple "aarch64-unknown-nto-qnx8.0.0")
        endif()
    endif()

    set(CMAKE_C_COMPILER_TARGET "${_qnx_clang_triple}")
    set(CMAKE_CXX_COMPILER_TARGET "${_qnx_clang_triple}")

    find_program(_aegis_llvm_ar NAMES llvm-ar NO_CMAKE_FIND_ROOT_PATH)
    find_program(_aegis_llvm_ranlib NAMES llvm-ranlib NO_CMAKE_FIND_ROOT_PATH)
    if(_aegis_llvm_ar)
        set(CMAKE_AR "${_aegis_llvm_ar}" CACHE FILEPATH "LLVM archiver for QNX ELF aarch64")
    endif()
    if(_aegis_llvm_ranlib)
        set(CMAKE_RANLIB "${_aegis_llvm_ranlib}" CACHE FILEPATH "LLVM ranlib for QNX ELF aarch64")
    endif()

    set(_qnx_clang_flags "--no-default-config -D__QNX__=800 -D__QNXNTO__=1 ${_qnx_defs}")
    set(_qnx_has_target FALSE)
    if(DEFINED ENV{QNX_TARGET})
        if(NOT "$ENV{QNX_TARGET}" STREQUAL "")
            set(_qnx_has_target TRUE)
        endif()
    endif()

    if(AEGIS_QNX_FREESTANDING_CHECK)
        set(CMAKE_TRY_COMPILE_TARGET_TYPE STATIC_LIBRARY)
        set(AEGIS_FREESTANDING_CROSS_CHECK ON)
        include("${CMAKE_CURRENT_LIST_DIR}/../FreestandingSysroot.cmake")
        string(
            APPEND _qnx_clang_flags
            " -ffreestanding -isystem \"${AEGIS_FREESTANDING_INCLUDE_DIR}\""
        )
    elseif(_qnx_has_target)
        set(CMAKE_SYSROOT "$ENV{QNX_TARGET}/aarch64le")
        set(CMAKE_FIND_ROOT_PATH "$ENV{QNX_TARGET}/aarch64le" "$ENV{QNX_TARGET}")
        string(APPEND _qnx_clang_flags " -isystem \"$ENV{QNX_TARGET}/usr/include\"")
        set(CMAKE_C_LINK_FLAGS "-fuse-ld=lld")
        set(CMAKE_CXX_LINK_FLAGS "-fuse-ld=lld")
    else()
        message(
            FATAL_ERROR
            "QNX_TARGET is not defined. Source QNX SDP 8.0 qnxsdp-env.sh for hosted QNX builds, "
            "or configure with preset 'qnx-aarch64-ci' (-DAEGIS_QNX_FREESTANDING_CHECK=ON)."
        )
    endif()

    set(CMAKE_C_FLAGS_INIT "${_qnx_clang_flags}")
    set(CMAKE_CXX_FLAGS_INIT "${_qnx_clang_flags}")
endif()

set(CMAKE_FIND_ROOT_PATH_MODE_PROGRAM NEVER)
set(CMAKE_FIND_ROOT_PATH_MODE_LIBRARY ONLY)
set(CMAKE_FIND_ROOT_PATH_MODE_INCLUDE ONLY)
set(CMAKE_FIND_ROOT_PATH_MODE_PACKAGE ONLY)
