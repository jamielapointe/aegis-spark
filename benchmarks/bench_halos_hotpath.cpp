#include <cstddef>
#include <cstdint>
#include <span>

#include "aegis_spark/aegis_spark.h"
#include "aegis_spark/aegis_spark.hpp"
#include "aegis_spark/halos_mailbox.h"

#if __has_include(<benchmark/benchmark.h>)
#include <benchmark/benchmark.h>
#else
// Minimal syntax-check shim used only when standalone clang++ -fsyntax-only is
// invoked in an environment without Google Benchmark headers installed.
// NOLINTBEGIN
namespace benchmark {

class State {
 public:
  struct Iterator {
    size_t remaining{};
    Iterator& operator++() noexcept {
      --remaining;
      return *this;
    }
    [[nodiscard]] size_t operator*() const noexcept { return remaining; }
    [[nodiscard]] bool operator!=(const Iterator& other) const noexcept {
      return remaining != other.remaining;
    }
  };

  [[nodiscard]] Iterator begin() noexcept { return Iterator{1uz}; }
  [[nodiscard]] static Iterator end() noexcept { return Iterator{0uz}; }
  [[nodiscard]] int64_t iterations() const noexcept { return 1; }
  void SetItemsProcessed(int64_t items) noexcept { (void)items; }
  void SetBytesProcessed(int64_t bytes) noexcept { (void)bytes; }
};

template <typename T>
inline void DoNotOptimize(const T& value) noexcept {
  __asm__ volatile("" : : "r,m"(value) : "memory");
}

inline void ClobberMemory() noexcept {
  __asm__ volatile("" : : : "memory");
}

inline void Initialize(int* argc, char** argv) noexcept {
  (void)argc;
  (void)argv;
}

[[nodiscard]] inline bool ReportUnrecognizedArguments(int argc,
                                                      char** argv) noexcept {
  (void)argc;
  (void)argv;
  return false;
}

inline size_t RunSpecifiedBenchmarks() noexcept {
  return 0uz;
}
inline void Shutdown() noexcept {
}

struct BenchmarkRegistration {
  explicit BenchmarkRegistration(void (*fn)(State&)) noexcept { (void)fn; }
};

}  // namespace benchmark

#define BENCHMARK(fn)                                              \
  [[maybe_unused]] static const ::benchmark::BenchmarkRegistration \
      kBenchReg##fn {                                              \
    &(fn)                                                          \
  }
// NOLINTEND
#endif

