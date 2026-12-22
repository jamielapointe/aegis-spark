#include <gtest/gtest.h>

#include <algorithm>
#include <cstddef>
#include <cstdint>
#include <limits>

#include "aegis_spark/aegis_spark.h"
#include "aegis_spark/aegis_spark.hpp"
#include "aegis_spark/halos_c_logger.h"

class HalosFaultInjectionTest : public ::testing::Test {
 protected:
  static constexpr float kSentinelTorque = 99.0F;

  void ResetSafeTorquesToSentinel() {
    std::ranges::fill(safe_torque_out_, kSentinelTorque);
  }

  void SetUp() override {
    aegis_spark::RuntimeGuard::EnsureInitialized();
    for (float& max_torque : env_.max_abs_torque_nm) {
      max_torque = 100.0F;
    }
    env_.state = HALOS_STATE_ACTIVE;

    cmd_.timestamp_ns = 1'000'000ULL;
    for (float& desired_torque : cmd_.desired_torque_nm) {
      desired_torque = 10.0F;
    }

    ResetSafeTorquesToSentinel();
    status_ = static_cast<enum halos_status>(-1);
  }

  struct halos_safety_envelope env_{};
  struct halos_joint_cmd cmd_{};
  float safe_torque_out_[HALOS_DOF_COUNT] = {};
  enum halos_status status_ = HALOS_OK;
};

TEST_F(HalosFaultInjectionTest, NominalCommandPassesThrough) {
  const uint64_t now_ns = 2'000'000ULL;

  halos_spark_intercept_joint_cmd(&env_, &cmd_, now_ns, safe_torque_out_,
                                  &status_);

  EXPECT_EQ(status_, HALOS_OK);
  EXPECT_EQ(env_.state, HALOS_STATE_ACTIVE);
  for (size_t i = 0uz; i < HALOS_DOF_COUNT; ++i) {
    EXPECT_FLOAT_EQ(safe_torque_out_[i], cmd_.desired_torque_nm[i]);
  }
}

TEST_F(HalosFaultInjectionTest, RejectsWhenSafetyGateNotActive) {
  env_.state = HALOS_STATE_INIT;
  const uint64_t now_ns = 2'000'000ULL;

  halos_spark_intercept_joint_cmd(&env_, &cmd_, now_ns, safe_torque_out_,
                                  &status_);

  EXPECT_EQ(status_, HALOS_ERR_NOT_ACTIVE);
  EXPECT_EQ(env_.state, HALOS_STATE_INIT);
  for (const float safe_torque : safe_torque_out_) {
    EXPECT_FLOAT_EQ(safe_torque, 0.0F);
  }
}

TEST_F(HalosFaultInjectionTest, RejectsStaleHeartbeatAndLatchesFaultEstop) {
  const uint64_t now_ns = 7'000'001ULL;

  halos_spark_intercept_joint_cmd(&env_, &cmd_, now_ns, safe_torque_out_,
                                  &status_);

  EXPECT_EQ(status_, HALOS_ERR_STALE_HEARTBEAT);
  EXPECT_EQ(env_.state, HALOS_STATE_FAULT_ESTOP);
  for (const float safe_torque : safe_torque_out_) {
    EXPECT_FLOAT_EQ(safe_torque, 0.0F);
  }
}

TEST_F(HalosFaultInjectionTest, RejectsClockRewindAndLatchesFaultEstop) {
  const uint64_t now_ns = 500'000ULL;

  halos_spark_intercept_joint_cmd(&env_, &cmd_, now_ns, safe_torque_out_,
                                  &status_);

  EXPECT_EQ(status_, HALOS_ERR_STALE_HEARTBEAT);
  EXPECT_EQ(env_.state, HALOS_STATE_FAULT_ESTOP);
  for (const float safe_torque : safe_torque_out_) {
    EXPECT_FLOAT_EQ(safe_torque, 0.0F);
  }
}

