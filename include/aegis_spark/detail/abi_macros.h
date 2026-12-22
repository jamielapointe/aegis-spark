#pragma once

#ifdef __cplusplus
#include <cstddef>
#include <cstdint>

#define AEGIS_RESTRICT __restrict
#define AEGIS_STATIC_ARRAY(n)
#define AEGIS_CONSTEXPR inline constexpr
#define AEGIS_NOEXCEPT noexcept
#define AEGIS_STATIC_CAST(type, expr) static_cast<type>(expr)
#else
#include <stddef.h>
#include <stdint.h>
#if __has_include(<stdckdint.h>)
#include <stdckdint.h>
#endif

#define AEGIS_RESTRICT restrict
#define AEGIS_STATIC_ARRAY(n) restrict static(n)
#define AEGIS_CONSTEXPR static constexpr
#define AEGIS_NOEXCEPT
#define AEGIS_STATIC_CAST(type, expr) ((type)(expr))
#endif

#ifdef __cplusplus
extern "C" {
#endif

// NOLINTBEGIN(bugprone-easily-swappable-parameters)
[[nodiscard]] static inline bool aegis_ckd_add_u64(
    uint64_t* AEGIS_RESTRICT out, uint64_t lhs, uint64_t rhs) AEGIS_NOEXCEPT {
  if (out == nullptr) {
    return true;
  }
#if !defined(__cplusplus) && __has_include(<stdckdint.h>)
  return ckd_add(out, lhs, rhs);
#else
  return __builtin_add_overflow(lhs, rhs, out);
#endif
}

[[nodiscard]] static inline bool aegis_ckd_sub_u64(
    uint64_t* AEGIS_RESTRICT out, uint64_t lhs, uint64_t rhs) AEGIS_NOEXCEPT {
  if (out == nullptr) {
    return true;
  }
#if !defined(__cplusplus) && __has_include(<stdckdint.h>)
  return ckd_sub(out, lhs, rhs);
#else
  return __builtin_sub_overflow(lhs, rhs, out);
#endif
}

[[nodiscard]] static inline bool aegis_ckd_mul_u64(
    uint64_t* AEGIS_RESTRICT out, uint64_t lhs, uint64_t rhs) AEGIS_NOEXCEPT {
  if (out == nullptr) {
    return true;
  }
#if !defined(__cplusplus) && __has_include(<stdckdint.h>)
  return ckd_mul(out, lhs, rhs);
#else
  return __builtin_mul_overflow(lhs, rhs, out);
#endif
}
// NOLINTEND(bugprone-easily-swappable-parameters)

#ifdef __cplusplus
}  // extern "C"
#endif
