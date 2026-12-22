#!/usr/bin/env python3
"""Static Stack Analysis and Zero Dynamic Allocation Verification Gate.

Enforces:
1. Every subprogram in the SPARK Ada 2022 safety kernel has bounded static stack
   usage (<= max_frame_bytes, default 4096 bytes per subprogram frame).
2. Strict zero dynamic heap allocation under ``pragma Profile (Jorvik)``: verifies
   that zero dynamic objects and zero dynamic stack frames exist in GCC callgraph
   (``.ci``) and stack-usage (``.su``) artifacts across out-of-source
   ``build/*/spark/obj``, ``target/qemu-virt-aarch64/obj``, and ``obj/``.
"""

import argparse
import re
import sys
from dataclasses import dataclass
from pathlib import Path
from typing import Final


REPO_ROOT: Final[Path] = Path(__file__).resolve().parents[2]
DEFAULT_MAX_FRAME_BYTES: Final[int] = 4096
_SU_COLUMNS: Final[int] = 3
_SKIPPED_OBJ_PARTS: Final[frozenset[str]] = frozenset({
    "asan_ubsan",
    "aunit",
    "coverage",
    "gnatprove",
    "rts",
    "tsan",
})

NODE_PATTERN: Final[re.Pattern[str]] = re.compile(
    r'node:\s*\{\s*title:\s*"([^"]+)"\s+label:\s*"([^"]+)".*?\}',
)
STATIC_STACK_PATTERN: Final[re.Pattern[str]] = re.compile(r"(\d+)\s+bytes\s+\(static\)")
DYNAMIC_STACK_PATTERN: Final[re.Pattern[str]] = re.compile(
    r"(\d+)\s+bytes\s+\(dynamic\)",
)
DYNAMIC_OBJECTS_PATTERN: Final[re.Pattern[str]] = re.compile(r"(\d+)\s+dynamic objects")


@dataclass(slots=True, frozen=True, kw_only=True)
class SubprogramStackInfo:
    """Represents stack usage and dynamic allocation metrics for a subprogram node."""

    file_path: Path
    title: str
    subprogram_name: str
    source_location: str
    static_bytes: int | None
    dynamic_bytes: int | None
    dynamic_objects: int | None


def parse_ci_file(ci_file: Path) -> list[SubprogramStackInfo]:
    """Parse a GCC callgraph (.ci) artifact into structured subprogram metrics.

    Args:
        ci_file: Path to the .ci callgraph file.

    Returns:
        List of parsed ``SubprogramStackInfo`` entries.
    """
    results: list[SubprogramStackInfo] = []
    content = ci_file.read_text(encoding="utf-8")

    for line in content.splitlines():
        match = NODE_PATTERN.search(line)
        if not match:
            continue

        title, label = match.group(1), match.group(2)
        parts = label.split("\\n")
        subprogram_name = parts[0] if parts else title
        source_loc = parts[1] if len(parts) > 1 else "unknown"

        static_match = STATIC_STACK_PATTERN.search(label)
        dynamic_match = DYNAMIC_STACK_PATTERN.search(label)
        objects_match = DYNAMIC_OBJECTS_PATTERN.search(label)

        static_bytes = int(static_match.group(1)) if static_match else None
        dynamic_bytes = int(dynamic_match.group(1)) if dynamic_match else None
        dynamic_objects = int(objects_match.group(1)) if objects_match else None

        results.append(
            SubprogramStackInfo(
                file_path=ci_file,
                title=title,
                subprogram_name=subprogram_name,
                source_location=source_loc,
                static_bytes=static_bytes,
                dynamic_bytes=dynamic_bytes,
                dynamic_objects=dynamic_objects,
            )
        )

    return results


def _filter_kernel_artifacts(paths: list[Path], base_dir: Path) -> list[Path]:
    """Exclude vendored RTS, AUnit harness, and sanitizer object subdirectories.

    Args:
        paths: Candidate ``.ci`` or ``.su`` artifact paths.
        base_dir: Base directory used to inspect relative path components.

    Returns:
        Filtered list of kernel/bare-metal artifact paths.
    """
    filtered: list[Path] = []
    for item in paths:
        try:
            rel_parts = item.relative_to(base_dir).parts
        except ValueError:
            rel_parts = item.parts
        if any(part in _SKIPPED_OBJ_PARTS for part in rel_parts[:-1]):
            continue
        filtered.append(item)
    return filtered


