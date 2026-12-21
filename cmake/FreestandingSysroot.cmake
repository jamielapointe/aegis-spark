# cmake/FreestandingSysroot.cmake
# Materializes minimal ISO C23 declaration headers inside ${CMAKE_BINARY_DIR}
# for freestanding cross-compilation CI checks (qnx-aarch64-ci and macOS-hosted
# cross-linux-aarch64 static archive verification when a target libc sysroot is absent).

set(AEGIS_FREESTANDING_SYSROOT_DIR "${CMAKE_BINARY_DIR}/_freestanding_sysroot")
set(AEGIS_FREESTANDING_INCLUDE_DIR "${AEGIS_FREESTANDING_SYSROOT_DIR}/include")
file(
    MAKE_DIRECTORY
        "${AEGIS_FREESTANDING_INCLUDE_DIR}"
        "${AEGIS_FREESTANDING_SYSROOT_DIR}/usr/include"
)

set(CMAKE_SYSROOT "${AEGIS_FREESTANDING_SYSROOT_DIR}")
set(CMAKE_FIND_ROOT_PATH "${AEGIS_FREESTANDING_SYSROOT_DIR}")

file(
    WRITE "${AEGIS_FREESTANDING_INCLUDE_DIR}/stdio.h"
    "#pragma once\n"
    "#include <stddef.h>\n"
    "#ifdef __cplusplus\n"
    "extern \"C\" {\n"
    "#endif\n"
    "typedef struct _aegis_freestanding_file FILE;\n"
    "extern FILE* stdout;\n"
    "extern FILE* stderr;\n"
    "#ifndef EOF\n"
    "#define EOF (-1)\n"
    "#endif\n"
    "int fputs(const char* s, FILE* stream);\n"
    "int fflush(FILE* stream);\n"
    "int printf(const char* format, ...) __attribute__((format(printf, 1, 2)));\n"
    "int snprintf(char* s, size_t n, const char* format, ...) __attribute__((format(printf, 3, 4)));\n"
    "#ifdef __cplusplus\n"
    "}\n"
    "#endif\n"
)

file(
    WRITE "${AEGIS_FREESTANDING_INCLUDE_DIR}/stdlib.h"
    "#pragma once\n"
    "#include <stddef.h>\n"
    "#ifdef __cplusplus\n"
    "extern \"C\" {\n"
    "#endif\n"
    "void abort(void) __attribute__((noreturn));\n"
    "#ifdef __cplusplus\n"
    "}\n"
    "#endif\n"
)

file(
    WRITE "${AEGIS_FREESTANDING_INCLUDE_DIR}/math.h"
    "#pragma once\n"
    "#ifdef __cplusplus\n"
    "extern \"C\" {\n"
    "#endif\n"
    "#ifndef isfinite\n"
    "#define isfinite(x) __builtin_isfinite(x)\n"
    "#endif\n"
    "#ifndef isnan\n"
    "#define isnan(x) __builtin_isnan(x)\n"
    "#endif\n"
    "#ifndef isinf\n"
    "#define isinf(x) __builtin_isinf(x)\n"
    "#endif\n"
    "float fabsf(float x);\n"
    "double fabs(double x);\n"
    "#ifdef __cplusplus\n"
    "}\n"
    "#endif\n"
)

file(
    WRITE "${AEGIS_FREESTANDING_INCLUDE_DIR}/string.h"
    "#pragma once\n"
    "#include <stddef.h>\n"
    "#ifdef __cplusplus\n"
    "extern \"C\" {\n"
    "#endif\n"
    "void* memcpy(void* dst, const void* src, size_t n);\n"
    "void* memset(void* dst, int c, size_t n);\n"
    "int memcmp(const void* s1, const void* s2, size_t n);\n"
    "size_t strlen(const char* s);\n"
    "#ifdef __cplusplus\n"
    "}\n"
    "#endif\n"
)

file(
    WRITE "${AEGIS_FREESTANDING_INCLUDE_DIR}/assert.h"
    "#pragma once\n"
    "#ifndef assert\n"
    "#define assert(expr) ((void)0)\n"
    "#endif\n"
)

file(
    WRITE "${AEGIS_FREESTANDING_INCLUDE_DIR}/errno.h"
    "#pragma once\n"
    "#ifdef __cplusplus\n"
    "extern \"C\" {\n"
    "#endif\n"
    "extern int errno;\n"
    "#ifdef __cplusplus\n"
    "}\n"
    "#endif\n"
)
