pragma Ada_2022;
with Halos_HSM;
with Halos_Mailbox;
with Interfaces;
with Interfaces.C;

package Test_Float_Helpers is

   Ieee754_Quiet_Nan_Bits : constant Interfaces.Unsigned_32 := 16#7FC0_0000#;
   Ieee754_Pos_Inf_Bits   : constant Interfaces.Unsigned_32 := 16#7F80_0000#;
   Ieee754_Neg_Inf_Bits   : constant Interfaces.Unsigned_32 := 16#FF80_0000#;

   --  Write an arbitrary 32-bit IEEE-754 bit pattern into a raw C_float FFI slot.
   procedure Write_Raw_Float_Bits (Slot : out Interfaces.C.C_float; Bits : Interfaces.Unsigned_32);

   --  Inject an IEEE-754 quiet NaN (0x7FC0_0000) into a raw C_float FFI slot.
   procedure Write_Quiet_NaN (Slot : out Interfaces.C.C_float);

   --  Inject IEEE-754 +Infinity (0x7F80_0000) into a raw C_float FFI slot.
   procedure Write_Pos_Infinity (Slot : out Interfaces.C.C_float);

   --  Corrupt an HSM state field with an out-of-range 32-bit C enum representation.
   procedure Corrupt_Hsm_State
     (HSM : in out Halos_HSM.Halos_HSM_Instance; Raw_State_Bits : Interfaces.Unsigned_32);

   --  Invoke Halos_HSM.Process_Event with raw 32-bit Event / Fault_Code bit patterns
   --  to verify Zero-Trust Potentially_Invalid FFI fail-closed handling.
   procedure Invoke_Corrupt_Hsm_Process_Event
     (HSM            : in out Halos_HSM.Halos_HSM_Instance;
      Raw_Event_Bits : Interfaces.Unsigned_32;
      Raw_Fault_Bits : Interfaces.Unsigned_32;
      Status         : out Halos_HSM.Halos_Hsm_Status);

   --  Corrupt a mailbox header Msg_Type field with an out-of-range 32-bit C enum value.
   procedure Corrupt_Mailbox_Msg_Type
     (Msg : in out Halos_Mailbox.Halos_Mailbox_Msg; Raw_Msg_Type_Bits : Interfaces.Unsigned_32);

end Test_Float_Helpers;