TEST_F(HalosFaultInjectionTest, RejectsNanTorqueAndLatchesFaultEstop) {
  const float nan_val = std::numeric_limits<float>::quiet_NaN();
  const uint64_t now_ns = 2'000'000ULL;

  for (size_t joint = 0uz; joint < HALOS_DOF_COUNT; ++joint) {
    SetUp();
    cmd_.desired_torque_nm[joint] = nan_val;

    halos_spark_intercept_joint_cmd(&env_, &cmd_, now_ns, safe_torque_out_,
                                    &status_);

    EXPECT_EQ(status_, HALOS_ERR_NON_FINITE_INPUT)
        << "Failed on joint " << joint;
    EXPECT_EQ(env_.state, HALOS_STATE_FAULT_ESTOP)
        << "Failed on joint " << joint;
    for (const float safe_torque : safe_torque_out_) {
      EXPECT_FLOAT_EQ(safe_torque, 0.0F);
    }
  }
}

TEST_F(HalosFaultInjectionTest,
       RejectsPositiveInfinityTorqueAndLatchesFaultEstop) {
  const float inf_val = std::numeric_limits<float>::infinity();
  const uint64_t now_ns = 2'000'000ULL;

  cmd_.desired_torque_nm[0] = inf_val;

  halos_spark_intercept_joint_cmd(&env_, &cmd_, now_ns, safe_torque_out_,
                                  &status_);

  EXPECT_EQ(status_, HALOS_ERR_NON_FINITE_INPUT);
  EXPECT_EQ(env_.state, HALOS_STATE_FAULT_ESTOP);
  for (const float safe_torque : safe_torque_out_) {
    EXPECT_FLOAT_EQ(safe_torque, 0.0F);
  }
}

TEST_F(HalosFaultInjectionTest,
       RejectsNegativeInfinityTorqueAndLatchesFaultEstop) {
  const float neg_inf_val = -std::numeric_limits<float>::infinity();
  const uint64_t now_ns = 2'000'000ULL;

  cmd_.desired_torque_nm[3] = neg_inf_val;

  halos_spark_intercept_joint_cmd(&env_, &cmd_, now_ns, safe_torque_out_,
                                  &status_);

  EXPECT_EQ(status_, HALOS_ERR_NON_FINITE_INPUT);
  EXPECT_EQ(env_.state, HALOS_STATE_FAULT_ESTOP);
  for (const float safe_torque : safe_torque_out_) {
    EXPECT_FLOAT_EQ(safe_torque, 0.0F);
  }
}

TEST_F(HalosFaultInjectionTest, RejectsTorqueExceedingEnvelopeLimit) {
  const uint64_t now_ns = 2'000'000ULL;
  cmd_.desired_torque_nm[2] = 120.0F;

  halos_spark_intercept_joint_cmd(&env_, &cmd_, now_ns, safe_torque_out_,
                                  &status_);

  EXPECT_EQ(status_, HALOS_ERR_TORQUE_LIMIT_EXCEEDED);
  EXPECT_EQ(env_.state, HALOS_STATE_FAULT_ESTOP);
  for (const float safe_torque : safe_torque_out_) {
    EXPECT_FLOAT_EQ(safe_torque, 0.0F);
  }
}

TEST_F(HalosFaultInjectionTest, RejectsNegativeTorqueExceedingEnvelopeLimit) {
  const uint64_t now_ns = 2'000'000ULL;
  cmd_.desired_torque_nm[5] = -105.0F;

  halos_spark_intercept_joint_cmd(&env_, &cmd_, now_ns, safe_torque_out_,
                                  &status_);

  EXPECT_EQ(status_, HALOS_ERR_TORQUE_LIMIT_EXCEEDED);
  EXPECT_EQ(env_.state, HALOS_STATE_FAULT_ESTOP);
  for (const float safe_torque : safe_torque_out_) {
    EXPECT_FLOAT_EQ(safe_torque, 0.0F);
  }
}

TEST_F(HalosFaultInjectionTest,
       DistinguishesFinite600NmTorqueLimitFromNanNonFinite) {
  const uint64_t now_ns = 2'000'000ULL;
  env_.max_abs_torque_nm[1] = 500.0F;
  cmd_.desired_torque_nm[1] = 600.0F;  // Finite out-of-range (> 500.0 Nm)

  halos_spark_intercept_joint_cmd(&env_, &cmd_, now_ns, safe_torque_out_,
                                  &status_);

  EXPECT_EQ(status_, HALOS_ERR_TORQUE_LIMIT_EXCEEDED);
  EXPECT_EQ(env_.state, HALOS_STATE_FAULT_ESTOP);
  for (const float safe_torque : safe_torque_out_) {
    EXPECT_FLOAT_EQ(safe_torque, 0.0F);
  }
}

