pragma Ada_2022;
with Ada.Unchecked_Conversion;

package body Halos_Mailbox
  with SPARK_Mode => On
is

   type U32_Words is array (1 .. 24) of Unsigned_32
   with Size => 768, Alignment => 4, Component_Size => 32;

   function Extract_Payload_Words (Payload : Halos_Trajectory_Payload) return U32_Words
   with
     Global              => null,
     --  SAFETY: Bitwise 32-bit CRC word view extracts raw bytes without IEEE-754 float loads.
     Potentially_Invalid => Payload;

   --  SAFETY: SPARK_Mode => Off isolates bitwise 768-bit payload-to-word conversion prior to
   --  IEEE-754 finiteness validation; U32_Words has zero invalid modular bit representations.
   function Extract_Payload_Words (Payload : Halos_Trajectory_Payload) return U32_Words
   with SPARK_Mode => Off
   is
      --  SAFETY: Suppress Validity_Check so NaN/Inf float bit patterns are hashed intact by CRC-32.
      pragma Suppress (Validity_Check);

      --  SAFETY: Exact 768-bit (24 x 32-bit) value conversion from Halos_Trajectory_Payload to
      --  unconstrained modular U32_Words without non-aliased formal parameter Address aliasing.
      function To_U32_Words is new
        Ada.Unchecked_Conversion (Source => Halos_Trajectory_Payload, Target => U32_Words);
   begin
      return To_U32_Words (Payload);
   end Extract_Payload_Words;

   function Calculate_Crc32 (Payload : Halos_Trajectory_Payload) return Unsigned_32 is
      Words : constant U32_Words := Extract_Payload_Words (Payload);
      Crc   : Unsigned_32 := 16#FFFF_FFFF#;
      Byte  : Unsigned_32;
   begin
      for I in 1 .. 24 loop
         for B in Natural range 0 .. 3 loop
            Byte := Shift_Right (Words (I), B * 8) and 16#FF#;
            Crc := @ xor Byte;
            for Bit in 1 .. 8 loop
               if (Crc and 1) /= 0 then
                  Crc := Shift_Right (@, 1) xor 16#EDB8_8320#;
               else
                  Crc := Shift_Right (@, 1);
               end if;
            end loop;
         end loop;
      end loop;
      return Crc xor 16#FFFF_FFFF#;
   end Calculate_Crc32;

   function Validate_Payload_Floats (Payload : Halos_Trajectory_Payload) return Boolean is
   begin
      for I in Dof_Index loop
         if not Payload.Position_Rad (I)'Valid
           or else not Payload.Velocity_Rad_S (I)'Valid
           or else not Payload.Torque_Nm (I)'Valid
           or else not Payload.Acceleration_Rad_S2 (I)'Valid
         then
            return False;
         end if;

         pragma
           Loop_Invariant
             (for all K in Dof_Index'First .. I =>
                Payload.Position_Rad (K)'Valid
                and then Payload.Velocity_Rad_S (K)'Valid
                and then Payload.Torque_Nm (K)'Valid
                and then Payload.Acceleration_Rad_S2 (K)'Valid);
      end loop;

      for I in Dof_Index loop
         if Payload.Position_Rad (I) < -Max_Position_Rad
           or else Payload.Position_Rad (I) > Max_Position_Rad
           or else Payload.Velocity_Rad_S (I) < -Max_Velocity_Rad_S
           or else Payload.Velocity_Rad_S (I) > Max_Velocity_Rad_S
           or else Payload.Torque_Nm (I) < -Max_Torque_Nm
           or else Payload.Torque_Nm (I) > Max_Torque_Nm
           or else Payload.Acceleration_Rad_S2 (I) < -Max_Acceleration_S2
           or else Payload.Acceleration_Rad_S2 (I) > Max_Acceleration_S2
         then
            return False;
         end if;

         pragma
           Loop_Invariant
             (Payload'Valid_Scalars
                and then (for all K in Dof_Index'First .. I =>
                            Payload.Position_Rad (K) >= -Max_Position_Rad
                            and then Payload.Position_Rad (K) <= Max_Position_Rad
                            and then Payload.Velocity_Rad_S (K) >= -Max_Velocity_Rad_S
                            and then Payload.Velocity_Rad_S (K) <= Max_Velocity_Rad_S
                            and then Payload.Torque_Nm (K) >= -Max_Torque_Nm
                            and then Payload.Torque_Nm (K) <= Max_Torque_Nm
                            and then Payload.Acceleration_Rad_S2 (K) >= -Max_Acceleration_S2
                            and then Payload.Acceleration_Rad_S2 (K) <= Max_Acceleration_S2));
      end loop;

      return True;
   end Validate_Payload_Floats;

   procedure Validate_Message
     (Magic        : Unsigned_64;
      Version      : Unsigned_32;
      Expected_Seq : Unsigned_64;
      Now_Ns       : Unsigned_64;
      Raw_Msg      : Halos_Mailbox_Msg;
      Status       : out Halos_Mailbox_Status) is
   begin
      if Magic /= Mailbox_Magic then
         Status := Mbx_Err_Corrupt_Magic;
         return;
      end if;

      if Version /= Mailbox_Version then
         Status := Mbx_Err_Version_Mismatch;
         return;
      end if;

      if Raw_Msg.Header.Sequence_Id /= Expected_Seq then
         Status := Mbx_Err_Seq_Gap;
         return;
      end if;

      if not Raw_Msg.Header.Msg_Type'Valid or else Raw_Msg.Header.Msg_Type = Msg_None then
         Status := Mbx_Err_Invalid_Msg_Type;
         return;
      end if;

      if (Raw_Msg.Header.Flags and Mbx_Flag_Valid) = 0 then
         Status := Mbx_Err_Invalid_Payload;
         return;
      end if;

      if Calculate_Crc32 (Raw_Msg.Payload) /= Raw_Msg.Header.Crc32 then
         Status := Mbx_Err_Crc_Mismatch;
         return;
      end if;

      if Now_Ns < Raw_Msg.Header.Timestamp_Ns
        or else (Now_Ns - Raw_Msg.Header.Timestamp_Ns) > Max_Msg_Age_Ns
      then
         Status := Mbx_Err_Stale_Timestamp;
         return;
      end if;

      if not Validate_Payload_Floats (Raw_Msg.Payload) then
         Status := Mbx_Err_Invalid_Payload;
         return;
      end if;

      Status := Mbx_Ok;
   end Validate_Message;

end Halos_Mailbox;
