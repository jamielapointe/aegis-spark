pragma Ada_2022;
with System;
use type System.Address;
with System.Storage_Elements; use System.Storage_Elements;

--  SPARK_Mode => Off Rationale: QNX Neutrino 8.0 (aarch64le) virtual device aperture manager
--  inspects runtime System.Address values returned by mmap_device_memory(..., 0x4000_1000) on
--  __QNX__ target silicon while maintaining deterministic RAM-backed registers for SIL & proof.

package body Aegis.HAL.Registers
  with
    SPARK_Mode    => Off, --  QNX Neutrino System.Address aperture validation for mmap_device_memory
    Refined_State => (Aperture_State => (Bound_Aperture_Addr, Bound_Aperture_Len, Is_Mapped))
is
   --  QNX <sys/mman.h> MAP_FAILED sentinel (-1 cast to Integer_Address)
   Qnx_Map_Failed_Addr : constant Integer_Address := Integer_Address'Last;

   Bound_Aperture_Addr : System.Address := System.Null_Address;
   Bound_Aperture_Len  : Unsigned_32 := 0;
   Is_Mapped           : Boolean := False;

   procedure Qnx_Bind_Virtual_Aperture
     (Virt_Base : System.Address; Mapped_Bytes : Unsigned_32; Success : out Boolean)
   is
      Raw_Addr : constant Integer_Address := To_Integer (Virt_Base);
   begin
      if Virt_Base = System.Null_Address
        or else Raw_Addr = Qnx_Map_Failed_Addr
        or else (Raw_Addr mod 4) /= 0
        or else Mapped_Bytes < Min_Uart0_Aperture_Bytes
      then
         Success := False;
         return;
      end if;

      Bound_Aperture_Addr := Virt_Base;
      Bound_Aperture_Len := Mapped_Bytes;
      Is_Mapped := True;
      Success := True;
   end Qnx_Bind_Virtual_Aperture;

   function Qnx_Is_Hardware_Mapped return Boolean is
   begin
      return Is_Mapped;
   end Qnx_Is_Hardware_Mapped;

   function Qnx_Get_Aperture_Base return System.Address is
   begin
      return Bound_Aperture_Addr;
   end Qnx_Get_Aperture_Base;

   function Qnx_Get_Aperture_Bytes return Unsigned_32 is
   begin
      return Bound_Aperture_Len;
   end Qnx_Get_Aperture_Bytes;

   procedure Qnx_Reset_Aperture is
   begin
      Bound_Aperture_Addr := System.Null_Address;
      Bound_Aperture_Len := 0;
      Is_Mapped := False;

      DR_Reg := (Data => 0, Reserved => 0);
      SR_Reg :=
        (Tx_Empty => True, Rx_Full => False, Busy => False, Err_Ovr => False, Reserved => 0);
      CR_Reg :=
        (Enable     => False,
         Tx_En      => False,
         Rx_En      => False,
         Reserved_1 => 0,
         Loopback   => False,
         Reserved_2 => 0);
      BAUD_Reg := 0;
      FBRD_Reg := 0;
      LCR_H_Reg :=
        (Brk      => False,
         Pen      => False,
         Eps      => False,
         Stp2     => False,
         Fen      => False,
         Wlen     => 0,
         Sps      => False,
         Reserved => 0);
   end Qnx_Reset_Aperture;

end Aegis.HAL.Registers;
