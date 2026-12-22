#pragma once

#include <array>
#include <atomic>
#include <cstddef>
#include <cstdint>
#include <expected>
#include <mutex>
#include <span>
#include <string_view>

#include "aegis_spark/aegis_spark.h"  // IWYU pragma: export

namespace aegis_spark {

inline constexpr size_t kDofCount = HALOS_DOF_COUNT;
inline constexpr size_t kCacheLineBytes = AEGIS_CACHE_LINE_BYTES;
inline constexpr size_t kMailboxCapacity = AEGIS_MAILBOX_CAPACITY;
inline constexpr uint32_t kWatchdogResetMagic = HALOS_WD_RESET_MAGIC;
inline constexpr uint32_t kHsmResetMagic = HALOS_HSM_RESET_MAGIC;
inline constexpr uint64_t kMaxCmdAgeNs = AEGIS_MAILBOX_MAX_AGE_NS;

using DofArray = std::array<float, kDofCount>;
using DofSpan = std::span<const float, kDofCount>;

struct SafeActuation {
  DofArray torque_nm{};
  DofArray velocity_rad_s{};
};

// Thread-safe, idempotent process-lifetime SPARK Ada runtime elaboration guard.
class RuntimeGuard {
 public:
  RuntimeGuard() noexcept { EnsureInitialized(); }

  static void EnsureInitialized() noexcept {
    static std::once_flag init_once;
    std::call_once(init_once, [] noexcept {
      aegis_sparkinit();
      InitializedFlag().store(true, std::memory_order_release);
    });
  }

  [[nodiscard]] static bool IsInitialized() noexcept {
    return InitializedFlag().load(std::memory_order_acquire);
  }

  [[nodiscard]] static std::string_view Version() noexcept {
    const char* const ver = aegis_spark_version_string();
    return (ver != nullptr) ? std::string_view{ver} : std::string_view{};
  }

 private:
  [[nodiscard]] static std::atomic<bool>& InitializedFlag() noexcept {
    static std::atomic<bool> initialized{false};
    return initialized;
  }
};

// Zero-heap RAII wrapper around Gold-proved SPARK Halos_Watchdog.
class Watchdog {
 public:
  Watchdog() noexcept {
    RuntimeGuard::EnsureInitialized();
    halos_watchdog_init(&device_);
  }

  [[nodiscard]] std::expected<void, halos_watchdog_status> Arm(
      const halos_watchdog_config& config, uint64_t start_ns) noexcept {
    const halos_watchdog_status rc =
        halos_watchdog_arm_checked(&device_, &config, start_ns);
    if (rc != WD_OK) {
      return std::unexpected(rc);
    }
    return {};
  }

  // NOLINTBEGIN(bugprone-easily-swappable-parameters)
  [[nodiscard]] std::expected<void, halos_watchdog_status> Arm(
      uint64_t min_interval_ns, uint64_t max_interval_ns,
      uint64_t start_ns) noexcept {
    // NOLINTEND(bugprone-easily-swappable-parameters)
    const halos_watchdog_config cfg{
        .min_interval_ns = min_interval_ns,
        .max_interval_ns = max_interval_ns,
    };
    return Arm(cfg, start_ns);
  }

  [[nodiscard]] std::expected<void, halos_watchdog_status> Pet(
      uint64_t now_ns) noexcept {
    const halos_watchdog_status rc =
        halos_watchdog_pet_checked(&device_, now_ns);
    if (rc != WD_OK) {
      return std::unexpected(rc);
    }
    return {};
  }

  [[nodiscard]] std::expected<void, halos_watchdog_status> CheckDeadline(
      uint64_t now_ns) noexcept {
    const halos_watchdog_status rc =
        halos_watchdog_check_deadline_checked(&device_, now_ns);
    if (rc != WD_OK) {
      return std::unexpected(rc);
    }
    return {};
  }

  // NOLINTBEGIN(bugprone-easily-swappable-parameters)
  [[nodiscard]] std::expected<void, halos_watchdog_status> Reset(
      uint32_t reset_key, uint64_t now_ns) noexcept {
    // NOLINTEND(bugprone-easily-swappable-parameters)
    const halos_watchdog_status rc =
        halos_watchdog_reset_checked(&device_, reset_key, now_ns);
    if (rc != WD_OK) {
      return std::unexpected(rc);
    }
    return {};
  }

