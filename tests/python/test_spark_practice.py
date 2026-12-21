"""Unit and end-to-end Red/Green proof tests for ``scripts.tools.spark_practice``."""

import json
import subprocess
from dataclasses import replace
from typing import TYPE_CHECKING, cast

import pytest

from scripts.tools.spark_practice import main
from scripts.tools.spark_practice_catalog import (
    CURRICULUM_MODULES,
    collect_status_entries,
    list_modules,
    load_practice_state,
    resolve_curriculum_module,
    save_practice_state,
    scaffold_custom_exercise,
    scaffold_module,
    select_next_module,
)
from scripts.tools.spark_practice_models import (
    ACAA_ADA22_AMD1_URL,
    ACAA_ADA22_LRM_TOC_URL,
    ADACORE_SPARK_RM_URL,
    ADACORE_SPARK_UG_URL,
    TRACKS,
)
from scripts.tools.spark_practice_templates import (
    derive_ada_package_name,
    derive_prefix,
    normalize_slug,
)
from scripts.tools.spark_practice_verify import (
    check_exercise_hygiene,
    check_ghost_stripping,
    detect_exercise_track,
    evaluate_test_run,
    parse_sarif_unproved_vcs,
    parse_unproved_vcs,
    resolve_exercise_dir,
)


if TYPE_CHECKING:
    from pathlib import Path


EXPECTED_CURRICULUM_SLUGS: tuple[str, ...] = (
    "01_strong_types_nan_shield",
    "02_flow_contracts_state_latch",
    "03_bounded_arrays_loop_invariants",
    "04_contract_cases_watchdog_ttc",
    "05_ring_buffer_modular_ghost",
    "06_redundant_sensor_voter_sparklib",
    "07_mmio_volatile_register_hal",
    "08_jorvik_protected_command_bus",
    "09_c23_to_spark_abi_gate",
    "10_spark_calling_c23_crc_driver",
    "11_cpp23_raii_expected_spark_bridge",
    "12_tri_language_zero_copy_pipeline",
)

MOD01_GREEN_SOLUTION_ADB = """\
pragma Ada_2022;

package body Av_Telemetry_Shield
  with SPARK_Mode => On
is

   procedure Sanitize_Packet
     (Pkt : Raw_Sensor_Packet; Safe_Out : out Safe_Chassis_State; Status : out Sanitize_Status)
   is
      Centibar_Quantum : constant Brake_Pressure_Bar := 0.01;
   begin
      if not Pkt'Valid_Scalars then
         Safe_Out := Zero_Safe_State;
         Status := Telemetry_Err_Invalid_Float;
         return;
      end if;

      if Pkt.Raw_Speed_Mps not in Wheel_Speed_Mps
        or else Pkt.Raw_Steer_Rad not in Steer_Angle_Rad
        or else Pkt.Raw_Brake_Cbar not in 0 .. 25_000
      then
         Safe_Out := Zero_Safe_State;
         Status := Telemetry_Err_Out_Of_Range;
         return;
      end if;

      Safe_Out :=
        (Speed_Mps => Pkt.Raw_Speed_Mps,
         Steer_Rad => Pkt.Raw_Steer_Rad,
         Brake_Bar => Centibar_Quantum * Pkt.Raw_Brake_Cbar,
         Next_Seq  => Pkt.Seq + 1);
      Status := Telemetry_Ok;
   end Sanitize_Packet;

end Av_Telemetry_Shield;
"""

