#!/usr/bin/env python3
"""Clang-Format checker and formatter for C23 and C++23 sources and headers in aegis-spark."""

import argparse
import os
import shutil
import subprocess
import sys
from pathlib import Path


REPO_ROOT = Path(__file__).resolve().parents[2]

SOURCE_DIRS: tuple[Path, ...] = (
    Path("include"),
    Path("src"),
    Path("target/qemu-virt-aarch64/src"),
    Path("tests/gtest"),
    Path("benchmarks"),
)
SOURCE_SUFFIXES: frozenset[str] = frozenset({".c", ".cc", ".cpp", ".h", ".hpp"})


def find_clang_format() -> str | None:
    """Locate the clang-format executable across Pixi, Homebrew LLVM, and system PATH.

    Returns:
        Absolute path to the clang-format binary if found, otherwise None.
    """
    conda_prefix = os.environ.get("CONDA_PREFIX")
    candidates: list[str] = []
    if conda_prefix:
        candidates.append(str(Path(conda_prefix) / "bin" / "clang-format"))
    candidates.append(
        str(REPO_ROOT / ".pixi" / "envs" / "default" / "bin" / "clang-format")
    )

    which_fmt = shutil.which("clang-format")
    if which_fmt:
        candidates.append(which_fmt)

    candidates.extend([
        "/opt/homebrew/opt/llvm/bin/clang-format",
        "/opt/homebrew/bin/clang-format",
        "/usr/local/opt/llvm/bin/clang-format",
        "/usr/bin/clang-format",
    ])

    for candidate in candidates:
        if Path(candidate).is_file() and os.access(candidate, os.X_OK):
            return candidate
    return None


def collect_c_files(root: Path) -> list[Path]:
    """Collect C/C++ sources and headers across include/, src/, target/, tests/gtest/, and benchmarks/.

    Args:
        root: Repository root directory.

    Returns:
        Sorted list of .c, .h, .cc, .cpp, and .hpp file paths.
    """
    discovered: set[Path] = set()
    for rel_dir in SOURCE_DIRS:
        scan_dir = root / rel_dir
        if not scan_dir.is_dir():
            continue
        for path in scan_dir.rglob("*"):
            if path.is_file() and path.suffix in SOURCE_SUFFIXES:
                discovered.add(path)
    return sorted(discovered)


def run_clang_format(root: Path, *, check_only: bool = False) -> int:
    """Run clang-format across all C23 and C++23 files in the repository.

    Args:
        root: Repository root directory.
        check_only: If True, run with --dry-run --Werror instead of formatting in-place.

    Returns:
        Exit status code (0 on success, non-zero on failure).
    """
    clang_format_bin = find_clang_format()
    if not clang_format_bin:
        sys.stderr.write("[ERROR] clang-format executable not found on PATH.\n")
        return 1

    files = collect_c_files(root)
    if not files:
        sys.stdout.write("[INFO] No C/C++ source or header files found.\n")
        return 0

    cmd: list[str] = [clang_format_bin, f"--style=file:{root / '.clang-format'}"]
    if check_only:
        cmd.extend(["--dry-run", "--Werror"])
    else:
        cmd.append("-i")
    cmd.extend(str(f) for f in files)

    res = subprocess.run(cmd, cwd=root, capture_output=True, text=True, check=False)
    if res.returncode != 0:
        sys.stderr.write("[FAIL] clang-format check failed:\n")
        if res.stdout:
            sys.stderr.write(res.stdout)
        if res.stderr:
            sys.stderr.write(res.stderr)
        return int(res.returncode)

    mode_str = "verified" if check_only else "formatted"
    sys.stdout.write(f"[OK] clang-format {mode_str} {len(files)} C23/C++23 file(s).\n")
    return 0


def main(argv: list[str] | None = None) -> int:
    """CLI entrypoint for clang-format runner.

    Args:
        argv: Command-line arguments.

    Returns:
        Exit code (0 on success, non-zero on error).
    """
    parser = argparse.ArgumentParser(
        description="Run clang-format on C23 and C++23 sources and headers."
    )
    parser.add_argument(
        "--root",
        type=Path,
        default=REPO_ROOT,
        help="Repository root path",
    )
    parser.add_argument(
        "--check",
        action="store_true",
        help="Check formatting without modifying files",
    )
    args = parser.parse_args(argv)
    return run_clang_format(args.root.resolve(), check_only=args.check)


if __name__ == "__main__":
    sys.exit(main())
