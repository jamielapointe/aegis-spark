"""Integration and verification tests for the Aegis-SPARK safety kernel and CI gates."""

import json
import os
import shutil
import subprocess
import tomllib
from pathlib import Path

import pytest

from scripts.ci import (
    agent_ci_hygiene,
    run_clang_format,
    run_clang_tidy,
    run_qemu_smoke,
    verify_spark_contracts,
    verify_static_stack,
)
from tests.python import aegis_ffi


REPO_ROOT = Path(__file__).resolve().parents[2]


@pytest.mark.unit
def test_repository_hygiene_passes() -> None:
    """Verify that repository layout, deletion safety, and secret hygiene pass."""
    assert agent_ci_hygiene.main(["--root", str(REPO_ROOT)]) == 0


@pytest.mark.unit
def test_standalone_pixi_and_pep621_pyproject_manifests() -> None:
    """Verify standalone pixi.toml, clean PEP 621/735 pyproject.toml, and py.typed marker."""
    pixi_path = REPO_ROOT / "pixi.toml"
    pyproject_path = REPO_ROOT / "pyproject.toml"
    py_typed = REPO_ROOT / "simulation" / "agent_planner_demo" / "py.typed"

    assert pixi_path.is_file()
    assert pyproject_path.is_file()
    assert py_typed.is_file()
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
    assert "dev" in pyproject_data["dependency-groups"]
    assert pyproject_data["tool"]["ruff"]["target-version"] == "py315"
    assert pyproject_data["tool"]["ruff"]["line-length"] == 88
    assert pyproject_data["tool"]["ruff"]["format"]["quote-style"] == "double"


@pytest.mark.unit
def test_rules_frontmatter_and_secret_hygiene_validators(tmp_path: Path) -> None:
    """Verify Antigravity 2.34.0 .agents/rules frontmatter and .cpp/.jsonc secret scanning."""
    rules_dir = tmp_path / ".agents" / "rules"
    rules_dir.mkdir(parents=True)

    (rules_dir / "valid_glob.md").write_text(
        '---\ntrigger: glob\ndescription: C23 ABI rules\nglobs: "src/**/*.c, src/**/*.h"\n---\n\n# Rule\n',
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
    rule_violations = agent_ci_hygiene.check_rules_frontmatter(tmp_path)
    assert any("missing_globs.md" in v for v in rule_violations)
    assert any("no_frontmatter.md" in v for v in rule_violations)
    assert any("oversized.md" in v for v in rule_violations)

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
def test_ffi_library_discovery_and_clang_source_collection(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Verify build/<preset>/ shared library discovery and multi-tree C/C++ collection."""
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
    preset_lib = tmp_path / "build" / "dev-debug" / "lib" / f"libaegis_spark{ext}"
    preset_lib.parent.mkdir(parents=True)
    preset_lib.write_bytes(b"\x7fELF")
    monkeypatch.setattr(aegis_ffi, "REPO_ROOT", tmp_path)
    monkeypatch.setenv("AEGIS_BUILD_PRESET", "dev-debug")
    assert aegis_ffi.locate_shared_library() == preset_lib


@pytest.mark.unit
def test_qemu_smoke_docker_command_fallback(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Verify run_qemu_smoke falls back to disposable docker run --rm when native QEMU is absent."""
    fake_elf = tmp_path / "aegis_spark_qemu.elf"
    fake_elf.write_bytes(b"\x7fELF")

    def _fake_helper_image(_docker_bin: str) -> str:
        return run_qemu_smoke.DOCKER_HELPER_IMAGE

    monkeypatch.setattr(run_qemu_smoke, "find_qemu_executable", lambda: None)
    monkeypatch.setattr(
        run_qemu_smoke,
        "find_available_docker",
        lambda: "/usr/bin/docker",
    )
    monkeypatch.setattr(
        run_qemu_smoke,
        "ensure_docker_qemu_image",
        _fake_helper_image,
    )

    cmd = run_qemu_smoke.build_qemu_command(fake_elf)
    assert cmd is not None
    assert cmd[:3] == ["/usr/bin/docker", "run", "--rm"]
    assert run_qemu_smoke.DOCKER_HELPER_IMAGE in cmd
    assert "qemu-system-aarch64" in cmd
    assert "/workspace/aegis_spark_qemu.elf" in cmd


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

    # Verify check_agent_and_build_hygiene catches forbidden root scratch files and legacy dirs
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


@pytest.mark.unit
def test_static_stack_and_zero_dynamic_allocation() -> None:
    """Verify that all SPARK subprograms have bounded stack usage and zero dynamic heap allocation."""
    assert verify_static_stack.main(["--root", str(REPO_ROOT)]) == 0


@pytest.mark.unit
def test_uart0_mmio_proof_of_concept_sources() -> None:
    """Verify that the SPARK Ada 2022 UART0 MMIO register and Dual-Tier HAL are present and well-formed."""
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

    # Verify Dual-Tier HAL register backends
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


@pytest.mark.unit
def test_clang_format_and_tidy_pass() -> None:
    """Verify that C23 and C++23 sources pass both clang-format and clang-tidy."""
    assert run_clang_format.main(["--root", str(REPO_ROOT), "--check"]) == 0
    assert run_clang_tidy.main(["--root", str(REPO_ROOT)]) == 0


@pytest.mark.unit
def test_native_cmake_compilation_database_and_clangd() -> None:
    """Verify that CMake generates native compile_commands.json without regex scraping."""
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
    assert "CompilationDatabase: build/host-sim-debug" in clangd_content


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
    binary_path = REPO_ROOT / "bin" / "aegis_spark"
    assert binary_path.is_file(), (
        f"Expected compiled binary at {binary_path}; run `pixi run build` first."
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
    """Verify that CMake workflow preset host-sim-debug configures, builds, and tests."""
    if os.environ.get("AEGIS_INSIDE_CTEST") == "1":
        pytest.skip("Skipping nested cmake workflow invocation inside CTest runner")

    cmake_bin = run_clang_tidy.find_cmake()
    assert cmake_bin is not None, "cmake executable must be available on PATH"

    res = subprocess.run(
        [cmake_bin, "--workflow", "--preset", "host-sim-debug"],
        cwd=REPO_ROOT,
        capture_output=True,
        text=True,
        check=False,
        timeout=120,
    )
    assert res.returncode == 0, (
        f"cmake --workflow --preset host-sim-debug failed:\n{res.stdout}\n{res.stderr}"
    )

    static_candidates = [
        REPO_ROOT / "lib" / "libaegis_spark.a",
        REPO_ROOT / "build" / "host-sim-debug" / "lib" / "libaegis_spark.a",
    ]
    c_logger_lib = (
        REPO_ROOT / "build" / "host-sim-debug" / "lib" / "libhalos_c_logger.a"
    )
    assert any(p.is_file() for p in static_candidates), (
        f"libaegis_spark.a missing in {static_candidates}"
    )
    assert c_logger_lib.is_file(), f"libhalos_c_logger.a missing at {c_logger_lib}"