MOD11_GREEN_SPARK_ADB = """\
pragma Ada_2022;

package body Trajectory_Gate
  with SPARK_Mode => On
is

   procedure Validate_Waypoint_Core
     (Ctx        : in out Controller_Context;
      Speed      : Speed_Scalar;
      Curvature  : Curvature_Scalar;
      Safe_Speed : out Speed_Scalar;
      Status     : out int)
   is
      Lat_Accel : C_float;
   begin
      if Ctx.Latched /= 0 then
         Safe_Speed := 0.0;
         Status := Traj_Err_Latched;
         return;
      end if;

      Lat_Accel := Speed * Speed * abs (Curvature);
      if Lat_Accel > Ctx.Max_Lat_Accel then
         Ctx.Latched := 1;
         Safe_Speed := 0.0;
         Status := Traj_Err_Lateral_Accel;
         return;
      end if;

      Safe_Speed := Speed;
      Status := Traj_Ok;
   end Validate_Waypoint_Core;

   procedure Spark_Eval_Waypoint
     (Ctx        : in out Controller_Context;
      Wp         : Raw_Waypoint;
      Safe_Speed : out C_float;
      Status     : out int)
   is
      Verified_Speed : Speed_Scalar;
   begin
      if not Ctx'Valid_Scalars then
         Ctx := (Max_Lat_Accel => 6.0, Latched => 1);
         Safe_Speed := 0.0;
         Status := Traj_Err_Non_Finite;
         return;
      end if;

      if Ctx.Latched /= 0 then
         Safe_Speed := 0.0;
         Status := Traj_Err_Latched;
         return;
      end if;

      if not Wp'Valid_Scalars then
         Ctx.Latched := 1;
         Safe_Speed := 0.0;
         Status := Traj_Err_Non_Finite;
         return;
      end if;

      if Wp.Target_Speed_Mps not in Speed_Scalar or else Wp.Curvature_Inv_M not in Curvature_Scalar
      then
         Ctx.Latched := 1;
         Safe_Speed := 0.0;
         Status := Traj_Err_Speed_Bounds;
         return;
      end if;

      Validate_Waypoint_Core
        (Ctx        => Ctx,
         Speed      => Wp.Target_Speed_Mps,
         Curvature  => Wp.Curvature_Inv_M,
         Safe_Speed => Verified_Speed,
         Status     => Status);
      Safe_Speed := Verified_Speed;
   end Spark_Eval_Waypoint;

end Trajectory_Gate;
"""

MOD11_GREEN_CPP23_BODY = """\
#include "trajectory_controller.hpp"

namespace aegis::av {

SparkTrajectoryController::SparkTrajectoryController(
    float max_lat_accel_mps2) noexcept
    : ctx_{.max_lat_accel = max_lat_accel_mps2, .latched = 0U} {}

std::expected<HorizonSummary, TrajectoryError>
SparkTrajectoryController::EvaluateHorizon(
    std::span<const spark_raw_waypoint> waypoints) noexcept {
  if (waypoints.empty()) {
    return std::unexpected(TrajectoryError::kEmptyHorizon);
  }
  if (ctx_.latched != 0U) {
    return std::unexpected(TrajectoryError::kFaultLatched);
  }

  float max_speed = 0.0F;
  uint32_t count = 0U;
  for (spark_raw_waypoint const& wp : waypoints) {
    float approved_speed = 0.0F;
    int32_t raw_status = 0;
    spark_eval_waypoint(&ctx_, &wp, &approved_speed, &raw_status);
    if (raw_status != 0) {
      return std::unexpected(static_cast<TrajectoryError>(raw_status));
    }
    if (approved_speed > max_speed) {
      max_speed = approved_speed;
    }
    ++count;
  }
  return HorizonSummary{
      .max_approved_speed_mps = max_speed,
      .approved_count = count,
  };
}

bool SparkTrajectoryController::IsLatched() const noexcept {
  return ctx_.latched != 0U;
}

}  // namespace aegis::av
"""


@pytest.mark.unit
def test_curriculum_catalog_contract_invariants() -> None:
    """Verify exact 12 curriculum module slugs, 4 tracks, and AdaCore citations."""
    assert tuple(m.slug for m in CURRICULUM_MODULES) == EXPECTED_CURRICULUM_SLUGS
    assert TRACKS == ("spark", "spark-c23", "spark-cpp23", "spark-c23-cpp23")
    assert len(list_modules("spark")) == 8
    assert len(list_modules("spark-c23")) == 2
    assert len(list_modules("spark-cpp23")) == 1
    assert len(list_modules("spark-c23-cpp23")) == 1

    for mod in CURRICULUM_MODULES:
        assert len(mod.requirements) == 4
        assert all(
            req.req_id.startswith(f"{mod.prefix}-REQ-") for req in mod.requirements
        )
        assert mod.ug_citations
        assert mod.rm_citations
        assert all("live/wave" not in c for c in (*mod.ug_citations, *mod.rm_citations))
        assert ADACORE_SPARK_UG_URL.startswith(
            "https://docs.adacore.com/spark2014-docs/html/ug/"
        )
        assert ADACORE_SPARK_RM_URL.startswith(
            "https://docs.adacore.com/spark2014-docs/html/lrm/"
        )
        assert ACAA_ADA22_AMD1_URL.startswith("http://www.ada-auth.org/")
        assert ACAA_ADA22_LRM_TOC_URL.startswith("http://www.ada-auth.org/")


