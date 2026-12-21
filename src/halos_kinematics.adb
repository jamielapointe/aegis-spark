pragma Ada_2022;

package body Halos_Kinematics
  with SPARK_Mode => On
is

   function Is_Valid_Kinematic_State (S : Halos_Kinematic_State) return Boolean is
   begin
      if not S.HSM.State'Valid or else not S.HSM.Last_Fault_Code'Valid then
         return False;
      end if;

      for I in Dof_Index loop
         if not S.Last_Cmd.Position_Rad (I)'Valid
           or else not S.Last_Cmd.Velocity_Rad (I)'Valid
           or else not S.Last_Cmd.Torque_Nm (I)'Valid
           or else not S.Limits.Max_Abs_Position_Rad (I)'Valid
           or else not S.Limits.Max_Abs_Velocity_Rad (I)'Valid
           or else not S.Limits.Max_Abs_Torque_Nm (I)'Valid
           or else not S.Limits.Max_Delta_Torque_Step (I)'Valid
         then
            return False;
         end if;

         pragma
           Loop_Invariant
             (for all K in Dof_Index'First .. I =>
                S.Last_Cmd.Position_Rad (K)'Valid
                and then S.Last_Cmd.Velocity_Rad (K)'Valid
                and then S.Last_Cmd.Torque_Nm (K)'Valid
                and then S.Limits.Max_Abs_Position_Rad (K)'Valid
                and then S.Limits.Max_Abs_Velocity_Rad (K)'Valid
                and then S.Limits.Max_Abs_Torque_Nm (K)'Valid
                and then S.Limits.Max_Delta_Torque_Step (K)'Valid);
      end loop;

      return True;
   end Is_Valid_Kinematic_State;

   procedure Latch_Kinematic_Fault (HSM : in out Halos_HSM_Instance; Fault : Halos_Fault_Code)
   with
     Global => null,
     Post   =>
       HSM.State = State_Fault_Estop
       and then HSM.Last_Fault_Code = Fault
       and then HSM.Transition_Count = HSM'Old.Transition_Count + 1
   is
   begin
      HSM.State := State_Fault_Estop;
      HSM.Last_Fault_Code := Fault;
      HSM.Transition_Count := @ + 1;
   end Latch_Kinematic_Fault;

   procedure Init (State : out Halos_Kinematic_State) is
   begin
      State :=
        (Last_Cmd =>
           (Timestamp_Ns => 0,
            Position_Rad => [others => 0.0],
            Velocity_Rad => [others => 0.0],
            Torque_Nm    => [others => 0.0]),
         Limits   =>
           (Max_Abs_Position_Rad  => [others => 3.14159265],
            Max_Abs_Velocity_Rad  => [others => 10.0],
            Max_Abs_Torque_Nm     => [others => 50.0],
            Max_Delta_Torque_Step => [others => 25.0]),
         HSM      => (State => State_Boot, Last_Fault_Code => Fault_None, Transition_Count => 0));
   end Init;

   procedure Intercept_Kinematic_Cmd
     (State           : in out Halos_Kinematic_State;
      Cmd_In          : Halos_Kinematic_Cmd;
      Safe_Torque_Out : out Torque_Array;
      Safe_Vel_Out    : out Velocity_Array;
      Status          : out Halos_Hsm_Status) is
   begin
      Safe_Torque_Out := [others => 0.0];
      Safe_Vel_Out := [others => 0.0];

      if not Is_Valid_Kinematic_State (State) then
         State := Scrubbed_Fault_Kinematic_State;
         Status := HSM_Err_Invalid_Transition;
         return;
      end if;

      if State.HSM.State /= State_Active and then State.HSM.State /= State_Degraded then
         Status := HSM_Err_Invalid_Transition;
         return;
      end if;

      --  1. Validate IEEE-754 finiteness across all incoming FFI float arrays first
      for I in Dof_Index loop
         if not Cmd_In.Position_Rad (I)'Valid
           or else not Cmd_In.Velocity_Rad (I)'Valid
           or else not Cmd_In.Torque_Nm (I)'Valid
         then
            Latch_Kinematic_Fault (State.HSM, Fault_Non_Finite_Input);
            Status := HSM_Err_Invalid_Transition;
            return;
         end if;

         pragma
           Loop_Invariant
             (State'Valid_Scalars
                and then State = State'Loop_Entry
                and then Is_Zero_Torque (Safe_Torque_Out)
                and then Is_Zero_Velocity (Safe_Vel_Out)
                and then (for all K in Dof_Index'First .. I =>
                            Cmd_In.Position_Rad (K)'Valid
                            and then Cmd_In.Velocity_Rad (K)'Valid
                            and then Cmd_In.Torque_Nm (K)'Valid));
      end loop;

      --  2. Validate finite physical kinematic bounds (position, velocity, torque, jerk)
      for I in Dof_Index loop
         declare
            Pos      : constant C_float := Cmd_In.Position_Rad (I);
            Vel      : constant C_float := Cmd_In.Velocity_Rad (I);
            Tau      : constant C_float := Cmd_In.Torque_Nm (I);
            Last_Tau : constant C_float := State.Last_Cmd.Torque_Nm (I);
            Pos_Lim  : constant Non_Neg_Position := State.Limits.Max_Abs_Position_Rad (I);
            Vel_Lim  : constant Non_Neg_Velocity := State.Limits.Max_Abs_Velocity_Rad (I);
            Tau_Lim  : constant Non_Neg_Torque := State.Limits.Max_Abs_Torque_Nm (I);
            Jerk_Lim : constant Non_Neg_Jerk := State.Limits.Max_Delta_Torque_Step (I);
         begin
            if Pos < -Pos_Lim or else Pos > Pos_Lim then
               Latch_Kinematic_Fault (State.HSM, Fault_Kinematic_Position);
               Status := HSM_Err_Invalid_Transition;
               return;
            end if;

            if Vel < -Vel_Lim or else Vel > Vel_Lim then
               Latch_Kinematic_Fault (State.HSM, Fault_Kinematic_Velocity);
               Status := HSM_Err_Invalid_Transition;
               return;
            end if;

            if Tau < -Tau_Lim or else Tau > Tau_Lim then
               Latch_Kinematic_Fault (State.HSM, Fault_Kinematic_Torque);
               Status := HSM_Err_Invalid_Transition;
               return;
            end if;

            if Last_Tau < -Max_Torque_Delta
              or else Last_Tau > Max_Torque_Delta
              or else abs (Tau - Last_Tau) > Jerk_Lim
            then
               Latch_Kinematic_Fault (State.HSM, Fault_Kinematic_Jerk);
               Status := HSM_Err_Invalid_Transition;
               return;
            end if;
         end;

         pragma
           Loop_Invariant
             (State'Valid_Scalars
                and then State = State'Loop_Entry
                and then Cmd_In'Valid_Scalars
                and then Is_Zero_Torque (Safe_Torque_Out)
                and then Is_Zero_Velocity (Safe_Vel_Out)
                and then (for all K in Dof_Index'First .. I =>
                            Cmd_In.Position_Rad (K) >= -State.Limits.Max_Abs_Position_Rad (K)
                            and then Cmd_In.Position_Rad (K)
                                     <= State.Limits.Max_Abs_Position_Rad (K)
                            and then Cmd_In.Velocity_Rad (K)
                                     >= -State.Limits.Max_Abs_Velocity_Rad (K)
                            and then Cmd_In.Velocity_Rad (K)
                                     <= State.Limits.Max_Abs_Velocity_Rad (K)
                            and then Cmd_In.Torque_Nm (K) >= -State.Limits.Max_Abs_Torque_Nm (K)
                            and then Cmd_In.Torque_Nm (K) <= State.Limits.Max_Abs_Torque_Nm (K)
                            and then State.Last_Cmd.Torque_Nm (K) >= -Max_Torque_Delta
                            and then State.Last_Cmd.Torque_Nm (K) <= Max_Torque_Delta
                            and then abs (Cmd_In.Torque_Nm (K) - State.Last_Cmd.Torque_Nm (K))
                                     <= State.Limits.Max_Delta_Torque_Step (K)));
      end loop;

      for I in Dof_Index loop
         Safe_Torque_Out (I) := Torque_Scalar (Cmd_In.Torque_Nm (I));
         Safe_Vel_Out (I) := Velocity_Scalar (Cmd_In.Velocity_Rad (I));

         pragma
           Loop_Invariant
             (State'Valid_Scalars
                and then State = State'Loop_Entry
                and then Cmd_In'Valid_Scalars
                and then Within_Kinematic_Envelope (Cmd_In, State.Last_Cmd, State.Limits)
                and then (for all K in Dof_Index'First .. I =>
                            Safe_Torque_Out (K) = Cmd_In.Torque_Nm (K)
                            and then Safe_Vel_Out (K) = Cmd_In.Velocity_Rad (K)));
      end loop;

      State.Last_Cmd := Cmd_In;
      Status := HSM_Ok;
   end Intercept_Kinematic_Cmd;

end Halos_Kinematics;