TEST_F(HalosFaultInjectionTest, FaultEstopStateIsImmutableAndLatched) {
  uint64_t now_ns = 10'000'000ULL;
  cmd_.timestamp_ns = 1'000'000ULL;

  halos_spark_intercept_joint_cmd(&env_, &cmd_, now_ns, safe_torque_out_,
                                  &status_);

  EXPECT_EQ(status_, HALOS_ERR_STALE_HEARTBEAT);
  EXPECT_EQ(env_.state, HALOS_STATE_FAULT_ESTOP);

  ResetSafeTorquesToSentinel();
  cmd_.timestamp_ns = 10'500'000ULL;
  now_ns = 11'000'000ULL;
  for (float& desired_torque : cmd_.desired_torque_nm) {
    desired_torque = 5.0F;
  }

  halos_spark_intercept_joint_cmd(&env_, &cmd_, now_ns, safe_torque_out_,
                                  &status_);

  EXPECT_EQ(status_, HALOS_ERR_NOT_ACTIVE);
  EXPECT_EQ(env_.state, HALOS_STATE_FAULT_ESTOP);
  for (const float safe_torque : safe_torque_out_) {
    EXPECT_FLOAT_EQ(safe_torque, 0.0F);
  }
}

// =============================================================================
// Watchdog Windowed Supervision Fault Injection Tests
// =============================================================================

TEST(HalosWatchdogFaultTest, EarlyPetTriggersFault) {
  aegis_spark::RuntimeGuard::EnsureInitialized();
  struct halos_watchdog_device wd{};
  const struct halos_watchdog_config config{
      .min_interval_ns = 500'000ULL,
      .max_interval_ns = 5'000'000ULL,
  };
  enum halos_watchdog_status status = WD_OK;

  halos_watchdog_init(&wd);
  halos_watchdog_arm(&wd, &config, 1'000'000ULL, &status);
  EXPECT_EQ(status, WD_OK);
  EXPECT_EQ(wd.state, WD_ARMED);

  halos_watchdog_pet(&wd, 1'200'000ULL, &status);
  EXPECT_EQ(status, WD_ERR_TOO_EARLY);
  EXPECT_EQ(wd.state, WD_FAULT_EARLY);
}

TEST(HalosWatchdogFaultTest, LatePetTriggersFault) {
  aegis_spark::RuntimeGuard::EnsureInitialized();
  struct halos_watchdog_device wd{};
  const struct halos_watchdog_config config{
      .min_interval_ns = 500'000ULL,
      .max_interval_ns = 5'000'000ULL,
  };
  enum halos_watchdog_status status = WD_OK;

  halos_watchdog_init(&wd);
  halos_watchdog_arm(&wd, &config, 1'000'000ULL, &status);
  EXPECT_EQ(status, WD_OK);

  halos_watchdog_pet(&wd, 7'000'000ULL, &status);
  EXPECT_EQ(status, WD_ERR_TOO_LATE);
  EXPECT_EQ(wd.state, WD_FAULT_LATE);
}

TEST(HalosWatchdogFaultTest, ClockRewindTriggersFault) {
  aegis_spark::RuntimeGuard::EnsureInitialized();
  struct halos_watchdog_device wd{};
  const struct halos_watchdog_config config{
      .min_interval_ns = 500'000ULL,
      .max_interval_ns = 5'000'000ULL,
  };
  enum halos_watchdog_status status = WD_OK;

  halos_watchdog_init(&wd);
  halos_watchdog_arm(&wd, &config, 5'000'000ULL, &status);
  EXPECT_EQ(status, WD_OK);

  halos_watchdog_pet(&wd, 4'000'000ULL, &status);
  EXPECT_EQ(status, WD_ERR_TIME_REWIND);
  EXPECT_EQ(wd.state, WD_FAULT_CLOCK);
}

TEST(HalosWatchdogFaultTest, CheckDeadlineDetectsExpiration) {
  aegis_spark::RuntimeGuard::EnsureInitialized();
  struct halos_watchdog_device wd{};
  const struct halos_watchdog_config config{
      .min_interval_ns = 500'000ULL,
      .max_interval_ns = 5'000'000ULL,
  };
  enum halos_watchdog_status status = WD_OK;

  halos_watchdog_init(&wd);
  halos_watchdog_arm(&wd, &config, 1'000'000ULL, &status);
  EXPECT_EQ(status, WD_OK);

  halos_watchdog_check_deadline(&wd, 7'000'000ULL, &status);
  EXPECT_EQ(status, WD_ERR_TOO_LATE);
  EXPECT_EQ(wd.state, WD_FAULT_LATE);
}

