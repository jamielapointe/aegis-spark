#if defined(__STDC_HOSTED__) && (__STDC_HOSTED__ == 1) &&             \
    (defined(__QNX__) || defined(__QNXNTO__) || defined(__linux__) || \
     defined(__APPLE__) || defined(__unix__)) &&                      \
    __has_include(<stdlib.h>)
#define AEGIS_ZFP_HAS_HOSTED_ABORT 1
#include <stdlib.h>  // IWYU pragma: keep
#else
#define AEGIS_ZFP_HAS_HOSTED_ABORT 0
#endif

#if defined(__GNUC__) || defined(__clang__)
#define AEGIS_ZFP_WEAK __attribute__((weak))
#else
#define AEGIS_ZFP_WEAK
#endif

// Freestanding / cross-target GNAT Zero-Footprint (ZFP) last-chance fault hook
// used when linking gnat_aarch64_elf ZFP libaegis_spark.a into QNX Neutrino or
// cross-Linux targets. Marked weak so full GNAT runtimes or board-specific
// bare-metal handlers override cleanly without duplicate symbol collisions.
// NOLINTBEGIN(bugprone-reserved-identifier,cert-dcl37-c,misc-use-internal-linkage,readability-identifier-naming)
[[noreturn]] AEGIS_ZFP_WEAK void __gnat_last_chance_handler(const char* msg,
                                                            int line);

[[noreturn]] AEGIS_ZFP_WEAK void __gnat_last_chance_handler(
    [[maybe_unused]] const char* msg, [[maybe_unused]] int line) {
  (void)msg;
  (void)line;
#if AEGIS_ZFP_HAS_HOSTED_ABORT
  abort();  // NOLINT(misc-include-cleaner)
#else
  for (;;) {
#ifdef __aarch64__
    __asm__ volatile("wfe");
#endif
  }
#endif
}
// NOLINTEND(bugprone-reserved-identifier,cert-dcl37-c,misc-use-internal-linkage,readability-identifier-naming)