@pytest.mark.unit
def test_module_resolution_and_identifier_helpers() -> None:
    """Verify module lookup by ID/slug and slug/package/prefix normalization."""
    assert resolve_curriculum_module("01").slug == "01_strong_types_nan_shield"
    assert resolve_curriculum_module("1").slug == "01_strong_types_nan_shield"
    assert (
        resolve_curriculum_module("c23_to_spark_abi_gate").slug
        == "09_c23_to_spark_abi_gate"
    )
    assert (
        resolve_curriculum_module("12_tri_language_zero_copy_pipeline").module_id
        == "12"
    )

    with pytest.raises(ValueError, match="Unknown curriculum module"):
        resolve_curriculum_module("99_nonexistent")

    assert normalize_slug("  AV--Lidar Brake!! ") == "av_lidar_brake"
    with pytest.raises(ValueError, match="Invalid exercise slug"):
        normalize_slug("12345")

    assert derive_ada_package_name("01_wheel_torque_gate") == "Wheel_Torque_Gate"
    assert derive_prefix("lidar_ttc_monitor") == "LTM"
    assert derive_prefix("brake", "aeb-01") == "AEB01"
    with pytest.raises(ValueError, match="Invalid --prefix"):
        derive_prefix("brake", "123")


@pytest.mark.unit
def test_cli_list_next_scaffold_and_status_lifecycle(
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
) -> None:
    """Verify CLI subcommands list, next, scaffold, scaffold-custom, and status."""
    assert main(["list", "--track", "spark-c23", "--json"]) == 0
    list_payload = cast("dict[str, object]", json.loads(capsys.readouterr().out))
    assert list_payload["count"] == 2

    assert main(["next", "--output-dir", str(tmp_path), "--json"]) == 0
    next_before = cast("dict[str, object]", json.loads(capsys.readouterr().out))
    assert next_before["progression_state"] == "not_started"
    next_mod = cast("dict[str, object]", next_before["next_module"])
    assert next_mod["slug"] == "01_strong_types_nan_shield"

    assert main(["scaffold", "01", "--output-dir", str(tmp_path), "--json"]) == 0
    scaf_out = cast("dict[str, object]", json.loads(capsys.readouterr().out))
    ex_dir = tmp_path / "01_strong_types_nan_shield"
    assert scaf_out["exercise_dir"] == str(ex_dir)
    assert (ex_dir / "alire.toml").is_file()
    assert (ex_dir / "SPEC.md").is_file()
    assert (ex_dir / "SYNTAX_PRIMER.md").is_file()
    assert (ex_dir / "practice.gpr").is_file()
    assert (ex_dir / "gnat_practice.adc").is_file()

    # Duplicate scaffold without --force must fail cleanly.
    assert main(["scaffold", "01", "--output-dir", str(tmp_path), "--json"]) == 1
    err_payload = cast("dict[str, object]", json.loads(capsys.readouterr().out))
    assert "--force" in str(err_payload["error"])

    # Force re-scaffold succeeds.
    assert main(["scaffold", "01", "--output-dir", str(tmp_path), "--force"]) == 0
    capsys.readouterr()

    # Mark module 01 green_verified and check that `next` advances to module 02.
    state = load_practice_state(ex_dir)
    assert state is not None
    save_practice_state(
        ex_dir,
        replace(state, red_verified=True, green_verified=True, green_level=4),
    )

    next_mod_obj, prog_state = select_next_module(output_dir=tmp_path)
    assert prog_state == "not_started"
    assert next_mod_obj is not None
    assert next_mod_obj.slug == "02_flow_contracts_state_latch"

    # Scaffold a custom scenario and confirm `status` includes both curriculum and custom.
    assert (
        main([
            "scaffold-custom",
            "av_wheel_slip_guard",
            "--track",
            "spark-c23",
            "--title",
            "AV Wheel Slip Guard",
            "--prefix",
            "SLIP",
            "--output-dir",
            str(tmp_path),
            "--json",
        ])
        == 0
    )
    capsys.readouterr()

    entries = collect_status_entries(tmp_path)
    assert len(entries) == 13
    custom_rows = [row for row in entries if row["slug"] == "av_wheel_slip_guard"]
    assert len(custom_rows) == 1
    assert custom_rows[0]["is_custom"] is True
    assert custom_rows[0]["track"] == "spark-c23"

    assert main(["status", "--output-dir", str(tmp_path), "--json"]) == 0
    stat_json = cast("dict[str, object]", json.loads(capsys.readouterr().out))
    assert stat_json["count"] == 13