  [[nodiscard]] halos_watchdog_state State() const noexcept {
    return device_.state;
  }

  [[nodiscard]] uint64_t LastPetNs() const noexcept {
    return device_.last_pet_ns;
  }

  [[nodiscard]] uint64_t PetCount() const noexcept { return device_.pet_count; }

  [[nodiscard]] const halos_watchdog_config& Config() const noexcept {
    return device_.config;
  }

  [[nodiscard]] const halos_watchdog_device& Raw() const noexcept {
    return device_;
  }

 private:
  halos_watchdog_device device_{};
};

// Zero-heap RAII wrapper around Gold-proved SPARK Halos_HSM.
class SafetyHsm {
 public:
  SafetyHsm() noexcept {
    RuntimeGuard::EnsureInitialized();
    halos_hsm_init(&instance_);
  }

  [[nodiscard]] std::expected<halos_hsm_state, halos_hsm_status> ProcessEvent(
      halos_hsm_event event) noexcept {
    return ProcessEvent(event, HALOS_FAULT_NONE);
  }

  [[nodiscard]] std::expected<halos_hsm_state, halos_hsm_status> ProcessEvent(
      halos_hsm_event event, halos_fault_code fault_code) noexcept {
    const halos_hsm_status rc =
        halos_hsm_process_event_checked(&instance_, event, fault_code);
    if (rc != HALOS_HSM_OK) {
      return std::unexpected(rc);
    }
    return instance_.state;
  }

  [[nodiscard]] std::expected<halos_hsm_state, halos_hsm_status> TriggerReset(
      uint32_t reset_key) noexcept {
    const halos_hsm_status rc =
        halos_hsm_trigger_reset_checked(&instance_, reset_key);
    if (rc != HALOS_HSM_OK) {
      return std::unexpected(rc);
    }
    return instance_.state;
  }

  [[nodiscard]] halos_hsm_state State() const noexcept {
    return instance_.state;
  }

  [[nodiscard]] halos_fault_code LastFaultCode() const noexcept {
    return instance_.last_fault_code;
  }

  [[nodiscard]] uint64_t TransitionCount() const noexcept {
    return instance_.transition_count;
  }

  [[nodiscard]] const halos_hsm_instance& Raw() const noexcept {
    return instance_;
  }

 private:
  halos_hsm_instance instance_{};
};

// Zero-heap RAII wrapper around Gold-proved SPARK Halos_Safety_Gate torque
// envelope interceptor.
class JointTorqueGate {
 public:
  JointTorqueGate() noexcept {
    RuntimeGuard::EnsureInitialized();
    for (float& max_torque : envelope_.max_abs_torque_nm) {
      max_torque = 100.0F;
    }
    envelope_.state = HALOS_STATE_ACTIVE;
  }

  explicit JointTorqueGate(
      DofSpan max_abs_torque_nm,
      halos_safety_state initial_state = HALOS_STATE_ACTIVE) noexcept {
    RuntimeGuard::EnsureInitialized();
    for (size_t i = 0uz; i < kDofCount; ++i) {
      envelope_.max_abs_torque_nm[i] = max_abs_torque_nm[i];
    }
    envelope_.state = initial_state;
  }

  // NOLINTBEGIN(bugprone-easily-swappable-parameters)
  [[nodiscard]] std::expected<DofArray, halos_status> Intercept(
      uint64_t cmd_timestamp_ns, DofSpan desired_torque_nm,
      uint64_t now_ns) noexcept {
    // NOLINTEND(bugprone-easily-swappable-parameters)
    halos_joint_cmd cmd{};
    cmd.timestamp_ns = cmd_timestamp_ns;
    for (size_t i = 0uz; i < kDofCount; ++i) {
      cmd.desired_torque_nm[i] = desired_torque_nm[i];
    }

    DofArray safe_torque{};
    const halos_status rc = halos_intercept_joint_cmd_checked(
        &envelope_, &cmd, now_ns, safe_torque.data());
    if (rc != HALOS_OK) {
      return std::unexpected(rc);
    }
    return safe_torque;
  }

