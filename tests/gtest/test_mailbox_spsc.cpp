#include <gtest/gtest.h>

#include <array>
#include <bit>
#include <cstddef>
#include <cstdint>
#include <latch>
#include <limits>
#include <thread>
#include <vector>

#include "aegis_spark/aegis_spark.hpp"
#include "aegis_spark/halos_c_logger.h"
#include "aegis_spark/halos_mailbox.h"

class HalosMailboxSpscTest : public ::testing::Test {
 protected:
  void SetUp() override {
    aegis_spark::RuntimeGuard::EnsureInitialized();
    const enum halos_mailbox_status rc = aegis_mailbox_init(&channel_, 1U);
    ASSERT_EQ(rc, HALOS_MBX_OK);
  }

  alignas(128) struct aegis_mailbox_channel channel_{};
};

TEST_F(HalosMailboxSpscTest, InitChannelAnd128ByteAlignmentValidation) {
  const auto addr = std::bit_cast<uintptr_t>(&channel_);
  EXPECT_EQ(addr % AEGIS_CACHE_LINE_BYTES, 0U);
  EXPECT_EQ(alignof(decltype(channel_)), 128uz);

  EXPECT_EQ(channel_.config.magic, AEGIS_MAILBOX_MAGIC);
  EXPECT_EQ(channel_.config.version, AEGIS_MAILBOX_VERSION);
  EXPECT_EQ(channel_.config.capacity, AEGIS_MAILBOX_CAPACITY);
  EXPECT_EQ(channel_.config.channel_id, 1U);
  EXPECT_EQ(channel_.producer.push_count, 0ULL);
  EXPECT_EQ(channel_.consumer.pop_count, 0ULL);
  EXPECT_EQ(channel_.producer.full_drops, 0ULL);
  EXPECT_EQ(channel_.consumer.crc_errors, 0ULL);
  EXPECT_EQ(channel_.consumer.seq_gaps, 0ULL);
}

TEST_F(HalosMailboxSpscTest, Rejects64ByteMisalignedAddress) {
  alignas(128) std::array<std::byte, sizeof(aegis_mailbox_channel) + 128uz>
      raw_storage{};
  const auto misaligned_addr =
      std::bit_cast<uintptr_t>(raw_storage.data()) + 64U;
  auto* const misaligned_chan =
      std::bit_cast<aegis_mailbox_channel*>(misaligned_addr);

  EXPECT_EQ(aegis_mailbox_init(misaligned_chan, 2U), HALOS_MBX_ERR_UNALIGNED);
  EXPECT_EQ(aegis_mailbox_init(nullptr, 2U), HALOS_MBX_ERR_NULL_PTR);
}

TEST_F(HalosMailboxSpscTest, EmptyChannelReturnsEmpty) {
  struct halos_mailbox_msg popped_msg{};
  const enum halos_mailbox_status rc =
      aegis_mailbox_try_pop(&channel_, 1'000'000ULL, &popped_msg);
  EXPECT_EQ(rc, HALOS_MBX_ERR_EMPTY);
}

TEST_F(HalosMailboxSpscTest, SingleMessagePushAndPop) {
  struct halos_trajectory_payload payload{};
  for (size_t i = 0uz; i < HALOS_DOF_COUNT; ++i) {
    payload.position_rad[i] = static_cast<float>(i) * 0.1F;
    payload.velocity_rad_s[i] = 1.0F;
    payload.torque_nm[i] = 5.0F;
    payload.acceleration_rad_s2[i] = 0.5F;
  }

  const uint64_t send_ts = 1'000'000ULL;
  enum halos_mailbox_status rc = aegis_mailbox_try_push(
      &channel_, HALOS_MSG_KINEMATIC_CMD, 0U, send_ts, &payload);
  EXPECT_EQ(rc, HALOS_MBX_OK);

  struct halos_mailbox_msg pop_msg{};
  const uint64_t pop_ts = send_ts + 100'000ULL;
  rc = aegis_mailbox_try_pop(&channel_, pop_ts, &pop_msg);
  EXPECT_EQ(rc, HALOS_MBX_OK);

  EXPECT_EQ(pop_msg.header.sequence_id, 0ULL);
  EXPECT_EQ(pop_msg.header.timestamp_ns, send_ts);
  EXPECT_EQ(pop_msg.header.msg_type, HALOS_MSG_KINEMATIC_CMD);
  EXPECT_EQ(pop_msg.header.crc32, aegis_mailbox_crc32(&payload));

  for (size_t i = 0uz; i < HALOS_DOF_COUNT; ++i) {
    EXPECT_FLOAT_EQ(pop_msg.payload.position_rad[i],
                    static_cast<float>(i) * 0.1F);
    EXPECT_FLOAT_EQ(pop_msg.payload.velocity_rad_s[i], 1.0F);
    EXPECT_FLOAT_EQ(pop_msg.payload.torque_nm[i], 5.0F);
    EXPECT_FLOAT_EQ(pop_msg.payload.acceleration_rad_s2[i], 0.5F);
  }

  rc = aegis_mailbox_try_pop(&channel_, pop_ts, &pop_msg);
  EXPECT_EQ(rc, HALOS_MBX_ERR_EMPTY);
}