namespace {

void BmComposedSafetyGateIntercept(benchmark::State& state) {
  uint64_t now_ns = 1'000'000ULL;
  aegis_spark::ComposedSafetyGate gate{now_ns};
  auto activated = gate.Activate();
  benchmark::DoNotOptimize(activated);

  const aegis_spark::DofArray pos{0.25F, -0.25F, 0.15F, 0.05F, -0.10F, 0.20F};
  const aegis_spark::DofArray vel{1.20F, -1.20F, 0.80F, 0.40F, -0.60F, 0.90F};
  const aegis_spark::DofArray trq{4.50F, -4.50F, 2.25F, 1.10F, -1.75F, 3.00F};

  for (auto _ : state) {
    (void)_;
    // Advance by 1.0 ms (1 kHz control tick inside [0.5 ms, 5.0 ms] window)
    now_ns += 1'000'000ULL;
    auto res = gate.Intercept(now_ns, std::span{pos}, std::span{vel},
                              std::span{trq}, now_ns);
    benchmark::DoNotOptimize(res);
    benchmark::ClobberMemory();
  }

  state.SetItemsProcessed(state.iterations());
}
BENCHMARK(BmComposedSafetyGateIntercept);

void BmKinematicsGateIntercept(benchmark::State& state) {
  aegis_spark::KinematicsGate gate{};
  auto activated = gate.Activate();
  benchmark::DoNotOptimize(activated);

  const aegis_spark::DofArray pos{0.20F, -0.20F, 0.10F, 0.00F, 0.15F, -0.15F};
  const aegis_spark::DofArray vel{1.00F, -1.00F, 0.50F, 0.25F, 0.75F, -0.75F};
  const aegis_spark::DofArray trq{5.00F, -5.00F, 2.50F, 1.25F, 3.00F, -3.00F};
  uint64_t now_ns = 1'000'000ULL;

  for (auto _ : state) {
    (void)_;
    now_ns += 1'000'000ULL;
    auto res =
        gate.Intercept(now_ns, std::span{pos}, std::span{vel}, std::span{trq});
    benchmark::DoNotOptimize(res);
    benchmark::ClobberMemory();
  }

  state.SetItemsProcessed(state.iterations());
}
BENCHMARK(BmKinematicsGateIntercept);

void BmMailboxChannelPushPopRoundTrip(benchmark::State& state) {
  aegis_spark::MailboxChannel mailbox{1U};
  halos_trajectory_payload payload{};
  for (size_t i = 0uz; i < aegis_spark::kDofCount; ++i) {
    payload.position_rad[i] = 0.25F;
    payload.velocity_rad_s[i] = 1.50F;
    payload.torque_nm[i] = 4.00F;
    payload.acceleration_rad_s2[i] = 0.75F;
  }

  uint64_t now_ns = 1'000'000ULL;
  for (auto _ : state) {
    (void)_;
    now_ns += 1'000ULL;
    auto push_res =
        mailbox.TryPush(HALOS_MSG_KINEMATIC_CMD, 0U, now_ns, payload);
    benchmark::DoNotOptimize(push_res);

    auto pop_res = mailbox.TryPop(now_ns + 100ULL);
    benchmark::DoNotOptimize(pop_res);
    benchmark::ClobberMemory();
  }

  state.SetItemsProcessed(state.iterations());
  state.SetBytesProcessed(state.iterations() *
                          static_cast<int64_t>(sizeof(halos_mailbox_msg)));
}
BENCHMARK(BmMailboxChannelPushPopRoundTrip);

void BmMailboxChannelBatch16Burst(benchmark::State& state) {
  aegis_spark::MailboxChannel mailbox{2U};
  halos_trajectory_payload payload{};
  for (size_t i = 0uz; i < aegis_spark::kDofCount; ++i) {
    payload.position_rad[i] = 0.10F;
    payload.velocity_rad_s[i] = 2.00F;
    payload.torque_nm[i] = 6.00F;
    payload.acceleration_rad_s2[i] = 1.00F;
  }

  uint64_t now_ns = 1'000'000ULL;
  for (auto _ : state) {
    (void)_;
    for (size_t slot = 0uz; slot < aegis_spark::kMailboxCapacity; ++slot) {
      now_ns += 1'000ULL;
      auto push_res =
          mailbox.TryPush(HALOS_MSG_KINEMATIC_CMD, 0U, now_ns, payload);
      benchmark::DoNotOptimize(push_res);
    }
    for (size_t slot = 0uz; slot < aegis_spark::kMailboxCapacity; ++slot) {
      auto pop_res = mailbox.TryPop(now_ns + 500ULL);
      benchmark::DoNotOptimize(pop_res);
    }
    benchmark::ClobberMemory();
  }

  state.SetItemsProcessed(state.iterations() *
                          static_cast<int64_t>(aegis_spark::kMailboxCapacity));
  state.SetBytesProcessed(state.iterations() *
                          static_cast<int64_t>(aegis_spark::kMailboxCapacity *
                                               sizeof(halos_mailbox_msg)));
}
BENCHMARK(BmMailboxChannelBatch16Burst);

}  // namespace

int main(int argc, char** argv) {
  aegis_spark::RuntimeGuard::EnsureInitialized();
  benchmark::Initialize(&argc, argv);
  if (benchmark::ReportUnrecognizedArguments(argc, argv)) {
    return 1;
  }
  (void)benchmark::RunSpecifiedBenchmarks();
  benchmark::Shutdown();
  return 0;
}
