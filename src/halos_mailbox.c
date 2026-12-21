#include "aegis_spark/halos_mailbox.h"

#include <stdatomic.h>
#include <stddef.h>
#include <stdint.h>

#if !(defined(AEGIS_HAS_SPARK_KERNEL) && AEGIS_HAS_SPARK_KERNEL)
#if __has_include(<math.h>)
#include <math.h>
#define AEGIS_ISFINITE(val) isfinite(val)
#define AEGIS_FABSF(val) fabsf(val)
#else
#define AEGIS_ISFINITE(val) __builtin_isfinite(val)
#define AEGIS_FABSF(val) __builtin_fabsf(val)
#endif

#include "aegis_spark/detail/abi_macros.h"

static constexpr float AEGIS_MBX_MAX_ABS_POS_RAD = 6.283185307F;
static constexpr float AEGIS_MBX_MAX_ABS_VEL_RAD_S = 50.0F;
static constexpr float AEGIS_MBX_MAX_ABS_TORQUE_NM = 500.0F;
static constexpr float AEGIS_MBX_MAX_ABS_ACCEL_RAD_S2 = 500.0F;
#endif

// Static Host SIL simulation channel instance (128-byte cache-line aligned)
// NOLINTBEGIN(cppcoreguidelines-avoid-non-const-global-variables)
alignas(128) struct aegis_mailbox_channel aegis_sim_mailbox = {};
// NOLINTEND(cppcoreguidelines-avoid-non-const-global-variables)

uint32_t aegis_mailbox_crc32(const struct halos_trajectory_payload* payload) {
  if (payload == nullptr) {
    return 0U;
  }

  const uint8_t* const bytes = (const uint8_t*)payload;
  uint32_t crc = 0xFFFFFFFFU;

  for (size_t i = 0U; i < sizeof(struct halos_trajectory_payload); ++i) {
    crc ^= (uint32_t)bytes[i];
    for (size_t bit = 0U; bit < 8U; ++bit) {
      if ((crc & 1U) != 0U) {
        crc = (crc >> 1U) ^ 0xEDB88320U;
      } else {
        crc >>= 1U;
      }
    }
  }

  return crc ^ 0xFFFFFFFFU;
}

#if !(defined(AEGIS_HAS_SPARK_KERNEL) && AEGIS_HAS_SPARK_KERNEL)
[[nodiscard]] static bool scalar_in_bound_c23(float val, float max_abs) {
  return AEGIS_ISFINITE(val) && AEGIS_FABSF(val) <= max_abs;
}

[[nodiscard]] static bool validate_payload_floats_c23(
    const struct halos_trajectory_payload* payload) {
  for (size_t i = 0U; i < HALOS_DOF_COUNT; ++i) {
    if (!scalar_in_bound_c23(payload->position_rad[i],
                             AEGIS_MBX_MAX_ABS_POS_RAD) ||
        !scalar_in_bound_c23(payload->velocity_rad_s[i],
                             AEGIS_MBX_MAX_ABS_VEL_RAD_S) ||
        !scalar_in_bound_c23(payload->torque_nm[i],
                             AEGIS_MBX_MAX_ABS_TORQUE_NM) ||
        !scalar_in_bound_c23(payload->acceleration_rad_s2[i],
                             AEGIS_MBX_MAX_ABS_ACCEL_RAD_S2)) {
      return false;
    }
  }
  return true;
}

// NOLINTBEGIN(bugprone-easily-swappable-parameters)
[[nodiscard]] static enum halos_mailbox_status
aegis_mailbox_validate_message_c23(uint64_t magic, uint32_t version,
                                   uint64_t expected_seq, uint64_t now_ns,
                                   const struct halos_mailbox_msg* raw_msg) {
  // NOLINTEND(bugprone-easily-swappable-parameters)
  if (magic != AEGIS_MAILBOX_MAGIC) {
    return HALOS_MBX_ERR_CORRUPT_MAGIC;
  }
  if (version != AEGIS_MAILBOX_VERSION) {
    return HALOS_MBX_ERR_VERSION_MISMATCH;
  }
  if (raw_msg->header.sequence_id != expected_seq) {
    return HALOS_MBX_ERR_SEQ_GAP;
  }
  if (raw_msg->header.msg_type == HALOS_MSG_NONE ||
      raw_msg->header.msg_type > HALOS_MSG_EMERGENCY_STOP) {
    return HALOS_MBX_ERR_INVALID_MSG_TYPE;
  }
  if ((raw_msg->header.flags & (uint32_t)HALOS_MBX_FLAG_VALID) == 0U) {
    return HALOS_MBX_ERR_INVALID_PAYLOAD;
  }
  if (raw_msg->header.crc32 != aegis_mailbox_crc32(&raw_msg->payload)) {
    return HALOS_MBX_ERR_CRC_MISMATCH;
  }
  uint64_t age_ns = 0ULL;
  if (aegis_ckd_sub_u64(&age_ns, now_ns, raw_msg->header.timestamp_ns) ||
      age_ns > AEGIS_MAILBOX_MAX_AGE_NS) {
    return HALOS_MBX_ERR_STALE_TIMESTAMP;
  }
  if (!validate_payload_floats_c23(&raw_msg->payload)) {
    return HALOS_MBX_ERR_INVALID_PAYLOAD;
  }
  return HALOS_MBX_OK;
}
#endif

