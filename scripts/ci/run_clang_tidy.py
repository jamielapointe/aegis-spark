#!/usr/bin/env python3
"""Clang-Tidy static analyzer for ISO C23 and C++23 translation units via CMake compile_commands.json."""

import argparse
import json
import os
import shutil
import subprocess
import sys
from pathlib import Path
from typing import cast


REPO_ROOT = Path(__file__).resolve().parents[2]

SOURCE_SCAN_DIRS: tuple[Path, ...] = (
    Path("include"),
    Path("src"),
    Path("target/qemu-virt-aarch64/src"),
    Path("tests/gtest"),
    Path("benchmarks"),
)
TRANSLATION_UNIT_SUFFIXES: frozenset[str] = frozenset({".c", ".cc", ".cpp"})

PREFERRED_CDB_PRESETS: tuple[str, ...] = (
    "dev-debug",
    "ci-debug",
)

CROSS_ONLY_FILENAMES: frozenset[str] = frozenset({
    "aegis_zfp_runtime.c",
})


def _env_with_local_bin() -> dict[str, str]:
    """Build environment dictionary ensuring ~/.local/bin is on PATH for Alire discovery.

    Returns:
        Environment variable mapping with ~/.local/bin appended if missing.
    """
    env = dict(os.environ)
    local_bin = str(Path.home() / ".local" / "bin")
    current_path = env.get("PATH", "")
    path_parts = current_path.split(os.pathsep) if current_path else []
    if local_bin not in path_parts:
        env["PATH"] = (
            f"{current_path}{os.pathsep}{local_bin}" if current_path else local_bin
        )
    return env


def _is_alire_available() -> bool:
    """Check whether the Alire CLI (alr) is installed on PATH or ~/.local/bin.

    Returns:
        True if the ``alr`` executable can be resolved, False otherwise.
    """
    env = _env_with_local_bin()
    return shutil.which("alr", path=env.get("PATH")) is not None


def find_clang_tidy() -> str | None:
    """Locate the clang-tidy executable across Pixi, Homebrew LLVM, and system PATH.

    Returns:
        Absolute path to the executable if found, None otherwise.
    """
    conda_prefix = os.environ.get("CONDA_PREFIX")
    candidates: list[str] = []
    if conda_prefix:
        candidates.append(str(Path(conda_prefix) / "bin" / "clang-tidy"))
    candidates.append(
        str(REPO_ROOT / ".pixi" / "envs" / "default" / "bin" / "clang-tidy")
    )

    which_tidy = shutil.which("clang-tidy")
    if which_tidy:
        candidates.append(which_tidy)

    candidates.extend([
        "/opt/homebrew/opt/llvm/bin/clang-tidy",
        "/opt/homebrew/bin/clang-tidy",
        "/usr/local/opt/llvm/bin/clang-tidy",
        "/usr/bin/clang-tidy",
    ])

    for candidate in candidates:
        if Path(candidate).is_file() and os.access(candidate, os.X_OK):
            return candidate
    return None


def find_cmake() -> str | None:
    """Locate the cmake executable across Pixi conda environment and PATH.

    Returns:
        Absolute path to the cmake executable if found, None otherwise.
    """
    conda_prefix = os.environ.get("CONDA_PREFIX")
    candidates: list[str] = []
    if conda_prefix:
        candidates.append(str(Path(conda_prefix) / "bin" / "cmake"))
    candidates.append(str(REPO_ROOT / ".pixi" / "envs" / "default" / "bin" / "cmake"))

    which_cmake = shutil.which("cmake")
    if which_cmake:
        candidates.append(which_cmake)

    candidates.extend([
        "/opt/homebrew/bin/cmake",
        "/usr/local/bin/cmake",
        "/usr/bin/cmake",
    ])

    for candidate in candidates:
        if Path(candidate).is_file() and os.access(candidate, os.X_OK):
            return candidate
    return None


