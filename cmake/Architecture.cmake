# cmake/Architecture.cmake
# Normalizes target ISA family (X86_64, ARM64, RISCV64, GENERIC), exports
# TARGET_CACHE_LINE_BYTES (128 on ARM64, 64 on X86_64), and compile-probes
# SIMD extensions (AVX2+FMA, AVX-512, NEON, SVE) inside an isolated block scope.

include_guard(GLOBAL)

add_library(project_architecture INTERFACE)

option(ENABLE_NATIVE_OPTIMIZATION "Enable host -march=native when not cross-compiling" OFF)

block(SCOPE_FOR VARIABLES POLICIES DIAGNOSTICS)
    include(CheckCCompilerFlag)
    include(CheckCSourceCompiles)
    include(CMakePushCheckState)

    if(CMAKE_SYSTEM_PROCESSOR MATCHES "^(x86_64|amd64|AMD64)$")
        set(_arch_family "X86_64")
        set(_cache_line_bytes 64)
    elseif(CMAKE_SYSTEM_PROCESSOR MATCHES "^(aarch64|aarch64le|arm64|ARM64)$")
        set(_arch_family "ARM64")
        set(_cache_line_bytes 128)
    elseif(CMAKE_SYSTEM_PROCESSOR MATCHES "^riscv64")
        set(_arch_family "RISCV64")
        set(_cache_line_bytes 64)
    else()
        set(_arch_family "GENERIC")
        set(_cache_line_bytes 64)
    endif()

    target_compile_definitions(
        project_architecture
        INTERFACE
            "$<BUILD_INTERFACE:ARCH_FAMILY_${_arch_family}=1>"
            "$<BUILD_INTERFACE:TARGET_CACHE_LINE_BYTES=${_cache_line_bytes}>"
    )

    if(ENABLE_NATIVE_OPTIMIZATION AND NOT CMAKE_CROSSCOMPILING)
        check_c_compiler_flag("-march=native" _has_march_native)
        if(_has_march_native)
            target_compile_options(
                project_architecture
                INTERFACE "$<BUILD_INTERFACE:-march=native>"
            )
        else()
            message(WARNING "ENABLE_NATIVE_OPTIMIZATION requested but -march=native failed")
        endif()
    endif()

    if(_arch_family STREQUAL "X86_64")
        cmake_push_check_state(RESET)
        set(CMAKE_REQUIRED_FLAGS "-mavx2 -mfma")
        check_c_source_compiles(
            "
            #include <immintrin.h>
            int main(void) {
                __m256 a = _mm256_set1_ps(1.0F);
                __m256 b = _mm256_fmadd_ps(a, a, a);
                return (int)_mm256_cvtss_f32(b);
            }
            "
            _has_avx2_fma
        )
        cmake_pop_check_state()
        if(_has_avx2_fma)
            target_compile_definitions(
                project_architecture
                INTERFACE "$<BUILD_INTERFACE:HAVE_AVX2=1;HAVE_FMA=1>"
            )
        endif()

        cmake_push_check_state(RESET)
        set(CMAKE_REQUIRED_FLAGS "-mavx512f -mavx512vl -mavx512dq -mavx512bw")
        check_c_source_compiles(
            "
            #include <immintrin.h>
            int main(void) {
                __m512 a = _mm512_set1_ps(1.0F);
                __m512 b = _mm512_fmadd_ps(a, a, a);
                return (int)_mm512_cvtss_f32(b);
            }
            "
            _has_avx512
        )
        cmake_pop_check_state()
        if(_has_avx512)
            target_compile_definitions(
                project_architecture
                INTERFACE "$<BUILD_INTERFACE:HAVE_AVX512=1>"
            )
        endif()
    elseif(_arch_family STREQUAL "ARM64")
        cmake_push_check_state(RESET)
        check_c_source_compiles(
            "
            #include <arm_neon.h>
            int main(void) {
                float32x4_t a = vdupq_n_f32(1.0F);
                float32x4_t b = vaddq_f32(a, a);
                return (int)vgetq_lane_f32(b, 0);
            }
            "
            _has_neon
        )
        cmake_pop_check_state()
        if(_has_neon)
            target_compile_definitions(
                project_architecture
                INTERFACE "$<BUILD_INTERFACE:HAVE_NEON=1>"
            )
        endif()

        cmake_push_check_state(RESET)
        set(CMAKE_REQUIRED_FLAGS "-march=armv8-a+sve")
        check_c_source_compiles(
            "
            #include <arm_sve.h>
            int main(void) {
                svfloat32_t a = svdup_f32(1.0F);
                svfloat32_t b = svadd_f32_z(svptrue_b32(), a, a);
                return (int)svcntb() + (int)(svlen_f32(b) > 0);
            }
            "
            _has_sve
        )
        cmake_pop_check_state()
        if(_has_sve)
            target_compile_definitions(
                project_architecture
                INTERFACE "$<BUILD_INTERFACE:HAVE_SVE=1>"
            )
        endif()
    endif()
endblock()