@pytest.mark.unit
def test_scaffolded_gpr_adc_and_alire_invariants(tmp_path: Path) -> None:
    """Verify upgraded GPR, ADC, Alire, CMake, and Zero-Trust FFI kata templates."""
    ex_dir = scaffold_module(resolve_curriculum_module("05"), output_dir=tmp_path)
    alire_toml_text = (ex_dir / "alire.toml").read_text(encoding="utf-8")
    assert 'gnat = ">=16.1"' in alire_toml_text
    assert 'gnatprove = ">=16.2.0"' in alire_toml_text

    practice_gpr_text = (ex_dir / "practice.gpr").read_text(encoding="utf-8")
    assert (
        'for Local_Configuration_Pragmas use "gnat_practice.adc";' in practice_gpr_text
    )
    assert '"-gnato11"' in practice_gpr_text
    assert '"-gnato13"' not in practice_gpr_text
    assert '"-gnaty-d"' not in practice_gpr_text
    assert '"-fstack-usage"' in practice_gpr_text
    assert '"-Wstack-usage=4096"' in practice_gpr_text
    assert '"-gnatR2jms"' in practice_gpr_text
    assert '"--checks-as-errors=on"' in practice_gpr_text
    assert '"--proof-warnings=on"' in practice_gpr_text

    adc_text = (ex_dir / "gnat_practice.adc").read_text(encoding="utf-8")
    assert "Assertions => Minimized" in adc_text
    assert "No_Finalization" in adc_text
    assert "No_Controlled_Parts" not in adc_text
    assert "No_Local_Allocators" in adc_text
    assert "No_Anonymous_Allocators" in adc_text

    tests_gpr_text = (ex_dir / "practice_tests.gpr").read_text(encoding="utf-8")
    assert 'for Local_Configuration_Pragmas use "gnat_test.adc";' in tests_gpr_text
    assert "package Format is" in tests_gpr_text
    assert '"-gnato13"' in tests_gpr_text
    assert '"-Sin"' in tests_gpr_text
    assert "Initialize_Scalars" in (ex_dir / "gnat_test.adc").read_text(
        encoding="utf-8"
    )
    assert "Ghost => Static" in (ex_dir / "src" / "sensor_ring_buffer.ads").read_text(
        encoding="utf-8"
    )

    _, ffi_dir = scaffold_custom_exercise(
        slug="custom_zero_trust_gate",
        track="spark-c23",
        output_dir=tmp_path,
    )
    cmake_text = (ffi_dir / "CMakeLists.txt").read_text(encoding="utf-8")
    assert "CONFIGURE_DEPENDS" in cmake_text
    assert "${CMAKE_CURRENT_SOURCE_DIR}/gnat_practice.adc" in cmake_text
    ffi_ads = (ffi_dir / "src" / "custom_zero_trust_gate.ads").read_text(
        encoding="utf-8"
    )
    assert "Potentially_Invalid => (Ctx, Pkt)" in ffi_ads
    assert "--  SAFETY:" in ffi_ads