TEST(HalosWatchdogFaultTest, ResetRequiresValidToken) {
  aegis_spark::RuntimeGuard::EnsureInitialized();
  struct halos_watchdog_device wd{};
  const struct halos_watchdog_config config{
      .min_interval_ns = 500'000ULL,
      .max_interval_ns = 5'000'000ULL,
  };
  enum halos_watchdog_status status = WD_OK;

  halos_watchdog_init(&wd);
  halos_watchdog_arm(&wd, &config, 1'000'000ULL, &status);
  halos_watchdog_pet(&wd, 7'000'000ULL, &status);
  EXPECT_EQ(wd.state, WD_FAULT_LATE);

  halos_watchdog_reset(&wd, 0xDEADBEEFU, 8'000'000ULL, &status);
  EXPECT_EQ(status, WD_ERR_INVALID_KEY);
  EXPECT_EQ(wd.state, WD_FAULT_LATE);

  halos_watchdog_reset(&wd, HALOS_WD_RESET_MAGIC, 8'000'000ULL, &status);
  EXPECT_EQ(status, WD_OK);
  EXPECT_EQ(wd.state, WD_ARMED);
}

// =============================================================================
// HSM Lifecycle & Fault Estop Latching Tests
// =============================================================================

TEST(HalosHsmFaultTest, IllegalTransitionsRejected) {
  aegis_spark::RuntimeGuard::EnsureInitialized();
  struct halos_hsm_instance hsm{};
  enum halos_hsm_status status = HALOS_HSM_OK;

  halos_hsm_init(&hsm);
  EXPECT_EQ(hsm.state, HALOS_HSM_BOOT);

  halos_hsm_process_event(&hsm, HALOS_EVENT_DEGRADE_REQUESTED, HALOS_FAULT_NONE,
                          &status);
  EXPECT_EQ(status, HALOS_HSM_ERR_INVALID_TRANSITION);
  EXPECT_EQ(hsm.state, HALOS_HSM_BOOT);

  halos_hsm_process_event(&hsm, HALOS_EVENT_SELF_TEST_PASSED, HALOS_FAULT_NONE,
                          &status);
  EXPECT_EQ(status, HALOS_HSM_OK);
  EXPECT_EQ(hsm.state, HALOS_HSM_ACTIVE);

  halos_hsm_process_event(&hsm, HALOS_EVENT_FAULT_DETECTED,
                          HALOS_FAULT_KINEMATIC_TORQUE, &status);
  EXPECT_EQ(status, HALOS_HSM_OK);
  EXPECT_EQ(hsm.state, HALOS_HSM_FAULT_ESTOP);

  halos_hsm_process_event(&hsm, HALOS_EVENT_SELF_TEST_PASSED, HALOS_FAULT_NONE,
                          &status);
  EXPECT_EQ(status, HALOS_HSM_ERR_INVALID_TRANSITION);
  EXPECT_EQ(hsm.state, HALOS_HSM_FAULT_ESTOP);
}

TEST(HalosHsmFaultTest, AuthenticatedResetKeyClearsFault) {
  aegis_spark::RuntimeGuard::EnsureInitialized();
  struct halos_hsm_instance hsm{};
  enum halos_hsm_status status = HALOS_HSM_OK;

  halos_hsm_init(&hsm);
  halos_hsm_process_event(&hsm, HALOS_EVENT_SELF_TEST_PASSED, HALOS_FAULT_NONE,
                          &status);
  halos_hsm_process_event(&hsm, HALOS_EVENT_FAULT_DETECTED,
                          HALOS_FAULT_WATCHDOG_TIMEOUT, &status);
  EXPECT_EQ(hsm.state, HALOS_HSM_FAULT_ESTOP);

  halos_hsm_trigger_reset(&hsm, 0x12345678U, &status);
  EXPECT_EQ(status, HALOS_HSM_ERR_INVALID_KEY);
  EXPECT_EQ(hsm.state, HALOS_HSM_FAULT_ESTOP);

  halos_hsm_trigger_reset(&hsm, HALOS_HSM_RESET_MAGIC, &status);
  EXPECT_EQ(status, HALOS_HSM_OK);
  EXPECT_EQ(hsm.state, HALOS_HSM_BOOT);
  EXPECT_EQ(hsm.last_fault_code, HALOS_FAULT_NONE);
}