def _locate_ci_files(root: Path, ci_dir: Path | None) -> list[Path]:
    """Discover ``.ci`` callgraph files across ``build/*/spark/obj`` and ``obj/``.

    Args:
        root: Repository root path.
        ci_dir: Optional specific directory override.

    Returns:
        Sorted list of matching ``.ci`` file paths.
    """
    if ci_dir is not None:
        if not ci_dir.is_dir():
            return []
        return _filter_kernel_artifacts(sorted(ci_dir.rglob("*.ci")), ci_dir)

    preferred_dirs: list[Path] = [
        root / "build" / preset / "spark" / "obj"
        for preset in ("dev-debug", "dev-release", "ci-debug", "sysroot-release")
    ]

    build_root = root / "build"
    if build_root.is_dir():
        for extra_spark_obj in sorted(build_root.glob("*/spark/obj")):
            if extra_spark_obj not in preferred_dirs:
                preferred_dirs.append(extra_spark_obj)
        for extra_qemu_obj in sorted(build_root.glob("*/qemu/obj")):
            if extra_qemu_obj not in preferred_dirs:
                preferred_dirs.append(extra_qemu_obj)

    preferred_dirs.extend((
        root / "obj" / "validation" / "host_sim" / "none" / "lib",
        root / "obj" / "validation" / "lib",
        root / "obj" / "validation",
        root / "obj" / "release",
        root / "obj",
        root / "target" / "qemu-virt-aarch64" / "obj",
    ))

    for cand in preferred_dirs:
        if cand.is_dir():
            matches = _filter_kernel_artifacts(sorted(cand.rglob("*.ci")), cand)
            if matches:
                return matches

    return []


def _validate_su_companions(
    ci_files: list[Path],
    root: Path,
    max_frame_bytes: int,
) -> list[str]:
    """Validate companion GNAT ``.su`` stack-usage files when present beside ``.ci`` files.

    Args:
        ci_files: Discovered kernel ``.ci`` files.
        root: Repository root directory.
        max_frame_bytes: Maximum permitted static stack frame size in bytes.

    Returns:
        List of ``.su`` violation strings.
    """
    su_dirs = sorted({ci_path.parent for ci_path in ci_files})
    violations: list[str] = []
    for su_dir in su_dirs:
        for su_file in sorted(su_dir.glob("*.su")):
            rel_su = (
                su_file.relative_to(root) if su_file.is_relative_to(root) else su_file
            )
            for raw_line in su_file.read_text(encoding="utf-8").splitlines():
                stripped = raw_line.strip()
                if not stripped:
                    continue
                parts = (
                    [p.strip() for p in stripped.split("\t")]
                    if "\t" in stripped
                    else stripped.rsplit(None, 2)
                )
                if len(parts) != _SU_COLUMNS:
                    continue
                try:
                    frame_bytes = int(parts[1])
                except ValueError:
                    continue
                qualifier = parts[2].lower()
                if qualifier != "static":
                    violations.append(
                        f"{rel_su}: {parts[0]} has non-static stack qualifier "
                        f"'{qualifier}' on safety hot path."
                    )
                if frame_bytes > max_frame_bytes:
                    violations.append(
                        f"{rel_su}: {parts[0]} frame size {frame_bytes} B exceeds "
                        f"{max_frame_bytes} B limit."
                    )
    return violations


def _validate_node(
    node: SubprogramStackInfo,
    root: Path,
    max_frame_bytes: int,
) -> list[str]:
    """Validate a single subprogram node for stack and dynamic allocation rules.

    Args:
        node: Parsed subprogram stack metrics.
        root: Repository root directory.
        max_frame_bytes: Maximum permitted stack frame size in bytes.

    Returns:
        List of violation strings.
    """
    violations: list[str] = []
    rel_path = (
        node.file_path.relative_to(root)
        if node.file_path.is_relative_to(root)
        else node.file_path
    )

    if node.dynamic_objects is not None and node.dynamic_objects > 0:
        violations.append(
            f'{rel_path}: Subprogram "{node.subprogram_name}" ({node.title}) at {node.source_location} '
            f"has {node.dynamic_objects} dynamic objects (heap allocation violates pragma Profile (Jorvik))."
        )

    if node.dynamic_bytes is not None and node.dynamic_bytes > 0:
        violations.append(
            f'{rel_path}: Subprogram "{node.subprogram_name}" ({node.title}) at {node.source_location} '
            f"uses {node.dynamic_bytes} dynamic stack bytes (unbounded/variable stack frame)."
        )

    if node.static_bytes is not None and node.static_bytes > max_frame_bytes:
        violations.append(
            f'{rel_path}: Subprogram "{node.subprogram_name}" ({node.title}) at {node.source_location} '
            f"exceeds static stack limit: {node.static_bytes} bytes > {max_frame_bytes} bytes limit."
        )

    return violations


