pragma Ada_2022;
with AUnit.Test_Cases;

package Test_Qnx_Hal is

   type Test_Case is new AUnit.Test_Cases.Test_Case with null record;

   overriding
   procedure Register_Tests (T : in out Test_Case);
   overriding
   function Name (T : Test_Case) return AUnit.Message_String;

   procedure Test_Valid_64B_Aligned_Aperture_Bind (T : in out AUnit.Test_Cases.Test_Case'Class);
   procedure Test_Null_And_Map_Failed_Rejection (T : in out AUnit.Test_Cases.Test_Case'Class);
   procedure Test_Misaligned_And_Undersized_Rejection (T : in out AUnit.Test_Cases.Test_Case'Class);
   procedure Test_Uart0_Init_Tx_Status_And_Reset (T : in out AUnit.Test_Cases.Test_Case'Class);
   procedure Test_Uart0_Status_Stall_Timeout (T : in out AUnit.Test_Cases.Test_Case'Class);

end Test_Qnx_Hal;