// =============================================================================
// 6-DOF Kinematic Envelope Clamping & Fail-Safe Tests
// =============================================================================

TEST(HalosKinematicsFaultTest, PositionExceedanceTriggersEstop) {
  aegis_spark::RuntimeGuard::EnsureInitialized();
  struct halos_kinematic_state state{};
  halos_kinematics_init(&state);
  state.hsm.state = HALOS_HSM_ACTIVE;

  for (size_t i = 0uz; i < HALOS_DOF_COUNT; ++i) {
    state.limits.max_abs_position_rad[i] = 3.14F;
    state.limits.max_abs_velocity_rad[i] = 10.0F;
    state.limits.max_abs_torque_nm[i] = 50.0F;
    state.limits.max_delta_torque_step[i] = 20.0F;
  }

  const struct halos_kinematic_cmd cmd{
      .timestamp_ns = 1'000'000ULL,
      .position_rad = {0.0F, 4.0F, 0.0F, 0.0F, 0.0F, 0.0F},
      .velocity_rad = {1.0F, 1.0F, 1.0F, 1.0F, 1.0F, 1.0F},
      .torque_nm = {5.0F, 5.0F, 5.0F, 5.0F, 5.0F, 5.0F},
  };
  float safe_torque[HALOS_DOF_COUNT] = {99.0F, 99.0F, 99.0F,
                                        99.0F, 99.0F, 99.0F};
  float safe_vel[HALOS_DOF_COUNT] = {99.0F, 99.0F, 99.0F, 99.0F, 99.0F, 99.0F};
  enum halos_hsm_status status = HALOS_HSM_OK;

  halos_kinematics_intercept_cmd(&state, &cmd, safe_torque, safe_vel, &status);
  EXPECT_NE(status, HALOS_HSM_OK);
  EXPECT_EQ(state.hsm.state, HALOS_HSM_FAULT_ESTOP);
  EXPECT_EQ(state.hsm.last_fault_code, HALOS_FAULT_KINEMATIC_POSITION);

  for (size_t i = 0uz; i < HALOS_DOF_COUNT; ++i) {
    EXPECT_FLOAT_EQ(safe_torque[i], 0.0F);
    EXPECT_FLOAT_EQ(safe_vel[i], 0.0F);
  }
}

TEST(HalosKinematicsFaultTest, VelocityExceedanceTriggersEstop) {
  aegis_spark::RuntimeGuard::EnsureInitialized();
  struct halos_kinematic_state state{};
  halos_kinematics_init(&state);
  state.hsm.state = HALOS_HSM_ACTIVE;

  for (size_t i = 0uz; i < HALOS_DOF_COUNT; ++i) {
    state.limits.max_abs_position_rad[i] = 3.14F;
    state.limits.max_abs_velocity_rad[i] = 5.0F;
    state.limits.max_abs_torque_nm[i] = 50.0F;
    state.limits.max_delta_torque_step[i] = 20.0F;
  }

  const struct halos_kinematic_cmd cmd{
      .timestamp_ns = 1'000'000ULL,
      .position_rad = {0.0F, 0.0F, 0.0F, 0.0F, 0.0F, 0.0F},
      .velocity_rad = {0.0F, 0.0F, 0.0F, 0.0F, 8.0F, 0.0F},
      .torque_nm = {5.0F, 5.0F, 5.0F, 5.0F, 5.0F, 5.0F},
  };
  float safe_torque[HALOS_DOF_COUNT] = {};
  float safe_vel[HALOS_DOF_COUNT] = {};
  enum halos_hsm_status status = HALOS_HSM_OK;

  halos_kinematics_intercept_cmd(&state, &cmd, safe_torque, safe_vel, &status);
  EXPECT_NE(status, HALOS_HSM_OK);
  EXPECT_EQ(state.hsm.state, HALOS_HSM_FAULT_ESTOP);
  EXPECT_EQ(state.hsm.last_fault_code, HALOS_FAULT_KINEMATIC_VELOCITY);

  for (size_t i = 0uz; i < HALOS_DOF_COUNT; ++i) {
    EXPECT_FLOAT_EQ(safe_torque[i], 0.0F);
    EXPECT_FLOAT_EQ(safe_vel[i], 0.0F);
  }
}

