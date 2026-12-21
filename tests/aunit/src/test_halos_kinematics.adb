pragma Ada_2022;
with AUnit.Assertions; use AUnit.Assertions;
with Halos_Kinematics; use Halos_Kinematics;
with Halos_HSM;        use Halos_HSM;
with Interfaces;       use Interfaces;
with Interfaces.C;     use Interfaces.C;

package body Test_Halos_Kinematics is

   procedure Write_Quiet_NaN (Slot : in out C_float) is
      Raw_Bits : Unsigned_32
      with Import, Address => Slot'Address;
   begin
      Raw_Bits := 16#7FC0_0000#;
   end Write_Quiet_NaN;

   function All_Zero_Torque (Tau : Torque_Array) return Boolean
   is (for all I in Dof_Index => Tau (I) = 0.0);

   function All_Zero_Velocity (Vel : Velocity_Array) return Boolean
   is (for all I in Dof_Index => Vel (I) = 0.0);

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
      Cmd      : Halos_Kinematic_Cmd;
      Safe_Tau : Torque_Array;
      Safe_Vel : Velocity_Array;
      Status   : Halos_Hsm_Status;
   begin
      Init (State);
      State.HSM.State := State_Active;

      Cmd :=
        (Timestamp_Ns => 1_000_000,
         Position_Rad => [others => 1.0],
         Velocity_Rad => [others => 2.0],
         Torque_Nm    => [others => 10.0]);

      Intercept_Kinematic_Cmd (State, Cmd, Safe_Tau, Safe_Vel, Status);
      Assert (Status = HSM_Ok, "Nominal command should pass");
      Assert (State.HSM.State = State_Active, "State should remain Active");
      Assert (Safe_Tau (0) = 10.0, "Torque output should match command");
      Assert (Safe_Vel (0) = 2.0, "Velocity output should match command");
   end Test_Nominal_Kinematic_Pass;

   procedure Test_Position_Limit_Exceeded (T : in out AUnit.Test_Cases.Test_Case'Class) is
      pragma Unreferenced (T);
      State    : Halos_Kinematic_State;
      Cmd      : Halos_Kinematic_Cmd;
      Safe_Tau : Torque_Array;
      Safe_Vel : Velocity_Array;
      Status   : Halos_Hsm_Status;
   begin
      Init (State);
      State.HSM.State := State_Active;
      State.Limits.Max_Abs_Position_Rad := [others => 3.14159265];

      Cmd :=
        (Timestamp_Ns => 1_000_000,
         Position_Rad => [2 => 4.0, others => 0.0],
         Velocity_Rad => [others => 1.0],
         Torque_Nm    => [others => 5.0]);

      Intercept_Kinematic_Cmd (State, Cmd, Safe_Tau, Safe_Vel, Status);
      Assert (Status /= HSM_Ok, "Out of bounds position should fail");
      Assert (State.HSM.State = State_Fault_Estop, "Must latch in Fault_Estop");
      Assert (State.HSM.Last_Fault_Code = Fault_Kinematic_Position, "Fault code position");
      Assert (All_Zero_Torque (Safe_Tau), "All joints must be clamped to zero torque");
   end Test_Position_Limit_Exceeded;

   procedure Test_Velocity_Limit_Exceeded (T : in out AUnit.Test_Cases.Test_Case'Class) is
      pragma Unreferenced (T);
      State    : Halos_Kinematic_State;
      Cmd      : Halos_Kinematic_Cmd;
      Safe_Tau : Torque_Array;
      Safe_Vel : Velocity_Array;
      Status   : Halos_Hsm_Status;
   begin
      Init (State);
      State.HSM.State := State_Active;
      State.Limits.Max_Abs_Velocity_Rad := [others => 10.0];

      Cmd :=
        (Timestamp_Ns => 1_000_000,
         Position_Rad => [others => 0.0],
         Velocity_Rad => [5 => 15.0, others => 1.0],
         Torque_Nm    => [others => 5.0]);

      Intercept_Kinematic_Cmd (State, Cmd, Safe_Tau, Safe_Vel, Status);
      Assert (Status /= HSM_Ok, "Out of bounds velocity should fail");
      Assert (State.HSM.State = State_Fault_Estop, "Must latch in Fault_Estop");
      Assert (State.HSM.Last_Fault_Code = Fault_Kinematic_Velocity, "Fault code velocity");
      Assert (All_Zero_Torque (Safe_Tau), "All joints clamped to 0.0");
   end Test_Velocity_Limit_Exceeded;

   procedure Test_Torque_Limit_Exceeded (T : in out AUnit.Test_Cases.Test_Case'Class) is
      pragma Unreferenced (T);
      State    : Halos_Kinematic_State;
      Cmd      : Halos_Kinematic_Cmd;
      Safe_Tau : Torque_Array;
      Safe_Vel : Velocity_Array;
      Status   : Halos_Hsm_Status;
   begin
      Init (State);
      State.HSM.State := State_Active;
      State.Limits.Max_Abs_Torque_Nm := [others => 50.0];

      Cmd :=
        (Timestamp_Ns => 1_000_000,
         Position_Rad => [others => 0.0],
         Velocity_Rad => [others => 1.0],
         Torque_Nm    => [0 => 75.0, others => 10.0]);

      Intercept_Kinematic_Cmd (State, Cmd, Safe_Tau, Safe_Vel, Status);
      Assert (Status /= HSM_Ok, "Over torque should fail");
      Assert (State.HSM.State = State_Fault_Estop, "Must latch in Fault_Estop");
      Assert (State.HSM.Last_Fault_Code = Fault_Kinematic_Torque, "Fault code torque");
      Assert (All_Zero_Torque (Safe_Tau), "All joints clamped to 0.0");
   end Test_Torque_Limit_Exceeded;

   procedure Test_Finite_600_Vs_NaN_Distinction (T : in out AUnit.Test_Cases.Test_Case'Class) is
      pragma Unreferenced (T);
      State    : Halos_Kinematic_State;
      Cmd      : Halos_Kinematic_Cmd;
      Safe_Tau : Torque_Array;
      Safe_Vel : Velocity_Array;
      Status   : Halos_Hsm_Status;
   begin
      --  1. Finite 600.0 Nm (> 500.0 hardware bound) must report Fault_Kinematic_Torque
      Init (State);
      State.HSM.State := State_Active;
      Cmd :=
        (Timestamp_Ns => 1_000_000,
         Position_Rad => [others => 0.0],
         Velocity_Rad => [others => 1.0],
         Torque_Nm    => [0 => 600.0, others => 10.0]);

      Intercept_Kinematic_Cmd (State, Cmd, Safe_Tau, Safe_Vel, Status);
      Assert (Status /= HSM_Ok, "Finite 600.0 Nm torque must be rejected");
      Assert (State.HSM.State = State_Fault_Estop, "Must latch Fault_Estop");
      Assert
        (State.HSM.Last_Fault_Code = Fault_Kinematic_Torque,
         "Finite 600.0 Nm must report Fault_Kinematic_Torque, not Fault_Non_Finite_Input");
      Assert (All_Zero_Torque (Safe_Tau), "Safe torque zeroed on 600.0 Nm violation");

      --  2. IEEE-754 quiet NaN must report Fault_Non_Finite_Input
      Init (State);
      State.HSM.State := State_Active;
      Cmd :=
        (Timestamp_Ns => 1_000_000,
         Position_Rad => [others => 0.0],
         Velocity_Rad => [others => 1.0],
         Torque_Nm    => [others => 10.0]);
      Write_Quiet_NaN (Cmd.Torque_Nm (3));

      Intercept_Kinematic_Cmd (State, Cmd, Safe_Tau, Safe_Vel, Status);
      Assert (Status /= HSM_Ok, "IEEE-754 NaN torque must be rejected");
      Assert (State.HSM.State = State_Fault_Estop, "Must latch Fault_Estop");
      Assert
        (State.HSM.Last_Fault_Code = Fault_Non_Finite_Input,
         "IEEE-754 NaN must report Fault_Non_Finite_Input");
      Assert (All_Zero_Torque (Safe_Tau), "Safe torque zeroed on NaN violation");
   end Test_Finite_600_Vs_NaN_Distinction;

   procedure Test_Jerk_Step_Delta_Exceeded (T : in out AUnit.Test_Cases.Test_Case'Class) is
      pragma Unreferenced (T);
      State    : Halos_Kinematic_State;
      Cmd1     : Halos_Kinematic_Cmd;
      Cmd2     : Halos_Kinematic_Cmd;
      Safe_Tau : Torque_Array;
      Safe_Vel : Velocity_Array;
      Status   : Halos_Hsm_Status;
   begin
      Init (State);
      State.HSM.State := State_Active;
      State.Limits.Max_Delta_Torque_Step := [others => 20.0];

      Cmd1 :=
        (Timestamp_Ns => 1_000_000,
         Position_Rad => [others => 0.0],
         Velocity_Rad => [others => 1.0],
         Torque_Nm    => [others => 10.0]);

      Intercept_Kinematic_Cmd (State, Cmd1, Safe_Tau, Safe_Vel, Status);
      Assert (Status = HSM_Ok, "First step ok");

      Cmd2 :=
        (Timestamp_Ns => 2_000_000,
         Position_Rad => [others => 0.0],
         Velocity_Rad => [others => 1.0],
         Torque_Nm    => [3 => 45.0, others => 10.0]);

      Intercept_Kinematic_Cmd (State, Cmd2, Safe_Tau, Safe_Vel, Status);
      Assert (Status /= HSM_Ok, "Jerk jump should be rejected");
      Assert (State.HSM.State = State_Fault_Estop, "Must latch in Fault_Estop");
      Assert (State.HSM.Last_Fault_Code = Fault_Kinematic_Jerk, "Fault code jerk");
      Assert (All_Zero_Torque (Safe_Tau), "All joints clamped to 0.0");
   end Test_Jerk_Step_Delta_Exceeded;

   procedure Test_Zero_Torque_Fail_Safe_Latch (T : in out AUnit.Test_Cases.Test_Case'Class) is
      pragma Unreferenced (T);
      State    : Halos_Kinematic_State;
      Cmd      : Halos_Kinematic_Cmd;
      Safe_Tau : Torque_Array;
      Safe_Vel : Velocity_Array;
      Status   : Halos_Hsm_Status;
   begin
      Init (State);
      State.HSM.State := State_Fault_Estop;

      Cmd :=
        (Timestamp_Ns => 1_000_000,
         Position_Rad => [others => 0.0],
         Velocity_Rad => [others => 0.0],
         Torque_Nm    => [others => 10.0]);

      Intercept_Kinematic_Cmd (State, Cmd, Safe_Tau, Safe_Vel, Status);
      Assert (Status /= HSM_Ok, "Commands rejected in Estop");
      Assert (All_Zero_Torque (Safe_Tau), "Safe torque must be zero in Estop");
      Assert (All_Zero_Velocity (Safe_Vel), "Safe vel must be zero in Estop");
   end Test_Zero_Torque_Fail_Safe_Latch;

end Test_Halos_Kinematics;
