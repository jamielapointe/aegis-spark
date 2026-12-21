#pragma once

#ifdef __cplusplus
#include <cstddef>
#include <cstdint>
#else
#include <stddef.h>
#include <stdint.h>
#endif

#include "aegis_spark/detail/abi_macros.h"  // IWYU pragma: export

#ifdef __cplusplus
extern "C" {
#endif

#ifndef HALOS_DOF_COUNT_DEFINED
#define HALOS_DOF_COUNT_DEFINED
AEGIS_CONSTEXPR size_t HALOS_DOF_COUNT = 6U;
#endif

// NOLINTBEGIN(cppcoreguidelines-use-enum-class)
enum halos_status : int32_t {
  HALOS_OK = 0,
  HALOS_ERR_NOT_ACTIVE = 1,
  HALOS_ERR_STALE_HEARTBEAT = 2,
  HALOS_ERR_NON_FINITE_INPUT = 3,
  HALOS_ERR_TORQUE_LIMIT_EXCEEDED = 4,
};

enum halos_safety_state : uint8_t {
  HALOS_STATE_INIT = 0U,
  HALOS_STATE_ACTIVE = 1U,
  HALOS_STATE_FAULT_ESTOP = 2U,
};

enum halos_log_status : int32_t {
  HALOS_LOG_OK = 0,
  HALOS_LOG_ERR_NULL_PTR = -1,
  HALOS_LOG_ERR_IO = -2,
};
// NOLINTEND(cppcoreguidelines-use-enum-class)

struct halos_joint_cmd {
  uint64_t timestamp_ns;
  float desired_torque_nm[HALOS_DOF_COUNT];
};

struct halos_safety_envelope {
  float max_abs_torque_nm[HALOS_DOF_COUNT];
  enum halos_safety_state state;
  uint8_t reserved_pad[3];
};

static_assert(sizeof(enum halos_status) == 4U,
              "ABI requires 32-bit Halos_Status enum");
static_assert(alignof(enum halos_status) == 4U,
              "ABI requires 4-byte aligned Halos_Status enum");
static_assert(sizeof(enum halos_safety_state) == 1U,
              "ABI requires 8-bit Halos_Safety_State enum");
static_assert(alignof(enum halos_safety_state) == 1U,
              "ABI requires 1-byte aligned Halos_Safety_State enum");
static_assert(sizeof(enum halos_log_status) == 4U,
              "ABI requires 32-bit Halos_Log_Status enum");
static_assert(alignof(enum halos_log_status) == 4U,
              "ABI requires 4-byte aligned Halos_Log_Status enum");

static_assert(sizeof(struct halos_joint_cmd) == 32U,
              "ABI requires 32-byte halos_joint_cmd struct");
static_assert(alignof(struct halos_joint_cmd) == 8U,
              "ABI requires 8-byte aligned halos_joint_cmd struct");
static_assert(offsetof(struct halos_joint_cmd, timestamp_ns) == 0U,
              "timestamp_ns offset mismatch");
static_assert(offsetof(struct halos_joint_cmd, desired_torque_nm) == 8U,
              "desired_torque_nm offset mismatch");

static_assert(sizeof(struct halos_safety_envelope) == 28U,
              "ABI requires 28-byte halos_safety_envelope struct");
static_assert(alignof(struct halos_safety_envelope) == 4U,
              "ABI requires 4-byte aligned halos_safety_envelope struct");
static_assert(offsetof(struct halos_safety_envelope, max_abs_torque_nm) == 0U,
              "max_abs_torque_nm offset mismatch");
static_assert(offsetof(struct halos_safety_envelope, state) == 24U,
              "state offset mismatch");
static_assert(offsetof(struct halos_safety_envelope, reserved_pad) == 25U,
              "reserved_pad offset mismatch");

[[nodiscard]] enum halos_log_status halos_log_suite_header(void);

[[nodiscard]] enum halos_log_status halos_log_intercept_step(
    uint32_t step_id, uint64_t now_ns,
    const struct halos_joint_cmd* AEGIS_RESTRICT cmd_in,
    const struct halos_safety_envelope* AEGIS_RESTRICT env,
    const float safe_out[AEGIS_STATIC_ARRAY(HALOS_DOF_COUNT)],
    enum halos_status status);

[[nodiscard]] enum halos_log_status halos_log_suite_footer(void);

// Thin void wrappers for SPARK Ada FFI boundary (Halos_Logger package body)
void halos_c_log_suite_header(void);

void halos_c_log_intercept_step(
    uint32_t step_id, uint64_t now_ns,
    const struct halos_joint_cmd* AEGIS_RESTRICT cmd_in,
    const struct halos_safety_envelope* AEGIS_RESTRICT env,
    const float safe_out[AEGIS_STATIC_ARRAY(HALOS_DOF_COUNT)],
    enum halos_status status);

void halos_c_log_suite_footer(void);

#ifdef __cplusplus
}  // extern "C"
#endif
