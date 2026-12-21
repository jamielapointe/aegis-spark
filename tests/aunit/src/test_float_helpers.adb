pragma Ada_2022;
with Ada.Unchecked_Conversion;

package body Test_Float_Helpers is

   --  SAFETY: Intentional 32-bit IEEE-754 bit-pattern conversion (quiet NaN / +/-Inf)
   --  into unconstrained Interfaces.C.C_float for Zero-Trust FFI ingress tests.
   function Bits_To_C_Float is new
     Ada.Unchecked_Conversion (Source => Interfaces.Unsigned_32, Target => Interfaces.C.C_float);

   --  SAFETY: Intentional out-of-range 32-bit bit-pattern conversion into Convention => C
   --  Halos_Hsm_State to verify Zero-Trust Potentially_Invalid struct scrubbing.
   function Bits_To_Hsm_State is new
     Ada.Unchecked_Conversion
       (Source => Interfaces.Unsigned_32,
        Target => Halos_HSM.Halos_Hsm_State);

   --  SAFETY: Intentional out-of-range 32-bit bit-pattern conversion into Convention => C
   --  Halos_Msg_Type to verify Zero-Trust SPSC mailbox header validation.
   function Bits_To_Msg_Type is new
     Ada.Unchecked_Conversion
       (Source => Interfaces.Unsigned_32,
        Target => Halos_Mailbox.Halos_Msg_Type);

   --  SAFETY: Direct C23 ABI binding to halos_hsm_process_event accepting raw 32-bit
   --  Unsigned_32 words so out-of-range enum bit-patterns reach the Zero-Trust FFI gate.
   procedure C_Halos_Hsm_Process_Event
     (HSM            : in out Halos_HSM.Halos_HSM_Instance;
      Raw_Event_Bits : Interfaces.Unsigned_32;
      Raw_Fault_Bits : Interfaces.Unsigned_32;
      Status         : out Halos_HSM.Halos_Hsm_Status)
   with Import => True, Convention => C, External_Name => "halos_hsm_process_event";

   procedure Write_Raw_Float_Bits (Slot : out Interfaces.C.C_float; Bits : Interfaces.Unsigned_32)
   is
      --  SAFETY: Suppress caller-side -gnatVa float validity check while injecting NaN/Inf bits.
      pragma Suppress (Validity_Check);
   begin
      Slot := Bits_To_C_Float (Bits);
   end Write_Raw_Float_Bits;

   procedure Write_Quiet_NaN (Slot : out Interfaces.C.C_float) is
   begin
      Write_Raw_Float_Bits (Slot => Slot, Bits => Ieee754_Quiet_Nan_Bits);
   end Write_Quiet_NaN;

   procedure Write_Pos_Infinity (Slot : out Interfaces.C.C_float) is
   begin
      Write_Raw_Float_Bits (Slot => Slot, Bits => Ieee754_Pos_Inf_Bits);
   end Write_Pos_Infinity;

   procedure Corrupt_Hsm_State
     (HSM : in out Halos_HSM.Halos_HSM_Instance; Raw_State_Bits : Interfaces.Unsigned_32)
   is
      --  SAFETY: Suppress caller-side -gnatVa enum check while injecting corrupted struct bits.
      pragma Suppress (Validity_Check);
   begin
      HSM.State := Bits_To_Hsm_State (Raw_State_Bits);
   end Corrupt_Hsm_State;

   procedure Invoke_Corrupt_Hsm_Process_Event
     (HSM            : in out Halos_HSM.Halos_HSM_Instance;
      Raw_Event_Bits : Interfaces.Unsigned_32;
      Raw_Fault_Bits : Interfaces.Unsigned_32;
      Status         : out Halos_HSM.Halos_Hsm_Status) is
   begin
      C_Halos_Hsm_Process_Event
        (HSM            => HSM,
         Raw_Event_Bits => Raw_Event_Bits,
         Raw_Fault_Bits => Raw_Fault_Bits,
         Status         => Status);
   end Invoke_Corrupt_Hsm_Process_Event;

   procedure Corrupt_Mailbox_Msg_Type
     (Msg : in out Halos_Mailbox.Halos_Mailbox_Msg; Raw_Msg_Type_Bits : Interfaces.Unsigned_32)
   is
      --  SAFETY: Suppress caller-side -gnatVa enum check while injecting corrupted mailbox header.
      pragma Suppress (Validity_Check);
   begin
      Msg.Header.Msg_Type := Bits_To_Msg_Type (Raw_Msg_Type_Bits);
   end Corrupt_Mailbox_Msg_Type;

end Test_Float_Helpers;
