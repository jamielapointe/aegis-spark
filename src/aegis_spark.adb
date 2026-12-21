pragma Ada_2022;
with Halos_Logger;      use Halos_Logger;
with Halos_Mailbox;
use type Halos_Mailbox.Halos_Mailbox_Status;
with Halos_Safety_Gate; use Halos_Safety_Gate;
with Interfaces;        use Interfaces;
with Interfaces.C;      use Interfaces.C;
with Uart0_Mmio;

procedure Aegis_Spark with SPARK_Mode => On is
   Env : Halos_Safety_Envelope :=
     (Max_Abs_Torque_Nm => [others => 50.0], State => State_Active, Reserved_Pad => [others => 0]);

   Valid_Cmd : constant Halos_Joint_Cmd :=
     (Timestamp_Ns => 1_000_000, Desired_Torque_Nm => [others => 12.5]);

   Over_Torque_Cmd : constant Halos_Joint_Cmd :=
     (Timestamp_Ns => 2_000_000, Desired_Torque_Nm => [0 => 75.0, others => 10.0]);

   Demo_Payload : constant Halos_Mailbox.Halos_Trajectory_Payload :=
     (Position_Rad        => [others => 0.25],
      Velocity_Rad_S      => [others => 1.0],
      Torque_Nm           => [others => 12.5],
      Acceleration_Rad_S2 => [others => 0.0]);

   Demo_Mbx_Msg : constant Halos_Mailbox.Halos_Mailbox_Msg :=
     (Header  =>
        (Sequence_Id  => 0,
         Timestamp_Ns => 1_000_000,
         Msg_Type     => Halos_Mailbox.Msg_Torque_Cmd,
         Flags        => Halos_Mailbox.Mbx_Flag_Valid,
         Crc32        => Halos_Mailbox.Calculate_Crc32 (Demo_Payload),
         Reserved     => 0),
      Payload => Demo_Payload);

   Safe_Out   : Safe_Torque_Array;
   Status     : Halos_Status;
   Mbx_Status : Halos_Mailbox.Halos_Mailbox_Status;
begin
   --  Activate UART0 MMIO driver routines under 4-Tier HAL (mock RAM in host_sim)
   Uart0_Mmio.Uart0_Init (Baud_Divisor => 115_200);
   declare
      Timed_Out : Boolean;
   begin
      Uart0_Mmio.Uart0_Putc (Byte => Character'Pos ('['), Timed_Out => Timed_Out);
      if not Timed_Out then
         Uart0_Mmio.Uart0_Putc (Byte => Character'Pos ('A'), Timed_Out => Timed_Out);
      end if;
      if not Timed_Out then
         Uart0_Mmio.Uart0_Putc (Byte => Character'Pos ('E'), Timed_Out => Timed_Out);
      end if;
      if not Timed_Out then
         Uart0_Mmio.Uart0_Putc (Byte => Character'Pos ('G'), Timed_Out => Timed_Out);
      end if;
      if not Timed_Out then
         Uart0_Mmio.Uart0_Putc (Byte => Character'Pos ('I'), Timed_Out => Timed_Out);
      end if;
      if not Timed_Out then
         Uart0_Mmio.Uart0_Putc (Byte => Character'Pos ('S'), Timed_Out => Timed_Out);
      end if;
      if not Timed_Out then
         Uart0_Mmio.Uart0_Putc (Byte => Character'Pos (']'), Timed_Out => Timed_Out);
      end if;
      if Timed_Out then
         return;
      end if;
   end;

   --  0. Verify Gold-proved SPSC mailbox validator on nominal trajectory frame
   Halos_Mailbox.Validate_Message
     (Magic        => Halos_Mailbox.Mailbox_Magic,
      Version      => Halos_Mailbox.Mailbox_Version,
      Expected_Seq => 0,
      Now_Ns       => 2_000_000,
      Raw_Msg      => Demo_Mbx_Msg,
      Status       => Mbx_Status);
   pragma Assert (Mbx_Status = Halos_Mailbox.Mbx_Ok);

   Log_Suite_Header;

   --  1. Nominal command within watchdog deadline and torque envelope
   Intercept_Joint_Cmd
     (Env             => Env,
      Cmd_In          => Valid_Cmd,
      Now_Ns          => 2_000_000,
      Safe_Torque_Out => Safe_Out,
      Status          => Status);
   pragma Assert (Status = Halos_Ok);
   pragma Assert (Env.State = State_Active);
   Log_Intercept_Step
     (Step_Id  => 1,
      Now_Ns   => 2_000_000,
      Cmd_In   => Valid_Cmd,
      Env      => Env,
      Safe_Out => Safe_Out,
      Status   => Status);

   --  2. Command exceeding torque envelope triggers Fault_Estop & zero torque
   Intercept_Joint_Cmd
     (Env             => Env,
      Cmd_In          => Over_Torque_Cmd,
      Now_Ns          => 2_500_000,
      Safe_Torque_Out => Safe_Out,
      Status          => Status);
   pragma Assert (Status /= Halos_Ok);
   pragma Assert (Env.State = State_Fault_Estop);
   pragma Assert (for all I in Dof_Index => Safe_Out (I) = 0.0);
   Log_Intercept_Step
     (Step_Id  => 2,
      Now_Ns   => 2_500_000,
      Cmd_In   => Over_Torque_Cmd,
      Env      => Env,
      Safe_Out => Safe_Out,
      Status   => Status);

   --  3. Subsequent valid command stays rejected while latched in Fault_Estop
   Intercept_Joint_Cmd
     (Env             => Env,
      Cmd_In          => Valid_Cmd,
      Now_Ns          => 3_000_000,
      Safe_Torque_Out => Safe_Out,
      Status          => Status);
   pragma Assert (Status /= Halos_Ok);
   pragma Assert (Env.State = State_Fault_Estop);
   pragma Assert (for all I in Dof_Index => Safe_Out (I) = 0.0);
   Log_Intercept_Step
     (Step_Id  => 3,
      Now_Ns   => 3_000_000,
      Cmd_In   => Valid_Cmd,
      Env      => Env,
      Safe_Out => Safe_Out,
      Status   => Status);

   Log_Suite_Footer;
end Aegis_Spark;
