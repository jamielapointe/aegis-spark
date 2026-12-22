pragma Ada_2022;
with AUnit.Test_Cases;

package Test_Halos_Mailbox is

   type Test_Case is new AUnit.Test_Cases.Test_Case with null record;

   overriding
   procedure Register_Tests (T : in out Test_Case);
   overriding
   function Name (T : Test_Case) return AUnit.Message_String;

   procedure Test_Channel_128B_Alignment_And_Size (T : in out AUnit.Test_Cases.Test_Case'Class);
   procedure Test_Corrupt_Magic_And_Version (T : in out AUnit.Test_Cases.Test_Case'Class);
   procedure Test_CRC32_Calculation (T : in out AUnit.Test_Cases.Test_Case'Class);
   procedure Test_Valid_Message_Acceptance (T : in out AUnit.Test_Cases.Test_Case'Class);
   procedure Test_Sequence_Gap_And_Msg_Type (T : in out AUnit.Test_Cases.Test_Case'Class);
   procedure Test_Stale_Timestamp_Rejection (T : in out AUnit.Test_Cases.Test_Case'Class);
   procedure Test_Payload_NaN_And_600_Bounds (T : in out AUnit.Test_Cases.Test_Case'Class);

end Test_Halos_Mailbox;
