"""Integration and unit verification tests for the Aegis-SPARK safety kernel and CI gates."""

import ctypes
import json
import os
import shutil
import subprocess
import tomllib
from pathlib import Path
from typing import cast

import pytest

from aegis_spark import ffi as aegis_ffi
from aegis_spark.ffi import (
    AEGIS_MAILBOX_ALIGNMENT,
    AegisMailboxChannel,
    HalosJointCmd,
    HalosSafetyEnvelope,
    allocate_aligned_mailbox,
)
from scripts.ci import (
    agent_ci_hygiene,
    run_clang_format,
    run_clang_tidy,
    run_qemu_smoke,
    verify_spark_contracts,
    verify_static_stack,
)


REPO_ROOT = Path(__file__).resolve().parents[2]


@pytest.mark.integration
def test_repository_hygiene_passes() -> None:
    """Verify that repository layout, deletion safety, and secret hygiene pass."""
    assert agent_ci_hygiene.main(["--root", str(REPO_ROOT)]) == 0


@pytest.mark.unit
def test_standalone_pixi_and_pep621_pyproject_manifests() -> None:
    """Verify standalone pixi.toml, clean PEP 621/735 pyproject.toml, and py.typed marker."""
    pixi_path = REPO_ROOT / "pixi.toml"
    pyproject_path = REPO_ROOT / "pyproject.toml"
    py_typed = REPO_ROOT / "python" / "src" / "aegis_spark" / "py.typed"

    assert pixi_path.is_file()
    assert pyproject_path.is_file()
    assert py_typed.is_file()
    assert not (REPO_ROOT / "simulation").exists()
    assert not (REPO_ROOT / "tests" / "python" / "aegis_ffi.py").exists()
    assert not (REPO_ROOT / "scripts" / "ci" / "reorder_pyproject.py").exists()

    pixi_data = tomllib.loads(pixi_path.read_text(encoding="utf-8"))
    workspace = pixi_data["workspace"]
    assert workspace["requires-pixi"] == ">=0.84.2"
    assert set(workspace["platforms"]) == {"linux-64", "linux-aarch64", "osx-arm64"}
    assert pixi_data["dependencies"]["python"] == ">=3.15.2,<3.16"
    assert "cmake-fmt" in pixi_data["environments"]
    assert "~" not in pixi_data["activation"]["env"]["CCACHE_DIR"]

    pyproject_data = tomllib.loads(pyproject_path.read_text(encoding="utf-8"))
    assert "pixi" not in pyproject_data.get("tool", {})
    assert pyproject_data["project"]["requires-python"] == ">=3.15"
    assert pyproject_data["build-system"]["build-backend"] == "uv_build"
    assert pyproject_data["tool"]["uv"]["build-backend"] == {
        "module-root": "python/src",
        "module-name": "aegis_spark",
    }
    assert (
        pyproject_data["project"]["scripts"]["aegis-planner-demo"]
        == "aegis_spark.planner.__main__:main"
    )
    runtime_deps = cast("list[str]", pyproject_data["project"]["dependencies"])
    assert not any(dep.startswith("pypdf") for dep in runtime_deps)
    dep_groups = cast("dict[str, list[object]]", pyproject_data["dependency-groups"])
    assert "dev" in dep_groups
    assert any(str(dep).startswith("pypdf") for dep in dep_groups["tools"])
    assert not any(str(dep).startswith("gersemi") for dep in dep_groups["lint"])
    assert "per_rule_ignores" not in pyproject_data["tool"]["deptry"]
    assert pyproject_data["tool"]["ruff"]["target-version"] == "py315"
    assert pyproject_data["tool"]["ruff"]["line-length"] == 88
    assert pyproject_data["tool"]["ruff"]["format"]["quote-style"] == "double"