  [[nodiscard]] halos_safety_state State() const noexcept {
    return envelope_.state;
  }

  void SetState(halos_safety_state new_state) noexcept {
    envelope_.state = new_state;
  }

  [[nodiscard]] const halos_safety_envelope& Raw() const noexcept {
    return envelope_;
  }

 private:
  halos_safety_envelope envelope_{};
};

// Zero-heap RAII wrapper around Gold-proved SPARK Halos_Kinematics 6-DOF gate.
class KinematicsGate {
 public:
  KinematicsGate() noexcept {
    RuntimeGuard::EnsureInitialized();
    halos_kinematics_init(&state_);
  }

  void SetLimits(const halos_kinematic_limits& limits) noexcept {
    state_.limits = limits;
  }

  void SetLimits(DofSpan max_abs_position_rad, DofSpan max_abs_velocity_rad,
                 DofSpan max_abs_torque_nm,
                 DofSpan max_delta_torque_step) noexcept {
    for (size_t i = 0uz; i < kDofCount; ++i) {
      state_.limits.max_abs_position_rad[i] = max_abs_position_rad[i];
      state_.limits.max_abs_velocity_rad[i] = max_abs_velocity_rad[i];
      state_.limits.max_abs_torque_nm[i] = max_abs_torque_nm[i];
      state_.limits.max_delta_torque_step[i] = max_delta_torque_step[i];
    }
  }

  [[nodiscard]] std::expected<halos_hsm_state, halos_hsm_status>
  Activate() noexcept {
    return ProcessHsmEvent(HALOS_EVENT_SELF_TEST_PASSED, HALOS_FAULT_NONE);
  }

  [[nodiscard]] std::expected<halos_hsm_state, halos_hsm_status>
  ProcessHsmEvent(halos_hsm_event event, halos_fault_code fault_code) noexcept {
    const halos_hsm_status rc =
        halos_hsm_process_event_checked(&state_.hsm, event, fault_code);
    if (rc != HALOS_HSM_OK) {
      return std::unexpected(rc);
    }
    return state_.hsm.state;
  }

  [[nodiscard]] std::expected<halos_hsm_state, halos_hsm_status> TriggerReset(
      uint32_t reset_key) noexcept {
    const halos_hsm_status rc =
        halos_hsm_trigger_reset_checked(&state_.hsm, reset_key);
    if (rc != HALOS_HSM_OK) {
      return std::unexpected(rc);
    }
    return state_.hsm.state;
  }

  [[nodiscard]] std::expected<SafeActuation, halos_hsm_status> Intercept(
      const halos_kinematic_cmd& cmd) noexcept {
    SafeActuation out{};
    const halos_hsm_status rc = halos_kinematics_intercept_checked(
        &state_, &cmd, out.torque_nm.data(), out.velocity_rad_s.data());
    if (rc != HALOS_HSM_OK) {
      return std::unexpected(rc);
    }
    return out;
  }

  [[nodiscard]] std::expected<SafeActuation, halos_hsm_status> Intercept(
      uint64_t timestamp_ns, DofSpan position_rad, DofSpan velocity_rad_s,
      DofSpan torque_nm) noexcept {
    halos_kinematic_cmd cmd{};
    cmd.timestamp_ns = timestamp_ns;
    for (size_t i = 0uz; i < kDofCount; ++i) {
      cmd.position_rad[i] = position_rad[i];
      cmd.velocity_rad[i] = velocity_rad_s[i];
      cmd.torque_nm[i] = torque_nm[i];
    }
    return Intercept(cmd);
  }

  [[nodiscard]] halos_hsm_state HsmState() const noexcept {
    return state_.hsm.state;
  }

  [[nodiscard]] halos_fault_code LastFaultCode() const noexcept {
    return state_.hsm.last_fault_code;
  }

  [[nodiscard]] const halos_kinematic_state& Raw() const noexcept {
    return state_;
  }

 private:
  halos_kinematic_state state_{};
};

// Zero-heap RAII wrapper around Gold-proved SPARK Composed Safety Gate
// combining windowed Watchdog supervision, Safety HSM, and 6-DOF Kinematics.
class ComposedSafetyGate {
 public:
  ComposedSafetyGate() noexcept { ResetAndInit(0ULL); }

