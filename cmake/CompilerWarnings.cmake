# cmake/CompilerWarnings.cmake
# Encapsulates strict ISO C23 and ISO C++23 compiler warning flags
# using $<BUILD_INTERFACE:...> and per-language generator expressions.

include_guard(GLOBAL)

add_library(project_warnings INTERFACE)

option(WARNINGS_AS_ERRORS "Treat compiler warnings as errors" ON)

block(SCOPE_FOR VARIABLES POLICIES DIAGNOSTICS)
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
        -Wnull-dereference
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

    set(_c_warnings
        -Wstrict-prototypes
        -Wmissing-prototypes
        -Wmissing-declarations
        -Wold-style-definition
        -Wbad-function-cast
        -Wwrite-strings
        -ftrivial-auto-var-init=zero
    )

    set(_cxx_warnings -Wnon-virtual-dtor -Wold-style-cast -Woverloaded-virtual)

    set(_gcc_warnings -Wmisleading-indentation -Wduplicated-cond -Wduplicated-branches -Wlogical-op)

    target_compile_options(
        project_warnings
        INTERFACE
            "$<BUILD_INTERFACE:${_common_warnings}>"
            "$<BUILD_INTERFACE:$<$<COMPILE_LANGUAGE:C>:${_c_warnings}>>"
            "$<BUILD_INTERFACE:$<$<COMPILE_LANGUAGE:CXX>:${_cxx_warnings}>>"
            "$<BUILD_INTERFACE:$<$<AND:$<COMPILE_LANGUAGE:C>,$<C_COMPILER_ID:GNU>>:${_gcc_warnings}>>"
            "$<BUILD_INTERFACE:$<$<AND:$<COMPILE_LANGUAGE:CXX>,$<CXX_COMPILER_ID:GNU>>:${_gcc_warnings}>>"
    )
endblock()
