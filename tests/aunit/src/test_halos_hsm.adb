pragma Ada_2022;
with AUnit.Assertions; use AUnit.Assertions;
with Halos_HSM;        use Halos_HSM;
with Interfaces;       use Interfaces;
with Test_Float_Helpers;

package body Test_Halos_HSM is

   overriding
   function Name (T : Test_Case) return AUnit.Message_String is
      pragma Unreferenced (T);
   begin
      return AUnit.Format ("Halos.HSM.Lifecycle");
   end Name;

   overriding
   procedure Register_Tests (T : in out Test_Case) is
      use AUnit.Test_Cases.Registration;
   begin
      Register_Routine (T, Test_Boot_And_Self_Test'Access, "Test Boot State & Self-Test Pass");
      Register_Routine (T, Test_Self_Test_Failed'Access, "Test Self-Test Failure to Estop");
      Register_Routine
        (T, Test_Active_Degraded_Transitions'Access, "Test Active <-> Degraded Transitions");
      Register_Routine (T, Test_Fault_Estop_Latching'Access, "Test Fault Detection Latching");
      Register_Routine (T, Test_Illegal_Estop_Bypass'Access, "Test Illegal Estop Bypass Rejection");
      Register_Routine (T, Test_Authorized_Reset'Access, "Test Authorized Fault Reset Key");
      Register_Routine
        (T,
         Test_Zero_Trust_Invalid_Enum_Ffi'Access,
         "Test Zero-Trust FFI Fail-Closed on Corrupt Enum Bit-Patterns");
   end Register_Tests;

   procedure Test_Boot_And_Self_Test (T : in out AUnit.Test_Cases.Test_Case'Class) is
      pragma Unreferenced (T);
      HSM    : Halos_HSM_Instance;
      Status : Halos_Hsm_Status;
   begin
      Init (HSM);
      Assert (HSM.State = State_Boot, "Initial state must be Boot");
      Assert (HSM.Last_Fault_Code = Fault_None, "Fault code must be None");
      Assert (HSM.Transition_Count = 0, "Transition count should be 0");

      --  Self-test passed transitions Boot -> Active
      Process_Event
        (HSM => HSM, Event => Event_Self_Test_Passed, Fault_Code => Fault_None, Status => Status);
      Assert (Status = HSM_Ok, "Self-test pass should succeed, got " & Status'Image);
      Assert (HSM.State = State_Active, "State must transition to Active");
      Assert (HSM.Transition_Count = 1, "Transition count should be 1");
   end Test_Boot_And_Self_Test;

   procedure Test_Self_Test_Failed (T : in out AUnit.Test_Cases.Test_Case'Class) is
      pragma Unreferenced (T);
      HSM    : Halos_HSM_Instance;
      Status : Halos_Hsm_Status;
   begin
      Init (HSM);
      Process_Event
        (HSM => HSM, Event => Event_Self_Test_Failed, Fault_Code => Fault_None, Status => Status);
      Assert (Status = HSM_Ok, "Event processed, got " & Status'Image);
      Assert (HSM.State = State_Fault_Estop, "Failed BIST must transition to Fault_Estop");
      Assert (HSM.Last_Fault_Code = Fault_Hardware_Bist, "Fault code must be BIST");
   end Test_Self_Test_Failed;

   procedure Test_Active_Degraded_Transitions (T : in out AUnit.Test_Cases.Test_Case'Class) is
      pragma Unreferenced (T);
      HSM    : Halos_HSM_Instance;
      Status : Halos_Hsm_Status;
   begin
      Init (HSM);
      Process_Event
        (HSM => HSM, Event => Event_Self_Test_Passed, Fault_Code => Fault_None, Status => Status);
      Assert (Status = HSM_Ok, "Boot -> Active expected HSM_Ok, got " & Status'Image);
      Assert (HSM.State = State_Active, "Active state");

      --  Active -> Degraded
      Process_Event
        (HSM => HSM, Event => Event_Degrade_Requested, Fault_Code => Fault_None, Status => Status);
      Assert (Status = HSM_Ok, "Degrade request should succeed, got " & Status'Image);
      Assert (HSM.State = State_Degraded, "State should be Degraded");

      --  Degraded -> Active
      Process_Event
        (HSM => HSM, Event => Event_Recover_Nominal, Fault_Code => Fault_None, Status => Status);
      Assert (Status = HSM_Ok, "Recover nominal should succeed, got " & Status'Image);
      Assert (HSM.State = State_Active, "State should return to Active");
   end Test_Active_Degraded_Transitions;

   procedure Test_Fault_Estop_Latching (T : in out AUnit.Test_Cases.Test_Case'Class) is
      pragma Unreferenced (T);
      HSM    : Halos_HSM_Instance;
      Status : Halos_Hsm_Status;
   begin
      Init (HSM);
      Process_Event
        (HSM => HSM, Event => Event_Self_Test_Passed, Fault_Code => Fault_None, Status => Status);
      Assert (Status = HSM_Ok, "Boot -> Active expected HSM_Ok, got " & Status'Image);

      --  Fault detected from Active
      Process_Event
        (HSM        => HSM,
         Event      => Event_Fault_Detected,
         Fault_Code => Fault_Kinematic_Torque,
         Status     => Status);
      Assert (Status = HSM_Ok, "Fault transition succeeded, got " & Status'Image);
      Assert (HSM.State = State_Fault_Estop, "Must latch in Fault_Estop");
      Assert (HSM.Last_Fault_Code = Fault_Kinematic_Torque, "Fault code recorded");
   end Test_Fault_Estop_Latching;

   procedure Test_Illegal_Estop_Bypass (T : in out AUnit.Test_Cases.Test_Case'Class) is
      pragma Unreferenced (T);
      HSM    : Halos_HSM_Instance;
      Status : Halos_Hsm_Status;
   begin
      Init (HSM);
      Process_Event
        (HSM        => HSM,
         Event      => Event_Fault_Detected,
         Fault_Code => Fault_Watchdog_Timeout,
         Status     => Status);
      Assert (HSM.State = State_Fault_Estop, "In Estop");

      --  Attempt direct transition to Active
      Process_Event
        (HSM => HSM, Event => Event_Self_Test_Passed, Fault_Code => Fault_None, Status => Status);
      Assert
        (Status = HSM_Err_Invalid_Transition,
         "Must reject direct transition from Estop, got " & Status'Image);
      Assert (HSM.State = State_Fault_Estop, "Must remain in Estop");

      --  Attempt direct transition to Degraded
      Process_Event
        (HSM => HSM, Event => Event_Degrade_Requested, Fault_Code => Fault_None, Status => Status);
      Assert
        (Status = HSM_Err_Invalid_Transition,
         "Must reject degrade from Estop, got " & Status'Image);
      Assert (HSM.State = State_Fault_Estop, "Must remain in Estop");
   end Test_Illegal_Estop_Bypass;

   procedure Test_Authorized_Reset (T : in out AUnit.Test_Cases.Test_Case'Class) is
      pragma Unreferenced (T);
      HSM    : Halos_HSM_Instance;
      Status : Halos_Hsm_Status;
   begin
      Init (HSM);
      Process_Event
        (HSM        => HSM,
         Event      => Event_Fault_Detected,
         Fault_Code => Fault_Kinematic_Position,
         Status     => Status);
      Assert (HSM.State = State_Fault_Estop, "In Estop");

      --  Reset with wrong key
      Trigger_Reset (HSM => HSM, Reset_Key => 16#CAFE_BABE#, Status => Status);
      Assert (Status = HSM_Err_Invalid_Key, "Invalid key must be rejected, got " & Status'Image);
      Assert (HSM.State = State_Fault_Estop, "Must remain in Estop");

      --  Reset with correct key 0x48534D52 ("HSMR")
      Trigger_Reset (HSM => HSM, Reset_Key => Halos_Hsm_Reset_Magic, Status => Status);
      Assert (Status = HSM_Ok, "Authorized reset accepted, got " & Status'Image);
      Assert (HSM.State = State_Boot, "Must transition strictly to Boot");
      Assert (HSM.Last_Fault_Code = Fault_None, "Fault code cleared");
   end Test_Authorized_Reset;

   procedure Test_Zero_Trust_Invalid_Enum_Ffi (T : in out AUnit.Test_Cases.Test_Case'Class) is
      pragma Unreferenced (T);
      HSM    : Halos_HSM_Instance;
      Status : Halos_Hsm_Status;
   begin
      --  1. Out-of-range Event bit-pattern (0x0000_00FF > Event_Reset_Requested = 6)
      Init (HSM);
      Process_Event
        (HSM => HSM, Event => Event_Self_Test_Passed, Fault_Code => Fault_None, Status => Status);
      Assert (HSM.State = State_Active, "Precondition: HSM in State_Active");

      Test_Float_Helpers.Invoke_Corrupt_Hsm_Process_Event
        (HSM => HSM, Raw_Event_Bits => 16#0000_00FF#, Raw_Fault_Bits => 0, Status => Status);
      Assert
        (Status = HSM_Err_Invalid_Transition,
         "Out-of-range Event must return HSM_Err_Invalid_Transition, got " & Status'Image);
      Assert
        (HSM.State = State_Fault_Estop, "Out-of-range Event must fail closed to State_Fault_Estop");
      Assert
        (HSM.Last_Fault_Code = Fault_Non_Finite_Input,
         "Out-of-range Event must record Fault_Non_Finite_Input");

      --  2. Out-of-range Fault_Code bit-pattern (0x0000_00FF > Fault_Hardware_Bist = 9)
      Init (HSM);
      Process_Event
        (HSM => HSM, Event => Event_Self_Test_Passed, Fault_Code => Fault_None, Status => Status);

      Test_Float_Helpers.Invoke_Corrupt_Hsm_Process_Event
        (HSM => HSM, Raw_Event_Bits => 5, Raw_Fault_Bits => 16#0000_00FF#, Status => Status);
      Assert
        (Status = HSM_Err_Invalid_Transition,
         "Out-of-range Fault_Code must return HSM_Err_Invalid_Transition, got " & Status'Image);
      Assert
        (HSM.State = State_Fault_Estop,
         "Out-of-range Fault_Code must fail closed to State_Fault_Estop");
      Assert
        (HSM.Last_Fault_Code = Fault_Non_Finite_Input,
         "Out-of-range Fault_Code must scrub Last_Fault_Code to Fault_Non_Finite_Input");

      --  3. Corrupted in-out HSM.State field scrubbed fail-closed to valid State_Fault_Estop
      Init (HSM);
      Test_Float_Helpers.Corrupt_Hsm_State (HSM => HSM, Raw_State_Bits => 16#0000_007F#);
      Process_Event_C
        (HSM            => HSM,
         Raw_Event      => Halos_Hsm_Event'Pos (Event_Self_Test_Passed),
         Raw_Fault_Code => Halos_Fault_Code'Pos (Fault_None),
         Status         => Status);
      Assert
        (Status = HSM_Err_Invalid_Transition,
         "Corrupt HSM.State must return HSM_Err_Invalid_Transition, got " & Status'Image);
      Assert
        (HSM.State = State_Fault_Estop,
         "Corrupt HSM.State must be scrubbed to valid State_Fault_Estop");
      Assert
        (HSM.Last_Fault_Code = Fault_Non_Finite_Input,
         "Corrupt HSM.State must record Fault_Non_Finite_Input");
   end Test_Zero_Trust_Invalid_Enum_Ffi;

end Test_Halos_HSM;