  explicit ComposedSafetyGate(uint64_t start_ns) noexcept {
    ResetAndInit(start_ns);
  }

  void ResetAndInit(uint64_t start_ns) noexcept {
    RuntimeGuard::EnsureInitialized();
    halos_composed_gate_init(&gate_, start_ns);
  }

  void SetLimits(const halos_kinematic_limits& limits) noexcept {
    gate_.kinematics.limits = limits;
  }

  void SetLimits(DofSpan max_abs_position_rad, DofSpan max_abs_velocity_rad,
                 DofSpan max_abs_torque_nm,
                 DofSpan max_delta_torque_step) noexcept {
    for (size_t i = 0uz; i < kDofCount; ++i) {
      gate_.kinematics.limits.max_abs_position_rad[i] = max_abs_position_rad[i];
      gate_.kinematics.limits.max_abs_velocity_rad[i] = max_abs_velocity_rad[i];
      gate_.kinematics.limits.max_abs_torque_nm[i] = max_abs_torque_nm[i];
      gate_.kinematics.limits.max_delta_torque_step[i] =
          max_delta_torque_step[i];
    }
  }

  [[nodiscard]] std::expected<void, halos_watchdog_status> ConfigureWatchdog(
      const halos_watchdog_config& config, uint64_t start_ns) noexcept {
    const halos_watchdog_status rc =
        halos_watchdog_arm_checked(&gate_.watchdog, &config, start_ns);
    if (rc != WD_OK) {
      return std::unexpected(rc);
    }
    return {};
  }

  [[nodiscard]] std::expected<halos_hsm_state, halos_hsm_status>
  Activate() noexcept {
    return ProcessHsmEvent(HALOS_EVENT_SELF_TEST_PASSED, HALOS_FAULT_NONE);
  }

  [[nodiscard]] std::expected<halos_hsm_state, halos_hsm_status>
  ProcessHsmEvent(halos_hsm_event event, halos_fault_code fault_code) noexcept {
    const halos_hsm_status rc =
        halos_hsm_process_event_checked(&gate_.hsm, event, fault_code);
    gate_.kinematics.hsm = gate_.hsm;
    if (rc != HALOS_HSM_OK) {
      return std::unexpected(rc);
    }
    return gate_.hsm.state;
  }

  [[nodiscard]] std::expected<SafeActuation, halos_hsm_status> Intercept(
      const halos_kinematic_cmd& cmd, uint64_t now_ns) noexcept {
    SafeActuation out{};
    const halos_hsm_status rc = halos_composed_gate_intercept_checked(
        &gate_, &cmd, now_ns, out.torque_nm.data(), out.velocity_rad_s.data());
    if (rc != HALOS_HSM_OK) {
      return std::unexpected(rc);
    }
    return out;
  }

  // NOLINTBEGIN(bugprone-easily-swappable-parameters)
  [[nodiscard]] std::expected<SafeActuation, halos_hsm_status> Intercept(
      uint64_t cmd_timestamp_ns, DofSpan position_rad, DofSpan velocity_rad_s,
      DofSpan torque_nm, uint64_t now_ns) noexcept {
    // NOLINTEND(bugprone-easily-swappable-parameters)
    halos_kinematic_cmd cmd{};
    cmd.timestamp_ns = cmd_timestamp_ns;
    for (size_t i = 0uz; i < kDofCount; ++i) {
      cmd.position_rad[i] = position_rad[i];
      cmd.velocity_rad[i] = velocity_rad_s[i];
      cmd.torque_nm[i] = torque_nm[i];
    }
    return Intercept(cmd, now_ns);
  }

  [[nodiscard]] halos_watchdog_state WatchdogState() const noexcept {
    return gate_.watchdog.state;
  }

  [[nodiscard]] halos_hsm_state HsmState() const noexcept {
    return gate_.hsm.state;
  }

  [[nodiscard]] halos_fault_code LastFaultCode() const noexcept {
    return gate_.hsm.last_fault_code;
  }

  [[nodiscard]] const halos_composed_gate& Raw() const noexcept {
    return gate_;
  }

