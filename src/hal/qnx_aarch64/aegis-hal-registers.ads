pragma Ada_2022;
with Interfaces; use Interfaces;
with System;

package Aegis.HAL.Registers
  with
    SPARK_Mode     => On,
    Always_Terminates,
    Abstract_State => Aperture_State,
    Initializes    => (Aperture_State, DR_Reg, SR_Reg, CR_Reg, BAUD_Reg, FBRD_Reg, LCR_H_Reg)
is
   --  QNX Neutrino 8.0 (aarch64le) IGX Thor FSI UART0 physical MMIO aperture constants.
   --  On QNX target silicon, privileged safety supervisors invoke ThreadCtl(_NTO_TCTL_IO, 0)
   --  and mmap_device_memory(nullptr, 4096, PROT_READ | PROT_WRITE | PROT_NOCACHE, 0,
   --  16#4000_1000#); for Host SIL and gnatprove verification, deterministic RAM-backed
   --  Full_Access_Only registers provide identical 32-bit volatile semantics.
   Fsi_Uart0_Phys_Base      : constant Unsigned_64 := 16#4000_1000#;
   Fsi_Uart0_Aperture_Bytes : constant Unsigned_32 := 4096;
   Min_Uart0_Aperture_Bytes : constant Unsigned_32 := 64;

   --  QNX <sys/mman.h> PROT_READ (0x0100) | PROT_WRITE (0x0200) | PROT_NOCACHE (0x0800)
   Qnx_Prot_Rw_Nocache : constant Unsigned_32 := 16#0B00#;

   type UInt2 is mod 2**2 with Size => 2;
   type UInt4 is mod 2**4 with Size => 4;
   type UInt24 is mod 2**24 with Size => 24;
   type UInt28 is mod 2**28 with Size => 28;

   type Uart_Data_Reg is record
      Data     : Unsigned_8 := 0;
      Reserved : UInt24 := 0;
   end record
   with Size => 32, Object_Size => 32, Alignment => 4, Bit_Order => System.Low_Order_First;

   for Uart_Data_Reg use
     record
       Data at 0 range 0 .. 7;
       Reserved at 0 range 8 .. 31;
     end record;

   type Uart_Status_Reg is record
      Tx_Empty : Boolean := True;
      Rx_Full  : Boolean := False;
      Busy     : Boolean := False;
      Err_Ovr  : Boolean := False;
      Reserved : UInt28 := 0;
   end record
   with Size => 32, Object_Size => 32, Alignment => 4, Bit_Order => System.Low_Order_First;

   for Uart_Status_Reg use
     record
       Tx_Empty at 0 range 0 .. 0;
       Rx_Full at 0 range 1 .. 1;
       Busy at 0 range 2 .. 2;
       Err_Ovr at 0 range 3 .. 3;
       Reserved at 0 range 4 .. 31;
     end record;

   type Uart_Ctrl_Reg is record
      Enable     : Boolean := False;
      Tx_En      : Boolean := False;
      Rx_En      : Boolean := False;
      Reserved_1 : UInt4 := 0;
      Loopback   : Boolean := False;
      Reserved_2 : UInt24 := 0;
   end record
   with Size => 32, Object_Size => 32, Alignment => 4, Bit_Order => System.Low_Order_First;

   for Uart_Ctrl_Reg use
     record
       Enable at 0 range 0 .. 0;
       Tx_En at 0 range 1 .. 1;
       Rx_En at 0 range 2 .. 2;
       Reserved_1 at 0 range 3 .. 6;
       Loopback at 0 range 7 .. 7;
       Reserved_2 at 0 range 8 .. 31;
     end record;

   type Uart_Line_Ctrl_Reg is record
      Brk      : Boolean := False;
      Pen      : Boolean := False;
      Eps      : Boolean := False;
      Stp2     : Boolean := False;
      Fen      : Boolean := True;
      Wlen     : UInt2 := 3;
      Sps      : Boolean := False;
      Reserved : UInt24 := 0;
   end record
   with Size => 32, Object_Size => 32, Alignment => 4, Bit_Order => System.Low_Order_First;

   for Uart_Line_Ctrl_Reg use
     record
       Brk at 0 range 0 .. 0;
       Pen at 0 range 1 .. 1;
       Eps at 0 range 2 .. 2;
       Stp2 at 0 range 3 .. 3;
       Fen at 0 range 4 .. 4;
       Wlen at 0 range 5 .. 6;
       Sps at 0 range 7 .. 7;
       Reserved at 0 range 8 .. 31;
     end record;

   --  Deterministic 32-bit Full_Access_Only volatile register aperture for QNX aarch64
   DR_Reg : Uart_Data_Reg := (Data => 0, Reserved => 0)
   with
     Volatile,
     Full_Access_Only,
     Async_Writers    => False,
     Async_Readers    => True,
     Effective_Reads  => False,
     Effective_Writes => True,
     Export,
     Convention       => C,
     External_Name    => "aegis_qnx_uart0_dr";

   SR_Reg : Uart_Status_Reg :=
     (Tx_Empty => True, Rx_Full => False, Busy => False, Err_Ovr => False, Reserved => 0)
   with
     Volatile,
     Full_Access_Only,
     Async_Writers    => True,
     Async_Readers    => False,
     Effective_Reads  => False,
     Effective_Writes => False,
     Export,
     Convention       => C,
     External_Name    => "aegis_qnx_uart0_sr";

   FR_Reg : Uart_Status_Reg renames SR_Reg;

   CR_Reg : Uart_Ctrl_Reg :=
     (Enable     => False,
      Tx_En      => False,
      Rx_En      => False,
      Reserved_1 => 0,
      Loopback   => False,
      Reserved_2 => 0)
   with
     Volatile,
     Full_Access_Only,
     Async_Writers    => False,
     Async_Readers    => True,
     Effective_Reads  => False,
     Effective_Writes => True,
     Export,
     Convention       => C,
     External_Name    => "aegis_qnx_uart0_cr";

   BAUD_Reg : Unsigned_32 := 0
   with
     Volatile,
     Full_Access_Only,
     Async_Writers    => False,
     Async_Readers    => True,
     Effective_Reads  => False,
     Effective_Writes => True,
     Export,
     Convention       => C,
     External_Name    => "aegis_qnx_uart0_baud";

   FBRD_Reg : Unsigned_32 := 0
   with
     Volatile,
     Full_Access_Only,
     Async_Writers    => False,
     Async_Readers    => True,
     Effective_Reads  => False,
     Effective_Writes => True,
     Export,
     Convention       => C,
     External_Name    => "aegis_qnx_uart0_fbrd";

   LCR_H_Reg : Uart_Line_Ctrl_Reg :=
     (Brk      => False,
      Pen      => False,
      Eps      => False,
      Stp2     => False,
      Fen      => False,
      Wlen     => 0,
      Sps      => False,
      Reserved => 0)
   with
     Volatile,
     Full_Access_Only,
     Async_Writers    => False,
     Async_Readers    => True,
     Effective_Reads  => False,
     Effective_Writes => True,
     Export,
     Convention       => C,
     External_Name    => "aegis_qnx_uart0_lcr_h";

   --  Bind a QNX Neutrino virtual aperture returned by mmap_device_memory() on __QNX__
   procedure Qnx_Bind_Virtual_Aperture
     (Virt_Base : System.Address; Mapped_Bytes : Unsigned_32; Success : out Boolean)
   with
     Global  => (In_Out => Aperture_State),
     Depends => ((Aperture_State, Success) => (Aperture_State, Virt_Base, Mapped_Bytes)),
     Always_Terminates;

   function Qnx_Is_Hardware_Mapped return Boolean
   with
     Global  => (Input => Aperture_State),
     Depends => (Qnx_Is_Hardware_Mapped'Result => Aperture_State);

   function Qnx_Get_Aperture_Base return System.Address
   with
     Global  => (Input => Aperture_State),
     Depends => (Qnx_Get_Aperture_Base'Result => Aperture_State);

   function Qnx_Get_Aperture_Bytes return Unsigned_32
   with
     Global  => (Input => Aperture_State),
     Depends => (Qnx_Get_Aperture_Bytes'Result => Aperture_State);

   procedure Qnx_Reset_Aperture
   with
     Global  => (Output => (Aperture_State, DR_Reg, SR_Reg, CR_Reg, BAUD_Reg, FBRD_Reg, LCR_H_Reg)),
     Depends => ((Aperture_State, DR_Reg, SR_Reg, CR_Reg, BAUD_Reg, FBRD_Reg, LCR_H_Reg) => null),
     Always_Terminates;

end Aegis.HAL.Registers;
