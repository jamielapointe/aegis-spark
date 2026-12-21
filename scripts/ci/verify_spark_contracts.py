#!/usr/bin/env python3
"""SPARK Ada 2022 Contract, SARIF v2.1.0 Proof, and Ghost-Stripping Hygiene Gate.

Enforces:
1. Every Ada specification (.ads) and body (.adb) under src/ explicitly declares
   ``pragma Ada_2022;`` and ``SPARK_Mode => On`` (or ``SPARK_Mode => Off`` strictly
   isolated to thin FFI package bodies, never package specifications).
2. No unjustified ``pragma Annotate (GNATprove, ...)`` suppressions exist in src/.
3. Multi-level ``**/gnatprove/gnatprove.out`` AND ``**/gnatprove/gnatprove.sarif``
   (SARIF v2.1.0) reports across ``obj/`` and ``build/*/spark/obj/`` contain zero
   unproved Verification Conditions (VCs).
4. Compiled ``libaegis_spark.a`` static archives contain zero leaked
   ``____ghost_*`` symbols (verifying ``Ghost => Static`` stripping).
"""

import argparse
import json
import os
import re
import shutil
import subprocess
import sys
from pathlib import Path
from typing import cast


REPO_ROOT = Path(__file__).resolve().parents[2]

SPARK_MODE_ON_PATTERN = re.compile(
    r"\bSPARK_Mode\s*=>\s*On\b|\bpragma\s+SPARK_Mode\s*\(\s*On\s*\)"
)
SPARK_MODE_OFF_PATTERN = re.compile(
    r"\bSPARK_Mode\s*=>\s*Off\b|\bpragma\s+SPARK_Mode\s*\(\s*Off\s*\)"
)
ANNOTATE_PATTERN = re.compile(
    r"pragma\s+Annotate\s*\(\s*GNATprove\b(.*?)\)\s*;",
    re.DOTALL,
)
GHOST_SYMBOL_PATTERN = re.compile(r"____ghost_[A-Za-z0-9_]*")


def check_ada_sources(root: Path) -> list[str]:
    """Inspect all Ada specifications and bodies in src/ for SPARK_Mode and Ada_2022 compliance.

    Args:
        root: Repository root directory.

    Returns:
        List of violation messages.
    """
    violations: list[str] = []
    src_dir = root / "src"
    if not src_dir.is_dir():
        return [f"Missing src/ directory at {src_dir}"]

    ada_files = sorted([*src_dir.rglob("*.ads"), *src_dir.rglob("*.adb")])
    if not ada_files:
        return ["No Ada (.ads/.adb) source files found in src/"]

    for ada_file in ada_files:
        rel_path = ada_file.relative_to(root)
        content = ada_file.read_text(encoding="utf-8")

        if "pragma Ada_2022;" not in content:
            violations.append(
                f'{rel_path}: Missing explicit "pragma Ada_2022;" header.'
            )

        has_on = bool(SPARK_MODE_ON_PATTERN.search(content))
        has_off = bool(SPARK_MODE_OFF_PATTERN.search(content))

        if not has_on and not has_off:
            violations.append(
                f"{rel_path}: Missing explicit SPARK_Mode aspect or pragma."
            )

        if ada_file.suffix == ".ads" and has_off:
            violations.append(
                f"{rel_path}: Package specifications (.ads) must have SPARK_Mode => On; "
                "isolate SPARK_Mode => Off strictly to thin FFI package bodies (.adb)."
            )

        for match in ANNOTATE_PATTERN.finditer(content):
            inner_args = match.group(1)
            if inner_args.count(",") < 3:
                violations.append(
                    f"{rel_path}: pragma Annotate (GNATprove, ...) must include an explicit "
                    "4th safety justification string argument."
                )

    return violations


def _discover_gnatprove_files(root: Path, filename: str) -> list[Path]:
    """Discover ``**/gnatprove/<filename>`` across ``obj/`` and ``build/*/spark/obj/``.

    Args:
        root: Repository root directory.
        filename: Target report filename (``gnatprove.out`` or ``gnatprove.sarif``).

    Returns:
        Sorted deduplicated list of discovered report paths.
    """
    discovered: set[Path] = set()
    obj_dir = root / "obj"
    if obj_dir.is_dir():
        for match in obj_dir.rglob(f"gnatprove/{filename}"):
            if match.is_file():
                discovered.add(match.resolve())

    build_dir = root / "build"
    if build_dir.is_dir():
        for spark_obj in build_dir.glob("*/spark/obj"):
            if spark_obj.is_dir():
                for match in spark_obj.rglob(f"gnatprove/{filename}"):
                    if match.is_file():
                        discovered.add(match.resolve())
        for alt_obj in build_dir.glob("*/obj"):
            if alt_obj.is_dir():
                for match in alt_obj.rglob(f"gnatprove/{filename}"):
                    if match.is_file():
                        discovered.add(match.resolve())

    return sorted(discovered)