enum halos_mailbox_status aegis_mailbox_init(struct aegis_mailbox_channel* chan,
                                             uint32_t channel_id) {
  if (chan == nullptr) {
    return HALOS_MBX_ERR_NULL_PTR;
  }

  if (((uintptr_t)chan % AEGIS_CACHE_LINE_BYTES) != 0U) {
    return HALOS_MBX_ERR_UNALIGNED;
  }

  *chan = (struct aegis_mailbox_channel){
      .config =
          {
              .magic = AEGIS_MAILBOX_MAGIC,
              .version = AEGIS_MAILBOX_VERSION,
              .capacity = AEGIS_MAILBOX_CAPACITY,
              .slot_size = AEGIS_MAILBOX_SLOT_SIZE,
              .channel_id = channel_id,
          },
  };
  atomic_store_explicit(&chan->producer.tail, 0ULL, memory_order_relaxed);
  atomic_store_explicit(&chan->consumer.head, 0ULL, memory_order_relaxed);

  return HALOS_MBX_OK;
}

// NOLINTBEGIN(bugprone-easily-swappable-parameters)
enum halos_mailbox_status aegis_mailbox_try_push(
    struct aegis_mailbox_channel* chan, enum halos_msg_type msg_type,
    uint32_t flags, uint64_t now_ns,
    const struct halos_trajectory_payload* payload) {
  // NOLINTEND(bugprone-easily-swappable-parameters)
  if (chan == nullptr || payload == nullptr) {
    return HALOS_MBX_ERR_NULL_PTR;
  }

  if (chan->config.magic != AEGIS_MAILBOX_MAGIC) {
    return HALOS_MBX_ERR_CORRUPT_MAGIC;
  }

  if (chan->config.version != AEGIS_MAILBOX_VERSION) {
    return HALOS_MBX_ERR_VERSION_MISMATCH;
  }

  if (msg_type == HALOS_MSG_NONE || msg_type > HALOS_MSG_EMERGENCY_STOP) {
    return HALOS_MBX_ERR_INVALID_MSG_TYPE;
  }

  const uint64_t tail =
      atomic_load_explicit(&chan->producer.tail, memory_order_relaxed);
  uint64_t cached_head = chan->producer.cached_head;

  if ((tail - cached_head) >= AEGIS_MAILBOX_CAPACITY) {
    cached_head =
        atomic_load_explicit(&chan->consumer.head, memory_order_acquire);
    chan->producer.cached_head = cached_head;
    if ((tail - cached_head) >= AEGIS_MAILBOX_CAPACITY) {
      chan->producer.full_drops++;
      return HALOS_MBX_ERR_FULL;
    }
  }

  const uint32_t slot_idx =
      (uint32_t)(tail & (uint64_t)(AEGIS_MAILBOX_CAPACITY - 1U));
  struct halos_mailbox_msg* const slot = &chan->slots[slot_idx];

  slot->payload = *payload;
  slot->header.sequence_id = tail;
  slot->header.timestamp_ns = now_ns;
  slot->header.msg_type = msg_type;
  slot->header.flags = flags | (uint32_t)HALOS_MBX_FLAG_VALID;
  slot->header.crc32 = aegis_mailbox_crc32(payload);
  slot->header.reserved = 0U;

  atomic_store_explicit(&chan->producer.tail, tail + 1ULL,
                        memory_order_release);
  chan->producer.push_count++;

  return HALOS_MBX_OK;
}

enum halos_mailbox_status aegis_mailbox_try_pop(
    struct aegis_mailbox_channel* chan, uint64_t now_ns,
    struct halos_mailbox_msg* msg_out) {
  if (chan == nullptr || msg_out == nullptr) {
    return HALOS_MBX_ERR_NULL_PTR;
  }

  if (chan->config.magic != AEGIS_MAILBOX_MAGIC) {
    return HALOS_MBX_ERR_CORRUPT_MAGIC;
  }

  if (chan->config.version != AEGIS_MAILBOX_VERSION) {
    return HALOS_MBX_ERR_VERSION_MISMATCH;
  }

  const uint64_t head =
      atomic_load_explicit(&chan->consumer.head, memory_order_relaxed);
  uint64_t cached_tail = chan->consumer.cached_tail;

  if (head == cached_tail) {
    cached_tail =
        atomic_load_explicit(&chan->producer.tail, memory_order_acquire);
    chan->consumer.cached_tail = cached_tail;
    if (head == cached_tail) {
      return HALOS_MBX_ERR_EMPTY;
    }
  }

  const uint32_t slot_idx =
      (uint32_t)(head & (uint64_t)(AEGIS_MAILBOX_CAPACITY - 1U));
  *msg_out = chan->slots[slot_idx];

  enum halos_mailbox_status val_status = HALOS_MBX_ERR_INVALID_PAYLOAD;
#if defined(AEGIS_HAS_SPARK_KERNEL) && AEGIS_HAS_SPARK_KERNEL
  halos_mailbox_validate_message(chan->config.magic, chan->config.version, head,
                                 now_ns, msg_out, &val_status);
#else
  val_status = aegis_mailbox_validate_message_c23(
      chan->config.magic, chan->config.version, head, now_ns, msg_out);
#endif

  if (val_status != HALOS_MBX_OK) {
    if (val_status == HALOS_MBX_ERR_SEQ_GAP) {
      chan->consumer.seq_gaps++;
    } else if (val_status == HALOS_MBX_ERR_CRC_MISMATCH) {
      chan->consumer.crc_errors++;
    }
    return val_status;
  }

  atomic_store_explicit(&chan->consumer.head, head + 1ULL,
                        memory_order_release);
  chan->consumer.pop_count++;

  return HALOS_MBX_OK;
}