def verify_static_stack(
    root: Path,
    ci_dir: Path | None = None,
    max_frame_bytes: int = DEFAULT_MAX_FRAME_BYTES,
    verbose: bool = False,
) -> tuple[int, list[str]]:
    """Verify bounded static stack frames and zero dynamic objects across all .ci files.

    Args:
        root: Repository root directory.
        ci_dir: Optional specific directory to search for .ci files.
        max_frame_bytes: Maximum permitted stack frame size per function in bytes.
        verbose: Whether to print detailed subprogram metrics.

    Returns:
        A tuple of ``(exit_code, violations_list)``.
    """
    ci_files = _locate_ci_files(root, ci_dir)
    if not ci_files:
        return 1, [
            "No GCC callgraph (.ci) files found under build/*/spark/obj or obj/. "
            "Ensure the project is built with -fcallgraph-info=su,da."
        ]

    all_nodes: list[SubprogramStackInfo] = []
    for ci_file in ci_files:
        all_nodes.extend(parse_ci_file(ci_file))

    metrics_nodes = [
        node
        for node in all_nodes
        if node.static_bytes is not None or node.dynamic_objects is not None
    ]
    if not metrics_nodes:
        return 1, [
            "No nodes with stack or dynamic object information found in .ci files."
        ]

    violations: list[str] = []
    max_observed_stack = 0
    max_observed_node: SubprogramStackInfo | None = None

    for node in metrics_nodes:
        violations.extend(_validate_node(node, root, max_frame_bytes))
        if node.static_bytes is not None and node.static_bytes > max_observed_stack:
            max_observed_stack = node.static_bytes
            max_observed_node = node

        if verbose:
            rel_name = node.file_path.name
            sys.stdout.write(
                f"  [{rel_name}] {node.subprogram_name:<30} static={node.static_bytes or 0:>5} B, "
                f"dyn_objs={node.dynamic_objects or 0} ({node.source_location})\n"
            )

    violations.extend(_validate_su_companions(ci_files, root, max_frame_bytes))
    if violations:
        return 1, violations

    name = f'"{max_observed_node.subprogram_name}"' if max_observed_node else "none"
    sys.stdout.write(
        f"[OK] Static stack analysis passed: {len(metrics_nodes)} subprograms in {len(ci_files)} .ci file(s).\n"
        f"     Max static stack frame: {max_observed_stack} B in {name} (limit: {max_frame_bytes} B).\n"
        f"     Dynamic objects: 0 across all units (strict Jorvik compliance verified).\n"
    )
    return 0, []


def main(argv: list[str] | None = None) -> int:
    """CLI entrypoint for static stack analysis and Jorvik zero-heap verification.

    Args:
        argv: Command-line arguments.

    Returns:
        Exit code (0 on success, 1 on violations).
    """
    parser = argparse.ArgumentParser(
        description="Verify bounded static stack frames and zero dynamic heap allocation via GCC callgraph (.ci) files."
    )
    parser.add_argument(
        "--root",
        type=Path,
        default=REPO_ROOT,
        help="Repository root path",
    )
    parser.add_argument(
        "--ci-dir",
        type=Path,
        default=None,
        help="Directory containing .ci files to scan",
    )
    parser.add_argument(
        "--max-frame-bytes",
        type=int,
        default=DEFAULT_MAX_FRAME_BYTES,
        help=f"Maximum allowed static stack frame in bytes per subprogram (default: {DEFAULT_MAX_FRAME_BYTES})",
    )
    parser.add_argument(
        "--verbose",
        action="store_true",
        help="Print detailed per-subprogram stack usage",
    )

    args = parser.parse_args(argv)
    code, violations = verify_static_stack(
        root=args.root.resolve(),
        ci_dir=args.ci_dir.resolve() if args.ci_dir else None,
        max_frame_bytes=args.max_frame_bytes,
        verbose=args.verbose,
    )

    if code != 0:
        sys.stderr.write(
            "[FAIL] Static stack and heap verification violations detected:\n"
        )
        for violation in violations:
            sys.stderr.write(f"  - {violation}\n")
        return code

    return 0


if __name__ == "__main__":
    sys.exit(main())
