pragma Ada_2022;

package body Halos_Safety_Gate
  with SPARK_Mode => On
is

   function Is_Valid_Envelope (Env : Halos_Safety_Envelope) return Boolean
   with
     Global              => null,
     --  SAFETY: Validates enum State and all constrained torque limits of untrusted C23 envelope.
     Potentially_Invalid => Env,
     Post                => Is_Valid_Envelope'Result = Env'Valid_Scalars
   is
   begin
      if not Env.State'Valid then
         return False;
      end if;

      for I in Dof_Index loop
         if not Env.Max_Abs_Torque_Nm (I)'Valid then
            return False;
         end if;

         pragma
           Loop_Invariant (for all K in Dof_Index'First .. I => Env.Max_Abs_Torque_Nm (K)'Valid);
      end loop;

      return True;
   end Is_Valid_Envelope;

   procedure Intercept_Joint_Cmd
     (Env             : in out Halos_Safety_Envelope;
      Cmd_In          : Halos_Joint_Cmd;
      Now_Ns          : Unsigned_64;
      Safe_Torque_Out : out Safe_Torque_Array;
      Status          : out Halos_Status) is
   begin
      Safe_Torque_Out := [others => 0.0];

      if not Is_Valid_Envelope (Env) then
         Env := Scrubbed_Fault_Envelope;
         Status := Halos_Err_Non_Finite_Input;
         return;
      end if;

      if Env.State /= State_Active then
         Status := Halos_Err_Not_Active;
         return;
      end if;

      --  1. Validate IEEE-754 finiteness across untrusted C23 float inputs
      for I in Dof_Index loop
         if not Cmd_In.Desired_Torque_Nm (I)'Valid then
            Env.State := State_Fault_Estop;
            Status := Halos_Err_Non_Finite_Input;
            return;
         end if;

         pragma
           Loop_Invariant
             (Env = Env'Loop_Entry
                and then Is_Zero_Torque (Safe_Torque_Out)
                and then (for all K in Dof_Index'First .. I => Cmd_In.Desired_Torque_Nm (K)'Valid));
      end loop;

      --  2. Check monotonic watchdog heartbeat freshness
      if Now_Ns < Cmd_In.Timestamp_Ns or else (Now_Ns - Cmd_In.Timestamp_Ns) > Halos_Max_Cmd_Age_Ns
      then
         Env.State := State_Fault_Estop;
         Status := Halos_Err_Stale_Heartbeat;
         return;
      end if;

      --  3. Check finite domain torque envelope bounds
      for I in Dof_Index loop
         declare
            Req   : constant C_float := Cmd_In.Desired_Torque_Nm (I);
            Limit : constant Non_Negative_Torque := Env.Max_Abs_Torque_Nm (I);
         begin
            if Req < -Limit or else Req > Limit then
               Env.State := State_Fault_Estop;
               Safe_Torque_Out := [others => 0.0];
               Status := Halos_Err_Torque_Limit_Exceeded;
               return;
            end if;

            Safe_Torque_Out (I) := Safe_Torque_Scalar (Req);
         end;

         pragma
           Loop_Invariant
             (Env = Env'Loop_Entry
                and then Cmd_In'Valid_Scalars
                and then (for all K in Dof_Index'First .. I =>
                            Safe_Torque_Out (K) = Cmd_In.Desired_Torque_Nm (K)
                            and then Cmd_In.Desired_Torque_Nm (K) >= -Env.Max_Abs_Torque_Nm (K)
                            and then Cmd_In.Desired_Torque_Nm (K) <= Env.Max_Abs_Torque_Nm (K)
                            and then abs (Safe_Torque_Out (K)) <= Env.Max_Abs_Torque_Nm (K)));
      end loop;

      Status := Halos_Ok;
   end Intercept_Joint_Cmd;

   procedure Init_Composed_Gate (Gate : out Halos_Composed_Gate; Start_Ns : Unsigned_64) is
      Wd_Cfg    : constant Halos_Watchdog.Halos_Watchdog_Config :=
        (Min_Interval_Ns => Halos_Wd_Min_Interval_Ns, Max_Interval_Ns => Halos_Wd_Max_Deadline_Ns);
      Wd_Status : Halos_Watchdog.Halos_Watchdog_Status;
   begin
      Halos_Watchdog.Init (Gate.Watchdog);
      Halos_Watchdog.Arm (Gate.Watchdog, Wd_Cfg, Start_Ns, Wd_Status);
      pragma Assert (Wd_Status = Halos_Watchdog.WD_Ok);
      Halos_HSM.Init (Gate.HSM);
      Halos_Kinematics.Init (Gate.Kinematics);
   end Init_Composed_Gate;

   procedure Intercept_Composed_Cmd
     (Gate            : in out Halos_Composed_Gate;
      Cmd_In          : Halos_Kinematics.Halos_Kinematic_Cmd;
      Now_Ns          : Unsigned_64;
      Safe_Torque_Out : out Halos_Kinematics.Torque_Array;
      Safe_Vel_Out    : out Halos_Kinematics.Velocity_Array;
      Status          : out Halos_HSM.Halos_Hsm_Status)
   is
      Wd_Status  : Halos_Watchdog.Halos_Watchdog_Status;
      Hsm_Status : Halos_HSM.Halos_Hsm_Status;
   begin
      Safe_Torque_Out := [others => 0.0];
      Safe_Vel_Out := [others => 0.0];

      if not Gate.Watchdog.State'Valid
        or else not Gate.HSM.State'Valid
        or else not Gate.HSM.Last_Fault_Code'Valid
        or else not Halos_Kinematics.Is_Valid_Kinematic_State (Gate.Kinematics)
      then
         Gate := Scrubbed_Fault_Composed_Gate;
         Status := Halos_HSM.HSM_Err_Invalid_Transition;
         return;
      end if;

      --  1. Evaluate windowed watchdog supervision
      Halos_Watchdog.Pet (Gate.Watchdog, Now_Ns, Wd_Status);
      if Wd_Status /= Halos_Watchdog.WD_Ok then
         declare
            Fault : Halos_HSM.Halos_Fault_Code;
         begin
            case Wd_Status is
               when Halos_Watchdog.WD_Err_Too_Early   =>
                  Fault := Halos_HSM.Fault_Watchdog_Early_Pet;

               when Halos_Watchdog.WD_Err_Too_Late    =>
                  Fault := Halos_HSM.Fault_Watchdog_Timeout;

               when Halos_Watchdog.WD_Err_Time_Rewind =>
                  Fault := Halos_HSM.Fault_Watchdog_Clock_Rewind;

               when others                            =>
                  Fault := Halos_HSM.Fault_Watchdog_Timeout;
            end case;

            Halos_HSM.Process_Event
              (HSM        => Gate.HSM,
               Event      => Halos_HSM.Event_Fault_Detected,
               Fault_Code => Fault,
               Status     => Hsm_Status);
            Gate.Kinematics.HSM := Gate.HSM;
            if Hsm_Status = Halos_HSM.HSM_Ok then
               Status := Halos_HSM.HSM_Err_Invalid_Transition;
            else
               Status := Hsm_Status;
            end if;
            return;
         end;
      end if;

      --  2. Evaluate 6-DOF kinematic envelope
      Gate.Kinematics.HSM := Gate.HSM;
      Halos_Kinematics.Intercept_Kinematic_Cmd
        (State           => Gate.Kinematics,
         Cmd_In          => Cmd_In,
         Safe_Torque_Out => Safe_Torque_Out,
         Safe_Vel_Out    => Safe_Vel_Out,
         Status          => Status);
      Gate.HSM := Gate.Kinematics.HSM;
   end Intercept_Composed_Cmd;

end Halos_Safety_Gate;