TEST_F(HalosMailboxSpscTest, RejectsNonFiniteAndOutOfRangePayloadsOnPop) {
  // 1. Push a payload containing NaN (valid CRC over raw bytes, must fail
  //    payload float validation on pop)
  struct halos_trajectory_payload nan_payload{};
  nan_payload.torque_nm[2] = std::numeric_limits<float>::quiet_NaN();
  ASSERT_EQ(aegis_mailbox_try_push(&channel_, HALOS_MSG_TORQUE_CMD, 0U,
                                   1'000'000ULL, &nan_payload),
            HALOS_MBX_OK);

  struct halos_mailbox_msg popped{};
  EXPECT_EQ(aegis_mailbox_try_pop(&channel_, 1'100'000ULL, &popped),
            HALOS_MBX_ERR_INVALID_PAYLOAD);

  // Re-init channel and test finite out-of-range torque (600.0F > 500.0F)
  ASSERT_EQ(aegis_mailbox_init(&channel_, 1U), HALOS_MBX_OK);
  struct halos_trajectory_payload oor_payload{};
  oor_payload.torque_nm[0] = 600.0F;
  ASSERT_EQ(aegis_mailbox_try_push(&channel_, HALOS_MSG_TORQUE_CMD, 0U,
                                   1'000'000ULL, &oor_payload),
            HALOS_MBX_OK);
  EXPECT_EQ(aegis_mailbox_try_pop(&channel_, 1'100'000ULL, &popped),
            HALOS_MBX_ERR_INVALID_PAYLOAD);
}

TEST_F(HalosMailboxSpscTest, TracksCrcErrorsAndSequenceGaps) {
  struct halos_trajectory_payload payload{};
  ASSERT_EQ(aegis_mailbox_try_push(&channel_, HALOS_MSG_TORQUE_CMD, 0U,
                                   1'000'000ULL, &payload),
            HALOS_MBX_OK);

  // Corrupt CRC in slot 0
  channel_.slots[0].header.crc32 ^= 0x1U;
  struct halos_mailbox_msg popped{};
  EXPECT_EQ(aegis_mailbox_try_pop(&channel_, 1'100'000ULL, &popped),
            HALOS_MBX_ERR_CRC_MISMATCH);
  EXPECT_EQ(channel_.consumer.crc_errors, 1ULL);

  // Restore CRC, corrupt sequence_id in slot 0
  channel_.slots[0].header.crc32 ^= 0x1U;
  channel_.slots[0].header.sequence_id = 99ULL;
  EXPECT_EQ(aegis_mailbox_try_pop(&channel_, 1'100'000ULL, &popped),
            HALOS_MBX_ERR_SEQ_GAP);
  EXPECT_EQ(channel_.consumer.seq_gaps, 1ULL);
}

