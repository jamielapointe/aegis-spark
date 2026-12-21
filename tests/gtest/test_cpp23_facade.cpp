#include <gtest/gtest.h>

#include <array>
#include <bit>
#include <cstddef>
#include <cstdint>
#include <expected>
#include <latch>
#include <limits>
#include <span>
#include <string_view>
#include <thread>

#include "aegis_spark/aegis_spark.h"
#include "aegis_spark/aegis_spark.hpp"
#include "aegis_spark/halos_c_logger.h"
#include "aegis_spark/halos_mailbox.h"

namespace {

TEST(Cpp23FacadeTest, RuntimeGuardIsIdempotentAndThreadSafe) {
  std::latch start_gate{4};
  std::array<std::jthread, 4> workers;
  for (std::jthread& worker : workers) {
    worker = std::jthread([&start_gate] {
      start_gate.arrive_and_wait();
      const aegis_spark::RuntimeGuard guard{};
      (void)guard;
    });
  }
  for (std::jthread& worker : workers) {
    worker.join();
  }

  EXPECT_TRUE(aegis_spark::RuntimeGuard::IsInitialized());
  EXPECT_EQ(aegis_spark::RuntimeGuard::Version(), std::string_view{"0.1.0"});
}

TEST(Cpp23FacadeTest, WatchdogExpectedNominalAndErrorPaths) {
  aegis_spark::Watchdog wd{};
  EXPECT_EQ(wd.State(), WD_DISABLED);

  // Invalid config (min >= max) returns std::unexpected(WD_ERR_INVALID_CONFIG)
  const auto bad_arm = wd.Arm(5'000'000ULL, 500'000ULL, 1'000'000ULL);
  ASSERT_FALSE(bad_arm.has_value());
  EXPECT_EQ(bad_arm.error(), WD_ERR_INVALID_CONFIG);

  // Valid arm + nominal pet + deadline check via monadic chaining (no .value())
  const auto ok_chain =
      wd.Arm(500'000ULL, 5'000'000ULL, 1'000'000ULL)
          .and_then([&wd] { return wd.CheckDeadline(2'000'000ULL); })
          .and_then([&wd] { return wd.Pet(2'000'000ULL); });
  EXPECT_TRUE(ok_chain.has_value());
  EXPECT_EQ(wd.PetCount(), 1ULL);
  EXPECT_EQ(wd.LastPetNs(), 2'000'000ULL);

  // Early pet error + authenticated reset
  const auto early_pet = wd.Pet(2'100'000ULL);
  ASSERT_FALSE(early_pet.has_value());
  EXPECT_EQ(early_pet.error(), WD_ERR_TOO_EARLY);
  EXPECT_EQ(wd.State(), WD_FAULT_EARLY);

  const auto bad_reset = wd.Reset(0U, 3'000'000ULL);
  ASSERT_FALSE(bad_reset.has_value());
  EXPECT_EQ(bad_reset.error(), WD_ERR_INVALID_KEY);

  const auto good_reset =
      wd.Reset(aegis_spark::kWatchdogResetMagic, 3'000'000ULL);
  EXPECT_TRUE(good_reset.has_value());
  EXPECT_EQ(wd.State(), WD_ARMED);
}

TEST(Cpp23FacadeTest, SafetyHsmTransitionsAndReset) {
  aegis_spark::SafetyHsm hsm{};
  EXPECT_EQ(hsm.State(), HALOS_HSM_BOOT);

  const auto illegal = hsm.ProcessEvent(HALOS_EVENT_RECOVER_NOMINAL);
  ASSERT_FALSE(illegal.has_value());
  EXPECT_EQ(illegal.error(), HALOS_HSM_ERR_INVALID_TRANSITION);

  const auto active = hsm.ProcessEvent(HALOS_EVENT_SELF_TEST_PASSED);
  ASSERT_TRUE(active.has_value());
  EXPECT_EQ(*active, HALOS_HSM_ACTIVE);

  const auto degraded = hsm.ProcessEvent(HALOS_EVENT_DEGRADE_REQUESTED);
  ASSERT_TRUE(degraded.has_value());
  EXPECT_EQ(*degraded, HALOS_HSM_DEGRADED);

  const auto faulted =
      hsm.ProcessEvent(HALOS_EVENT_FAULT_DETECTED, HALOS_FAULT_KINEMATIC_JERK);
  ASSERT_TRUE(faulted.has_value());
  EXPECT_EQ(*faulted, HALOS_HSM_FAULT_ESTOP);
  EXPECT_EQ(hsm.LastFaultCode(), HALOS_FAULT_KINEMATIC_JERK);

  const auto reset_ok = hsm.TriggerReset(aegis_spark::kHsmResetMagic);
  ASSERT_TRUE(reset_ok.has_value());
  EXPECT_EQ(*reset_ok, HALOS_HSM_BOOT);
  EXPECT_EQ(hsm.TransitionCount(), 4ULL);
}

TEST(Cpp23FacadeTest, JointTorqueGateDistinguishes600NmFromNan) {
  const aegis_spark::DofArray limits{500.0F, 500.0F, 500.0F,
                                     500.0F, 500.0F, 500.0F};
  aegis_spark::JointTorqueGate gate{std::span{limits}};

  const aegis_spark::DofArray nominal{12.0F, -12.0F, 5.0F, -5.0F, 1.0F, 0.0F};
  const auto ok_res =
      gate.Intercept(1'000'000ULL, std::span{nominal}, 2'000'000ULL);
  ASSERT_TRUE(ok_res.has_value());
  EXPECT_FLOAT_EQ((*ok_res)[0], 12.0F);

  // Finite 600.0F > 500.0F hardware limit -> HALOS_ERR_TORQUE_LIMIT_EXCEEDED
  const aegis_spark::DofArray finite_oor{600.0F, 0.0F, 0.0F, 0.0F, 0.0F, 0.0F};
  const auto oor_res =
      gate.Intercept(2'000'000ULL, std::span{finite_oor}, 2'500'000ULL);
  ASSERT_FALSE(oor_res.has_value());
  EXPECT_EQ(oor_res.error(), HALOS_ERR_TORQUE_LIMIT_EXCEEDED);
  EXPECT_EQ(gate.State(), HALOS_STATE_FAULT_ESTOP);

  // Reset to ACTIVE and verify NaN -> HALOS_ERR_NON_FINITE_INPUT
  gate.SetState(HALOS_STATE_ACTIVE);
  const aegis_spark::DofArray nan_cmd{
      0.0F, std::numeric_limits<float>::quiet_NaN(), 0.0F, 0.0F, 0.0F, 0.0F};
  const auto nan_res =
      gate.Intercept(3'000'000ULL, std::span{nan_cmd}, 3'500'000ULL);
  ASSERT_FALSE(nan_res.has_value());
  EXPECT_EQ(nan_res.error(), HALOS_ERR_NON_FINITE_INPUT);
  EXPECT_EQ(gate.State(), HALOS_STATE_FAULT_ESTOP);
}

TEST(Cpp23FacadeTest, KinematicsAndComposedSafetyGateExpectedPaths) {
  aegis_spark::KinematicsGate kin_gate{};
  ASSERT_TRUE(kin_gate.Activate().has_value());

  const aegis_spark::DofArray pos{0.2F, -0.2F, 0.1F, 0.0F, 0.3F, -0.3F};
  const aegis_spark::DofArray vel{1.5F, -1.5F, 0.5F, 0.0F, 2.0F, -2.0F};
  const aegis_spark::DofArray trq{8.0F, -8.0F, 4.0F, 1.0F, 3.0F, -3.0F};

  const auto kin_ok = kin_gate.Intercept(1'000'000ULL, std::span{pos},
                                         std::span{vel}, std::span{trq});
  ASSERT_TRUE(kin_ok.has_value());
  EXPECT_FLOAT_EQ(kin_ok->torque_nm[0], 8.0F);
  EXPECT_FLOAT_EQ(kin_ok->velocity_rad_s[4], 2.0F);

  // Finite 600.0F torque on KinematicsGate -> HALOS_FAULT_KINEMATIC_TORQUE
  const aegis_spark::DofArray oor_trq{600.0F, 0.0F, 0.0F, 0.0F, 0.0F, 0.0F};
  const auto kin_oor = kin_gate.Intercept(2'000'000ULL, std::span{pos},
                                          std::span{vel}, std::span{oor_trq});
  ASSERT_FALSE(kin_oor.has_value());
  EXPECT_EQ(kin_gate.HsmState(), HALOS_HSM_FAULT_ESTOP);
  EXPECT_EQ(kin_gate.LastFaultCode(), HALOS_FAULT_KINEMATIC_TORQUE);

  // ComposedSafetyGate full 1 kHz step + recovery
  aegis_spark::ComposedSafetyGate composed{1'000'000ULL};
  ASSERT_TRUE(composed.Activate().has_value());

  const auto step_ok =
      composed.Intercept(2'000'000ULL, std::span{pos}, std::span{vel},
                         std::span{trq}, 2'000'000ULL);
  ASSERT_TRUE(step_ok.has_value());
  EXPECT_FLOAT_EQ(step_ok->torque_nm[1], -8.0F);

  // Watchdog timeout (> 5 ms)
  const auto step_late =
      composed.Intercept(9'000'000ULL, std::span{pos}, std::span{vel},
                         std::span{trq}, 9'000'000ULL);
  ASSERT_FALSE(step_late.has_value());
  EXPECT_EQ(composed.HsmState(), HALOS_HSM_FAULT_ESTOP);
  EXPECT_EQ(composed.LastFaultCode(), HALOS_FAULT_WATCHDOG_TIMEOUT);

  composed.ResetAndInit(10'000'000ULL);
  EXPECT_EQ(composed.HsmState(), HALOS_HSM_BOOT);
  EXPECT_EQ(composed.WatchdogState(), WD_ARMED);
}

TEST(Cpp23FacadeTest, MailboxChannel128BAlignmentAndRoundTrip) {
  aegis_spark::MailboxChannel mailbox{7U};
  EXPECT_EQ(std::bit_cast<uintptr_t>(&mailbox) % 128U, 0U);
  EXPECT_EQ(mailbox.ChannelId(), 7U);

  const auto empty_pop = mailbox.TryPop(1'000'000ULL);
  ASSERT_FALSE(empty_pop.has_value());
  EXPECT_EQ(empty_pop.error(), HALOS_MBX_ERR_EMPTY);

  const aegis_spark::DofArray pos{0.1F, 0.2F, 0.3F, 0.4F, 0.5F, 0.6F};
  const aegis_spark::DofArray vel{1.0F, 1.0F, 1.0F, 1.0F, 1.0F, 1.0F};
  const aegis_spark::DofArray trq{3.0F, 3.0F, 3.0F, 3.0F, 3.0F, 3.0F};
  const aegis_spark::DofArray acc{0.5F, 0.5F, 0.5F, 0.5F, 0.5F, 0.5F};

  ASSERT_TRUE(mailbox
                  .TryPush(HALOS_MSG_KINEMATIC_CMD, 0U, 1'000'000ULL,
                           std::span{pos}, std::span{vel}, std::span{trq},
                           std::span{acc})
                  .has_value());

  const auto popped = mailbox.TryPop(1'200'000ULL);
  ASSERT_TRUE(popped.has_value());
  EXPECT_EQ(popped->header.sequence_id, 0ULL);
  EXPECT_FLOAT_EQ(popped->payload.position_rad[5], 0.6F);
  EXPECT_EQ(mailbox.PushCount(), 1ULL);
  EXPECT_EQ(mailbox.PopCount(), 1ULL);
}

}  // namespace
