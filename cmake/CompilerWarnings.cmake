# cmake/CompilerWarnings.cmake
# Encapsulates strict ISO C23 and ISO C++23 compiler warning flags across Clang,
# AppleClang, GNU, and QNX QCC using $<BUILD_INTERFACE:...> and language/compiler guards.

include_guard(GLOBAL)

add_library(project_warnings INTERFACE)

option(WARNINGS_AS_ERRORS "Treat compiler warnings as errors" ON)

block(SCOPE_FOR VARIABLES POLICIES DIAGNOSTICS)
    foreach(_lang IN ITEMS C CXX)
        if(
            DEFINED CMAKE_${_lang}_COMPILER_ID
            AND NOT CMAKE_${_lang}_COMPILER_ID MATCHES "^(Clang|AppleClang|GNU|QCC)$"
        )
            message(
                WARNING
                "Unrecognized ${_lang} compiler ID '${CMAKE_${_lang}_COMPILER_ID}'; skipping strict warning flags."
            )
        endif()
    endforeach()

    set(_common_warnings
        -Wall
        -Wextra
        -Wpedantic
        -Wconversion
        -Wsign-conversion
        -Wshadow
        -Wcast-align
        -Wcast-qual
        -Wunused
        -Wdouble-promotion
        -Wformat=2
        -Wformat-security
        -Wimplicit-fallthrough
        -Wundef
        -Wswitch-enum
        -Wvla
    )

    if(WARNINGS_AS_ERRORS)
        list(APPEND _common_warnings -Werror)
    endif()

    set(_clang_gnu_common_warnings -Wnull-dereference)

    set(_c_warnings
        -Wstrict-prototypes
        -Wmissing-prototypes
        -Wmissing-declarations
        -Wold-style-definition
        -Wbad-function-cast
        -Wwrite-strings
    )

    set(_clang_gnu_c_hardening -ftrivial-auto-var-init=zero)

    set(_cxx_warnings -Wnon-virtual-dtor -Wold-style-cast -Woverloaded-virtual)

    set(_gcc_warnings -Wmisleading-indentation -Wduplicated-cond -Wduplicated-branches -Wlogical-op)

    target_compile_options(
        project_warnings
        INTERFACE
            "$<BUILD_INTERFACE:$<$<AND:$<COMPILE_LANGUAGE:C>,$<C_COMPILER_ID:Clang,AppleClang,GNU,QCC>>:${_common_warnings};${_c_warnings}>>"
            "$<BUILD_INTERFACE:$<$<AND:$<COMPILE_LANGUAGE:C>,$<C_COMPILER_ID:Clang,AppleClang,GNU>>:${_clang_gnu_common_warnings};${_clang_gnu_c_hardening}>>"
            "$<BUILD_INTERFACE:$<$<AND:$<COMPILE_LANGUAGE:CXX>,$<CXX_COMPILER_ID:Clang,AppleClang,GNU,QCC>>:${_common_warnings};${_cxx_warnings}>>"
            "$<BUILD_INTERFACE:$<$<AND:$<COMPILE_LANGUAGE:CXX>,$<CXX_COMPILER_ID:Clang,AppleClang,GNU>>:${_clang_gnu_common_warnings}>>"
            "$<BUILD_INTERFACE:$<$<AND:$<COMPILE_LANGUAGE:C>,$<C_COMPILER_ID:GNU>>:${_gcc_warnings}>>"
            "$<BUILD_INTERFACE:$<$<AND:$<COMPILE_LANGUAGE:CXX>,$<CXX_COMPILER_ID:GNU>>:${_gcc_warnings}>>"
    )
endblock()