def _load_cdb_files(cdb_file: Path) -> set[Path]:
    """Parse compile_commands.json and extract resolved source file paths.

    Args:
        cdb_file: Path to compile_commands.json.

    Returns:
        Set of resolved Path objects listed in the compilation database.
    """
    try:
        entries: object = json.loads(cdb_file.read_text(encoding="utf-8"))
    except OSError, json.JSONDecodeError:
        return set()

    if not isinstance(entries, list):
        return set()

    resolved: set[Path] = set()
    for raw_entry in cast("list[object]", entries):
        if isinstance(raw_entry, dict):
            entry_dict = cast("dict[str, object]", raw_entry)
            file_val = entry_dict.get("file")
            if isinstance(file_val, str):
                resolved.add(Path(file_val).resolve())
    return resolved


def _configure_cmake_cdb(root: Path) -> Path | None:
    """Invoke CMake preset dev-debug (fallback ci-debug) to generate compile_commands.json.

    Args:
        root: Repository root directory.

    Returns:
        Directory containing the generated compile_commands.json, or None on failure.
    """
    cmake_bin = find_cmake()
    if not cmake_bin:
        return None

    env = _env_with_local_bin()
    for preset in PREFERRED_CDB_PRESETS:
        res = subprocess.run(
            [cmake_bin, "--preset", preset],
            cwd=root,
            env=env,
            capture_output=True,
            text=True,
            check=False,
        )
        if res.returncode == 0:
            target_cdb = root / "build" / preset / "compile_commands.json"
            if target_cdb.is_file():
                return target_cdb.parent
        else:
            sys.stderr.write(
                f"[WARN] cmake --preset {preset} failed:\n{res.stdout}\n{res.stderr}\n"
            )
    return None


def locate_or_generate_compilation_database(root: Path) -> Path | None:
    """Find compile_commands.json under build/dev-debug (fallback build/ci-debug) or generate it.

    Args:
        root: Repository root path.

    Returns:
        Directory path containing compile_commands.json, or None if unavailable.
    """
    candidates = [
        root / "build" / "dev-debug" / "compile_commands.json",
        root / "build" / "ci-debug" / "compile_commands.json",
        root / "build" / "compile_commands.json",
    ]
    for cdb in candidates:
        if cdb.is_file():
            if _is_alire_available():
                cdb_files = _load_cdb_files(cdb)
                ffi_unit = (root / "src" / "aegis_spark_ffi.c").resolve()
                if ffi_unit.is_file() and ffi_unit not in cdb_files:
                    refreshed = _configure_cmake_cdb(root)
                    if refreshed is not None:
                        return refreshed
            return cdb.parent

    return _configure_cmake_cdb(root)


def collect_c_sources(root: Path) -> list[Path]:
    """Discover C and C++ translation units across include/, src/, target/, tests/gtest/, and benchmarks/.

    Args:
        root: Repository root path.

    Returns:
        Sorted list of discovered .c, .cc, and .cpp source file paths.
    """
    discovered: set[Path] = set()
    for rel_dir in SOURCE_SCAN_DIRS:
        scan_dir = root / rel_dir
        if not scan_dir.is_dir():
            continue
        for path in scan_dir.rglob("*"):
            if path.is_file() and path.suffix in TRANSLATION_UNIT_SUFFIXES:
                discovered.add(path.resolve())
    return sorted(discovered)


