#!/usr/bin/env python3
"""Headless QEMU bare-metal ARM64 smoke test runner for Aegis-SPARK.

Launches QEMU virt emulator with Cortex-A72 CPU under deterministic -icount,
streams serial UART output, verifies the safety supervisor boot and fault
telemetry tokens in sequential order, and asserts clean semihosting exit (code 0).
When qemu-system-aarch64 is not installed natively on PATH, transparently falls back
to executing QEMU inside a disposable Docker container (`docker run --rm`) backed by
a cached local ubuntu:24.04 helper image when Docker is available.
"""

import argparse
import os
import shlex
import shutil
import subprocess
import sys
from pathlib import Path


REPO_ROOT = Path(__file__).resolve().parents[2]

DOCKER_HELPER_IMAGE = "aegis-spark-qemu-runner:ubuntu-24.04"
DOCKER_BASE_IMAGE = "ubuntu:24.04"

EXPECTED_TELEMETRY_TOKENS: tuple[str, ...] = (
    "[AEGIS_SPARK] Initializing bare-metal ARM64 safety supervisor",
    "HALOS_GATE: BOOT OK",
    "HALOS_GATE: SELF-TEST PASS",
    "HALOS_GATE: FAULT_ESTOP LATCHED",
    "HALOS_GATE: TELEMETRY OK",
)

QEMU_MACHINE_ARGS: tuple[str, ...] = (
    "-M",
    "virt",
    "-cpu",
    "cortex-a72",
    "-nographic",
    "-nic",
    "none",
    "-m",
    "128M",
    "-icount",
    "shift=auto",
    "-semihosting",
    "-semihosting-config",
    "enable=on,target=native",
)


def _env_with_local_bin() -> dict[str, str]:
    """Return environment dictionary ensuring ~/.local/bin is on PATH for Alire."""
    env = dict(os.environ)
    local_bin = str(Path.home() / ".local" / "bin")
    current_path = env.get("PATH", "")
    path_parts = current_path.split(os.pathsep) if current_path else []
    if local_bin not in path_parts:
        env["PATH"] = (
            f"{current_path}{os.pathsep}{local_bin}" if current_path else local_bin
        )
    return env


def find_qemu_executable() -> str | None:
    """Locate qemu-system-aarch64 across system PATH and standard package manager prefixes.

    Returns:
        Absolute path to qemu-system-aarch64 if found, None otherwise.
    """
    candidates: list[str] = []

    which_qemu = shutil.which("qemu-system-aarch64")
    if which_qemu:
        candidates.append(which_qemu)

    candidates.extend([
        "/opt/homebrew/bin/qemu-system-aarch64",
        "/usr/local/bin/qemu-system-aarch64",
        "/usr/bin/qemu-system-aarch64",
    ])

    for candidate in candidates:
        cand_path = Path(candidate)
        if cand_path.is_file() and os.access(cand_path, os.X_OK):
            return candidate

    return None


def find_available_docker() -> str | None:
    """Locate a working Docker CLI connected to an active daemon.

    Returns:
        Path to the docker executable if usable, otherwise None.
    """
    docker_bin = shutil.which("docker")
    if not docker_bin:
        return None

    try:
        probe = subprocess.run(
            [docker_bin, "info"],
            capture_output=True,
            text=True,
            timeout=10.0,
            check=False,
        )
    except OSError, subprocess.TimeoutExpired:
        return None

    return docker_bin if probe.returncode == 0 else None


def ensure_docker_qemu_image(docker_bin: str) -> str | None:
    """Ensure a cached ubuntu:24.04 helper image containing qemu-system-aarch64 exists.

    Args:
        docker_bin: Path to the docker CLI binary.

    Returns:
        Helper image tag if ready, or None if building the helper image failed.
    """
    inspect_res = subprocess.run(
        [docker_bin, "image", "inspect", DOCKER_HELPER_IMAGE],
        capture_output=True,
        text=True,
        check=False,
    )
    if inspect_res.returncode == 0:
        return DOCKER_HELPER_IMAGE

    sys.stdout.write(
        f"[INFO] Building cached QEMU helper container '{DOCKER_HELPER_IMAGE}' from {DOCKER_BASE_IMAGE}...\n"
    )
    dockerfile = (
        f"FROM {DOCKER_BASE_IMAGE}\n"
        "RUN apt-get update && "
        "DEBIAN_FRONTEND=noninteractive apt-get install -y --no-install-recommends "
        "qemu-system-arm ipxe-qemu && "
        "rm -rf /var/lib/apt/lists/*\n"
    )
    try:
        build_res = subprocess.run(
            [docker_bin, "build", "-q", "-t", DOCKER_HELPER_IMAGE, "-"],
            input=dockerfile,
            capture_output=True,
            text=True,
            timeout=180.0,
            check=False,
        )
    except (OSError, subprocess.TimeoutExpired) as err:
        sys.stderr.write(
            f"[WARN] Docker helper image build failed or timed out: {err}\n"
        )
        return None

    if build_res.returncode != 0:
        sys.stderr.write(
            f"[WARN] Failed to build Docker helper image '{DOCKER_HELPER_IMAGE}':\n{build_res.stderr}\n"
        )
        return None

    return DOCKER_HELPER_IMAGE


