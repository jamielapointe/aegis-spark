pragma Ada_2022;
with AUnit.Assertions; use AUnit.Assertions;
with Halos_HSM;        use Halos_HSM;
with Halos_Kinematics; use Halos_Kinematics;
with Interfaces.C;     use Interfaces.C;
with Test_Float_Helpers;

package body Test_Halos_Kinematics is

   Nominal_Cmd : constant Halos_Kinematic_Cmd :=
     (Timestamp_Ns => 1_000_000,
      Position_Rad => [others => 0.0],
      Velocity_Rad => [others => 1.0],
      Torque_Nm    => [others => 10.0]);

   overriding
   function Name (T : Test_Case) return AUnit.Message_String is
      pragma Unreferenced (T);
   begin
      return AUnit.Format ("Halos.Kinematics.6DOF");
   end Name;

   overriding
   procedure Register_Tests (T : in out Test_Case) is
      use AUnit.Test_Cases.Registration;
   begin
      Register_Routine
        (T, Test_Nominal_Kinematic_Pass'Access, "Test Nominal Kinematic Command Pass");
      Register_Routine
        (T, Test_Position_Limit_Exceeded'Access, "Test Position Bound Violation Latching");
      Register_Routine
        (T, Test_Velocity_Limit_Exceeded'Access, "Test Velocity Bound Violation Latching");
      Register_Routine
        (T, Test_Torque_Limit_Exceeded'Access, "Test Torque Bound Violation Latching");
      Register_Routine
        (T,
         Test_Finite_600_Vs_NaN_Distinction'Access,
         "Test Finite 600.0 Torque Limit vs IEEE-754 NaN Fault Distinction");
      Register_Routine
        (T, Test_Jerk_Step_Delta_Exceeded'Access, "Test Jerk Step Delta Violation Latching");
      Register_Routine
        (T, Test_Zero_Torque_Fail_Safe_Latch'Access, "Test Fail-Safe Zero Clamping on Violation");
   end Register_Tests;

   procedure Test_Nominal_Kinematic_Pass (T : in out AUnit.Test_Cases.Test_Case'Class) is
      pragma Unreferenced (T);
      State    : Halos_Kinematic_State;
      Cmd      : constant Halos_Kinematic_Cmd :=
        (Nominal_Cmd with delta Position_Rad => [others => 1.0], Velocity_Rad => [others => 2.0]);
      Safe_Tau : Torque_Array;
      Safe_Vel : Velocity_Array;
      Status   : Halos_Hsm_Status;
   begin
      Init (State);
      State.HSM.State := State_Active;

      Intercept_Kinematic_Cmd
        (State           => State,
         Cmd_In          => Cmd,
         Safe_Torque_Out => Safe_Tau,
         Safe_Vel_Out    => Safe_Vel,
         Status          => Status);
      Assert (Status = HSM_Ok, "Nominal command should pass, got " & Status'Image);
      Assert (State.HSM.State = State_Active, "State should remain Active");
      Assert ((for all S of Safe_Tau => S = 10.0), "Torque output should match command");
      Assert ((for all V of Safe_Vel => V = 2.0), "Velocity output should match command");
   end Test_Nominal_Kinematic_Pass;

   procedure Test_Position_Limit_Exceeded (T : in out AUnit.Test_Cases.Test_Case'Class) is
      pragma Unreferenced (T);
      State    : Halos_Kinematic_State;
      Cmd      : constant Halos_Kinematic_Cmd :=
        (Nominal_Cmd
         with delta Position_Rad => [2 => 4.0, others => 0.0], Torque_Nm => [others => 5.0]);
      Safe_Tau : Torque_Array;
      Safe_Vel : Velocity_Array;
      Status   : Halos_Hsm_Status;
   begin
      Init (State);
      State.HSM.State := State_Active;
      State.Limits.Max_Abs_Position_Rad := [others => 3.14159265];

      Intercept_Kinematic_Cmd
        (State           => State,
         Cmd_In          => Cmd,
         Safe_Torque_Out => Safe_Tau,
         Safe_Vel_Out    => Safe_Vel,
         Status          => Status);
      Assert
        (Status = HSM_Err_Invalid_Transition,
         "Out of bounds position must return HSM_Err_Invalid_Transition, got " & Status'Image);
      Assert (State.HSM.State = State_Fault_Estop, "Must latch in Fault_Estop");
      Assert (State.HSM.Last_Fault_Code = Fault_Kinematic_Position, "Fault code position");
      Assert ((for all S of Safe_Tau => S = 0.0), "All joints must be clamped to zero torque");
   end Test_Position_Limit_Exceeded;

   procedure Test_Velocity_Limit_Exceeded (T : in out AUnit.Test_Cases.Test_Case'Class) is
      pragma Unreferenced (T);
      State    : Halos_Kinematic_State;
      Cmd      : constant Halos_Kinematic_Cmd :=
        (Nominal_Cmd
         with delta Velocity_Rad => [5 => 15.0, others => 1.0], Torque_Nm => [others => 5.0]);
      Safe_Tau : Torque_Array;
      Safe_Vel : Velocity_Array;
      Status   : Halos_Hsm_Status;
   begin
      Init (State);
      State.HSM.State := State_Active;
      State.Limits.Max_Abs_Velocity_Rad := [others => 10.0];

      Intercept_Kinematic_Cmd
        (State           => State,
         Cmd_In          => Cmd,
         Safe_Torque_Out => Safe_Tau,
         Safe_Vel_Out    => Safe_Vel,
         Status          => Status);
      Assert
        (Status = HSM_Err_Invalid_Transition,
         "Out of bounds velocity must return HSM_Err_Invalid_Transition, got " & Status'Image);
      Assert (State.HSM.State = State_Fault_Estop, "Must latch in Fault_Estop");
      Assert (State.HSM.Last_Fault_Code = Fault_Kinematic_Velocity, "Fault code velocity");
      Assert ((for all S of Safe_Tau => S = 0.0), "All joints clamped to 0.0");
   end Test_Velocity_Limit_Exceeded;

   procedure Test_Torque_Limit_Exceeded (T : in out AUnit.Test_Cases.Test_Case'Class) is
      pragma Unreferenced (T);
      State    : Halos_Kinematic_State;
      Cmd      : constant Halos_Kinematic_Cmd :=
        (Nominal_Cmd with delta Torque_Nm => [0 => 75.0, others => 10.0]);
      Safe_Tau : Torque_Array;
      Safe_Vel : Velocity_Array;
      Status   : Halos_Hsm_Status;
   begin
      Init (State);
      State.HSM.State := State_Active;
      State.Limits.Max_Abs_Torque_Nm := [others => 50.0];

      Intercept_Kinematic_Cmd
        (State           => State,
         Cmd_In          => Cmd,
         Safe_Torque_Out => Safe_Tau,
         Safe_Vel_Out    => Safe_Vel,
         Status          => Status);
      Assert
        (Status = HSM_Err_Invalid_Transition,
         "Over torque must return HSM_Err_Invalid_Transition, got " & Status'Image);
      Assert (State.HSM.State = State_Fault_Estop, "Must latch in Fault_Estop");
      Assert (State.HSM.Last_Fault_Code = Fault_Kinematic_Torque, "Fault code torque");
      Assert ((for all S of Safe_Tau => S = 0.0), "All joints clamped to 0.0");
   end Test_Torque_Limit_Exceeded;

   procedure Test_Finite_600_Vs_NaN_Distinction (T : in out AUnit.Test_Cases.Test_Case'Class) is
      pragma Unreferenced (T);
      State    : Halos_Kinematic_State;
      Cmd_600  : constant Halos_Kinematic_Cmd :=
        (Nominal_Cmd with delta Torque_Nm => [0 => 600.0, others => 10.0]);
      Cmd_NaN  : Halos_Kinematic_Cmd := Nominal_Cmd;
      Safe_Tau : Torque_Array;
      Safe_Vel : Velocity_Array;
      Status   : Halos_Hsm_Status;
   begin
      --  1. Finite 600.0 Nm (> 500.0 hardware bound) must report Fault_Kinematic_Torque
      Init (State);
      State.HSM.State := State_Active;

      Intercept_Kinematic_Cmd
        (State           => State,
         Cmd_In          => Cmd_600,
         Safe_Torque_Out => Safe_Tau,
         Safe_Vel_Out    => Safe_Vel,
         Status          => Status);
      Assert
        (Status = HSM_Err_Invalid_Transition,
         "Finite 600.0 Nm torque must return HSM_Err_Invalid_Transition, got " & Status'Image);
      Assert (State.HSM.State = State_Fault_Estop, "Must latch Fault_Estop");
      Assert
        (State.HSM.Last_Fault_Code = Fault_Kinematic_Torque,
         "Finite 600.0 Nm must report Fault_Kinematic_Torque, not Fault_Non_Finite_Input");
      Assert ((for all S of Safe_Tau => S = 0.0), "Safe torque zeroed on 600.0 Nm violation");

      --  2. IEEE-754 quiet NaN must report Fault_Non_Finite_Input
      Init (State);
      State.HSM.State := State_Active;
      Test_Float_Helpers.Write_Quiet_NaN (Cmd_NaN.Torque_Nm (3));

      Intercept_Kinematic_Cmd
        (State           => State,
         Cmd_In          => Cmd_NaN,
         Safe_Torque_Out => Safe_Tau,
         Safe_Vel_Out    => Safe_Vel,
         Status          => Status);
      Assert
        (Status = HSM_Err_Invalid_Transition,
         "IEEE-754 NaN torque must return HSM_Err_Invalid_Transition, got " & Status'Image);
      Assert (State.HSM.State = State_Fault_Estop, "Must latch Fault_Estop");
      Assert
        (State.HSM.Last_Fault_Code = Fault_Non_Finite_Input,
         "IEEE-754 NaN must report Fault_Non_Finite_Input");
      Assert ((for all S of Safe_Tau => S = 0.0), "Safe torque zeroed on NaN violation");
   end Test_Finite_600_Vs_NaN_Distinction;

   procedure Test_Jerk_Step_Delta_Exceeded (T : in out AUnit.Test_Cases.Test_Case'Class) is
      pragma Unreferenced (T);
      State    : Halos_Kinematic_State;
      Cmd2     : constant Halos_Kinematic_Cmd :=
        (Nominal_Cmd
         with delta Timestamp_Ns => 2_000_000, Torque_Nm => [3 => 45.0, others => 10.0]);
      Safe_Tau : Torque_Array;
      Safe_Vel : Velocity_Array;
      Status   : Halos_Hsm_Status;
   begin
      Init (State);
      State.HSM.State := State_Active;
      State.Limits.Max_Delta_Torque_Step := [others => 20.0];

      Intercept_Kinematic_Cmd
        (State           => State,
         Cmd_In          => Nominal_Cmd,
         Safe_Torque_Out => Safe_Tau,
         Safe_Vel_Out    => Safe_Vel,
         Status          => Status);
      Assert (Status = HSM_Ok, "First step expected HSM_Ok, got " & Status'Image);

      Intercept_Kinematic_Cmd
        (State           => State,
         Cmd_In          => Cmd2,
         Safe_Torque_Out => Safe_Tau,
         Safe_Vel_Out    => Safe_Vel,
         Status          => Status);
      Assert
        (Status = HSM_Err_Invalid_Transition,
         "Jerk jump must return HSM_Err_Invalid_Transition, got " & Status'Image);
      Assert (State.HSM.State = State_Fault_Estop, "Must latch in Fault_Estop");
      Assert (State.HSM.Last_Fault_Code = Fault_Kinematic_Jerk, "Fault code jerk");
      Assert ((for all S of Safe_Tau => S = 0.0), "All joints clamped to 0.0");
   end Test_Jerk_Step_Delta_Exceeded;

   procedure Test_Zero_Torque_Fail_Safe_Latch (T : in out AUnit.Test_Cases.Test_Case'Class) is
      pragma Unreferenced (T);
      State    : Halos_Kinematic_State;
      Cmd      : constant Halos_Kinematic_Cmd :=
        (Nominal_Cmd with delta Velocity_Rad => [others => 0.0]);
      Safe_Tau : Torque_Array;
      Safe_Vel : Velocity_Array;
      Status   : Halos_Hsm_Status;
   begin
      Init (State);
      State.HSM.State := State_Fault_Estop;

      Intercept_Kinematic_Cmd
        (State           => State,
         Cmd_In          => Cmd,
         Safe_Torque_Out => Safe_Tau,
         Safe_Vel_Out    => Safe_Vel,
         Status          => Status);
      Assert
        (Status = HSM_Err_Invalid_Transition,
         "Commands in Estop must return HSM_Err_Invalid_Transition, got " & Status'Image);
      Assert ((for all S of Safe_Tau => S = 0.0), "Safe torque must be zero in Estop");
      Assert ((for all V of Safe_Vel => V = 0.0), "Safe velocity must be zero in Estop");
   end Test_Zero_Torque_Fail_Safe_Latch;

end Test_Halos_Kinematics;