def _select_active_units(
    root: Path,
    cdb_dir: Path,
    all_units: list[Path],
) -> list[Path] | None:
    """Filter discovered translation units against the host CMake compilation database.

    Args:
        root: Repository root path.
        cdb_dir: Directory containing compile_commands.json.
        all_units: Candidate C/C++ translation units discovered on disk.

    Returns:
        Non-empty list of active units to analyze, or None on configuration error.
    """
    cdb_files = _load_cdb_files(cdb_dir / "compile_commands.json")
    qemu_target_dir = (root / "target" / "qemu-virt-aarch64").resolve()
    qnx_hal_dir = (root / "src" / "hal" / "qnx_aarch64").resolve()
    benchmarks_dir = (root / "benchmarks").resolve()
    alire_present = _is_alire_available()

    active_units: list[Path] = []
    for unit in all_units:
        if unit in cdb_files:
            active_units.append(unit)
            continue

        rel_unit = unit.relative_to(root)
        if (
            unit.is_relative_to(qemu_target_dir)
            or unit.is_relative_to(qnx_hal_dir)
            or unit.name in CROSS_ONLY_FILENAMES
        ):
            sys.stdout.write(
                f"[INFO] Skipping cross-target unit not in host compile_commands.json: {rel_unit}\n"
            )
            continue

        if unit.is_relative_to(benchmarks_dir):
            sys.stdout.write(
                f"[INFO] Skipping optional benchmark unit not enabled in {cdb_dir.name}: {rel_unit}\n"
            )
            continue

        if not alire_present:
            sys.stdout.write(
                f"[WARN] Skipping {rel_unit} (Alire 'alr' not installed; target omitted from compile_commands.json).\n"
            )
            continue

        sys.stderr.write(
            f"[ERROR] Host unit {rel_unit} is missing from {cdb_dir / 'compile_commands.json'} despite Alire being available.\n"
        )
        return None

    if not active_units:
        sys.stderr.write(
            "[ERROR] Zero translation units matched compile_commands.json.\n"
        )
        return None

    return active_units


def run_clang_tidy(root: Path, extra_args: list[str] | None = None) -> int:
    """Execute LLVM clang-tidy against the native CMake compilation database.

    Args:
        root: Repository root path.
        extra_args: Optional additional command-line arguments to pass to clang-tidy.

    Returns:
        Exit code (0 on success, non-zero on failure).
    """
    clang_tidy_bin = find_clang_tidy()
    if not clang_tidy_bin:
        sys.stderr.write(
            "[ERROR] clang-tidy executable not found on PATH or standard LLVM locations.\n"
        )
        return 1

    all_units = collect_c_sources(root)
    if not all_units:
        sys.stdout.write(
            "[INFO] No C/C++ translation units found; skipping clang-tidy.\n"
        )
        return 0

    cdb_dir = locate_or_generate_compilation_database(root)
    if not cdb_dir:
        sys.stderr.write(
            "[ERROR] Native compile_commands.json not found and could not be "
            "generated via CMake preset dev-debug or ci-debug.\n"
        )
        return 1

    active_units = _select_active_units(root, cdb_dir, all_units)
    if active_units is None:
        return 1

    base_cmd: list[str] = [
        clang_tidy_bin,
        "--warnings-as-errors=*",
        "--header-filter=^.*(include|src|tests/gtest|benchmarks)/.*",
        "--quiet",
        "-p",
        str(cdb_dir),
    ]
    if extra_args:
        base_cmd.extend(extra_args)

    cmd = [*base_cmd, *(str(p) for p in active_units)]
    res = subprocess.run(cmd, cwd=root, capture_output=True, text=True, check=False)
    if res.returncode != 0:
        sys.stderr.write("[FAIL] clang-tidy static analysis reported issues:\n")
        if res.stdout:
            sys.stderr.write(res.stdout)
        if res.stderr:
            sys.stderr.write(res.stderr)
        return int(res.returncode)

    rel_files = ", ".join(str(p.relative_to(root)) for p in active_units)
    sys.stdout.write(
        f"[OK] clang-tidy C23/C++23 static analysis passed ({len(active_units)} unit(s): {rel_files}).\n"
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
        description="Run clang-tidy on C23 and C++23 sources using native CMake compilation database."
    )
    parser.add_argument(
        "--root",
        type=Path,
        default=REPO_ROOT,
        help="Repository root path",
    )
    args, unknown = parser.parse_known_args(argv)
    extra = [arg for arg in unknown if arg.startswith("-")]
    return run_clang_tidy(args.root.resolve(), extra_args=extra)


if __name__ == "__main__":
    sys.exit(main())