@pytest.mark.unit
def test_rules_frontmatter_budgets_and_gitleaks_validators(tmp_path: Path) -> None:
    """Verify .agents/rules frontmatter, <24 KB budgets, .gitleaks.toml, and secret hygiene."""
    rules_dir = tmp_path / ".agents" / "rules"
    rules_dir.mkdir(parents=True)

    (rules_dir / "valid_glob.md").write_text(
        '---\ntrigger: glob\ndescription: C23 ABI rules\nglobs: "include/**/*.h, src/**/*.c"\n---\n\n# Rule\n',
        encoding="utf-8",
    )
    (rules_dir / "valid_decision.md").write_text(
        "---\ntrigger: model_decision\ndescription: Python 3.15 tooling standards\n---\n\n# Python\n",
        encoding="utf-8",
    )
    assert agent_ci_hygiene.check_rules_frontmatter(tmp_path) == []

    (rules_dir / "missing_globs.md").write_text(
        "---\ntrigger: glob\ndescription: Missing globs field\n---\n\n# Bad\n",
        encoding="utf-8",
    )
    (rules_dir / "no_frontmatter.md").write_text("# Legacy Rule\n", encoding="utf-8")
    (rules_dir / "oversized.md").write_text(
        "---\ntrigger: always_on\ndescription: Oversized\n---\n" + ("x" * 24_050),
        encoding="utf-8",
    )
    skill_dir = tmp_path / ".agents" / "skills" / "huge"
    skill_dir.mkdir(parents=True)
    (skill_dir / "SKILL.md").write_text("y" * 24_050, encoding="utf-8")
    (tmp_path / "AGENTS.md").write_text("z" * 24_050, encoding="utf-8")

    rule_violations = agent_ci_hygiene.check_rules_frontmatter(tmp_path)
    assert any("missing_globs.md" in v for v in rule_violations)
    assert any("no_frontmatter.md" in v for v in rule_violations)
    assert any("oversized.md" in v for v in rule_violations)
    assert any("SKILL.md" in v for v in rule_violations)
    assert any("AGENTS.md" in v for v in rule_violations)

    # Verify Gitleaks default-extension validator
    (tmp_path / ".gitleaks.toml").write_text(
        'title = "broken gitleaks"\n', encoding="utf-8"
    )
    assert agent_ci_hygiene.check_gitleaks_config(tmp_path) != []
    (tmp_path / ".gitleaks.toml").write_text(
        'title = "valid gitleaks"\n\n[extend]\nuseDefault = true\n',
        encoding="utf-8",
    )
    assert agent_ci_hygiene.check_gitleaks_config(tmp_path) == []

    fake_key = "AIza" + ("A" * 35)
    (tmp_path / "leak.cpp").write_text(
        f'const char* k = "{fake_key}";\n',
        encoding="utf-8",
    )
    (tmp_path / "config.jsonc").write_text(
        f'// comment\n{{"key": "{fake_key}"}}\n',
        encoding="utf-8",
    )
    secret_violations = agent_ci_hygiene.check_secret_hygiene(tmp_path)
    assert any("leak.cpp" in v for v in secret_violations)
    assert any("config.jsonc" in v for v in secret_violations)


@pytest.mark.unit
def test_ffi_128b_aligned_mailbox_and_struct_layout_unit() -> None:
    """Verify 128-byte aligned mailbox helper and explicit HalosSafetyEnvelope padding."""
    assert ctypes.sizeof(HalosJointCmd) == 32
    assert ctypes.alignment(HalosJointCmd) == 8
    assert ctypes.sizeof(HalosSafetyEnvelope) == 28
    assert ctypes.alignment(HalosSafetyEnvelope) == 4
    assert HalosSafetyEnvelope.max_abs_torque_nm.offset == 0
    assert HalosSafetyEnvelope.state.offset == 24
    assert HalosSafetyEnvelope.reserved_pad.offset == 25
    assert ctypes.sizeof(AegisMailboxChannel) == 2304

    for _ in range(8):
        chan = allocate_aligned_mailbox()
        assert ctypes.addressof(chan) % AEGIS_MAILBOX_ALIGNMENT == 0
        assert chan.backing_buffer is not None

    with pytest.raises(ValueError, match="power of two"):
        allocate_aligned_mailbox(alignment=96)