def build_qemu_command(elf_path: Path) -> list[str] | None:
    """Construct native or disposable-Docker QEMU command line for the given ELF binary.

    Args:
        elf_path: Resolved path to the bare-metal ARM64 ELF binary.

    Returns:
        Command vector to execute, or None if neither native QEMU nor Docker is available.
    """
    qemu_bin = find_qemu_executable()
    if qemu_bin:
        return [qemu_bin, *QEMU_MACHINE_ARGS, "-kernel", str(elf_path)]

    docker_bin = find_available_docker()
    if docker_bin:
        helper_image = ensure_docker_qemu_image(docker_bin)
        resolved_elf = elf_path.resolve()
        mount_spec = f"{resolved_elf.parent}:/workspace:ro"
        container_elf = f"/workspace/{resolved_elf.name}"
        if helper_image:
            return [
                docker_bin,
                "run",
                "--rm",
                "--network",
                "none",
                "-v",
                mount_spec,
                helper_image,
                "qemu-system-aarch64",
                *QEMU_MACHINE_ARGS,
                "-kernel",
                container_elf,
            ]
        quoted_machine_args = " ".join(shlex.quote(arg) for arg in QEMU_MACHINE_ARGS)
        return [
            docker_bin,
            "run",
            "--rm",
            "-v",
            mount_spec,
            DOCKER_BASE_IMAGE,
            "bash",
            "-c",
            (
                "apt-get update -qq && "
                "DEBIAN_FRONTEND=noninteractive apt-get install -y -qq --no-install-recommends qemu-system-arm ipxe-qemu >/dev/null && "
                f"exec qemu-system-aarch64 {quoted_machine_args} -kernel {shlex.quote(container_elf)}"
            ),
        ]

    return None


def ensure_elf_binary(elf_arg: Path | None, root: Path) -> Path:
    """Resolve or build the bare-metal ELF binary.

    Args:
        elf_arg: Optional explicit path to ELF binary.
        root: Repository root path.

    Returns:
        Resolved Path to the bare-metal ELF binary.

    Raises:
        FileNotFoundError: If the target directory or expected binary is not found.
        RuntimeError: If RTS or application build fails.
    """
    if elf_arg and elf_arg.is_file():
        return elf_arg.resolve()

    candidate_elfs = (
        root / "build" / "qemu-arm64" / "bin" / "aegis_spark_qemu.elf",
        root / "build" / "qemu-arm64" / "spark" / "bin" / "aegis_spark_qemu.elf",
        root / "build" / "qemu-arm64" / "aegis_spark_qemu.elf",
        root / "bin" / "aegis_spark_qemu.elf",
    )
    for cand in candidate_elfs:
        if cand.is_file():
            return cand.resolve()

    default_elf = root / "bin" / "aegis_spark_qemu.elf"

    sys.stdout.write(
        "[INFO] ELF image not found. Building bare-metal target via alr...\n"
    )
    target_dir = root / "target" / "qemu-virt-aarch64"
    if not target_dir.is_dir():
        msg = f"Target directory not found: {target_dir}"
        raise FileNotFoundError(msg)

    env = _env_with_local_bin()
    rts_dir = target_dir / "rts"
    if not (rts_dir / "lib" / "libgnat.a").is_file():
        sys.stdout.write("[INFO] Building minimal RTS library...\n")
        rts_res = subprocess.run(
            [
                "alr",
                "--non-interactive",
                "exec",
                "--",
                "gprbuild",
                "--target=aarch64-elf",
                "-P",
                "rts.gpr",
            ],
            cwd=rts_dir,
            env=env,
            capture_output=True,
            text=True,
            check=False,
        )
        if rts_res.returncode != 0:
            sys.stderr.write(f"[ERROR] RTS build failed:\n{rts_res.stderr}\n")
            msg = "Failed to build minimal Ada RTS"
            raise RuntimeError(msg)

    build_res = subprocess.run(
        [
            "alr",
            "--non-interactive",
            "exec",
            "--",
            "gprbuild",
            "--target=aarch64-elf",
            "-P",
            "aegis_spark_qemu.gpr",
        ],
        cwd=target_dir,
        env=env,
        capture_output=True,
        text=True,
        check=False,
    )
    if build_res.returncode != 0:
        sys.stderr.write(f"[ERROR] Bare-metal build failed:\n{build_res.stderr}\n")
        msg = "Failed to cross-compile bare-metal ELF image"
        raise RuntimeError(msg)

    if not default_elf.is_file():
        msg = f"Expected ELF binary missing after build: {default_elf}"
        raise FileNotFoundError(msg)

    return default_elf


