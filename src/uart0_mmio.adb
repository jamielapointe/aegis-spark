pragma Ada_2022;

package body Uart0_Mmio
  with SPARK_Mode => On
is

   procedure Uart0_Init (Baud_Divisor : Unsigned_32) is
   begin
      --  1. Disable peripheral before reprogramming baud and line-control registers
      CR_Reg :=
        (Enable     => False,
         Tx_En      => False,
         Rx_En      => False,
         Reserved_1 => 0,
         Loopback   => False,
         Reserved_2 => 0);

      --  2. Program integer and fractional baud rate divisors (PL011 UARTIBRD + UARTFBRD)
      BAUD_Reg := Baud_Divisor;
      FBRD_Reg := 0;

      --  3. Program PL011 UARTLCR_H (8 data bits, 1 stop bit, no parity, hardware FIFOs enabled)
      --     to latch IBRD/FBRD into the hardware baud generator
      LCR_H_Reg :=
        (Brk      => False,
         Pen      => False,
         Eps      => False,
         Stp2     => False,
         Fen      => True,
         Wlen     => 3,
         Sps      => False,
         Reserved => 0);

      --  4. Enable UART with TX and RX active (single 32-bit Full_Access_Only store)
      CR_Reg :=
        (Enable     => True,
         Tx_En      => True,
         Rx_En      => True,
         Reserved_1 => 0,
         Loopback   => False,
         Reserved_2 => 0);
   end Uart0_Init;

   procedure Uart0_Putc (Byte : Unsigned_8; Timed_Out : out Boolean) is
      Current_Status : Uart_Status_Reg;
   begin
      for Spin in 1 .. Max_Tx_Poll_Spins loop
         --  Volatile read with Async_Writers must be captured into a local variable
         Current_Status := SR_Reg;

         if Current_Status.Tx_Empty then
            DR_Reg := (Data => Byte, Reserved => 0);
            Timed_Out := False;
            return;
         end if;

         pragma Loop_Invariant (not Current_Status.Tx_Empty);
      end loop;

      Timed_Out := True;
   end Uart0_Putc;

   procedure Uart0_Puts (Str : String; Timed_Out : out Boolean) is
      Char_Timed_Out : Boolean;
   begin
      Timed_Out := False;
      for Idx in Str'Range loop
         Uart0_Putc (Byte => Character'Pos (Str (Idx)), Timed_Out => Char_Timed_Out);
         if Char_Timed_Out then
            Timed_Out := True;
            return;
         end if;

         pragma Loop_Invariant (not Char_Timed_Out and then not Timed_Out);
      end loop;
   end Uart0_Puts;

end Uart0_Mmio;