@pytest.mark.unit
def test_hygiene_and_oracle_edge_cases(tmp_path: Path) -> None:
    """Verify contract hygiene checks, track detection, and red/green test oracles."""
    mod01 = resolve_curriculum_module("01")
    ex_dir = scaffold_module(mod01, output_dir=tmp_path)
    assert detect_exercise_track(ex_dir) == "spark"
    assert resolve_exercise_dir("01", output_dir=tmp_path) == ex_dir
    assert check_exercise_hygiene(ex_dir).passed is True

    # Inject forbidden SPARK_Mode => Off into a .ads spec -> must fail hygiene.
    ads_path = ex_dir / "src" / "av_telemetry_shield.ads"
    orig_ads = ads_path.read_text(encoding="utf-8")
    ads_path.write_text(
        orig_ads.replace("SPARK_Mode => On", "SPARK_Mode => Off"),
        encoding="utf-8",
    )
    bad_spec_res = check_exercise_hygiene(ex_dir)
    assert bad_spec_res.passed is False
    assert "SPARK_Mode => On" in bad_spec_res.diagnostics
    ads_path.write_text(orig_ads, encoding="utf-8")

    # Inject unjustified pragma Annotate (GNATprove, False_Positive, ...) -> must fail.
    adb_path = ex_dir / "src" / "av_telemetry_shield.adb"
    orig_adb = adb_path.read_text(encoding="utf-8")
    adb_path.write_text(
        orig_adb.replace(
            "begin\n",
            'begin\n      pragma Annotate (GNATprove, False_Positive, "bad", "skip");\n',
        ),
        encoding="utf-8",
    )
    bad_ann = check_exercise_hygiene(ex_dir)
    assert bad_ann.passed is False
    assert "Unjustified" in bad_ann.diagnostics
    adb_path.write_text(orig_adb, encoding="utf-8")

    # Test anti-spoiler oracle on exit code 0 in red phase and crash detection on rc=139.
    leaked_proc = subprocess.CompletedProcess(
        args=["runner"],
        returncode=0,
        stdout="OK",
        stderr="",
    )
    leaked_step = evaluate_test_run(
        leaked_proc,
        phase="red",
        command=("runner",),
        harness_label="AUnit",
    )
    assert leaked_step.passed is False
    assert "ANTI-SPOILER VIOLATION" in leaked_step.summary

    crash_proc = subprocess.CompletedProcess(
        args=["runner"],
        returncode=139,
        stdout="",
        stderr="Segmentation fault",
    )
    crash_step = evaluate_test_run(
        crash_proc,
        phase="red",
        command=("runner",),
        harness_label="GTest",
    )
    assert crash_step.passed is False

    # Test gnatprove.out and gnatprove.sarif parsers plus empty ghost-stripping check.
    gp_out = tmp_path / "gnatprove.out"
    gp_out.write_text("Total  12  12 (100%)  .  .\n", encoding="utf-8")
    assert parse_unproved_vcs(gp_out) == (True, 0)
    gp_out.write_text("Total  12  10 (83%)   .  2\n", encoding="utf-8")
    assert parse_unproved_vcs(gp_out) == (True, 2)

    gp_sarif = tmp_path / "gnatprove.sarif"
    gp_sarif.write_text('{"version":"2.1.0","runs":[{"results":[]}]}', encoding="utf-8")
    assert parse_sarif_unproved_vcs(gp_sarif) == (True, 0, 0)
    gp_sarif.write_text(
        '{"version":"2.1.0","runs":[{"results":[{"level":"error","message":{"text":"postcondition might fail"}}]}]}',
        encoding="utf-8",
    )
    assert parse_sarif_unproved_vcs(gp_sarif) == (True, 1, 0)
    assert check_ghost_stripping(ex_dir).passed is True


@pytest.mark.unit
def test_custom_scaffolding_track_detection_without_state(tmp_path: Path) -> None:
    """Verify track inference fallback when .practice_state.json is removed."""
    for track in TRACKS:
        slug = f"infer_{track.replace('-', '_')}"
        _, ex_dir = scaffold_custom_exercise(
            slug=slug,
            track=track,
            output_dir=tmp_path,
        )
        (ex_dir / ".practice_state.json").unlink()
        assert detect_exercise_track(ex_dir) == track