TEST(HalosKinematicsFaultTest, StepJerkExceedanceTriggersEstop) {
  aegis_spark::RuntimeGuard::EnsureInitialized();
  struct halos_kinematic_state state{};
  halos_kinematics_init(&state);
  state.hsm.state = HALOS_HSM_ACTIVE;

  for (size_t i = 0uz; i < HALOS_DOF_COUNT; ++i) {
    state.limits.max_abs_position_rad[i] = 3.14F;
    state.limits.max_abs_velocity_rad[i] = 5.0F;
    state.limits.max_abs_torque_nm[i] = 50.0F;
    state.limits.max_delta_torque_step[i] = 5.0F;
    state.last_cmd.torque_nm[i] = 0.0F;
  }

  const struct halos_kinematic_cmd cmd{
      .timestamp_ns = 1'000'000ULL,
      .position_rad = {0.0F, 0.0F, 0.0F, 0.0F, 0.0F, 0.0F},
      .velocity_rad = {0.0F, 0.0F, 0.0F, 0.0F, 0.0F, 0.0F},
      .torque_nm = {12.0F, 0.0F, 0.0F, 0.0F, 0.0F, 0.0F},
  };
  float safe_torque[HALOS_DOF_COUNT] = {};
  float safe_vel[HALOS_DOF_COUNT] = {};
  enum halos_hsm_status status = HALOS_HSM_OK;

  halos_kinematics_intercept_cmd(&state, &cmd, safe_torque, safe_vel, &status);
  EXPECT_NE(status, HALOS_HSM_OK);
  EXPECT_EQ(state.hsm.state, HALOS_HSM_FAULT_ESTOP);
  EXPECT_EQ(state.hsm.last_fault_code, HALOS_FAULT_KINEMATIC_JERK);

  for (size_t i = 0uz; i < HALOS_DOF_COUNT; ++i) {
    EXPECT_FLOAT_EQ(safe_torque[i], 0.0F);
    EXPECT_FLOAT_EQ(safe_vel[i], 0.0F);
  }
}

// =============================================================================
// Composed Safety Gate & C23 Checked Helper Tests
// =============================================================================

TEST(HalosComposedGateFaultTest, NominalCycleAndWatchdogTimeoutEstop) {
  aegis_spark::RuntimeGuard::EnsureInitialized();
  struct halos_composed_gate gate{};
  halos_composed_gate_init(&gate, 1'000'000ULL);
  EXPECT_EQ(gate.watchdog.state, WD_ARMED);
  EXPECT_EQ(gate.hsm.state, HALOS_HSM_BOOT);

  EXPECT_EQ(halos_hsm_process_event_checked(
                &gate.hsm, HALOS_EVENT_SELF_TEST_PASSED, HALOS_FAULT_NONE),
            HALOS_HSM_OK);

  const struct halos_kinematic_cmd cmd{
      .timestamp_ns = 2'000'000ULL,
      .position_rad = {0.5F, -0.5F, 0.2F, 0.0F, 0.1F, -0.1F},
      .velocity_rad = {1.0F, -1.0F, 0.5F, 0.0F, 0.2F, -0.2F},
      .torque_nm = {4.0F, -4.0F, 2.0F, 1.0F, 1.5F, -1.5F},
  };
  float safe_torque[HALOS_DOF_COUNT] = {};
  float safe_vel[HALOS_DOF_COUNT] = {};

  // Nominal 1 ms step (within [0.5 ms, 5.0 ms] watchdog window)
  EXPECT_EQ(halos_composed_gate_intercept_checked(&gate, &cmd, 2'000'000ULL,
                                                  safe_torque, safe_vel),
            HALOS_HSM_OK);
  for (size_t i = 0uz; i < HALOS_DOF_COUNT; ++i) {
    EXPECT_FLOAT_EQ(safe_torque[i], cmd.torque_nm[i]);
    EXPECT_FLOAT_EQ(safe_vel[i], cmd.velocity_rad[i]);
  }

  // Stale step at +7 ms (> 5.0 ms deadline) latches FAULT_ESTOP and zeroes out
  EXPECT_NE(halos_composed_gate_intercept_checked(&gate, &cmd, 9'000'000ULL,
                                                  safe_torque, safe_vel),
            HALOS_HSM_OK);
  EXPECT_EQ(gate.hsm.state, HALOS_HSM_FAULT_ESTOP);
  EXPECT_EQ(gate.hsm.last_fault_code, HALOS_FAULT_WATCHDOG_TIMEOUT);
  for (size_t i = 0uz; i < HALOS_DOF_COUNT; ++i) {
    EXPECT_FLOAT_EQ(safe_torque[i], 0.0F);
    EXPECT_FLOAT_EQ(safe_vel[i], 0.0F);
  }
}

