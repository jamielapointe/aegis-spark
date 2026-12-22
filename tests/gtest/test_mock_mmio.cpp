#include <gtest/gtest.h>

#include <bit>
#include <cstdint>

#include "aegis_spark/aegis_spark.h"
#include "aegis_spark/aegis_spark.hpp"

class HalosMockMmioTest : public ::testing::Test {
 protected:
  static constexpr uint32_t kCtrlEnableMask = (1U << 0U);
  static constexpr uint32_t kCtrlTxEnMask = (1U << 1U);
  static constexpr uint32_t kCtrlRxEnMask = (1U << 2U);
  static constexpr uint32_t kCtrlLoopbackMask = (1U << 7U);

  static constexpr uint32_t kStatusTxEmptyMask = (1U << 0U);
  static constexpr uint32_t kStatusRxFullMask = (1U << 1U);
  static constexpr uint32_t kStatusBusyMask = (1U << 2U);
  static constexpr uint32_t kStatusErrOvrMask = (1U << 3U);

  void SetUp() override {
    aegis_spark::RuntimeGuard::EnsureInitialized();
    // Reset volatile mock registers using full 32-bit stores
    aegis_mock_uart0_dr = 0U;
    aegis_mock_uart0_sr = kStatusTxEmptyMask;
    aegis_mock_uart0_cr = 0U;
    aegis_mock_uart0_baud = 0U;
  }
};

TEST_F(HalosMockMmioTest, MemoryAddressesAccessibleWithoutSigsegv) {
  EXPECT_NO_FATAL_FAILURE({
    aegis_mock_uart0_dr = 0xAAU;
    aegis_mock_uart0_sr = 0x01U;
    aegis_mock_uart0_cr = 0x03U;
    aegis_mock_uart0_baud = 115200U;

    EXPECT_EQ(aegis_mock_uart0_dr, 0xAAU);
    EXPECT_EQ(aegis_mock_uart0_sr, 0x01U);
    EXPECT_EQ(aegis_mock_uart0_cr, 0x03U);
    EXPECT_EQ(aegis_mock_uart0_baud, 115200U);
  });
}

TEST_F(HalosMockMmioTest, ControlRegisterBitfields) {
  aegis_uart_ctrl_reg cr{};
  cr.enable = 1U;
  cr.tx_en = 1U;
  cr.rx_en = 0U;
  cr.loopback = 1U;

  aegis_mock_uart0_cr = std::bit_cast<uint32_t>(cr);

  const uint32_t raw_cr = aegis_mock_uart0_cr;
  const auto decoded = std::bit_cast<aegis_uart_ctrl_reg>(raw_cr);

  EXPECT_EQ(static_cast<uint32_t>(decoded.enable), 1U);
  EXPECT_EQ(static_cast<uint32_t>(decoded.tx_en), 1U);
  EXPECT_EQ(static_cast<uint32_t>(decoded.rx_en), 0U);
  EXPECT_EQ(static_cast<uint32_t>(decoded.loopback), 1U);

  // Bit 0 = enable (1), Bit 1 = tx_en (2), Bit 7 = loopback (128) -> 0x83
  EXPECT_EQ(raw_cr & 0xFFU,
            kCtrlEnableMask | kCtrlTxEnMask | kCtrlLoopbackMask);
  EXPECT_EQ(raw_cr & kCtrlRxEnMask, 0U);
}

TEST_F(HalosMockMmioTest, StatusRegisterBitfields) {
  aegis_uart_status_reg sr{};
  sr.tx_empty = 1U;
  sr.rx_full = 0U;
  sr.busy = 1U;
  sr.err_ovr = 0U;

  aegis_mock_uart0_sr = std::bit_cast<uint32_t>(sr);

  const uint32_t raw_sr = aegis_mock_uart0_sr;
  const auto decoded = std::bit_cast<aegis_uart_status_reg>(raw_sr);

  EXPECT_EQ(static_cast<uint32_t>(decoded.tx_empty), 1U);
  EXPECT_EQ(static_cast<uint32_t>(decoded.rx_full), 0U);
  EXPECT_EQ(static_cast<uint32_t>(decoded.busy), 1U);
  EXPECT_EQ(static_cast<uint32_t>(decoded.err_ovr), 0U);

  // Bit 0 = tx_empty (1), Bit 2 = busy (4) -> 0x05
  EXPECT_EQ(raw_sr & 0x0FU, kStatusTxEmptyMask | kStatusBusyMask);
  EXPECT_EQ(raw_sr & (kStatusRxFullMask | kStatusErrOvrMask), 0U);
}

TEST_F(HalosMockMmioTest, DataRegisterByteTransfer) {
  aegis_uart_data_reg dr{};
  dr.data = static_cast<uint32_t>('X');
  dr.reserved = 0U;

  aegis_mock_uart0_dr = std::bit_cast<uint32_t>(dr);

  const uint32_t raw_dr = aegis_mock_uart0_dr;
  const auto decoded = std::bit_cast<aegis_uart_data_reg>(raw_dr);

  EXPECT_EQ(static_cast<uint32_t>(decoded.data), static_cast<uint32_t>('X'));
  EXPECT_EQ(raw_dr & 0xFFU, static_cast<uint32_t>('X'));
}

TEST_F(HalosMockMmioTest, BaudRateDivisorConfiguration) {
  constexpr uint32_t kBaud115200 = 24'000'000U / (16U * 115200U);
  aegis_mock_uart0_baud = kBaud115200;

  EXPECT_EQ(aegis_mock_uart0_baud, kBaud115200);
}