def run_qemu_smoke(
    elf_path: Path,
    timeout_seconds: float = 30.0,
    *,
    allow_skip: bool = False,
) -> int:
    """Execute bare-metal ELF in QEMU (native or Docker fallback) and assert sequential telemetry.

    Args:
        elf_path: Path to the bare-metal ELF binary.
        timeout_seconds: Timeout in seconds before terminating QEMU.
        allow_skip: If True, returns 0 when neither native QEMU nor Docker is available.

    Returns:
        Exit code (0 on success, non-zero on failure).
    """
    cmd = build_qemu_command(elf_path)
    if cmd is None:
        if allow_skip:
            sys.stdout.write(
                "[WARN] Neither qemu-system-aarch64 nor Docker found on host. Skipping QEMU smoke test.\n"
            )
            return 0
        sys.stderr.write(
            "[ERROR] qemu-system-aarch64 executable not found on PATH and Docker fallback unavailable. "
            "Install QEMU (e.g. `brew install qemu` or `apt-get install qemu-system-arm`) or start Docker.\n"
        )
        return 1

    sys.stdout.write(f"[INFO] Invoking QEMU: {shlex.join(cmd)}\n")

    try:
        proc = subprocess.run(
            cmd,
            capture_output=True,
            text=True,
            timeout=timeout_seconds,
            check=False,
        )
    except subprocess.TimeoutExpired:
        sys.stderr.write(
            f"[FAIL] QEMU timed out after {timeout_seconds}s without clean termination.\n"
        )
        return 1

    stdout_output = proc.stdout
    stderr_output = proc.stderr

    sys.stdout.write("--- QEMU Serial Output Start ---\n")
    sys.stdout.write(stdout_output)
    if not stdout_output.endswith("\n"):
        sys.stdout.write("\n")
    sys.stdout.write("--- QEMU Serial Output End ---\n")

    if stderr_output.strip():
        sys.stderr.write(f"[QEMU STDERR]:\n{stderr_output}\n")

    if proc.returncode != 0:
        sys.stderr.write(
            f"[FAIL] QEMU process exited with non-zero status: {proc.returncode}\n"
        )
        return int(proc.returncode)

    last_idx = 0
    for idx, token in enumerate(EXPECTED_TELEMETRY_TOKENS, start=1):
        found_pos = stdout_output.find(token, last_idx)
        if found_pos == -1:
            sys.stderr.write(
                f"[FAIL] Missing expected telemetry token {idx}/{len(EXPECTED_TELEMETRY_TOKENS)}: '{token}'\n"
            )
            return 1
        sys.stdout.write(
            f"[OK] Verified telemetry token {idx}/{len(EXPECTED_TELEMETRY_TOKENS)}: '{token}'\n"
        )
        last_idx = found_pos + len(token)

    sys.stdout.write(
        f"[PASS] QEMU bare-metal emulation passed all {len(EXPECTED_TELEMETRY_TOKENS)} "
        "telemetry checks with exit code 0.\n"
    )
    return 0


def main(argv: list[str] | None = None) -> int:
    """CLI entrypoint.

    Args:
        argv: Optional command-line arguments.

    Returns:
        Exit code (0 on success, non-zero on failure).
    """
    parser = argparse.ArgumentParser(
        description="Run bare-metal ARM64 QEMU emulation smoke test and verify UART telemetry."
    )
    parser.add_argument(
        "--elf",
        type=Path,
        default=None,
        help="Path to bare-metal ELF binary (default: bin/aegis_spark_qemu.elf)",
    )
    parser.add_argument(
        "--root",
        type=Path,
        default=REPO_ROOT,
        help="Repository root directory",
    )
    parser.add_argument(
        "--timeout",
        type=float,
        default=30.0,
        help="Timeout in seconds (default: 30.0)",
    )
    parser.add_argument(
        "--allow-skip",
        action="store_true",
        help="Exit with 0 if neither qemu-system-aarch64 nor Docker is available",
    )

    args = parser.parse_args(argv)

    try:
        elf_binary = ensure_elf_binary(args.elf, args.root.resolve())
    except (FileNotFoundError, RuntimeError) as err:
        sys.stderr.write(f"[ERROR] {err}\n")
        return 1

    return run_qemu_smoke(
        elf_path=elf_binary,
        timeout_seconds=args.timeout,
        allow_skip=args.allow_skip,
    )


if __name__ == "__main__":
    sys.exit(main())
