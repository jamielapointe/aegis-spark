pragma Ada_2022;
with Test_Debug_Pool_Safety;
with Test_Halos_HSM;
with Test_Halos_Kinematics;
with Test_Halos_Mailbox;
with Test_Halos_Mock_Mmio;
with Test_Halos_Safety_Gate;
with Test_Halos_Watchdog;

package body Aegis_Spark_Suite is

   Gate_Tests       : aliased Test_Halos_Safety_Gate.Test_Case;
   Mmio_Tests       : aliased Test_Halos_Mock_Mmio.Test_Case;
   Watchdog_Tests   : aliased Test_Halos_Watchdog.Test_Case;
   Hsm_Tests        : aliased Test_Halos_HSM.Test_Case;
   Kinematics_Tests : aliased Test_Halos_Kinematics.Test_Case;
   Mailbox_Tests    : aliased Test_Halos_Mailbox.Test_Case;
   Debug_Pool_Tests : aliased Test_Debug_Pool_Safety.Test_Case;

   function Suite return AUnit.Test_Suites.Access_Test_Suite is
      Result : constant AUnit.Test_Suites.Access_Test_Suite := AUnit.Test_Suites.New_Suite;
   begin
      Result.Add_Test (Gate_Tests'Access);
      Result.Add_Test (Mmio_Tests'Access);
      Result.Add_Test (Watchdog_Tests'Access);
      Result.Add_Test (Hsm_Tests'Access);
      Result.Add_Test (Kinematics_Tests'Access);
      Result.Add_Test (Mailbox_Tests'Access);
      Result.Add_Test (Debug_Pool_Tests'Access);
      return Result;
   end Suite;

end Aegis_Spark_Suite;