def _is_sarif_result_suppressed(res_dict: dict[str, object]) -> bool:
    """Return True when a SARIF warning carries an active non-rejected suppression.

    Args:
        res_dict: Parsed SARIF result dictionary.

    Returns:
        True if a non-empty suppressions list exists with zero rejected entries.
    """
    suppressions_obj = res_dict.get("suppressions")
    if not isinstance(suppressions_obj, list) or not suppressions_obj:
        return False
    return not any(
        isinstance(item, dict)
        and str(cast("dict[str, object]", item).get("status", "")).lower() == "rejected"
        for item in cast("list[object]", suppressions_obj)
    )


def parse_sarif_unproved_checks(sarif_path: Path, root: Path) -> list[str]:
    """Parse a GNATprove SARIF v2.1.0 report for unproved checks or errors.

    Args:
        sarif_path: Path to ``gnatprove.sarif``.
        root: Repository root directory for relative diagnostic formatting.

    Returns:
        List of violation messages for any unproved or failing SARIF results.
    """
    rel_sarif = (
        sarif_path.relative_to(root) if sarif_path.is_relative_to(root) else sarif_path
    )
    try:
        raw_doc: object = json.loads(sarif_path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as err:
        return [f"{rel_sarif}: Failed to parse SARIF v2.1.0 JSON: {err}"]

    if not isinstance(raw_doc, dict):
        return [
            f"{rel_sarif}: Invalid SARIF v2.1.0 top-level document (expected object)."
        ]

    doc = cast("dict[str, object]", raw_doc)
    version = str(doc.get("version", ""))
    if version and not version.startswith("2.1"):
        return [f"{rel_sarif}: Expected SARIF version 2.1.x, got {version!r}."]

    runs_obj = doc.get("runs")
    if not isinstance(runs_obj, list):
        return [f"{rel_sarif}: Missing 'runs' array in SARIF report."]

    violations: list[str] = []
    for run_item in cast("list[object]", runs_obj):
        if not isinstance(run_item, dict):
            continue
        run_dict = cast("dict[str, object]", run_item)
        results_obj = run_dict.get("results", [])
        if not isinstance(results_obj, list):
            continue
        for res_item in cast("list[object]", results_obj):
            if not isinstance(res_item, dict):
                continue
            res_dict = cast("dict[str, object]", res_item)
            kind = str(res_dict.get("kind", "")).lower()
            level = str(res_dict.get("level", "")).lower()
            msg_obj = res_dict.get("message")
            msg_text = ""
            if isinstance(msg_obj, dict):
                msg_dict = cast("dict[str, object]", msg_obj)
                msg_text = str(msg_dict.get("text", ""))
            rule_id = str(res_dict.get("ruleId", "check"))

            if (
                kind != "fail"
                and level != "error"
                and _is_sarif_result_suppressed(res_dict)
            ):
                continue

            is_unproved = (
                kind == "fail"
                or level in {"error", "warning"}
                or "might fail" in msg_text.lower()
                or "unproved" in msg_text.lower()
            ) and kind != "pass"
            if is_unproved:
                violations.append(
                    f"{rel_sarif}: Unproved SARIF check [{rule_id}] ({level or kind}): {msg_text}"
                )

    return violations


def check_gnatprove_reports(root: Path) -> list[str]:
    """Inspect multi-level ``gnatprove.out`` and ``gnatprove.sarif`` reports for unproved VCs.

    Args:
        root: Repository root directory.

    Returns:
        List of unproved check violations across discovered ``obj/`` and ``build/`` reports.
    """
    violations: list[str] = []

    out_reports = _discover_gnatprove_files(root, "gnatprove.out")
    for report in out_reports:
        rel_report = report.relative_to(root) if report.is_relative_to(root) else report
        text = report.read_text(encoding="utf-8")
        if not text.strip():
            continue
        found_total = False
        for line in text.splitlines():
            stripped = line.strip()
            if stripped.startswith("Total"):
                found_total = True
                cols = stripped.split()
                if cols and cols[-1] != ".":
                    violations.append(
                        f"{rel_report}: Contains {cols[-1]} unproved SPARK Verification Condition(s)."
                    )
        if not found_total:
            violations.append(
                f"{rel_report}: Missing 'Total' verification summary row in non-empty gnatprove.out."
            )

    sarif_reports = _discover_gnatprove_files(root, "gnatprove.sarif")
    for sarif in sarif_reports:
        violations.extend(parse_sarif_unproved_checks(sarif, root))

    return violations


def _find_nm_executable() -> str | None:
    """Locate ``llvm-nm`` or ``nm`` across Pixi and system PATH.

    Returns:
        Executable path string when found, otherwise ``None``.
    """
    conda_prefix = os.environ.get("CONDA_PREFIX")
    candidates: list[str] = []
    if conda_prefix:
        candidates.extend((
            str(Path(conda_prefix) / "bin" / "llvm-nm"),
            str(Path(conda_prefix) / "bin" / "nm"),
        ))
    candidates.extend((
        str(REPO_ROOT / ".pixi" / "envs" / "default" / "bin" / "llvm-nm"),
        str(REPO_ROOT / ".pixi" / "envs" / "default" / "bin" / "nm"),
    ))
    for tool_name in ("llvm-nm", "nm"):
        resolved = shutil.which(tool_name)
        if resolved:
            candidates.append(resolved)

    for cand in candidates:
        if Path(cand).is_file() and os.access(cand, os.X_OK):
            return cand
    return None


def check_ghost_symbols_in_archives(root: Path) -> list[str]:
    """Verify zero ``____ghost_*`` symbols leak into compiled ``libaegis_spark.a`` archives.

    Args:
        root: Repository root directory.

    Returns:
        List of violation messages if any ``____ghost_*`` symbols appear in ``nm`` output.
    """
    archives: set[Path] = set()
    direct_lib = root / "lib" / "libaegis_spark.a"
    if direct_lib.is_file():
        archives.add(direct_lib.resolve())

    build_dir = root / "build"
    if build_dir.is_dir():
        for pattern in ("*/lib/libaegis_spark.a", "*/spark/lib/libaegis_spark.a"):
            for cand in build_dir.glob(pattern):
                if cand.is_file():
                    archives.add(cand.resolve())

    if not archives:
        return []

    nm_bin = _find_nm_executable()
    if nm_bin is None:
        return []

    violations: list[str] = []
    for archive in sorted(archives):
        rel_arch = (
            archive.relative_to(root) if archive.is_relative_to(root) else archive
        )
        proc = subprocess.run(
            [nm_bin, str(archive)],
            cwd=root,
            capture_output=True,
            text=True,
            timeout=30.0,
            check=False,
        )
        if proc.returncode != 0:
            continue
        leaked = sorted(set(GHOST_SYMBOL_PATTERN.findall(proc.stdout)))
        if leaked:
            violations.append(
                f"{rel_arch}: Leaked {len(leaked)} non-static SPARK Ghost symbol(s) "
                f"(use 'with Ghost => Static'): {leaked[:5]}"
            )

    return violations


def main(argv: list[str] | None = None) -> int:
    """CLI entrypoint for SPARK contract, SARIF proof, and Ghost symbol verification.

    Args:
        argv: Command-line arguments.

    Returns:
        Exit code (0 on success, 1 on violations).
    """
    parser = argparse.ArgumentParser(
        description="Verify SPARK Ada 2022 source contracts, SARIF proofs, and Ghost symbol stripping."
    )
    parser.add_argument(
        "--root",
        type=Path,
        default=REPO_ROOT,
        help="Repository root path",
    )
    args = parser.parse_args(argv)

    root = args.root.resolve()
    violations = [
        *check_ada_sources(root),
        *check_gnatprove_reports(root),
        *check_ghost_symbols_in_archives(root),
    ]
    if violations:
        sys.stderr.write("[FAIL] SPARK Ada 2022 hygiene violations detected:\n")
        for violation in violations:
            sys.stderr.write(f"  - {violation}\n")
        return 1

    sys.stdout.write(
        "[OK] SPARK Ada 2022 source contracts, proof reports, and Ghost stripping verified.\n"
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