TEST(HalosCheckedHelpersTest, AllNineC23CheckedWrappersAndNullGuards) {
  aegis_spark::RuntimeGuard::EnsureInitialized();

  // Watchdog checked helpers
  struct halos_watchdog_device wd{};
  halos_watchdog_init(&wd);
  const struct halos_watchdog_config cfg{
      .min_interval_ns = 500'000ULL,
      .max_interval_ns = 5'000'000ULL,
  };
  EXPECT_EQ(halos_watchdog_arm_checked(nullptr, &cfg, 0ULL),
            WD_ERR_INVALID_CONFIG);
  EXPECT_EQ(halos_watchdog_arm_checked(&wd, &cfg, 1'000'000ULL), WD_OK);
  EXPECT_EQ(halos_watchdog_check_deadline_checked(&wd, 2'000'000ULL), WD_OK);
  EXPECT_EQ(halos_watchdog_pet_checked(&wd, 2'000'000ULL), WD_OK);
  EXPECT_EQ(halos_watchdog_reset_checked(nullptr, HALOS_WD_RESET_MAGIC, 0ULL),
            WD_ERR_INVALID_KEY);
  EXPECT_EQ(
      halos_watchdog_reset_checked(&wd, HALOS_WD_RESET_MAGIC, 3'000'000ULL),
      WD_OK);

  // HSM checked helpers
  struct halos_hsm_instance hsm{};
  halos_hsm_init(&hsm);
  EXPECT_EQ(halos_hsm_process_event_checked(
                nullptr, HALOS_EVENT_SELF_TEST_PASSED, HALOS_FAULT_NONE),
            HALOS_HSM_ERR_INVALID_TRANSITION);
  EXPECT_EQ(halos_hsm_process_event_checked(&hsm, HALOS_EVENT_SELF_TEST_PASSED,
                                            HALOS_FAULT_NONE),
            HALOS_HSM_OK);
  EXPECT_EQ(halos_hsm_process_event_checked(&hsm, HALOS_EVENT_FAULT_DETECTED,
                                            HALOS_FAULT_HARDWARE_BIST),
            HALOS_HSM_OK);
  EXPECT_EQ(halos_hsm_trigger_reset_checked(&hsm, HALOS_HSM_RESET_MAGIC),
            HALOS_HSM_OK);

  // Kinematics, Joint-Cmd, and Composed-Gate null guards
  float safe_torque[HALOS_DOF_COUNT] = {9.0F, 9.0F, 9.0F, 9.0F, 9.0F, 9.0F};
  float safe_vel[HALOS_DOF_COUNT] = {9.0F, 9.0F, 9.0F, 9.0F, 9.0F, 9.0F};
  EXPECT_EQ(halos_kinematics_intercept_checked(nullptr, nullptr, safe_torque,
                                               safe_vel),
            HALOS_HSM_ERR_INVALID_TRANSITION);
  EXPECT_FLOAT_EQ(safe_torque[0], 0.0F);
  EXPECT_FLOAT_EQ(safe_vel[0], 0.0F);

  safe_torque[0] = 9.0F;
  EXPECT_EQ(
      halos_intercept_joint_cmd_checked(nullptr, nullptr, 0ULL, safe_torque),
      HALOS_ERR_NOT_ACTIVE);
  EXPECT_FLOAT_EQ(safe_torque[0], 0.0F);

  safe_torque[0] = 9.0F;
  safe_vel[0] = 9.0F;
  EXPECT_EQ(halos_composed_gate_intercept_checked(nullptr, nullptr, 0ULL,
                                                  safe_torque, safe_vel),
            HALOS_HSM_ERR_INVALID_TRANSITION);
  EXPECT_FLOAT_EQ(safe_torque[0], 0.0F);
  EXPECT_FLOAT_EQ(safe_vel[0], 0.0F);
}