 private:
  halos_composed_gate gate_{};
};

// 128-byte cache-line isolated lock-free SPSC mailbox channel facade.
class alignas(128) MailboxChannel {
 public:
  MailboxChannel() noexcept : MailboxChannel(0U) {}

  explicit MailboxChannel(uint32_t channel_id) noexcept {
    RuntimeGuard::EnsureInitialized();
    const halos_mailbox_status rc = aegis_mailbox_init(&channel_, channel_id);
    (void)rc;
  }

  MailboxChannel(const MailboxChannel&) = delete;
  MailboxChannel& operator=(const MailboxChannel&) = delete;
  MailboxChannel(MailboxChannel&&) = delete;
  MailboxChannel& operator=(MailboxChannel&&) = delete;
  ~MailboxChannel() noexcept = default;

  [[nodiscard]] std::expected<void, halos_mailbox_status> Reinit(
      uint32_t channel_id) noexcept {
    const halos_mailbox_status rc = aegis_mailbox_init(&channel_, channel_id);
    if (rc != HALOS_MBX_OK) {
      return std::unexpected(rc);
    }
    return {};
  }

  // NOLINTBEGIN(bugprone-easily-swappable-parameters)
  [[nodiscard]] std::expected<void, halos_mailbox_status> TryPush(
      halos_msg_type msg_type, uint32_t flags, uint64_t now_ns,
      const halos_trajectory_payload& payload) noexcept {
    // NOLINTEND(bugprone-easily-swappable-parameters)
    const halos_mailbox_status rc =
        aegis_mailbox_try_push(&channel_, msg_type, flags, now_ns, &payload);
    if (rc != HALOS_MBX_OK) {
      return std::unexpected(rc);
    }
    return {};
  }

  // NOLINTBEGIN(bugprone-easily-swappable-parameters)
  [[nodiscard]] std::expected<void, halos_mailbox_status> TryPush(
      halos_msg_type msg_type, uint32_t flags, uint64_t now_ns,
      DofSpan position_rad, DofSpan velocity_rad_s, DofSpan torque_nm,
      DofSpan acceleration_rad_s2) noexcept {
    // NOLINTEND(bugprone-easily-swappable-parameters)
    halos_trajectory_payload payload{};
    for (size_t i = 0uz; i < kDofCount; ++i) {
      payload.position_rad[i] = position_rad[i];
      payload.velocity_rad_s[i] = velocity_rad_s[i];
      payload.torque_nm[i] = torque_nm[i];
      payload.acceleration_rad_s2[i] = acceleration_rad_s2[i];
    }
    return TryPush(msg_type, flags, now_ns, payload);
  }

  [[nodiscard]] std::expected<halos_mailbox_msg, halos_mailbox_status> TryPop(
      uint64_t now_ns) noexcept {
    halos_mailbox_msg msg{};
    const halos_mailbox_status rc =
        aegis_mailbox_try_pop(&channel_, now_ns, &msg);
    if (rc != HALOS_MBX_OK) {
      return std::unexpected(rc);
    }
    return msg;
  }

  [[nodiscard]] uint32_t ChannelId() const noexcept {
    return channel_.config.channel_id;
  }

  [[nodiscard]] uint64_t PushCount() const noexcept {
    return channel_.producer.push_count;
  }

  [[nodiscard]] uint64_t PopCount() const noexcept {
    return channel_.consumer.pop_count;
  }

  [[nodiscard]] uint64_t FullDrops() const noexcept {
    return channel_.producer.full_drops;
  }

  [[nodiscard]] uint64_t CrcErrors() const noexcept {
    return channel_.consumer.crc_errors;
  }

  [[nodiscard]] uint64_t SeqGaps() const noexcept {
    return channel_.consumer.seq_gaps;
  }

  [[nodiscard]] const aegis_mailbox_channel& Raw() const noexcept {
    return channel_;
  }

  [[nodiscard]] aegis_mailbox_channel& RawMut() noexcept { return channel_; }

 private:
  aegis_mailbox_channel channel_{};
};

static_assert(alignof(MailboxChannel) == kCacheLineBytes,
              "MailboxChannel must maintain 128-byte cache-line alignment");
static_assert(sizeof(MailboxChannel) == sizeof(aegis_mailbox_channel),
              "MailboxChannel must have zero layout overhead");

}  // namespace aegis_spark
