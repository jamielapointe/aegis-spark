pragma Ada_2022;
with AUnit.Assertions;        use AUnit.Assertions;
with Aegis.HAL.Registers;
with Interfaces;              use Interfaces;
with System;
use type System.Address;
with System.Storage_Elements; use System.Storage_Elements;
with Uart0_Mmio;

package body Test_Qnx_Hal is

   type Aligned_Aperture_Buffer is array (1 .. 128) of aliased Unsigned_8 with Alignment => 64;

   overriding
   function Name (T : Test_Case) return AUnit.Message_String is
      pragma Unreferenced (T);
   begin
      return AUnit.Format ("Halos.HAL.QNX_AArch64_Registers");
   end Name;

   overriding
   procedure Register_Tests (T : in out Test_Case) is
      use AUnit.Test_Cases.Registration;
   begin
      Register_Routine
        (T,
         Test_Valid_64B_Aligned_Aperture_Bind'Access,
         "Test Valid 64-Byte Aligned QNX Virtual Aperture Binding");
      Register_Routine
        (T,
         Test_Null_And_Map_Failed_Rejection'Access,
         "Test Null_Address and QNX MAP_FAILED Aperture Rejection");
      Register_Routine
        (T,
         Test_Misaligned_And_Undersized_Rejection'Access,
         "Test 2-Byte Misaligned and < 64 B Length Aperture Rejection");
      Register_Routine
        (T,
         Test_Uart0_Init_Tx_Status_And_Reset'Access,
         "Test QNX UART0 Baud Divisors, TX Byte/String, Status, and Reset");
      Register_Routine
        (T, Test_Uart0_Status_Stall_Timeout'Access, "Test QNX UART0 Status Stall Bounded Timeout");
   end Register_Tests;

   pragma
     Compile_Time_Error
       (Aegis.HAL.Registers.Fsi_Uart0_Phys_Base /= 16#4000_1000#,
        "IGX Thor FSI UART0 physical base must equal 0x4000_1000");
   pragma
     Compile_Time_Error
       (Aegis.HAL.Registers.Qnx_Prot_Rw_Nocache /= 16#0B00#,
        "QNX PROT_READ|PROT_WRITE|PROT_NOCACHE must equal 0x0B00");

   procedure Test_Valid_64B_Aligned_Aperture_Bind (T : in out AUnit.Test_Cases.Test_Case'Class) is
      pragma Unreferenced (T);
      Aperture_Buf : aliased Aligned_Aperture_Buffer := [others => 0];
      Success      : Boolean;
   begin
      Aegis.HAL.Registers.Qnx_Reset_Aperture;
      Assert
        (not Aegis.HAL.Registers.Qnx_Is_Hardware_Mapped,
         "QNX aperture must start unmapped after reset");
      Assert
        (Aegis.HAL.Registers.Qnx_Get_Aperture_Base = System.Null_Address,
         "QNX aperture base must start at Null_Address");
      Assert
        (Aegis.HAL.Registers.Qnx_Get_Aperture_Bytes = 0,
         "QNX aperture byte length must start at 0");

      Aegis.HAL.Registers.Qnx_Bind_Virtual_Aperture
        (Virt_Base    => Aperture_Buf'Address,
         Mapped_Bytes => Aegis.HAL.Registers.Min_Uart0_Aperture_Bytes,
         Success      => Success);

      Assert (Success, "64-byte aligned >= 64 B aperture bind must succeed");
      Assert
        (Aegis.HAL.Registers.Qnx_Is_Hardware_Mapped,
         "Qnx_Is_Hardware_Mapped must be True after valid bind");
      Assert
        (Aegis.HAL.Registers.Qnx_Get_Aperture_Base = Aperture_Buf'Address,
         "Qnx_Get_Aperture_Base must match bound buffer address");
      Assert
        (Aegis.HAL.Registers.Qnx_Get_Aperture_Bytes = Aegis.HAL.Registers.Min_Uart0_Aperture_Bytes,
         "Qnx_Get_Aperture_Bytes must match 64-byte minimum aperture");

      Aegis.HAL.Registers.Qnx_Reset_Aperture;
   end Test_Valid_64B_Aligned_Aperture_Bind;

   procedure Test_Null_And_Map_Failed_Rejection (T : in out AUnit.Test_Cases.Test_Case'Class) is
      pragma Unreferenced (T);
      Map_Failed_Umax  : constant System.Address := To_Address (Integer_Address'Last);
      Map_Failed_Slast : constant System.Address :=
        To_Address (Integer_Address (Storage_Offset'Last));
      Success          : Boolean;
   begin
      Aegis.HAL.Registers.Qnx_Reset_Aperture;

      Aegis.HAL.Registers.Qnx_Bind_Virtual_Aperture
        (Virt_Base    => System.Null_Address,
         Mapped_Bytes => Aegis.HAL.Registers.Fsi_Uart0_Aperture_Bytes,
         Success      => Success);
      Assert (not Success, "Null_Address must be rejected");
      Assert
        (not Aegis.HAL.Registers.Qnx_Is_Hardware_Mapped,
         "Aperture must remain unmapped after Null_Address rejection");

      Aegis.HAL.Registers.Qnx_Bind_Virtual_Aperture
        (Virt_Base    => Map_Failed_Umax,
         Mapped_Bytes => Aegis.HAL.Registers.Fsi_Uart0_Aperture_Bytes,
         Success      => Success);
      Assert (not Success, "QNX MAP_FAILED (-1 / Integer_Address'Last) must be rejected");
      Assert
        (not Aegis.HAL.Registers.Qnx_Is_Hardware_Mapped,
         "Aperture must remain unmapped after MAP_FAILED rejection");

      Aegis.HAL.Registers.Qnx_Bind_Virtual_Aperture
        (Virt_Base    => Map_Failed_Slast,
         Mapped_Bytes => Aegis.HAL.Registers.Fsi_Uart0_Aperture_Bytes,
         Success      => Success);
      Assert (not Success, "To_Address (Storage_Offset'Last) must be rejected");
      Assert
        (not Aegis.HAL.Registers.Qnx_Is_Hardware_Mapped,
         "Aperture must remain unmapped after Storage_Offset'Last rejection");
   end Test_Null_And_Map_Failed_Rejection;

   procedure Test_Misaligned_And_Undersized_Rejection (T : in out AUnit.Test_Cases.Test_Case'Class)
   is
      pragma Unreferenced (T);
      Aperture_Buf : aliased Aligned_Aperture_Buffer := [others => 0];
      Success      : Boolean;
   begin
      Aegis.HAL.Registers.Qnx_Reset_Aperture;

      --  2-byte misaligned address ((Raw_Addr mod 4) = 2 /= 0)
      Aegis.HAL.Registers.Qnx_Bind_Virtual_Aperture
        (Virt_Base    => Aperture_Buf (Aperture_Buf'First + 2)'Address,
         Mapped_Bytes => Aegis.HAL.Registers.Fsi_Uart0_Aperture_Bytes,
         Success      => Success);
      Assert (not Success, "2-byte misaligned virtual address must be rejected");
      Assert
        (not Aegis.HAL.Registers.Qnx_Is_Hardware_Mapped,
         "Aperture must remain unmapped after 2-byte misaligned rejection");

      --  Undersized (< 64 B) aperture length
      Aegis.HAL.Registers.Qnx_Bind_Virtual_Aperture
        (Virt_Base    => Aperture_Buf'Address,
         Mapped_Bytes => Aegis.HAL.Registers.Min_Uart0_Aperture_Bytes - 1,
         Success      => Success);
      Assert (not Success, "Aperture length 63 B (< 64 B) must be rejected");

      Aegis.HAL.Registers.Qnx_Bind_Virtual_Aperture
        (Virt_Base => Aperture_Buf'Address, Mapped_Bytes => 0, Success => Success);
      Assert (not Success, "Zero-length aperture must be rejected");
      Assert
        (not Aegis.HAL.Registers.Qnx_Is_Hardware_Mapped,
         "Aperture must remain unmapped after < 64 B rejections");
   end Test_Misaligned_And_Undersized_Rejection;

   procedure Test_Uart0_Init_Tx_Status_And_Reset (T : in out AUnit.Test_Cases.Test_Case'Class) is
      pragma Unreferenced (T);
      Aperture_Buf : aliased Aligned_Aperture_Buffer := [others => 0];
      Success      : Boolean;
      Timed_Out    : Boolean;
      Status_Snap  : Aegis.HAL.Registers.Uart_Status_Reg;
   begin
      Aegis.HAL.Registers.Qnx_Reset_Aperture;
      Aegis.HAL.Registers.Qnx_Bind_Virtual_Aperture
        (Virt_Base    => Aperture_Buf'Address,
         Mapped_Bytes => Aegis.HAL.Registers.Fsi_Uart0_Aperture_Bytes,
         Success      => Success);
      Assert (Success, "4096-byte aligned QNX aperture bind must succeed");

      --  Configure baud divisors (BAUD_Reg + FBRD_Reg) and 8N1 framing
      Uart0_Mmio.Uart0_Init (Baud_Divisor => 115_200);
      Aegis.HAL.Registers.FBRD_Reg := 35;

      Assert (Aegis.HAL.Registers.CR_Reg.Enable, "CR_Reg.Enable must be True after Uart0_Init");
      Assert (Aegis.HAL.Registers.CR_Reg.Tx_En, "CR_Reg.Tx_En must be True after Uart0_Init");
      Assert (Aegis.HAL.Registers.CR_Reg.Rx_En, "CR_Reg.Rx_En must be True after Uart0_Init");
      Assert (Aegis.HAL.Registers.BAUD_Reg = 115_200, "BAUD_Reg integer divisor must be 115200");
      Assert (Aegis.HAL.Registers.FBRD_Reg = 35, "FBRD_Reg fractional divisor must be 35");
      Assert (Aegis.HAL.Registers.LCR_H_Reg.Fen, "LCR_H_Reg.Fen must be True");
      Assert (Natural (Aegis.HAL.Registers.LCR_H_Reg.Wlen) = 3, "LCR_H_Reg.Wlen must be 3 (8N1)");

      Status_Snap := Aegis.HAL.Registers.SR_Reg;
      Assert (Status_Snap.Tx_Empty, "Default QNX SR_Reg.Tx_Empty must be True");

      --  Write TX byte and string through Uart0_Mmio onto QNX DR_Reg
      Uart0_Mmio.Uart0_Putc (Byte => Character'Pos ('Q'), Timed_Out => Timed_Out);
      Assert (not Timed_Out, "Uart0_Putc should not time out when SR_Reg.Tx_Empty is True");
      Assert
        (Aegis.HAL.Registers.DR_Reg.Data = Character'Pos ('Q'),
         "DR_Reg.Data must capture transmitted 'Q' byte");

      Uart0_Mmio.Uart0_Puts (Str => "QNX8", Timed_Out => Timed_Out);
      Assert (not Timed_Out, "Uart0_Puts should not time out under nominal QNX status");
      Assert
        (Aegis.HAL.Registers.DR_Reg.Data = Character'Pos ('8'),
         "DR_Reg.Data must capture trailing '8' byte");

      --  Verify Qnx_Reset_Aperture clears mapping metadata and all MMIO registers
      Aegis.HAL.Registers.Qnx_Reset_Aperture;
      Status_Snap := Aegis.HAL.Registers.SR_Reg;

      Assert (not Aegis.HAL.Registers.Qnx_Is_Hardware_Mapped, "Unmapped after Qnx_Reset_Aperture");
      Assert
        (Aegis.HAL.Registers.Qnx_Get_Aperture_Base = System.Null_Address,
         "Null_Address after Qnx_Reset_Aperture");
      Assert (Aegis.HAL.Registers.Qnx_Get_Aperture_Bytes = 0, "0 bytes after Qnx_Reset_Aperture");
      Assert (Aegis.HAL.Registers.DR_Reg.Data = 0, "DR_Reg zeroed after Qnx_Reset_Aperture");
      Assert (Status_Snap.Tx_Empty, "SR_Reg.Tx_Empty restored after Qnx_Reset_Aperture");
      Assert (not Aegis.HAL.Registers.CR_Reg.Enable, "CR_Reg disabled after Qnx_Reset_Aperture");
      Assert (Aegis.HAL.Registers.BAUD_Reg = 0, "BAUD_Reg zeroed after Qnx_Reset_Aperture");
      Assert (Aegis.HAL.Registers.FBRD_Reg = 0, "FBRD_Reg zeroed after Qnx_Reset_Aperture");
      Assert
        (not Aegis.HAL.Registers.LCR_H_Reg.Fen, "LCR_H_Reg.Fen cleared after Qnx_Reset_Aperture");
   end Test_Uart0_Init_Tx_Status_And_Reset;

   procedure Test_Uart0_Status_Stall_Timeout (T : in out AUnit.Test_Cases.Test_Case'Class) is
      pragma Unreferenced (T);
      Prev_Status : Aegis.HAL.Registers.Uart_Status_Reg;
      Timed_Out   : Boolean;
   begin
      Aegis.HAL.Registers.Qnx_Reset_Aperture;
      Uart0_Mmio.Uart0_Init (Baud_Divisor => 115_200);

      Prev_Status := Aegis.HAL.Registers.SR_Reg;
      Aegis.HAL.Registers.SR_Reg := (Prev_Status with delta Tx_Empty => False, Busy => True);

      Uart0_Mmio.Uart0_Putc (Byte => Character'Pos ('!'), Timed_Out => Timed_Out);
      Assert (Timed_Out, "Uart0_Putc must bound-timeout when QNX SR_Reg.Tx_Empty is False");

      Aegis.HAL.Registers.Qnx_Reset_Aperture;
   end Test_Uart0_Status_Stall_Timeout;

end Test_Qnx_Hal;
