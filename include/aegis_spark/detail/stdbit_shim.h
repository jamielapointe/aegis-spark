#pragma once

#include "aegis_spark/detail/abi_macros.h"

#if !defined(__cplusplus) && __has_include(<stdbit.h>)
#include <stdbit.h>  // IWYU pragma: export
#else

#ifdef __cplusplus
#include <climits>
extern "C" {
#else
#include <limits.h>
#endif

[[nodiscard]] static inline unsigned int stdc_leading_zeros_ui(unsigned int val)
    AEGIS_NOEXCEPT {
  if (val == 0U) {
    return AEGIS_STATIC_CAST(unsigned int, sizeof(unsigned int) * CHAR_BIT);
  }
  return AEGIS_STATIC_CAST(unsigned int, __builtin_clz(val));
}

[[nodiscard]] static inline unsigned int stdc_trailing_zeros_ui(
    unsigned int val) AEGIS_NOEXCEPT {
  if (val == 0U) {
    return AEGIS_STATIC_CAST(unsigned int, sizeof(unsigned int) * CHAR_BIT);
  }
  return AEGIS_STATIC_CAST(unsigned int, __builtin_ctz(val));
}

[[nodiscard]] static inline unsigned int stdc_count_ones_ui(unsigned int val)
    AEGIS_NOEXCEPT {
  return AEGIS_STATIC_CAST(unsigned int, __builtin_popcount(val));
}

#ifdef __cplusplus
}  // extern "C"
#endif

#endif
