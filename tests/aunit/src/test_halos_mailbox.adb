pragma Ada_2022;
with AUnit.Assertions; use AUnit.Assertions;
with Halos_Mailbox;    use Halos_Mailbox;
with Interfaces;       use Interfaces;
with Test_Float_Helpers;

package body Test_Halos_Mailbox is

   overriding
   function Name (T : Test_Case) return AUnit.Message_String is
      pragma Unreferenced (T);
   begin
      return AUnit.Format ("Halos.Mailbox.SPSC");
   end Name;

   overriding
   procedure Register_Tests (T : in out Test_Case) is
      use AUnit.Test_Cases.Registration;
   begin
      Register_Routine
        (T,
         Test_Channel_128B_Alignment_And_Size'Access,
         "Test 128-Byte Cache-Line Channel Alignment and 2304-Byte Size");
      Register_Routine
        (T,
         Test_Corrupt_Magic_And_Version'Access,
         "Test Corrupt Magic and Version Mismatch Rejection");
      Register_Routine (T, Test_CRC32_Calculation'Access, "Test CRC32 Calculation Determinism");
      Register_Routine
        (T,
         Test_Valid_Message_Acceptance'Access,
         "Test Stateless Gold-Proved Validate_Message Acceptance");
      Register_Routine
        (T,
         Test_Sequence_Gap_And_Msg_Type'Access,
         "Test Sequence Gap, Msg_None, Corrupt Enum, Flags, and CRC Mismatch");
      Register_Routine
        (T, Test_Stale_Timestamp_Rejection'Access, "Test Stale and Future Timestamp Rejection");
      Register_Routine
        (T,
         Test_Payload_NaN_And_600_Bounds'Access,
         "Test IEEE-754 NaN and Out-of-Range 600.0 Payload Rejection");
   end Register_Tests;

   function Make_Nominal_Msg
     (Seq_Id : Unsigned_64 := 0; Ts_Ns : Unsigned_64 := 1_000_000) return Halos_Mailbox_Msg
   is
      Payload : constant Halos_Trajectory_Payload :=
        (Position_Rad        => [others => 0.5],
         Velocity_Rad_S      => [others => 1.5],
         Torque_Nm           => [others => 12.0],
         Acceleration_Rad_S2 => [others => 0.0]);
   begin
      return
        (Header  =>
           (Sequence_Id  => Seq_Id,
            Timestamp_Ns => Ts_Ns,
            Msg_Type     => Msg_Kinematic_Cmd,
            Flags        => Mbx_Flag_Valid,
            Crc32        => Calculate_Crc32 (Payload),
            Reserved     => 0),
         Payload => Payload);
   end Make_Nominal_Msg;

   procedure Test_Channel_128B_Alignment_And_Size (T : in out AUnit.Test_Cases.Test_Case'Class) is
      pragma Unreferenced (T);
   begin
      Assert
        (Aegis_Mailbox_Channel'Alignment = 128,
         "Aegis_Mailbox_Channel must have 128-byte Apple Silicon / ARM64 alignment");
      Assert
        (Aegis_Mailbox_Channel'Size = 18_432,
         "Aegis_Mailbox_Channel must be 2304 bytes (18432 bits)");
   end Test_Channel_128B_Alignment_And_Size;

   procedure Test_Corrupt_Magic_And_Version (T : in out AUnit.Test_Cases.Test_Case'Class) is
      pragma Unreferenced (T);
      Msg    : constant Halos_Mailbox_Msg := Make_Nominal_Msg;
      Status : Halos_Mailbox_Status;
   begin
      Validate_Message
        (Magic        => 16#DEAD_BEEF_CAFE_0000#,
         Version      => Mailbox_Version,
         Expected_Seq => 0,
         Now_Ns       => 1_500_000,
         Raw_Msg      => Msg,
         Status       => Status);
      Assert
        (Status = Mbx_Err_Corrupt_Magic,
         "Corrupt magic must return Mbx_Err_Corrupt_Magic, got " & Status'Image);

      Validate_Message
        (Magic        => Mailbox_Magic,
         Version      => 2,
         Expected_Seq => 0,
         Now_Ns       => 1_500_000,
         Raw_Msg      => Msg,
         Status       => Status);
      Assert
        (Status = Mbx_Err_Version_Mismatch,
         "Version /= 1 must return Mbx_Err_Version_Mismatch, got " & Status'Image);
   end Test_Corrupt_Magic_And_Version;

   procedure Test_CRC32_Calculation (T : in out AUnit.Test_Cases.Test_Case'Class) is
      pragma Unreferenced (T);
      Zero_Payload    : constant Halos_Trajectory_Payload :=
        (Position_Rad        => [others => 0.0],
         Velocity_Rad_S      => [others => 0.0],
         Torque_Nm           => [others => 0.0],
         Acceleration_Rad_S2 => [others => 0.0]);
      Shifted_Payload : constant Halos_Trajectory_Payload :=
        (Zero_Payload with delta Position_Rad => [0 => 1.0, others => 0.0]);
      Crc1            : Unsigned_32;
      Crc2            : Unsigned_32;
   begin
      Crc1 := Calculate_Crc32 (Zero_Payload);
      Assert (Crc1 /= 0, "CRC32 should be non-zero");

      Crc2 := Calculate_Crc32 (Zero_Payload);
      Assert (Crc1 = Crc2, "CRC32 calculation must be deterministic");

      Crc2 := Calculate_Crc32 (Shifted_Payload);
      Assert (Crc1 /= Crc2, "Modified payload must produce distinct CRC32");
   end Test_CRC32_Calculation;

   procedure Test_Valid_Message_Acceptance (T : in out AUnit.Test_Cases.Test_Case'Class) is
      pragma Unreferenced (T);
      Msg    : constant Halos_Mailbox_Msg := Make_Nominal_Msg (Seq_Id => 7, Ts_Ns => 1_000_000);
      Status : Halos_Mailbox_Status;
   begin
      Validate_Message
        (Magic        => Mailbox_Magic,
         Version      => Mailbox_Version,
         Expected_Seq => 7,
         Now_Ns       => 2_000_000,
         Raw_Msg      => Msg,
         Status       => Status);
      Assert (Status = Mbx_Ok, "Valid message must return Mbx_Ok, got " & Status'Image);
   end Test_Valid_Message_Acceptance;

   procedure Test_Sequence_Gap_And_Msg_Type (T : in out AUnit.Test_Cases.Test_Case'Class) is
      pragma Unreferenced (T);
      Base_Msg     : constant Halos_Mailbox_Msg :=
        Make_Nominal_Msg (Seq_Id => 0, Ts_Ns => 1_000_000);
      Seq_Gap_Msg  : constant Halos_Mailbox_Msg :=
        Make_Nominal_Msg (Seq_Id => 5, Ts_Ns => 1_000_000);
      Msg_None_Msg : constant Halos_Mailbox_Msg :=
        (Base_Msg with delta Header => (Base_Msg.Header with delta Msg_Type => Msg_None));
      Unflagged    : constant Halos_Mailbox_Msg :=
        (Base_Msg with delta Header => (Base_Msg.Header with delta Flags => Mbx_Flag_None));
      Msg          : Halos_Mailbox_Msg := Base_Msg;
      Status       : Halos_Mailbox_Status;
   begin
      Validate_Message
        (Magic        => Mailbox_Magic,
         Version      => Mailbox_Version,
         Expected_Seq => 0,
         Now_Ns       => 2_000_000,
         Raw_Msg      => Seq_Gap_Msg,
         Status       => Status);
      Assert
        (Status = Mbx_Err_Seq_Gap,
         "Sequence mismatch must return Mbx_Err_Seq_Gap, got " & Status'Image);

      Validate_Message
        (Magic        => Mailbox_Magic,
         Version      => Mailbox_Version,
         Expected_Seq => 0,
         Now_Ns       => 2_000_000,
         Raw_Msg      => Msg_None_Msg,
         Status       => Status);
      Assert
        (Status = Mbx_Err_Invalid_Msg_Type,
         "Msg_None must return Mbx_Err_Invalid_Msg_Type, got " & Status'Image);

      Test_Float_Helpers.Corrupt_Mailbox_Msg_Type (Msg => Msg, Raw_Msg_Type_Bits => 16#0000_00FE#);
      Validate_Message
        (Magic        => Mailbox_Magic,
         Version      => Mailbox_Version,
         Expected_Seq => 0,
         Now_Ns       => 2_000_000,
         Raw_Msg      => Msg,
         Status       => Status);
      Assert
        (Status = Mbx_Err_Invalid_Msg_Type,
         "Out-of-range Msg_Type bits must return Mbx_Err_Invalid_Msg_Type, got " & Status'Image);

      Validate_Message
        (Magic        => Mailbox_Magic,
         Version      => Mailbox_Version,
         Expected_Seq => 0,
         Now_Ns       => 2_000_000,
         Raw_Msg      => Unflagged,
         Status       => Status);
      Assert
        (Status = Mbx_Err_Invalid_Payload,
         "Missing Mbx_Flag_Valid must return Mbx_Err_Invalid_Payload, got " & Status'Image);

      Msg := Base_Msg;
      Msg.Header.Crc32 := @ xor 16#0000_00FF#;
      Validate_Message
        (Magic        => Mailbox_Magic,
         Version      => Mailbox_Version,
         Expected_Seq => 0,
         Now_Ns       => 2_000_000,
         Raw_Msg      => Msg,
         Status       => Status);
      Assert
        (Status = Mbx_Err_Crc_Mismatch,
         "Corrupted CRC32 must return Mbx_Err_Crc_Mismatch, got " & Status'Image);
   end Test_Sequence_Gap_And_Msg_Type;

   procedure Test_Stale_Timestamp_Rejection (T : in out AUnit.Test_Cases.Test_Case'Class) is
      pragma Unreferenced (T);
      Msg    : constant Halos_Mailbox_Msg := Make_Nominal_Msg (Seq_Id => 0, Ts_Ns => 1_000_000);
      Status : Halos_Mailbox_Status;
   begin
      Validate_Message
        (Magic        => Mailbox_Magic,
         Version      => Mailbox_Version,
         Expected_Seq => 0,
         Now_Ns       => 7_000_000,
         Raw_Msg      => Msg,
         Status       => Status);
      Assert
        (Status = Mbx_Err_Stale_Timestamp,
         "Message older than 5 ms must return Mbx_Err_Stale_Timestamp, got " & Status'Image);

      Validate_Message
        (Magic        => Mailbox_Magic,
         Version      => Mailbox_Version,
         Expected_Seq => 0,
         Now_Ns       => 500_000,
         Raw_Msg      => Msg,
         Status       => Status);
      Assert
        (Status = Mbx_Err_Stale_Timestamp,
         "Future message timestamp must return Mbx_Err_Stale_Timestamp, got " & Status'Image);
   end Test_Stale_Timestamp_Rejection;

   procedure Test_Payload_NaN_And_600_Bounds (T : in out AUnit.Test_Cases.Test_Case'Class) is
      pragma Unreferenced (T);
      Msg    : Halos_Mailbox_Msg := Make_Nominal_Msg (Seq_Id => 0, Ts_Ns => 1_000_000);
      Status : Halos_Mailbox_Status;
   begin
      --  1. IEEE-754 NaN with recomputed valid CRC32 must fail at step (8) as Invalid_Payload
      Test_Float_Helpers.Write_Quiet_NaN (Msg.Payload.Torque_Nm (2));
      Msg.Header.Crc32 := Calculate_Crc32 (Msg.Payload);
      Validate_Message
        (Magic        => Mailbox_Magic,
         Version      => Mailbox_Version,
         Expected_Seq => 0,
         Now_Ns       => 1_500_000,
         Raw_Msg      => Msg,
         Status       => Status);
      Assert
        (Status = Mbx_Err_Invalid_Payload,
         "IEEE-754 NaN payload float must return Mbx_Err_Invalid_Payload, got " & Status'Image);

      --  2. Finite 600.0 Nm (> 500.0 domain bound) with valid CRC32 must also fail step (8)
      Msg := Make_Nominal_Msg (Seq_Id => 0, Ts_Ns => 1_000_000);
      Msg.Payload.Torque_Nm (0) := 600.0;
      Msg.Header.Crc32 := Calculate_Crc32 (Msg.Payload);
      Validate_Message
        (Magic        => Mailbox_Magic,
         Version      => Mailbox_Version,
         Expected_Seq => 0,
         Now_Ns       => 1_500_000,
         Raw_Msg      => Msg,
         Status       => Status);
      Assert
        (Status = Mbx_Err_Invalid_Payload,
         "Finite out-of-range 600.0 Nm payload float must return Mbx_Err_Invalid_Payload, got "
         & Status'Image);
   end Test_Payload_NaN_And_600_Bounds;

end Test_Halos_Mailbox;
