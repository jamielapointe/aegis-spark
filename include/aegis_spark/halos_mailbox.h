#pragma once

#include "aegis_spark/detail/abi_macros.h"
#include "aegis_spark/detail/stdbit_shim.h"  // IWYU pragma: export

#ifdef __cplusplus
#include <atomic>
#include <cstddef>
#include <cstdint>

using aegis_atomic_u64 = std::atomic<uint64_t>;
static_assert(std::atomic<uint64_t>::is_always_lock_free,
              "64-bit atomics must be lock-free");
extern "C" {
#else
#include <stdatomic.h>
#include <stddef.h>
#include <stdint.h>

typedef _Atomic uint64_t aegis_atomic_u64;
static_assert(ATOMIC_LLONG_LOCK_FREE == 2, "64-bit atomics must be lock-free");
#endif

static_assert(sizeof(aegis_atomic_u64) == 8U,
              "aegis_atomic_u64 must be 64 bits");
static_assert(alignof(aegis_atomic_u64) == 8U,
              "aegis_atomic_u64 must be 8-byte aligned");

#if defined(__BYTE_ORDER__) && defined(__ORDER_LITTLE_ENDIAN__)
static_assert(__BYTE_ORDER__ == __ORDER_LITTLE_ENDIAN__,
              "Aegis-SPARK mailbox ABI requires little-endian byte order");
#endif

AEGIS_CONSTEXPR size_t AEGIS_CACHE_LINE_BYTES = 128U;
AEGIS_CONSTEXPR uint64_t AEGIS_MAILBOX_MAGIC =
    0x41454749534D4258ULL;  // "AEGISMBX"
AEGIS_CONSTEXPR uint32_t AEGIS_MAILBOX_VERSION = 1U;
AEGIS_CONSTEXPR uint32_t AEGIS_MAILBOX_CAPACITY = 16U;
AEGIS_CONSTEXPR uint32_t AEGIS_MAILBOX_SLOT_SIZE = 128U;
AEGIS_CONSTEXPR uint64_t AEGIS_MAILBOX_MAX_AGE_NS = 5'000'000ULL;

static_assert(AEGIS_MAILBOX_CAPACITY > 0U,
              "Mailbox ring capacity must be non-zero");
static_assert((AEGIS_MAILBOX_CAPACITY & (AEGIS_MAILBOX_CAPACITY - 1U)) == 0U,
              "Mailbox ring capacity must be a power of two");

#ifndef HALOS_DOF_COUNT_DEFINED
#define HALOS_DOF_COUNT_DEFINED
AEGIS_CONSTEXPR size_t HALOS_DOF_COUNT = 6U;
#endif

// NOLINTBEGIN(cppcoreguidelines-use-enum-class)
enum halos_msg_type : uint32_t {
  HALOS_MSG_NONE = 0U,
  HALOS_MSG_TORQUE_CMD = 1U,
  HALOS_MSG_KINEMATIC_CMD = 2U,
  HALOS_MSG_HEARTBEAT_PET = 3U,
  HALOS_MSG_RESET_FAULT = 4U,
  HALOS_MSG_EMERGENCY_STOP = 5U,
};

enum halos_mailbox_flags : uint32_t {
  HALOS_MBX_FLAG_NONE = 0U,
  HALOS_MBX_FLAG_VALID = (1U << 0U),
  HALOS_MBX_FLAG_ACK_REQ = (1U << 1U),
  HALOS_MBX_FLAG_DEGRADED = (1U << 2U),
  HALOS_MBX_FLAG_ESTOP = (1U << 3U),
};

enum halos_mailbox_status : int32_t {
  HALOS_MBX_OK = 0,
  HALOS_MBX_ERR_EMPTY = 1,
  HALOS_MBX_ERR_FULL = 2,
  HALOS_MBX_ERR_NULL_PTR = 3,
  HALOS_MBX_ERR_UNALIGNED = 4,
  HALOS_MBX_ERR_CORRUPT_MAGIC = 5,
  HALOS_MBX_ERR_VERSION_MISMATCH = 6,
  HALOS_MBX_ERR_SEQ_GAP = 7,
  HALOS_MBX_ERR_OVERRUN = 8,
  HALOS_MBX_ERR_CRC_MISMATCH = 9,
  HALOS_MBX_ERR_INVALID_PAYLOAD = 10,
  HALOS_MBX_ERR_STALE_TIMESTAMP = 11,
  HALOS_MBX_ERR_INVALID_MSG_TYPE = 12,
};
// NOLINTEND(cppcoreguidelines-use-enum-class)

struct halos_mailbox_header {
  uint64_t sequence_id;
  uint64_t timestamp_ns;
  enum halos_msg_type msg_type;
  uint32_t flags;
  uint32_t crc32;
  uint32_t reserved;
};

struct halos_trajectory_payload {
  float position_rad[HALOS_DOF_COUNT];
  float velocity_rad_s[HALOS_DOF_COUNT];
  float torque_nm[HALOS_DOF_COUNT];
  float acceleration_rad_s2[HALOS_DOF_COUNT];
};

struct halos_mailbox_msg {
  struct halos_mailbox_header header;
  struct halos_trajectory_payload payload;
};

struct aegis_mailbox_config {
  alignas(64) uint64_t magic;
  uint32_t version;
  uint32_t capacity;
  uint32_t slot_size;
  uint32_t channel_id;
  uint8_t reserved[40];
};

struct aegis_mailbox_producer {
  alignas(64) aegis_atomic_u64 tail;
  uint64_t cached_head;
  uint64_t push_count;
  uint64_t full_drops;
  uint8_t reserved[32];
};

struct aegis_mailbox_consumer {
  alignas(64) aegis_atomic_u64 head;
  uint64_t cached_tail;
  uint64_t pop_count;
  uint64_t crc_errors;
  uint64_t seq_gaps;
  uint8_t reserved[24];
};

struct aegis_mailbox_channel {
  alignas(128) struct aegis_mailbox_config config;
  struct aegis_mailbox_producer producer;
  struct aegis_mailbox_consumer consumer;
  alignas(64) uint8_t reserved_line[64];
  alignas(64) struct halos_mailbox_msg slots[AEGIS_MAILBOX_CAPACITY];
};

// Compile-Time Layout, Alignment, and Field-Offset Parity Assertions
static_assert(sizeof(enum halos_msg_type) == 4U, "msg_type size mismatch");
static_assert(alignof(enum halos_msg_type) == 4U, "msg_type align mismatch");
static_assert(sizeof(enum halos_mailbox_flags) == 4U, "flags size mismatch");
static_assert(alignof(enum halos_mailbox_flags) == 4U, "flags align mismatch");
static_assert(sizeof(enum halos_mailbox_status) == 4U, "status size mismatch");
static_assert(alignof(enum halos_mailbox_status) == 4U,
              "status align mismatch");

static_assert(sizeof(struct halos_mailbox_header) == 32U,
              "Header size mismatch");
static_assert(alignof(struct halos_mailbox_header) == 8U,
              "Header alignment mismatch");
static_assert(offsetof(struct halos_mailbox_header, sequence_id) == 0U,
              "sequence_id offset mismatch");
static_assert(offsetof(struct halos_mailbox_header, timestamp_ns) == 8U,
              "timestamp_ns offset mismatch");
static_assert(offsetof(struct halos_mailbox_header, msg_type) == 16U,
              "msg_type offset mismatch");
static_assert(offsetof(struct halos_mailbox_header, flags) == 20U,
              "flags offset mismatch");
static_assert(offsetof(struct halos_mailbox_header, crc32) == 24U,
              "crc32 offset mismatch");
static_assert(offsetof(struct halos_mailbox_header, reserved) == 28U,
              "reserved offset mismatch");

static_assert(sizeof(struct halos_trajectory_payload) == 96U,
              "Payload size mismatch");
static_assert(alignof(struct halos_trajectory_payload) == 4U,
              "Payload alignment mismatch");
static_assert(offsetof(struct halos_trajectory_payload, position_rad) == 0U,
              "position_rad offset mismatch");
static_assert(offsetof(struct halos_trajectory_payload, velocity_rad_s) == 24U,
              "velocity_rad_s offset mismatch");
static_assert(offsetof(struct halos_trajectory_payload, torque_nm) == 48U,
              "torque_nm offset mismatch");
static_assert(offsetof(struct halos_trajectory_payload, acceleration_rad_s2) ==
                  72U,
              "acceleration_rad_s2 offset mismatch");

static_assert(sizeof(struct halos_mailbox_msg) == 128U,
              "Message size mismatch");
static_assert(alignof(struct halos_mailbox_msg) == 8U,
              "Message alignment mismatch");
static_assert(offsetof(struct halos_mailbox_msg, header) == 0U,
              "header offset mismatch");
static_assert(offsetof(struct halos_mailbox_msg, payload) == 32U,
              "payload offset mismatch");

static_assert(sizeof(struct aegis_mailbox_config) == 64U,
              "Config size mismatch");
static_assert(alignof(struct aegis_mailbox_config) == 64U,
              "Config alignment mismatch");
static_assert(offsetof(struct aegis_mailbox_config, magic) == 0U,
              "magic offset mismatch");
static_assert(offsetof(struct aegis_mailbox_config, version) == 8U,
              "version offset mismatch");
static_assert(offsetof(struct aegis_mailbox_config, capacity) == 12U,
              "capacity offset mismatch");
static_assert(offsetof(struct aegis_mailbox_config, slot_size) == 16U,
              "slot_size offset mismatch");
static_assert(offsetof(struct aegis_mailbox_config, channel_id) == 20U,
              "channel_id offset mismatch");
static_assert(offsetof(struct aegis_mailbox_config, reserved) == 24U,
              "config.reserved offset mismatch");

static_assert(sizeof(struct aegis_mailbox_producer) == 64U,
              "Producer size mismatch");
static_assert(alignof(struct aegis_mailbox_producer) == 64U,
              "Producer alignment mismatch");
static_assert(offsetof(struct aegis_mailbox_producer, tail) == 0U,
              "tail offset mismatch");
static_assert(offsetof(struct aegis_mailbox_producer, cached_head) == 8U,
              "cached_head offset mismatch");
static_assert(offsetof(struct aegis_mailbox_producer, push_count) == 16U,
              "push_count offset mismatch");
static_assert(offsetof(struct aegis_mailbox_producer, full_drops) == 24U,
              "full_drops offset mismatch");
static_assert(offsetof(struct aegis_mailbox_producer, reserved) == 32U,
              "producer.reserved offset mismatch");

static_assert(sizeof(struct aegis_mailbox_consumer) == 64U,
              "Consumer size mismatch");
static_assert(alignof(struct aegis_mailbox_consumer) == 64U,
              "Consumer alignment mismatch");
static_assert(offsetof(struct aegis_mailbox_consumer, head) == 0U,
              "head offset mismatch");
static_assert(offsetof(struct aegis_mailbox_consumer, cached_tail) == 8U,
              "cached_tail offset mismatch");
static_assert(offsetof(struct aegis_mailbox_consumer, pop_count) == 16U,
              "pop_count offset mismatch");
static_assert(offsetof(struct aegis_mailbox_consumer, crc_errors) == 24U,
              "crc_errors offset mismatch");
static_assert(offsetof(struct aegis_mailbox_consumer, seq_gaps) == 32U,
              "seq_gaps offset mismatch");
static_assert(offsetof(struct aegis_mailbox_consumer, reserved) == 40U,
              "consumer.reserved offset mismatch");

static_assert(sizeof(struct aegis_mailbox_channel) == 2304U,
              "Channel size mismatch");
static_assert(alignof(struct aegis_mailbox_channel) == AEGIS_CACHE_LINE_BYTES,
              "Channel 128-byte cache-line alignment mismatch");
static_assert(offsetof(struct aegis_mailbox_channel, config) == 0U,
              "channel.config offset mismatch");
static_assert(offsetof(struct aegis_mailbox_channel, producer) == 64U,
              "channel.producer offset mismatch");
static_assert(offsetof(struct aegis_mailbox_channel, consumer) == 128U,
              "channel.consumer offset mismatch");
static_assert(offsetof(struct aegis_mailbox_channel, reserved_line) == 192U,
              "channel.reserved_line offset mismatch");
static_assert(offsetof(struct aegis_mailbox_channel, slots) == 256U,
              "channel.slots offset mismatch");

// Exported Host SIL simulation channel instance (128-byte cache-line aligned)
// NOLINTBEGIN(cppcoreguidelines-avoid-non-const-global-variables)
extern struct aegis_mailbox_channel aegis_sim_mailbox;
// NOLINTEND(cppcoreguidelines-avoid-non-const-global-variables)

// Stateless Gold-proved SPARK Ada message validator (Halos_Mailbox)
// NOLINTBEGIN(bugprone-easily-swappable-parameters)
void halos_mailbox_validate_message(uint64_t magic, uint32_t version,
                                    uint64_t expected_seq, uint64_t now_ns,
                                    const struct halos_mailbox_msg* raw_msg,
                                    enum halos_mailbox_status* status);
// NOLINTEND(bugprone-easily-swappable-parameters)

// Producer & Channel APIs (ISO C23)
[[nodiscard]] enum halos_mailbox_status aegis_mailbox_init(
    struct aegis_mailbox_channel* chan, uint32_t channel_id);

// NOLINTBEGIN(bugprone-easily-swappable-parameters)
[[nodiscard]] enum halos_mailbox_status aegis_mailbox_try_push(
    struct aegis_mailbox_channel* chan, enum halos_msg_type msg_type,
    uint32_t flags, uint64_t now_ns,
    const struct halos_trajectory_payload* payload);
// NOLINTEND(bugprone-easily-swappable-parameters)

[[nodiscard]] enum halos_mailbox_status aegis_mailbox_try_pop(
    struct aegis_mailbox_channel* chan, uint64_t now_ns,
    struct halos_mailbox_msg* msg_out);

[[nodiscard]] uint32_t aegis_mailbox_crc32(
    const struct halos_trajectory_payload* payload);

#ifdef __cplusplus
}  // extern "C"
#endif