@pytest.mark.e2e
def test_end_to_end_pure_spark_red_to_green_proof_and_aunit(
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
) -> None:
    """End-to-end test: scaffold 01, verify red, apply solution, verify green level=4."""
    assert (
        main([
            "scaffold",
            "01_strong_types_nan_shield",
            "--output-dir",
            str(tmp_path),
        ])
        == 0
    )
    capsys.readouterr()
    ex_dir = tmp_path / "01_strong_types_nan_shield"

    # 1. Red phase must compile cleanly with zero warnings and fail 4-tier AUnit cleanly.
    assert main(["verify", str(ex_dir), "--phase", "red", "--json"]) == 0
    red_report = cast("dict[str, object]", json.loads(capsys.readouterr().out))
    assert red_report["passed"] is True

    # 2. Green phase on the unimplemented stub MUST fail (both gnatprove and AUnit).
    assert (
        main(["verify", str(ex_dir), "--phase", "green", "--level", "2", "--json"]) == 1
    )
    premature_green = cast("dict[str, object]", json.loads(capsys.readouterr().out))
    assert premature_green["passed"] is False

    # 3. Apply valid Gold-provable SPARK Ada 2022 fixture solution in tmp_path.
    (ex_dir / "src" / "av_telemetry_shield.adb").write_text(
        MOD01_GREEN_SOLUTION_ADB,
        encoding="utf-8",
    )

    # 4. Anti-spoiler check: running --phase red on a solved exercise MUST return exit 1!
    assert main(["verify", str(ex_dir), "--phase", "red", "--json"]) == 1
    spoiler_report = cast("dict[str, object]", json.loads(capsys.readouterr().out))
    assert spoiler_report["passed"] is False

    # 5. Green phase at --level 4 must prove 100% of VCs (0 unproved) and pass AUnit!
    assert (
        main(["verify", str(ex_dir), "--phase", "green", "--level", "4", "--json"]) == 0
    )
    green_report = cast("dict[str, object]", json.loads(capsys.readouterr().out))
    assert green_report["passed"] is True
    assert green_report["unproved_vcs"] == 0

    final_state = load_practice_state(ex_dir)
    assert final_state is not None
    assert final_state.red_verified is True
    assert final_state.green_verified is True
    assert final_state.green_level == 4


@pytest.mark.e2e
def test_end_to_end_cpp23_spark_ffi_red_to_green_proof_and_gtest(
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
) -> None:
    """End-to-end polyglot FFI test: scaffold 11, verify red, solve, verify green."""
    assert (
        main([
            "scaffold",
            "11_cpp23_raii_expected_spark_bridge",
            "--output-dir",
            str(tmp_path),
        ])
        == 0
    )
    capsys.readouterr()
    ex_dir = tmp_path / "11_cpp23_raii_expected_spark_bridge"

    # 1. Red phase builds SPARK static lib + C++23 (-fno-exceptions -fno-rtti) + GTest.
    assert main(["verify", str(ex_dir), "--phase", "red", "--json"]) == 0
    red_report = cast("dict[str, object]", json.loads(capsys.readouterr().out))
    assert red_report["passed"] is True

    # 2. Apply Gold SPARK + C++23 std::expected fixture solutions in tmp_path.
    (ex_dir / "src" / "trajectory_gate.adb").write_text(
        MOD11_GREEN_SPARK_ADB,
        encoding="utf-8",
    )
    (ex_dir / "cpp_src" / "trajectory_controller.cpp").write_text(
        MOD11_GREEN_CPP23_BODY,
        encoding="utf-8",
    )

    # 3. Green phase proves 100% of SPARK Gold VCs at --level 4 and passes GoogleTest!
    assert (
        main(["verify", str(ex_dir), "--phase", "green", "--level", "4", "--json"]) == 0
    )
    green_report = cast("dict[str, object]", json.loads(capsys.readouterr().out))
    assert green_report["passed"] is True
    assert green_report["unproved_vcs"] == 0