TEST_F(HalosMailboxSpscTest, QueueCapacityAndFullHandling) {
  struct halos_trajectory_payload payload{};

  uint32_t pushed_count = 0U;
  for (uint64_t i = 0ULL; i < AEGIS_MAILBOX_CAPACITY + 4ULL; ++i) {
    const uint64_t now_ns = 1'000'000ULL + (i * 10'000ULL);
    const enum halos_mailbox_status rc = aegis_mailbox_try_push(
        &channel_, HALOS_MSG_TORQUE_CMD, 0U, now_ns, &payload);
    if (rc == HALOS_MBX_OK) {
      ++pushed_count;
    } else {
      EXPECT_EQ(rc, HALOS_MBX_ERR_FULL);
    }
  }

  EXPECT_EQ(pushed_count, AEGIS_MAILBOX_CAPACITY);
  EXPECT_EQ(channel_.producer.full_drops, 4ULL);

  for (uint64_t i = 0ULL; i < pushed_count; ++i) {
    struct halos_mailbox_msg popped{};
    const uint64_t now_ns = 1'000'000ULL + (i * 10'000ULL) + 50'000ULL;
    const enum halos_mailbox_status rc =
        aegis_mailbox_try_pop(&channel_, now_ns, &popped);
    EXPECT_EQ(rc, HALOS_MBX_OK);
    EXPECT_EQ(popped.header.sequence_id, i);
  }

  struct halos_mailbox_msg empty_msg{};
  EXPECT_EQ(aegis_mailbox_try_pop(&channel_, 2'000'000ULL, &empty_msg),
            HALOS_MBX_ERR_EMPTY);
}

TEST_F(HalosMailboxSpscTest, RejectsCorruptChannelMagic) {
  channel_.config.magic = 0xDEADBEEFULL;

  struct halos_trajectory_payload payload{};
  struct halos_mailbox_msg msg{};
  EXPECT_EQ(aegis_mailbox_try_push(&channel_, HALOS_MSG_TORQUE_CMD, 0U,
                                   1'000'000ULL, &payload),
            HALOS_MBX_ERR_CORRUPT_MAGIC);
  EXPECT_EQ(aegis_mailbox_try_pop(&channel_, 1'000'000ULL, &msg),
            HALOS_MBX_ERR_CORRUPT_MAGIC);
}

TEST_F(HalosMailboxSpscTest, ConcurrentHighThroughputStreaming) {
  // Stream 10,000 commands across lock-free SPSC channel using std::latch
  // synchronization and strictly post-join GTest assertions.
  constexpr size_t kMessageCount = 10'000uz;
  std::vector<uint64_t> received_sequences;
  received_sequences.reserve(kMessageCount);
  uint64_t crc_mismatch_count = 0ULL;
  uint64_t unexpected_error_count = 0ULL;
  std::latch start_gate{2};

  std::jthread consumer([this, &start_gate, &received_sequences,
                         &crc_mismatch_count, &unexpected_error_count] {
    start_gate.arrive_and_wait();
    size_t count = 0uz;
    while (count < kMessageCount) {
      struct halos_mailbox_msg msg{};
      const uint64_t now_ns =
          ((static_cast<uint64_t>(count) + 1ULL) * 1'000ULL) + 100ULL;
      const enum halos_mailbox_status rc =
          aegis_mailbox_try_pop(&channel_, now_ns, &msg);
      if (rc == HALOS_MBX_OK) {
        const uint32_t expected_crc = aegis_mailbox_crc32(&msg.payload);
        if (msg.header.crc32 != expected_crc) {
          ++crc_mismatch_count;
        }
        received_sequences.push_back(msg.header.sequence_id);
        ++count;
      } else if (rc == HALOS_MBX_ERR_EMPTY) {
        std::this_thread::yield();
      } else {
        ++unexpected_error_count;
        break;
      }
    }
  });

  std::jthread producer([this, &start_gate] {
    struct halos_trajectory_payload payload{};
    start_gate.arrive_and_wait();

    for (size_t seq = 0uz; seq < kMessageCount; ++seq) {
      const uint64_t now_ns = (static_cast<uint64_t>(seq) + 1ULL) * 1'000ULL;
      const float norm_pos = static_cast<float>(seq % 1000uz) * 0.001F;
      for (size_t j = 0uz; j < HALOS_DOF_COUNT; ++j) {
        payload.position_rad[j] = norm_pos;
        payload.velocity_rad_s[j] = 1.0F;
        payload.torque_nm[j] = 2.0F;
        payload.acceleration_rad_s2[j] = 0.1F;
      }

      while (aegis_mailbox_try_push(&channel_, HALOS_MSG_KINEMATIC_CMD, 0U,
                                    now_ns, &payload) == HALOS_MBX_ERR_FULL) {
        std::this_thread::yield();
      }
    }
  });

  producer.join();
  consumer.join();

  EXPECT_EQ(crc_mismatch_count, 0ULL);
  EXPECT_EQ(unexpected_error_count, 0ULL);
  ASSERT_EQ(received_sequences.size(), kMessageCount);
  for (size_t i = 0uz; i < kMessageCount; ++i) {
    EXPECT_EQ(received_sequences[i], static_cast<uint64_t>(i));
  }
}