@pytest.mark.unit
def test_ffi_library_discovery_and_sanitizer_rejection(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Verify strict locate_shared_library priority and sanitizer/cross build rejection."""
    collected = run_clang_format.collect_c_files(REPO_ROOT)
    rel_collected = {str(p.relative_to(REPO_ROOT)) for p in collected}
    assert "src/aegis_spark.h" in rel_collected
    assert "target/qemu-virt-aarch64/src/qemu_exit.c" in rel_collected
    assert "tests/gtest/test_c23_abi.cpp" in rel_collected

    tidy_units = run_clang_tidy.collect_c_sources(REPO_ROOT)
    rel_tidy = {str(p.relative_to(REPO_ROOT)) for p in tidy_units}
    assert "src/halos_mailbox.c" in rel_tidy
    assert "tests/gtest/test_c23_abi.cpp" in rel_tidy

    ext = ".dylib" if os.uname().sysname == "Darwin" else ".so"
    lib_name = f"libaegis_spark{ext}"
    monkeypatch.setattr(aegis_ffi, "REPO_ROOT", tmp_path)
    monkeypatch.delenv("AEGIS_SPARK_LIB_PATH", raising=False)
    monkeypatch.delenv("AEGIS_BUILD_DIR", raising=False)
    monkeypatch.delenv("AEGIS_BUILD_PRESET", raising=False)

    # 1. Populate ONLY forbidden sanitizer and cross-target directories -> must reject all!
    forbidden_presets = (
        "host-sim-asan",
        "custom-tsan",
        "ci-debug",
        "ci-tsan",
        "qnx-aarch64",
        "qnx-aarch64-ci",
        "cross-linux-aarch64",
        "qemu-arm64",
    )
    for bad_preset in forbidden_presets:
        bad_lib = tmp_path / "build" / bad_preset / "lib" / lib_name
        bad_lib.parent.mkdir(parents=True, exist_ok=True)
        bad_lib.write_bytes(b"\x7fELF")

    with pytest.raises(FileNotFoundError, match="Rejected incompatible"):
        aegis_ffi.locate_shared_library()

    for bad_preset in forbidden_presets:
        monkeypatch.setenv("AEGIS_BUILD_PRESET", bad_preset)
        with pytest.raises(ValueError, match="Rejected sanitizer or cross-target"):
            aegis_ffi.locate_shared_library()
    monkeypatch.delenv("AEGIS_BUILD_PRESET", raising=False)

    monkeypatch.setenv(
        "AEGIS_SPARK_LIB_PATH",
        str(tmp_path / "build" / "ci-debug" / "lib" / lib_name),
    )
    with pytest.raises(ValueError, match="Rejected sanitizer or cross-target"):
        aegis_ffi.locate_shared_library()
    monkeypatch.delenv("AEGIS_SPARK_LIB_PATH", raising=False)

    monkeypatch.setenv("AEGIS_BUILD_DIR", str(tmp_path / "build" / "ci-tsan"))
    with pytest.raises(ValueError, match="Rejected sanitizer or cross-target"):
        aegis_ffi.locate_shared_library()
    monkeypatch.delenv("AEGIS_BUILD_DIR", raising=False)

    # 2. Legacy lib/ fallback works when no host CMake preset exists
    legacy_lib = tmp_path / "lib" / lib_name
    legacy_lib.parent.mkdir(parents=True)
    legacy_lib.write_bytes(b"\x7fELF")
    assert aegis_ffi.locate_shared_library() == legacy_lib

    # 3. Canonical non-sanitizer host preset dev-release beats legacy lib/, and dev-debug beats dev-release
    rel_lib = tmp_path / "build" / "dev-release" / "lib" / lib_name
    rel_lib.parent.mkdir(parents=True)
    rel_lib.write_bytes(b"\x7fELF")
    assert aegis_ffi.locate_shared_library() == rel_lib

    dbg_lib = tmp_path / "build" / "dev-debug" / "lib" / lib_name
    dbg_lib.parent.mkdir(parents=True)
    dbg_lib.write_bytes(b"\x7fELF")
    assert aegis_ffi.locate_shared_library() == dbg_lib

    # 4. AEGIS_BUILD_PRESET / AEGIS_BUILD_DIR / AEGIS_SPARK_LIB_PATH override default scan order
    monkeypatch.setenv("AEGIS_BUILD_PRESET", "dev-release")
    assert aegis_ffi.locate_shared_library() == rel_lib

    sysroot_lib = tmp_path / "build" / "sysroot-release" / "lib" / lib_name
    sysroot_lib.parent.mkdir(parents=True)
    sysroot_lib.write_bytes(b"\x7fELF")
    monkeypatch.setenv("AEGIS_BUILD_DIR", str(tmp_path / "build" / "sysroot-release"))
    assert aegis_ffi.locate_shared_library() == sysroot_lib

    explicit_lib = tmp_path / "staged" / lib_name
    explicit_lib.parent.mkdir(parents=True)
    explicit_lib.write_bytes(b"\x7fELF")
    monkeypatch.setenv("AEGIS_SPARK_LIB_PATH", str(explicit_lib))
    assert aegis_ffi.locate_shared_library() == explicit_lib


@pytest.mark.unit
def test_verify_spark_contracts_multilevel_sarif_and_ghost_symbols(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Verify 2+ level gnatprove.out, SARIF v2.1.0 checks, and ____ghost_* archive audit."""
    # Deep out-of-source gnatprove.out + SARIF v2.1.0 report
    gp_dir = (
        tmp_path
        / "build"
        / "dev-debug"
        / "spark"
        / "obj"
        / "validation"
        / "lib"
        / "gnatprove"
    )
    gp_dir.mkdir(parents=True)
    out_file = gp_dir / "gnatprove.out"
    sarif_file = gp_dir / "gnatprove.sarif"

    out_file.write_text("Total  24  24 (100%)  .  .\n", encoding="utf-8")
    sarif_file.write_text(
        json.dumps({
            "version": "2.1.0",
            "runs": [
                {
                    "results": [
                        {
                            "ruleId": "VC_POSTCONDITION",
                            "kind": "pass",
                            "level": "none",
                            "message": {"text": "postcondition proved"},
                        }
                    ]
                }
            ],
        }),
        encoding="utf-8",
    )
    assert verify_spark_contracts.check_gnatprove_reports(tmp_path) == []

    # Inject unproved VC in 2-level obj/validation/demo/gnatprove/gnatprove.out AND SARIF error
    demo_gp = tmp_path / "obj" / "validation" / "demo" / "gnatprove"
    demo_gp.mkdir(parents=True)
    (demo_gp / "gnatprove.out").write_text(
        "Total  24  22 (92%)  .  2\n", encoding="utf-8"
    )
    sarif_file.write_text(
        json.dumps({
            "version": "2.1.0",
            "runs": [
                {
                    "results": [
                        {
                            "ruleId": "VC_RANGE_CHECK",
                            "level": "error",
                            "message": {"text": "medium: range check might fail"},
                        }
                    ]
                }
            ],
        }),
        encoding="utf-8",
    )
    report_violations = verify_spark_contracts.check_gnatprove_reports(tmp_path)
    assert len(report_violations) == 2
    assert any("2 unproved" in v for v in report_violations)
    assert any("VC_RANGE_CHECK" in v for v in report_violations)

    # Simulate leaked ____ghost_* symbol in build/dev-debug/spark/lib/libaegis_spark.a
    arch_path = tmp_path / "build" / "dev-debug" / "spark" / "lib" / "libaegis_spark.a"
    arch_path.parent.mkdir(parents=True)
    arch_path.write_bytes(b"!<arch>\n")

    def _fake_nm_run(
        *_args: object,
        **_kwargs: object,
    ) -> subprocess.CompletedProcess[str]:
        return subprocess.CompletedProcess(
            args=["nm"],
            returncode=0,
            stdout="0000000000000010 T _halos_safety_gate____ghost_is_zero_torque\n",
            stderr="",
        )

    monkeypatch.setattr(verify_spark_contracts, "_find_nm_executable", lambda: "nm")
    monkeypatch.setattr(subprocess, "run", _fake_nm_run)
    ghost_violations = verify_spark_contracts.check_ghost_symbols_in_archives(tmp_path)
    assert len(ghost_violations) == 1
    assert "____ghost_is_zero_torque" in ghost_violations[0]


@pytest.mark.unit
def test_verify_static_stack_out_of_source_discovery(tmp_path: Path) -> None:
    """Verify static stack analyzer discovers .ci files under build/*/spark/obj/."""
    ci_dir = tmp_path / "build" / "dev-debug" / "spark" / "obj" / "validation" / "lib"
    ci_dir.mkdir(parents=True)
    (ci_dir / "halos_safety_gate.ci").write_text(
        'node: { title: "halos_safety_gate__intercept" '
        'label: "Intercept_Joint_Cmd\\nhalos_safety_gate.adb:7:4\\n128 bytes (static)\\n0 dynamic objects" }\n',
        encoding="utf-8",
    )
    rc, violations = verify_static_stack.verify_static_stack(tmp_path)
    assert rc == 0
    assert violations == []


@pytest.mark.unit
def test_qemu_smoke_docker_command_fallback(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Verify run_qemu_smoke falls back to disposable docker run --rm with shlex quoting."""
    spaced_dir = tmp_path / "dir with spaces"
    spaced_dir.mkdir()
    fake_elf = spaced_dir / "aegis spark qemu.elf"
    fake_elf.write_bytes(b"\x7fELF")

    def _no_helper_image(_docker_bin: str) -> str | None:
        return None

    monkeypatch.setattr(run_qemu_smoke, "find_qemu_executable", lambda: None)
    monkeypatch.setattr(
        run_qemu_smoke,
        "find_available_docker",
        lambda: "/usr/bin/docker",
    )
    monkeypatch.setattr(
        run_qemu_smoke,
        "ensure_docker_qemu_image",
        _no_helper_image,
    )

    cmd = run_qemu_smoke.build_qemu_command(fake_elf)
    assert cmd is not None
    assert cmd[:3] == ["/usr/bin/docker", "run", "--rm"]
    assert "'-kernel' '/workspace/aegis spark qemu.elf'" in cmd[-1] or (
        "-kernel '/workspace/aegis spark qemu.elf'" in cmd[-1]
    )


@pytest.mark.unit
def test_gitignore_and_agentic_hygiene_enforcement(tmp_path: Path) -> None:
    """Verify that .gitignore ignores agentic scratch paths and tracks canonical rules."""
    git_bin = shutil.which("git") or "/usr/bin/git"
    ignored_paths = [
        ".agents/teamwork/state.json",
        ".gemini/settings.json",
        ".antigravity/rules.md",
        ".als-alire",
        "TEST_INFRA.md",
        "TEST_READY.md",
        "ORIGINAL_REQUEST.md",
        "PROJECT.md",
        "AGENT.md",
        "GEMINI.md",
        "CLAUDE.md",
        ".claude/settings.json",
        ".cursor/rules",
        ".windsurf/rules",
        ".aider.chat.history.md",
    ]
    for rel_path in ignored_paths:
        res = subprocess.run(
            [git_bin, "check-ignore", "-q", rel_path],
            cwd=REPO_ROOT,
            check=False,
        )
        assert res.returncode == 0, f"Expected {rel_path} to be ignored by .gitignore"

    tracked_paths = [
        "AGENTS.md",
        ".agents/skills.json",
        ".agents/rules/c23-abi.md",
        ".agents/rules/cmake.md",
        ".agents/rules/spark-safety.md",
    ]
    for rel_path in tracked_paths:
        res = subprocess.run(
            [git_bin, "check-ignore", "-q", rel_path],
            cwd=REPO_ROOT,
            check=False,
        )
        assert res.returncode != 0, (
            f"Expected {rel_path} NOT to be ignored by .gitignore"
        )

    (tmp_path / "TEST_INFRA.md").write_text("# scratch\n", encoding="utf-8")
    (tmp_path / "PROJECT.md").write_text("# project\n", encoding="utf-8")
    (tmp_path / ".antigravity").mkdir()
    violations = agent_ci_hygiene.check_agent_and_build_hygiene(tmp_path)
    assert any("TEST_INFRA.md" in v for v in violations)
    assert any("PROJECT.md" in v for v in violations)
    assert any(".antigravity" in v for v in violations)


@pytest.mark.unit
def test_spark_contracts_hygiene_passes() -> None:
    """Verify that all Ada sources enforce Ada 2022 and SPARK_Mode hygiene."""
    assert verify_spark_contracts.main(["--root", str(REPO_ROOT)]) == 0


@pytest.mark.integration
def test_static_stack_and_zero_dynamic_allocation() -> None:
    """Verify that all SPARK subprograms have bounded stack usage and zero dynamic heap allocation."""
    assert verify_static_stack.main(["--root", str(REPO_ROOT)]) == 0


@pytest.mark.unit
def test_uart0_mmio_proof_of_concept_sources() -> None:
    """Verify that the SPARK Ada 2022 UART0 MMIO register and HAL backends are well-formed."""
    ads_path = REPO_ROOT / "src" / "uart0_mmio.ads"
    adb_path = REPO_ROOT / "src" / "uart0_mmio.adb"
    assert ads_path.is_file()
    assert adb_path.is_file()

    ads_content = ads_path.read_text(encoding="utf-8")
    assert "Aegis.HAL.Registers" in ads_content
    assert "DR_Reg" in ads_content
    assert "SR_Reg" in ads_content
    assert "CR_Reg" in ads_content
    assert "BAUD_Reg" in ads_content

    host_sim_ads = REPO_ROOT / "src" / "hal" / "host_sim" / "aegis-hal-registers.ads"
    qemu_ads = REPO_ROOT / "src" / "hal" / "qemu_virt" / "aegis-hal-registers.ads"
    thor_ads = REPO_ROOT / "src" / "hal" / "igx_thor" / "aegis-hal-registers.ads"
    assert host_sim_ads.is_file()
    assert qemu_ads.is_file()
    assert thor_ads.is_file()

    thor_content = thor_ads.read_text(encoding="utf-8")
    assert "16#4000_1000#" in thor_content
    assert "Async_Writers" in thor_content
    assert "Async_Readers" in thor_content
    assert "Effective_Writes" in thor_content
    assert "To_Address" in thor_content

    qemu_content = qemu_ads.read_text(encoding="utf-8")
    assert "16#0900_0000#" in qemu_content


@pytest.mark.integration
def test_clang_format_and_tidy_pass() -> None:
    """Verify that C23 and C++23 sources pass both clang-format and clang-tidy."""
    assert run_clang_format.main(["--root", str(REPO_ROOT), "--check"]) == 0
    assert run_clang_tidy.main(["--root", str(REPO_ROOT)]) == 0


@pytest.mark.integration
def test_native_cmake_compilation_database_and_clangd() -> None:
    """Verify that CMake generates native compile_commands.json under build/dev-debug."""
    root_cdb = REPO_ROOT / "compile_commands.json"
    assert not root_cdb.exists(), (
        "compile_commands.json must not exist at repository root"
    )

    cdb_dir = run_clang_tidy.locate_or_generate_compilation_database(REPO_ROOT)
    assert cdb_dir is not None
    cdb_path = cdb_dir / "compile_commands.json"
    assert cdb_path.is_file()

    entries = json.loads(cdb_path.read_text(encoding="utf-8"))
    assert len(entries) >= 1
    found_halos_logger = False
    for entry in entries:
        if "halos_c_logger.c" in entry.get("file", ""):
            found_halos_logger = True
            cmd = entry.get("command") or " ".join(entry.get("arguments", []))
            assert "-Wall" in cmd
            assert "-Wextra" in cmd
            assert "-Wpedantic" in cmd
            assert "-ftrivial-auto-var-init=zero" in cmd
            assert "-I" in cmd
    assert found_halos_logger, (
        "halos_c_logger.c entry missing from compile_commands.json"
    )

    clangd_path = REPO_ROOT / ".clangd"
    assert clangd_path.is_file()
    clangd_content = clangd_path.read_text(encoding="utf-8")
    assert "CompilationDatabase: build/dev-debug" in clangd_content


@pytest.mark.unit
def test_standalone_static_library_packaging() -> None:
    """Verify that aegis_spark_lib.gpr configures a standalone static library."""
    lib_gpr = REPO_ROOT / "aegis_spark_lib.gpr"
    demo_gpr = REPO_ROOT / "aegis_spark.gpr"
    assert lib_gpr.is_file()
    assert demo_gpr.is_file()

    lib_content = lib_gpr.read_text(encoding="utf-8")
    assert 'for Library_Name use "aegis_spark"' in lib_content
    assert 'for Library_Kind use "static"' in lib_content
    assert '"Halos_Safety_Gate"' in lib_content
    assert '"Halos_Logger"' in lib_content
    assert '"Uart0_Mmio"' in lib_content
    assert '"Aegis.HAL.Registers"' in lib_content
    assert 'for Library_Auto_Init use "True"' in lib_content

    demo_content = demo_gpr.read_text(encoding="utf-8")
    assert 'with "aegis_spark_lib.gpr"' in demo_content
    assert "-B/Library/Developer" not in demo_content


@pytest.mark.integration
def test_aegis_spark_binary_execution() -> None:
    """Verify that the compiled aegis_spark binary executes and enforces Gold safety invariants."""
    candidate_bins = (
        REPO_ROOT / "build" / "dev-debug" / "bin" / "aegis_spark",
        REPO_ROOT / "build" / "dev-debug" / "spark" / "bin" / "aegis_spark",
        REPO_ROOT / "bin" / "aegis_spark",
    )
    binary_path = next((p for p in candidate_bins if p.is_file()), None)
    assert binary_path is not None, (
        f"Expected compiled binary in {[str(p) for p in candidate_bins]}; "
        "run `pixi run build` or `pixi run cmake-build` first."
    )

    res = subprocess.run(
        [str(binary_path)],
        cwd=REPO_ROOT,
        capture_output=True,
        text=True,
        check=False,
    )
    assert res.returncode == 0, f"aegis_spark failed with stderr: {res.stderr}"

    output = res.stdout
    assert (
        "[INFO] [AEGIS-SPARK] Starting Aegis-SPARK (Halos) Safety Gate Verification"
        in output
    )
    assert (
        "[INFO] [Step 1] now_ns=2000000 cmd_ts_ns=1000000 | status=HALOS_OK | env_state=STATE_ACTIVE"
        in output
    )
    assert (
        "[WARN] [Step 2] now_ns=2500000 cmd_ts_ns=2000000 | "
        "status=HALOS_ERR_TORQUE_LIMIT_EXCEEDED | env_state=STATE_FAULT_ESTOP"
    ) in output
    assert (
        "[WARN] [Step 3] now_ns=3000000 cmd_ts_ns=1000000 | status=HALOS_ERR_NOT_ACTIVE | env_state=STATE_FAULT_ESTOP"
        in output
    )
    assert "safe_torque_nm = [0.0, 0.0, 0.0, 0.0, 0.0, 0.0]" in output
    assert (
        "[INFO] [AEGIS-SPARK] All Gold-proved safety assertions and checks succeeded."
        in output
    )


@pytest.mark.integration
def test_cmake_workflow_preset_execution() -> None:
    """Verify that CMake workflow preset dev-debug configures, builds, and tests."""
    if os.environ.get("AEGIS_INSIDE_CTEST") == "1":
        pytest.skip("Skipping nested cmake workflow invocation inside CTest runner")

    cmake_bin = run_clang_tidy.find_cmake()
    assert cmake_bin is not None, "cmake executable must be available on PATH"

    res = subprocess.run(
        [cmake_bin, "--workflow", "--preset", "dev-debug"],
        cwd=REPO_ROOT,
        capture_output=True,
        text=True,
        check=False,
        timeout=180,
    )
    assert res.returncode == 0, (
        f"cmake --workflow --preset dev-debug failed:\n{res.stdout}\n{res.stderr}"
    )

    static_candidates = [
        REPO_ROOT / "build" / "dev-debug" / "spark" / "lib" / "libaegis_spark.a",
        REPO_ROOT / "build" / "dev-debug" / "lib" / "libaegis_spark.a",
        REPO_ROOT / "lib" / "libaegis_spark.a",
    ]
    c_logger_lib = REPO_ROOT / "build" / "dev-debug" / "lib" / "libhalos_c_logger.a"
    assert any(p.is_file() for p in static_candidates), (
        f"libaegis_spark.a missing in {static_candidates}"
    )
    assert c_logger_lib.is_file(), f"libhalos_c_logger.a missing at {c_logger_lib}"
