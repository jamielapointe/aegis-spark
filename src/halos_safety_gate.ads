pragma Ada_2022;
with Interfaces;       use Interfaces;
with Interfaces.C;     use Interfaces.C;
with Halos_Watchdog;   use Halos_Watchdog;
with Halos_HSM;        use Halos_HSM;
with Halos_Kinematics; use Halos_Kinematics;

package Halos_Safety_Gate
  with SPARK_Mode => On, Always_Terminates
is
   Halos_Dof_Count      : constant := 6;
   Halos_Max_Cmd_Age_Ns : constant Unsigned_64 := 5_000_000; --  5 ms watchdog

   type Dof_Index is range 0 .. Halos_Dof_Count - 1;

   --  Constrained finite torque subtype (statically excludes IEEE-754 NaN and +/-Inf)
   Max_Hardware_Torque_Nm : constant := 500.0;
   subtype Safe_Torque_Scalar is C_float range -Max_Hardware_Torque_Nm .. Max_Hardware_Torque_Nm;
   subtype Non_Negative_Torque is C_float range 0.0 .. Max_Hardware_Torque_Nm;

   --  Raw unconstrained C23 FFI float array validated via Potentially_Invalid + 'Valid
   type Raw_Float_Array is array (Dof_Index) of C_float
   with Convention => C, Size => 192, Component_Size => 32;

   type Safe_Torque_Array is array (Dof_Index) of Safe_Torque_Scalar
   with Convention => C, Size => 192, Component_Size => 32;

   type Torque_Limit_Array is array (Dof_Index) of Non_Negative_Torque
   with Convention => C, Size => 192, Component_Size => 32;

   type Padding_3 is array (1 .. 3) of Unsigned_8
   with Convention => C, Size => 24, Component_Size => 8;

   type Halos_Status is
     (Halos_Ok,
      Halos_Err_Not_Active,
      Halos_Err_Stale_Heartbeat,
      Halos_Err_Non_Finite_Input,
      Halos_Err_Torque_Limit_Exceeded)
   with Convention => C, Size => 32;

   for Halos_Status use
     (Halos_Ok                        => 0,
      Halos_Err_Not_Active            => 1,
      Halos_Err_Stale_Heartbeat       => 2,
      Halos_Err_Non_Finite_Input      => 3,
      Halos_Err_Torque_Limit_Exceeded => 4);

   --  SAFETY: Halos_Safety_State matches ISO C23 enum halos_safety_state : uint8_t (sizeof == 1),
   --  enforced by compile-time static_assert in C23/C++23 ABI parity tests.
   pragma Warnings (Off, "the size of enums in C is implementation-defined");
   type Halos_Safety_State is (State_Init, State_Active, State_Fault_Estop)
   with Convention => C, Size => 8;
   pragma Warnings (On, "the size of enums in C is implementation-defined");

   for Halos_Safety_State use (State_Init => 0, State_Active => 1, State_Fault_Estop => 2);

   type Halos_Joint_Cmd is record
      Timestamp_Ns      : Unsigned_64;
      Desired_Torque_Nm : Raw_Float_Array;
   end record
   with Convention => C, Size => 256, Alignment => 8;

   for Halos_Joint_Cmd use
     record
       Timestamp_Ns at 0 range 0 .. 63;
       Desired_Torque_Nm at 8 range 0 .. 191;
     end record;

   type Halos_Safety_Envelope is record
      Max_Abs_Torque_Nm : Torque_Limit_Array;
      State             : Halos_Safety_State;
      Reserved_Pad      : Padding_3 := [others => 0];
   end record
   with Convention => C, Size => 224, Alignment => 4;

   for Halos_Safety_Envelope use
     record
       Max_Abs_Torque_Nm at 0 range 0 .. 191;
       State at 24 range 0 .. 7;
       Reserved_Pad at 25 range 0 .. 23;
     end record;

   --  Composed Safety Gate integrating Watchdog, HSM, and Kinematics (Phase 4)
   type Halos_Composed_Gate is record
      Watchdog   : Halos_Watchdog.Halos_Watchdog_Device;
      HSM        : Halos_HSM.Halos_HSM_Instance;
      Kinematics : Halos_Kinematics.Halos_Kinematic_State;
   end record
   with Convention => C, Size => 1984, Alignment => 8;

   for Halos_Composed_Gate use
     record
       Watchdog at 0 range 0 .. 319;
       HSM at 40 range 0 .. 127;
       Kinematics at 56 range 0 .. 1535;
     end record;

   function Scrubbed_Fault_Envelope return Halos_Safety_Envelope
   is ((Max_Abs_Torque_Nm => [others => 0.0],
        State             => State_Fault_Estop,
        Reserved_Pad      => [others => 0]));

   function Scrubbed_Fault_Composed_Gate return Halos_Composed_Gate
   is ((Watchdog   => Halos_Watchdog.Scrubbed_Fault_Device,
        HSM        => Halos_HSM.Scrubbed_Fault_Hsm,
        Kinematics => Halos_Kinematics.Scrubbed_Fault_Kinematic_State));

   --  Erased Static Ghost predicates for Gold-level contracts (zero ___ghost_* symbols)
   function Is_Zero_Torque (T : Safe_Torque_Array) return Boolean
   is (for all I in Dof_Index => T (I) = 0.0)
   with Ghost => Static;

   function Heartbeat_Is_Fresh (Cmd_Time_Ns : Unsigned_64; Now_Ns : Unsigned_64) return Boolean
   is (Now_Ns >= Cmd_Time_Ns and then Now_Ns - Cmd_Time_Ns <= Halos_Max_Cmd_Age_Ns)
   with Ghost => Static;

   function Torques_Within_Envelope
     (Desired : Safe_Torque_Array; Limits : Torque_Limit_Array) return Boolean
   is (for all I in Dof_Index => abs (Desired (I)) <= Limits (I))
   with Ghost => Static;

   function Raw_Torques_Within_Envelope
     (Desired : Raw_Float_Array; Limits : Torque_Limit_Array) return Boolean
   is (for all I in Dof_Index => Desired (I) >= -Limits (I) and then Desired (I) <= Limits (I))
   with Ghost => Static;

   function Matches_Requested_Torques
     (Actual : Safe_Torque_Array; Desired : Raw_Float_Array) return Boolean
   is (for all I in Dof_Index => Actual (I) = Desired (I))
   with Ghost => Static;

   function Watchdog_Pet_Ok
     (WD : Halos_Watchdog.Halos_Watchdog_Device; Now_Ns : Unsigned_64) return Boolean
   is (WD.State = WD_Armed
       and then Now_Ns >= WD.Last_Pet_Ns
       and then (Now_Ns - WD.Last_Pet_Ns) >= WD.Config.Min_Interval_Ns
       and then (Now_Ns - WD.Last_Pet_Ns) <= WD.Config.Max_Interval_Ns)
   with Ghost => Static;

   --  SAFETY: Unsigned_64/Unsigned_8 timestamp and padding fields have no invalid modular bit
   --  patterns; all enum and IEEE-754 float scalars are checked via 'Valid + Silver VCs.
   pragma
     Warnings
       (GNATprove,
        Off,
        "*[potentially-invalid-read]*",
        Reason => "Unsigned fields have no invalid bit patterns; Silver VCs prove all reads");

   --  Gold-proved safety command interceptor exported to C23 / C++23
   procedure Intercept_Joint_Cmd
     (Env             : in out Halos_Safety_Envelope;
      Cmd_In          : Halos_Joint_Cmd;
      Now_Ns          : Unsigned_64;
      Safe_Torque_Out : out Safe_Torque_Array;
      Status          : out Halos_Status)
   with
     Export              => True,
     Convention          => C,
     External_Name       => "halos_spark_intercept_joint_cmd",
     --  SAFETY: Untrusted C23 FFI envelope Env and command Cmd_In are validated via 'Valid.
     Potentially_Invalid => (Env, Cmd_In),
     Global              => null,
     Always_Terminates,
     Post                => Env'Valid_Scalars,
     Contract_Cases      =>
       (not Env'Valid_Scalars
        =>
          Status = Halos_Err_Non_Finite_Input
          and then Env = Scrubbed_Fault_Envelope
          and then Is_Zero_Torque (Safe_Torque_Out),

        Env'Valid_Scalars and then Env.State /= State_Active
        =>
          Status = Halos_Err_Not_Active
          and then Env = Env'Old
          and then Is_Zero_Torque (Safe_Torque_Out),

        Env'Valid_Scalars and then Env.State = State_Active and then not Cmd_In'Valid_Scalars
        =>
          Status = Halos_Err_Non_Finite_Input
          and then Env = (Env'Old with delta State => State_Fault_Estop)
          and then Is_Zero_Torque (Safe_Torque_Out),

        Env'Valid_Scalars
        and then Env.State = State_Active
        and then Cmd_In'Valid_Scalars
        and then not Heartbeat_Is_Fresh (Cmd_In.Timestamp_Ns, Now_Ns)
        =>
          Status = Halos_Err_Stale_Heartbeat
          and then Env = (Env'Old with delta State => State_Fault_Estop)
          and then Is_Zero_Torque (Safe_Torque_Out),

        Env'Valid_Scalars
        and then Env.State = State_Active
        and then Cmd_In'Valid_Scalars
        and then Heartbeat_Is_Fresh (Cmd_In.Timestamp_Ns, Now_Ns)
        and then not Raw_Torques_Within_Envelope (Cmd_In.Desired_Torque_Nm, Env.Max_Abs_Torque_Nm)
        =>
          Status = Halos_Err_Torque_Limit_Exceeded
          and then Env = (Env'Old with delta State => State_Fault_Estop)
          and then Is_Zero_Torque (Safe_Torque_Out),

        Env'Valid_Scalars
        and then Env.State = State_Active
        and then Cmd_In'Valid_Scalars
        and then Heartbeat_Is_Fresh (Cmd_In.Timestamp_Ns, Now_Ns)
        and then Raw_Torques_Within_Envelope (Cmd_In.Desired_Torque_Nm, Env.Max_Abs_Torque_Nm)
        =>
          Status = Halos_Ok
          and then Env = Env'Old
          and then Matches_Requested_Torques (Safe_Torque_Out, Cmd_In.Desired_Torque_Nm)
          and then Torques_Within_Envelope (Safe_Torque_Out, Env.Max_Abs_Torque_Nm));

   --  Composed Phase 4 Gate Initialization
   procedure Init_Composed_Gate (Gate : out Halos_Composed_Gate; Start_Ns : Unsigned_64)
   with
     Export        => True,
     Convention    => C,
     External_Name => "halos_composed_gate_init",
     Global        => null,
     Always_Terminates,
     Post          =>
       Gate.Watchdog.State = WD_Armed
       and then Gate.HSM.State = State_Boot
       and then Gate.Kinematics.HSM.State = State_Boot;

   --  Composed Phase 4 Command Interceptor
   procedure Intercept_Composed_Cmd
     (Gate            : in out Halos_Composed_Gate;
      Cmd_In          : Halos_Kinematics.Halos_Kinematic_Cmd;
      Now_Ns          : Unsigned_64;
      Safe_Torque_Out : out Halos_Kinematics.Torque_Array;
      Safe_Vel_Out    : out Halos_Kinematics.Velocity_Array;
      Status          : out Halos_HSM.Halos_Hsm_Status)
   with
     Export              => True,
     Convention          => C,
     External_Name       => "halos_composed_gate_intercept_cmd",
     --  SAFETY: Untrusted C23 FFI composed Gate and Cmd_In are validated via 'Valid.
     Potentially_Invalid => (Gate, Cmd_In),
     Global              => null,
     Always_Terminates,
     Post                => Gate'Valid_Scalars,
     Contract_Cases      =>
       (not Gate'Valid_Scalars                                                              =>
          Status = HSM_Err_Invalid_Transition
          and then Gate = Scrubbed_Fault_Composed_Gate
          and then Halos_Kinematics.Is_Zero_Torque (Safe_Torque_Out)
          and then Halos_Kinematics.Is_Zero_Velocity (Safe_Vel_Out),

        Gate'Valid_Scalars and then not Watchdog_Pet_Ok (Gate.Watchdog, Now_Ns)             =>
          Status /= HSM_Ok
          and then Gate.HSM.State = State_Fault_Estop
          and then Gate.Kinematics.HSM.State = State_Fault_Estop
          and then Gate.Kinematics.Limits = Gate'Old.Kinematics.Limits
          and then Gate.Kinematics.Last_Cmd = Gate'Old.Kinematics.Last_Cmd
          and then Halos_Kinematics.Is_Zero_Torque (Safe_Torque_Out)
          and then Halos_Kinematics.Is_Zero_Velocity (Safe_Vel_Out),

        Gate'Valid_Scalars
        and then Watchdog_Pet_Ok (Gate.Watchdog, Now_Ns)
        and then (Gate.HSM.State not in State_Active | State_Degraded)                      =>
          Status = HSM_Err_Invalid_Transition
          and then Gate.Watchdog.State = WD_Armed
          and then Gate.HSM = Gate'Old.HSM
          and then Gate.Kinematics.HSM = Gate'Old.HSM
          and then Gate.Kinematics.Limits = Gate'Old.Kinematics.Limits
          and then Gate.Kinematics.Last_Cmd = Gate'Old.Kinematics.Last_Cmd
          and then Halos_Kinematics.Is_Zero_Torque (Safe_Torque_Out)
          and then Halos_Kinematics.Is_Zero_Velocity (Safe_Vel_Out),

        Gate'Valid_Scalars
        and then Watchdog_Pet_Ok (Gate.Watchdog, Now_Ns)
        and then (Gate.HSM.State in State_Active | State_Degraded)
        and then (not Cmd_In'Valid_Scalars
                  or else not Halos_Kinematics.Within_Kinematic_Envelope
                                (Cmd_In, Gate.Kinematics.Last_Cmd, Gate.Kinematics.Limits)) =>
          Status = HSM_Err_Invalid_Transition
          and then Gate.Watchdog.State = WD_Armed
          and then Gate.HSM.State = State_Fault_Estop
          and then Gate.Kinematics.HSM.State = State_Fault_Estop
          and then Gate.Kinematics.Limits = Gate'Old.Kinematics.Limits
          and then Gate.Kinematics.Last_Cmd = Gate'Old.Kinematics.Last_Cmd
          and then Halos_Kinematics.Is_Zero_Torque (Safe_Torque_Out)
          and then Halos_Kinematics.Is_Zero_Velocity (Safe_Vel_Out),

        Gate'Valid_Scalars
        and then Watchdog_Pet_Ok (Gate.Watchdog, Now_Ns)
        and then (Gate.HSM.State in State_Active | State_Degraded)
        and then Cmd_In'Valid_Scalars
        and then Halos_Kinematics.Within_Kinematic_Envelope
                   (Cmd_In, Gate.Kinematics.Last_Cmd, Gate.Kinematics.Limits)               =>
          Status = HSM_Ok
          and then Gate.Watchdog.State = WD_Armed
          and then (Gate.HSM.State in State_Active | State_Degraded)
          and then Gate.HSM = Gate'Old.HSM
          and then Gate.Kinematics.HSM = Gate'Old.HSM
          and then Gate.Kinematics.Limits = Gate'Old.Kinematics.Limits
          and then Gate.Kinematics.Last_Cmd = Cmd_In
          and then Halos_Kinematics.Matches_Torque (Safe_Torque_Out, Cmd_In.Torque_Nm)
          and then Halos_Kinematics.Matches_Velocity (Safe_Vel_Out, Cmd_In.Velocity_Rad));

   pragma Warnings (GNATprove, On, "*[potentially-invalid-read]*");

end Halos_Safety_Gate;
