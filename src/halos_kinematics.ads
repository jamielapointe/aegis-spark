pragma Ada_2022;
with Interfaces;   use Interfaces;
with Interfaces.C; use Interfaces.C;
with Halos_HSM;    use Halos_HSM;

package Halos_Kinematics
  with SPARK_Mode => On, Always_Terminates
is
   Halos_Dof_Count : constant := 6;
   type Dof_Index is range 0 .. Halos_Dof_Count - 1;

   --  Constrained finite internal subtypes statically excluding IEEE-754 NaN and +/-Inf
   Max_Position_Rad : constant := 6.283185307;
   Max_Velocity_Rad : constant := 50.0;
   Max_Torque_Nm    : constant := 500.0;
   Max_Torque_Delta : constant := 1000.0;

   subtype Position_Scalar is C_float range -Max_Position_Rad .. Max_Position_Rad;
   subtype Velocity_Scalar is C_float range -Max_Velocity_Rad .. Max_Velocity_Rad;
   subtype Torque_Scalar is C_float range -Max_Torque_Nm .. Max_Torque_Nm;

   --  Non-negative limit subtypes
   subtype Non_Neg_Position is C_float range 0.0 .. Max_Position_Rad;
   subtype Non_Neg_Velocity is C_float range 0.0 .. Max_Velocity_Rad;
   subtype Non_Neg_Torque is C_float range 0.0 .. Max_Torque_Nm;
   subtype Non_Neg_Jerk is C_float range 0.0 .. Max_Torque_Nm;

   --  Raw unconstrained C23 FFI float array validated via Potentially_Invalid + 'Valid
   type Raw_Float_Array is array (Dof_Index) of C_float
   with Convention => C, Size => 192, Component_Size => 32;

   type Position_Array is array (Dof_Index) of Position_Scalar
   with Convention => C, Size => 192, Component_Size => 32;
   type Velocity_Array is array (Dof_Index) of Velocity_Scalar
   with Convention => C, Size => 192, Component_Size => 32;
   type Torque_Array is array (Dof_Index) of Torque_Scalar
   with Convention => C, Size => 192, Component_Size => 32;

   type Position_Limit_Array is array (Dof_Index) of Non_Neg_Position
   with Convention => C, Size => 192, Component_Size => 32;
   type Velocity_Limit_Array is array (Dof_Index) of Non_Neg_Velocity
   with Convention => C, Size => 192, Component_Size => 32;
   type Torque_Limit_Array is array (Dof_Index) of Non_Neg_Torque
   with Convention => C, Size => 192, Component_Size => 32;
   type Jerk_Limit_Array is array (Dof_Index) of Non_Neg_Jerk
   with Convention => C, Size => 192, Component_Size => 32;

   type Halos_Kinematic_Limits is record
      Max_Abs_Position_Rad  : Position_Limit_Array;
      Max_Abs_Velocity_Rad  : Velocity_Limit_Array;
      Max_Abs_Torque_Nm     : Torque_Limit_Array;
      Max_Delta_Torque_Step : Jerk_Limit_Array;
   end record
   with Convention => C, Size => 768, Alignment => 4;

   for Halos_Kinematic_Limits use
     record
       Max_Abs_Position_Rad at 0 range 0 .. 191;
       Max_Abs_Velocity_Rad at 24 range 0 .. 191;
       Max_Abs_Torque_Nm at 48 range 0 .. 191;
       Max_Delta_Torque_Step at 72 range 0 .. 191;
     end record;

   type Halos_Kinematic_Cmd is record
      Timestamp_Ns : Unsigned_64;
      Position_Rad : Raw_Float_Array;
      Velocity_Rad : Raw_Float_Array;
      Torque_Nm    : Raw_Float_Array;
   end record
   with Convention => C, Size => 640, Alignment => 8;

   for Halos_Kinematic_Cmd use
     record
       Timestamp_Ns at 0 range 0 .. 63;
       Position_Rad at 8 range 0 .. 191;
       Velocity_Rad at 32 range 0 .. 191;
       Torque_Nm at 56 range 0 .. 191;
     end record;

   type Halos_Kinematic_State is record
      Last_Cmd : Halos_Kinematic_Cmd;
      Limits   : Halos_Kinematic_Limits;
      HSM      : Halos_HSM.Halos_HSM_Instance;
   end record
   with Convention => C, Size => 1536, Alignment => 8;

   for Halos_Kinematic_State use
     record
       Last_Cmd at 0 range 0 .. 639;
       Limits at 80 range 0 .. 767;
       HSM at 176 range 0 .. 127;
     end record;

   function Scrubbed_Fault_Kinematic_State return Halos_Kinematic_State
   is ((Last_Cmd =>
          (Timestamp_Ns => 0,
           Position_Rad => [others => 0.0],
           Velocity_Rad => [others => 0.0],
           Torque_Nm    => [others => 0.0]),
        Limits   =>
          (Max_Abs_Position_Rad  => [others => 0.0],
           Max_Abs_Velocity_Rad  => [others => 0.0],
           Max_Abs_Torque_Nm     => [others => 0.0],
           Max_Delta_Torque_Step => [others => 0.0]),
        HSM      => Scrubbed_Fault_Hsm));

   function Is_Valid_Kinematic_State (S : Halos_Kinematic_State) return Boolean
   with
     Global              => null,
     --  SAFETY: Validates all enum and IEEE-754 float scalars of untrusted C23 state struct S.
     Potentially_Invalid => S,
     Post                => Is_Valid_Kinematic_State'Result = S'Valid_Scalars;

   function Is_Zero_Torque (T : Torque_Array) return Boolean
   is (for all I in Dof_Index => T (I) = 0.0)
   with Ghost => Static;

   function Is_Zero_Velocity (V : Velocity_Array) return Boolean
   is (for all I in Dof_Index => V (I) = 0.0)
   with Ghost => Static;

   function Matches_Torque (Actual : Torque_Array; Desired : Raw_Float_Array) return Boolean
   is (for all I in Dof_Index => Actual (I) = Desired (I))
   with Ghost => Static;

   function Matches_Velocity (Actual : Velocity_Array; Desired : Raw_Float_Array) return Boolean
   is (for all I in Dof_Index => Actual (I) = Desired (I))
   with Ghost => Static;

   function Within_Kinematic_Envelope
     (Cmd : Halos_Kinematic_Cmd; Last : Halos_Kinematic_Cmd; Limits : Halos_Kinematic_Limits)
      return Boolean
   is (for all I in Dof_Index =>
         Cmd.Position_Rad (I) >= -Limits.Max_Abs_Position_Rad (I)
         and then Cmd.Position_Rad (I) <= Limits.Max_Abs_Position_Rad (I)
         and then Cmd.Velocity_Rad (I) >= -Limits.Max_Abs_Velocity_Rad (I)
         and then Cmd.Velocity_Rad (I) <= Limits.Max_Abs_Velocity_Rad (I)
         and then Cmd.Torque_Nm (I) >= -Limits.Max_Abs_Torque_Nm (I)
         and then Cmd.Torque_Nm (I) <= Limits.Max_Abs_Torque_Nm (I)
         and then Last.Torque_Nm (I) >= -Max_Torque_Delta
         and then Last.Torque_Nm (I) <= Max_Torque_Delta
         and then abs (Cmd.Torque_Nm (I) - Last.Torque_Nm (I)) <= Limits.Max_Delta_Torque_Step (I))
   with Ghost => Static;

   procedure Init (State : out Halos_Kinematic_State)
   with
     Export        => True,
     Convention    => C,
     External_Name => "halos_kinematics_init",
     Global        => null,
     Always_Terminates,
     Post          =>
       State.HSM.State = State_Boot
       and then State.HSM.Last_Fault_Code = Fault_None
       and then State.HSM.Transition_Count = 0;

   --  SAFETY: Unsigned_64 Timestamp_Ns/Transition_Count fields have no invalid modular bit
   --  patterns; all enum and IEEE-754 float scalars are checked via 'Valid + Silver VCs.
   pragma
     Warnings
       (GNATprove,
        Off,
        "*[potentially-invalid-read]*",
        Reason => "Unsigned fields have no invalid bit patterns; Silver VCs prove all reads");

   procedure Intercept_Kinematic_Cmd
     (State           : in out Halos_Kinematic_State;
      Cmd_In          : Halos_Kinematic_Cmd;
      Safe_Torque_Out : out Torque_Array;
      Safe_Vel_Out    : out Velocity_Array;
      Status          : out Halos_Hsm_Status)
   with
     Export              => True,
     Convention          => C,
     External_Name       => "halos_kinematics_intercept_cmd",
     --  SAFETY: Untrusted C23 FFI supervisor State and command Cmd_In are validated via 'Valid.
     Potentially_Invalid => (State, Cmd_In),
     Global              => null,
     Always_Terminates,
     Post                => State'Valid_Scalars,
     Contract_Cases      =>
       (not State'Valid_Scalars                                                             =>
          Status = HSM_Err_Invalid_Transition
          and then State = Scrubbed_Fault_Kinematic_State
          and then Is_Zero_Torque (Safe_Torque_Out)
          and then Is_Zero_Velocity (Safe_Vel_Out),

        State'Valid_Scalars and then (State.HSM.State not in State_Active | State_Degraded) =>
          Status = HSM_Err_Invalid_Transition
          and then State = State'Old
          and then Is_Zero_Torque (Safe_Torque_Out)
          and then Is_Zero_Velocity (Safe_Vel_Out),

        State'Valid_Scalars
        and then (State.HSM.State in State_Active | State_Degraded)
        and then not Cmd_In'Valid_Scalars                                                   =>
          Status = HSM_Err_Invalid_Transition
          and then State'Valid_Scalars
          and then State.Limits = State'Old.Limits
          and then State.Last_Cmd = State'Old.Last_Cmd
          and then State.HSM
                   = (State'Old.HSM
                      with delta
                        State            => State_Fault_Estop,
                        Last_Fault_Code  => Fault_Non_Finite_Input,
                        Transition_Count => State'Old.HSM.Transition_Count + 1)
          and then Is_Zero_Torque (Safe_Torque_Out)
          and then Is_Zero_Velocity (Safe_Vel_Out),

        State'Valid_Scalars
        and then (State.HSM.State in State_Active | State_Degraded)
        and then Cmd_In'Valid_Scalars
        and then not Within_Kinematic_Envelope (Cmd_In, State.Last_Cmd, State.Limits)       =>
          Status = HSM_Err_Invalid_Transition
          and then State'Valid_Scalars
          and then State.Limits = State'Old.Limits
          and then State.Last_Cmd = State'Old.Last_Cmd
          and then State.HSM.State = State_Fault_Estop
          and then (State.HSM.Last_Fault_Code
                    in Fault_Kinematic_Position
                     | Fault_Kinematic_Velocity
                     | Fault_Kinematic_Torque
                     | Fault_Kinematic_Jerk)
          and then State.HSM.Transition_Count = State'Old.HSM.Transition_Count + 1
          and then Is_Zero_Torque (Safe_Torque_Out)
          and then Is_Zero_Velocity (Safe_Vel_Out),

        State'Valid_Scalars
        and then (State.HSM.State in State_Active | State_Degraded)
        and then Cmd_In'Valid_Scalars
        and then Within_Kinematic_Envelope (Cmd_In, State.Last_Cmd, State.Limits)           =>
          Status = HSM_Ok
          and then State.Limits = State'Old.Limits
          and then State.HSM = State'Old.HSM
          and then State.Last_Cmd = Cmd_In
          and then Matches_Torque (Safe_Torque_Out, Cmd_In.Torque_Nm)
          and then Matches_Velocity (Safe_Vel_Out, Cmd_In.Velocity_Rad));

   pragma Warnings (GNATprove, On, "*[potentially-invalid-read]*");

end Halos_Kinematics;
