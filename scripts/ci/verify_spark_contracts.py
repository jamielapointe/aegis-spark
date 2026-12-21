#!/usr/bin/env python3
"""SPARK Ada 2022 Contract, SARIF v2.1.0, Escape-Hatch, Stack, ABI & Ghost Gate.

Enforces full repo-native parity with ``audit_spark_proofs.py --strict`` and
``audit_ada_quality.py --strict`` across ``src/``, ``tests/aunit/src/``, and
``target/qemu-virt-aarch64/src/`` (explicitly skipping vendored ``rts/``):
1. ``pragma Ada_2022;`` on all Ada units and ``SPARK_Mode => On`` on ``src/`` specs
   (with ``SPARK_Mode => Off`` restricted to documented ``.adb`` bodies).
2. Quote-aware balanced ``pragma Annotate (GNATprove, False_Positive | Intentional, ...)``
   4-argument rationale verification, ``pragma Assume`` 3-line comment check, and
   ``Potentially_Invalid`` 3-line comment + ``'Valid``/``'Valid_Scalars`` pairing check.
3. ``--  SAFETY:`` 3-line proximity audit across all unchecked escape-hatch constructs
   (including Ada 2022 ``Address =>``, ``for X'Address use``, ``Unchecked_Conversion``,
   ``Unchecked_Deallocation``, ``Unchecked_Deallocate_Subpool``,
   ``Address_To_Access_Conversions``, ``'Unchecked_Access``, ``'Unrestricted_Access``,
   ``Import => True``, ``pragma Suppress``, and ``pragma Warnings (Off | GNATprove, Off)``).
4. ``.gpr`` / ``.adc`` hygiene (rejecting ``-gnatI``, ``-gnatX``/``-gnatX0``,
   ``Global_Configuration_Pragmas``, hardcoded home paths, and missing
   ``Local_Configuration_Pragmas`` / ``-gnat2022``).
5. Multi-level ``gnatprove.out`` and SARIF v2.1.0 ``gnatprove.sarif`` zero-unproved VC check.
6. 3+ underscore ``_*___ghost_[A-Za-z0-9_]*`` ELF/Mach-O Ghost symbol stripping check.
7. Optional build-artifact checks when ``.su`` or ``-gnatR2jms`` ``.json`` files exist
   (``<= 4096`` B static hot-path frames for ``src/`` & ``target/qemu-virt-aarch64/src/``,
   ``<= 16384`` B for ``tests/aunit/src/``, and bit-complete ``Convention => C`` records).
"""

import argparse
import fnmatch
import json
import os
import re
import shutil
import subprocess
import sys
from dataclasses import dataclass
from pathlib import Path
from typing import TYPE_CHECKING, Final, TypeGuard, cast


if TYPE_CHECKING:
    from collections.abc import Sequence


REPO_ROOT: Final[Path] = Path(__file__).resolve().parents[2]

_HOT_PATH_STACK_LIMIT: Final[int] = 4_096
_AUNIT_STACK_LIMIT: Final[int] = 16_384
_DIRECT_COMMENT_WINDOW: Final[int] = 3
_BLOCK_COMMENT_WINDOW: Final[int] = 5
_DECL_STEPBACK_LIMIT: Final[int] = 25
_ANNOTATE_MIN_ARGS: Final[int] = 2
_ANNOTATE_REQUIRED_ARGS: Final[int] = 4
_WARNINGS_MIN_ARGS: Final[int] = 3
_SU_FIELD_COUNT: Final[int] = 3
_BITS_PER_BYTE: Final[int] = 8
_LOC_MIN_PARTS: Final[int] = 2

_IGNORED_REPO_DIRS: Final[frozenset[str]] = frozenset({
    ".agent",
    ".agents",
    ".antigravity",
    ".cache",
    ".claude",
    ".cursor",
    ".gemini",
    ".git",
    ".pixi",
    ".venv",
    ".windsurf",
    "__pycache__",
    "alire",
    "alire_install",
    "bin",
    "build",
    "config",
    "dist",
    "lib",
    "obj",
    "rts",
})

SPARK_MODE_ON_PATTERN: Final[re.Pattern[str]] = re.compile(
    r"\bSPARK_Mode\s*=>\s*On\b|\bpragma\s+SPARK_Mode\s*\(\s*On\s*\)",
    re.IGNORECASE,
)
SPARK_MODE_OFF_PATTERN: Final[re.Pattern[str]] = re.compile(
    r"\bSPARK_Mode\s*=>\s*Off\b|\bpragma\s+SPARK_Mode\s*\(\s*Off\s*\)",
    re.IGNORECASE,
)
_PRAGMA_ADA2022_RE: Final[re.Pattern[str]] = re.compile(
    r"\bpragma\s+Ada_2022\s*;",
    re.IGNORECASE,
)
_PRAGMA_ASSUME_START_RE: Final[re.Pattern[str]] = re.compile(
    r"\bpragma\s+Assume\s*\(",
    re.IGNORECASE,
)
_PRAGMA_ANNOTATE_START_RE: Final[re.Pattern[str]] = re.compile(
    r"\bpragma\s+Annotate\s*\(",
    re.IGNORECASE,
)
_PRAGMA_WARNINGS_START_RE: Final[re.Pattern[str]] = re.compile(
    r"\bpragma\s+Warnings\s*\(",
    re.IGNORECASE,
)
_POTENTIALLY_INVALID_RE: Final[re.Pattern[str]] = re.compile(
    r"\bPotentially_Invalid\b",
    re.IGNORECASE,
)
_VALID_ATTR_RE: Final[re.Pattern[str]] = re.compile(
    r"'Valid(?:_Scalars)?\b",
    re.IGNORECASE,
)
_ADA_STRING_LITERAL_RE: Final[re.Pattern[str]] = re.compile(r'"((?:[^"]|"")*)"')
_PLACEHOLDER_INDEX_RE: Final[re.Pattern[str]] = re.compile(r"\{(\d+)\}")
_SAFETY_PREFIX_RE: Final[re.Pattern[str]] = re.compile(r"^SAFETY:\s*(?P<reason>.+)$")
_CONTEXT_CLAUSE_RE: Final[re.Pattern[str]] = re.compile(
    r"^\s*(?:(?:limited|private)\s+)*(?:with|use)\b",
    re.IGNORECASE,
)
_BLOCK_BOUNDARY_RE: Final[re.Pattern[str]] = re.compile(
    r"^(?:begin|declare|private|record|end\b|package\b(?!.*\bnew\b)|.*\bis\s*$)",
    re.IGNORECASE,
)

GHOST_SYMBOL_PATTERN: Final[re.Pattern[str]] = re.compile(
    r"_*___ghost_[A-Za-z0-9_]*",
)

_GNAT_IGNORE_REP_RE: Final[re.Pattern[str]] = re.compile(
    r"""(?:^|["'\s,])(-gnatI)(?=["'\s,]|$)""",
)
_GNAT_EXTENSIONS_RE: Final[re.Pattern[str]] = re.compile(
    r"""(?:^|["'\s,])(-gnatX0?)(?=["'\s,]|$)""",
)
_PRAGMA_EXTENSIONS_RE: Final[re.Pattern[str]] = re.compile(
    r"\bpragma\s+Extensions_Allowed\s*\(\s*(?:On|All_Extensions|All)\s*\)",
    re.IGNORECASE,
)
_GLOBAL_CONFIG_PRAGMAS_RE: Final[re.Pattern[str]] = re.compile(
    r"\bGlobal_Configuration_Pragmas\b",
    re.IGNORECASE,
)
_LOCAL_CONFIG_PRAGMAS_RE: Final[re.Pattern[str]] = re.compile(
    r"\bLocal_Configuration_Pragmas\b",
    re.IGNORECASE,
)
_GNAT_ADA2022_SWITCH_RE: Final[re.Pattern[str]] = re.compile(
    r"""(?:^|["'\s,])(-gnat2022|-gnat22)(?=["'\s,]|$)""",
    re.IGNORECASE,
)
_HARDCODED_HOME_RE: Final[re.Pattern[str]] = re.compile(
    r"(?<![A-Za-z0-9_])/(?:Users|home)/[A-Za-z0-9._-]+",
)

_ESCAPE_HATCH_PATTERNS: Final[tuple[tuple[str, re.Pattern[str], bool], ...]] = (
    (
        "Unchecked_Conversion",
        re.compile(r"\b(?:Ada\.)?Unchecked_Conversion\b", re.IGNORECASE),
        True,
    ),
    (
        "Unchecked_Deallocation",
        re.compile(r"\b(?:Ada\.)?Unchecked_Deallocation\b", re.IGNORECASE),
        True,
    ),
    (
        "Unchecked_Deallocate_Subpool",
        re.compile(r"\b(?:Ada\.)?Unchecked_Deallocate_Subpool\b", re.IGNORECASE),
        True,
    ),
    (
        "Address_To_Access_Conversions",
        re.compile(r"\b(?:System\.)?Address_To_Access_Conversions\b", re.IGNORECASE),
        True,
    ),
    (
        "Unchecked_Access",
        re.compile(r"'Unchecked_Access\b", re.IGNORECASE),
        False,
    ),
    (
        "Unrestricted_Access",
        re.compile(r"'Unrestricted_Access\b", re.IGNORECASE),
        False,
    ),
    (
        "Address_Overlay",
        re.compile(
            r"\bfor\s+[A-Za-z0-9_.]+\s*'Address\s+use\b|(?<!')\bAddress\s*=>",
            re.IGNORECASE,
        ),
        False,
    ),
    (
        "Import_Binding",
        re.compile(
            r"(?<!')\bImport\s*=>\s*True\b|\bpragma\s+Import\s*\(",
            re.IGNORECASE,
        ),
        False,
    ),
    (
        "Pragma_Suppress",
        re.compile(r"\bpragma\s+Suppress\s*\(", re.IGNORECASE),
        False,
    ),
    (
        "Pragma_Warnings_Off",
        re.compile(
            r"\bpragma\s+Warnings\s*\(\s*(?:[A-Za-z0-9_]+\s*,\s*)?Off\b",
            re.IGNORECASE,
        ),
        False,
    ),
)

_CONVENTION_CPP_RE: Final[re.Pattern[str]] = re.compile(
    r"\bConvention\s*=>\s*CPP\b|\bfor\s+[A-Za-z0-9_.]+\s*'Convention\s+use\s+CPP\b",
    re.IGNORECASE,
)
_ADA_RECORD_DECL_RE: Final[re.Pattern[str]] = re.compile(
    r"\btype\s+(?P<name>[A-Za-z][A-Za-z0-9_]*)"
    r"(?:\s*\([^)]*\))?\s+is\s+"
    r"(?:new\s+[A-Za-z0-9_.]+\s+with\s+)?"
    r"(?:(?:abstract|tagged|limited)\s+)*"
    r"(?:null\s+record\b|record\b(?P<body>.*?)end\s+record\b(?:\s+[A-Za-z][A-Za-z0-9_]*)?)"
    r"(?P<aspects>[^;]*);",
    re.IGNORECASE | re.DOTALL,
)
_ASPECT_CONVENTION_C_RE: Final[re.Pattern[str]] = re.compile(
    r"\bConvention\s*=>\s*C(?:_Pass_By_Copy)?\b",
    re.IGNORECASE,
)
_ASPECT_EXPLICIT_SIZE_RE: Final[re.Pattern[str]] = re.compile(
    r"\b(?:Object_)?Size\s*=>",
    re.IGNORECASE,
)
_GNAT_JSON_MARKER_KEYS: Final[frozenset[str]] = frozenset({
    "Alignment",
    "Convention",
    "Object_Size",
    "Size",
    "Value_Size",
    "formal",
    "location",
    "mechanism",
    "record",
})
_SU_LOC_RE: Final[re.Pattern[str]] = re.compile(
    r"^(?P<file>.+?):(?P<line>\d+):(?:\d+:)?(?P<symbol>[^:]+)$",
)


@dataclass(slots=True, frozen=True, kw_only=True)
class SplitAdaUnit:
    """Pre-split Ada or GPR file separating active code from ``--`` comments."""

    path: Path
    rel_path: str
    code_lines: list[str]
    comment_lines: list[str]
    clean_code: str


@dataclass(slots=True, frozen=True, kw_only=True)
class WarningSuppressionSpan:
    """Justified ``pragma Warnings (GNATprove, Off, ...)`` source span."""

    file_name: str
    rel_file: str
    start_line: int
    end_line: int
    pattern: str


@dataclass(slots=True, frozen=True, kw_only=True)
class CRecordSpec:
    """Discovered ``Convention => C`` Ada record declaration."""

    name: str
    rel_file: str
    line: int
    has_explicit_size: bool


def _is_exact_int(value: object) -> TypeGuard[int]:
    """Return True when ``value`` is a genuine ``int`` excluding ``bool``.

    Args:
        value: Parsed JSON value to test.

    Returns:
        True if ``value`` is an integer and not a boolean.
    """
    return not isinstance(value, bool) and isinstance(value, int)


def _split_ada_line(line: str) -> tuple[str, str]:
    """Split a single Ada/GPR source line into active code and ``--`` comment text.

    Args:
        line: Source line without trailing newline.

    Returns:
        Tuple ``(code_without_comment, stripped_comment)``.
    """
    in_string = False
    idx = 0
    length = len(line)
    while idx < length:
        ch = line[idx]
        if ch == '"':
            in_string = not in_string
            idx += 1
            continue
        if not in_string and line[idx : idx + 2] == "--":
            return (line[:idx], line[idx + 2 :].strip())
        idx += 1
    return (line, "")


def _load_split_unit(path: Path, root: Path) -> SplitAdaUnit:
    """Read and split an Ada, GPR, or ADC file into code and comment lines.

    Args:
        path: File path to load.
        root: Repository root path.

    Returns:
        Populated ``SplitAdaUnit`` value object.
    """
    raw_lines = path.read_text(encoding="utf-8").splitlines()
    pairs = [_split_ada_line(line) for line in raw_lines]
    code_lines = [pair[0] for pair in pairs]
    comment_lines = [pair[1] for pair in pairs]
    rel_str = (
        path.relative_to(root).as_posix()
        if path.is_relative_to(root)
        else path.as_posix()
    )
    return SplitAdaUnit(
        path=path,
        rel_path=rel_str,
        code_lines=code_lines,
        comment_lines=comment_lines,
        clean_code="\n".join(code_lines),
    )


def _extract_balanced_parens(text: str, open_paren_idx: int) -> tuple[str, int] | None:
    """Extract balanced parenthesized text while respecting Ada double-quoted strings.

    Args:
        text: Comment-stripped Ada source text.
        open_paren_idx: Index of opening ``(`` in ``text``.

    Returns:
        Tuple ``(inner_text, end_index_after_close_paren)`` or ``None`` if unbalanced.
    """
    depth = 0
    in_string = False
    for idx in range(open_paren_idx, len(text)):
        ch = text[idx]
        if ch == '"':
            in_string = not in_string
        elif not in_string:
            if ch == "(":
                depth += 1
            elif ch == ")":
                depth -= 1
                if depth == 0:
                    return (text[open_paren_idx + 1 : idx], idx + 1)
    return None


def _split_top_level_args(arg_text: str) -> list[str]:
    """Split comma-separated pragma arguments respecting quotes and nested parens.

    Args:
        arg_text: Inner text inside ``pragma Name (...)``.

    Returns:
        List of trimmed top-level pragma argument strings.
    """
    args: list[str] = []
    current: list[str] = []
    depth = 0
    in_string = False
    for ch in arg_text:
        if ch == '"':
            in_string = not in_string
            current.append(ch)
        elif not in_string and ch == "(":
            depth += 1
            current.append(ch)
        elif not in_string and ch == ")":
            depth = max(0, depth - 1)
            current.append(ch)
        elif not in_string and depth == 0 and ch == ",":
            args.append("".join(current).strip())
            current.clear()
        else:
            current.append(ch)
    tail = "".join(current).strip()
    if tail:
        args.append(tail)
    return args


def _extract_ada_string_value(expr: str) -> str:
    """Extract concatenated string literal text from an Ada pragma argument.

    Args:
        expr: Raw pragma argument expression (with optional ``Reason =>`` prefix).

    Returns:
        Extracted unquoted rationale string.
    """
    cleaned = expr.strip()
    if "=>" in cleaned:
        _, cleaned = cleaned.split("=>", 1)
        cleaned = cleaned.strip()
    literals = [
        m.group(1).replace('""', '"') for m in _ADA_STRING_LITERAL_RE.finditer(cleaned)
    ]
    if literals:
        return "".join(literals).strip()
    return cleaned.strip('"').strip()


def _update_backward_paren_depth(code_line: str, paren_depth: int) -> int:
    """Update parenthesis nesting depth while scanning an Ada code line right-to-left.

    Args:
        code_line: Comment-stripped Ada source line.
        paren_depth: Current right-to-left parenthesis depth.

    Returns:
        Updated parenthesis depth at the start of ``code_line``.
    """
    in_string = False
    for ch in reversed(code_line):
        if ch == '"':
            in_string = not in_string
        elif not in_string:
            if ch == ")":
                paren_depth += 1
            elif ch == "(":
                paren_depth = max(0, paren_depth - 1)
    return paren_depth


def _resolve_declaration_header_line(start_line: int, code_lines: Sequence[str]) -> int:
    """Step back across multi-line declaration lines until ``;`` outside parens or boundary.

    Args:
        start_line: 1-based line where a matched aspect/construct begins.
        code_lines: 0-indexed comment-stripped code lines.

    Returns:
        1-based start line of the enclosing Ada declaration or statement.
    """
    header_line = start_line
    steps = 0
    paren_depth = 0
    while header_line > 1 and steps < _DECL_STEPBACK_LIMIT:
        prev_code = code_lines[header_line - 2].strip()
        if not prev_code:
            break
        if paren_depth == 0 and (
            prev_code.endswith(";") or _BLOCK_BOUNDARY_RE.match(prev_code) is not None
        ):
            break
        paren_depth = _update_backward_paren_depth(prev_code, paren_depth)
        header_line -= 1
        steps += 1
    return header_line


def _find_comment_near_lines(
    anchor_line: int,
    end_line: int,
    code_lines: Sequence[str],
    comment_lines: Sequence[str],
    *,
    require_safety_prefix: bool,
) -> str:
    """Locate a justification comment inline or within 3 lines above ``anchor_line``.

    Args:
        anchor_line: 1-based start line to inspect above.
        end_line: 1-based end line of construct for inline comments.
        code_lines: 0-indexed comment-stripped code lines.
        comment_lines: 0-indexed stripped comment lines.
        require_safety_prefix: Require ``--  SAFETY: <rationale>`` prefix when True.

    Returns:
        Extracted justification text, or ``""`` when absent.
    """
    for line_no in range(anchor_line, min(end_line, len(comment_lines)) + 1):
        inline_comment = comment_lines[line_no - 1]
        if not inline_comment:
            continue
        if not require_safety_prefix:
            return inline_comment
        match = _SAFETY_PREFIX_RE.match(inline_comment)
        if match is not None:
            return f"SAFETY: {match.group('reason').strip()}"

    block: list[tuple[int, str]] = []
    min_idx = max(0, anchor_line - 1 - _BLOCK_COMMENT_WINDOW)
    idx = anchor_line - 2
    while idx >= min_idx:
        if not code_lines[idx].strip() and comment_lines[idx]:
            block.append(((anchor_line - 1) - idx, comment_lines[idx]))
            idx -= 1
            continue
        break

    if not block:
        return ""

    block.reverse()
    if not require_safety_prefix:
        near = [text for dist, text in block if dist <= _DIRECT_COMMENT_WINDOW and text]
        return " ".join(near) if near else block[0][1]

    for pos, (dist, text) in enumerate(block):
        match = _SAFETY_PREFIX_RE.match(text)
        if match is None:
            continue
        if dist > _DIRECT_COMMENT_WINDOW and pos != 0:
            continue
        reason = match.group("reason").strip()
        if reason:
            return f"SAFETY: {reason}"
    return ""


def _find_justification(
    *,
    start_line: int,
    end_line: int,
    code_lines: Sequence[str],
    comment_lines: Sequence[str],
    require_safety_prefix: bool,
) -> str:
    """Check both the construct line and its enclosing declaration header for rationale.

    Args:
        start_line: 1-based line of matched construct.
        end_line: 1-based end line of matched construct.
        code_lines: 0-indexed comment-stripped code lines.
        comment_lines: 0-indexed stripped comment lines.
        require_safety_prefix: Require ``SAFETY:`` prefix when True.

    Returns:
        Non-empty rationale string if justified, otherwise ``""``.
    """
    direct = _find_comment_near_lines(
        start_line,
        end_line,
        code_lines,
        comment_lines,
        require_safety_prefix=require_safety_prefix,
    )
    if direct:
        return direct
    decl_header = _resolve_declaration_header_line(start_line, code_lines)
    if decl_header < start_line:
        return _find_comment_near_lines(
            decl_header,
            start_line,
            code_lines,
            comment_lines,
            require_safety_prefix=require_safety_prefix,
        )
    return ""


def _check_pragmas_and_waivers(
    unit: SplitAdaUnit,
    *,
    unit_has_valid_attr: bool,
    require_spark_mode: bool,
    forbid_spec_off: bool,
) -> list[str]:
    """Audit Ada_2022, SPARK_Mode, Annotate, Assume, and Potentially_Invalid in one unit.

    Args:
        unit: Pre-split Ada source unit.
        unit_has_valid_attr: Whether the unit spec or body invokes ``'Valid``/``'Valid_Scalars``.
        require_spark_mode: Require explicit ``SPARK_Mode`` in the unit.
        forbid_spec_off: Forbid ``SPARK_Mode => Off`` in ``.ads`` specifications.

    Returns:
        List of violation messages for ``unit``.
    """
    violations: list[str] = []
    if _PRAGMA_ADA2022_RE.search(unit.clean_code) is None:
        violations.append(
            f'{unit.rel_path}: Missing explicit "pragma Ada_2022;" header.'
        )

    has_on = SPARK_MODE_ON_PATTERN.search(unit.clean_code) is not None
    off_matches = list(SPARK_MODE_OFF_PATTERN.finditer(unit.clean_code))
    has_off = bool(off_matches)

    if require_spark_mode and not has_on and not has_off:
        violations.append(
            f"{unit.rel_path}: Missing explicit SPARK_Mode aspect or pragma."
        )
    if forbid_spec_off and unit.path.suffix.lower() == ".ads" and has_off:
        violations.append(
            f"{unit.rel_path}: Package specifications (.ads) must have SPARK_Mode => On; "
            "isolate SPARK_Mode => Off strictly to thin FFI package bodies (.adb)."
        )

    for match in off_matches:
        line_no = unit.clean_code.count("\n", 0, match.start()) + 1
        end_no = unit.clean_code.count("\n", 0, match.end()) + 1
        if not _find_justification(
            start_line=line_no,
            end_line=end_no,
            code_lines=unit.code_lines,
            comment_lines=unit.comment_lines,
            require_safety_prefix=False,
        ):
            violations.append(
                f"{unit.rel_path}:{line_no}: SPARK_Mode => Off requires an inline or "
                "3-line preceding rationale comment."
            )

    for match in _PRAGMA_ASSUME_START_RE.finditer(unit.clean_code):
        extracted = _extract_balanced_parens(unit.clean_code, match.end() - 1)
        end_idx = extracted[1] if extracted is not None else match.end()
        line_no = unit.clean_code.count("\n", 0, match.start()) + 1
        end_no = unit.clean_code.count("\n", 0, end_idx) + 1
        if not _find_justification(
            start_line=line_no,
            end_line=end_no,
            code_lines=unit.code_lines,
            comment_lines=unit.comment_lines,
            require_safety_prefix=False,
        ):
            violations.append(
                f"{unit.rel_path}:{line_no}: pragma Assume requires an explicit 3-line "
                "soundness rationale comment."
            )

    violations.extend(_check_annotate_and_validity(unit, unit_has_valid_attr))
    return violations


def _check_annotate_and_validity(
    unit: SplitAdaUnit,
    unit_has_valid_attr: bool,
) -> list[str]:
    """Audit ``pragma Annotate`` waivers and ``Potentially_Invalid`` contracts in ``unit``.

    Args:
        unit: Pre-split Ada source unit.
        unit_has_valid_attr: Whether the unit spec or body invokes ``'Valid``/``'Valid_Scalars``.

    Returns:
        List of violation strings.
    """
    violations: list[str] = []
    for match in _PRAGMA_ANNOTATE_START_RE.finditer(unit.clean_code):
        extracted = _extract_balanced_parens(unit.clean_code, match.end() - 1)
        line_no = unit.clean_code.count("\n", 0, match.start()) + 1
        if extracted is None:
            violations.append(
                f"{unit.rel_path}:{line_no}: Unbalanced parentheses in pragma Annotate."
            )
            continue
        args = _split_top_level_args(extracted[0])
        if len(args) < _ANNOTATE_MIN_ARGS or args[0].lower() != "gnatprove":
            continue
        category = args[1].lower()
        if category in {"false_positive", "intentional"} and (
            len(args) < _ANNOTATE_REQUIRED_ARGS
            or not _extract_ada_string_value(args[3])
        ):
            violations.append(
                f"{unit.rel_path}:{line_no}: pragma Annotate (GNATprove, {args[1]}, ...) "
                "must include a non-empty 4th safety justification string argument."
            )

    for match in _POTENTIALLY_INVALID_RE.finditer(unit.clean_code):
        line_no = unit.clean_code.count("\n", 0, match.start()) + 1
        if not unit_has_valid_attr:
            violations.append(
                f"{unit.rel_path}:{line_no}: Potentially_Invalid contract lacks a "
                "corresponding 'Valid or 'Valid_Scalars check in the unit."
            )
        if not _find_justification(
            start_line=line_no,
            end_line=line_no,
            code_lines=unit.code_lines,
            comment_lines=unit.comment_lines,
            require_safety_prefix=False,
        ):
            violations.append(
                f"{unit.rel_path}:{line_no}: Potentially_Invalid requires a 3-line "
                "rationale comment above the aspect or subprogram declaration."
            )

    return violations


def _check_escape_hatches(unit: SplitAdaUnit) -> list[str]:
    """Enforce ``--  SAFETY:`` 3-line proximity across all 10 escape-hatch constructs.

    Args:
        unit: Pre-split Ada source unit.

    Returns:
        List of undocumented escape-hatch violation messages.
    """
    violations: list[str] = []
    for kind, pattern, can_be_with_clause in _ESCAPE_HATCH_PATTERNS:
        for match in pattern.finditer(unit.clean_code):
            start_line = unit.clean_code.count("\n", 0, match.start()) + 1
            end_line = unit.clean_code.count("\n", 0, match.end()) + 1
            if (
                can_be_with_clause
                and _CONTEXT_CLAUSE_RE.match(unit.code_lines[start_line - 1])
                is not None
            ):
                continue
            if not _find_justification(
                start_line=start_line,
                end_line=end_line,
                code_lines=unit.code_lines,
                comment_lines=unit.comment_lines,
                require_safety_prefix=True,
            ):
                violations.append(
                    f"{unit.rel_path}:{start_line}: Undocumented {kind} escape hatch "
                    "(add '--  SAFETY: <rationale>' within 3 preceding lines)."
                )
    return violations


def check_gpr_and_adc_hygiene(root: Path) -> list[str]:
    """Audit repository ``.gpr`` and ``.adc`` files for banned flags and missing pragmas.

    Args:
        root: Repository root directory.

    Returns:
        List of GPR/ADC hygiene violations.
    """
    violations: list[str] = []
    candidates: list[Path] = []
    for path in sorted(root.rglob("*")):
        if not path.is_file():
            continue
        rel_parts = path.relative_to(root).parts
        if any(part in _IGNORED_REPO_DIRS for part in rel_parts[:-1]):
            continue
        if path.suffix.lower() in {".gpr", ".adc"}:
            candidates.append(path)

    for path in candidates:
        unit = _load_split_unit(path, root)
        is_gpr = path.suffix.lower() == ".gpr"
        has_local_pragmas = False
        has_ada2022 = False
        for line_no, line in enumerate(unit.code_lines, start=1):
            if _GNAT_IGNORE_REP_RE.search(line) is not None:
                violations.append(
                    f"{unit.rel_path}:{line_no}: Forbidden '-gnatI' switch ignores "
                    "representation clauses; use pragma Initialize_Scalars instead."
                )
            ext_match = _GNAT_EXTENSIONS_RE.search(line)
            if ext_match is not None or _PRAGMA_EXTENSIONS_RE.search(line) is not None:
                violations.append(
                    f"{unit.rel_path}:{line_no}: Forbidden non-standard GNAT extension "
                    "switch/pragma (-gnatX/-gnatX0/Extensions_Allowed)."
                )
            if is_gpr and _GLOBAL_CONFIG_PRAGMAS_RE.search(line) is not None:
                violations.append(
                    f"{unit.rel_path}:{line_no}: Forbidden Builder'Global_Configuration_Pragmas; "
                    "use Compiler'Local_Configuration_Pragmas."
                )
            if is_gpr and _LOCAL_CONFIG_PRAGMAS_RE.search(line) is not None:
                has_local_pragmas = True
            if _GNAT_ADA2022_SWITCH_RE.search(line) is not None:
                has_ada2022 = True
            home_match = _HARDCODED_HOME_RE.search(line)
            if home_match is not None:
                violations.append(
                    f"{unit.rel_path}:{line_no}: Hardcoded home path "
                    f"'{home_match.group(0)}' breaks portability."
                )
        if is_gpr and not has_local_pragmas:
            violations.append(
                f"{unit.rel_path}: GPR project must bind Compiler'Local_Configuration_Pragmas."
            )
        if is_gpr and not has_ada2022:
            violations.append(
                f"{unit.rel_path}: GPR project must enforce '-gnat2022' in Compiler switches."
            )
    return violations


def _collect_scoped_ada_units(
    root: Path,
) -> tuple[list[SplitAdaUnit], list[SplitAdaUnit]]:
    """Load Ada source units from ``src/``, ``target/qemu-virt-aarch64/src/``, and ``tests/aunit/src/``.

    Args:
        root: Repository root directory.

    Returns:
        Tuple ``(spark_units, aunit_units)``.
    """
    spark_paths: list[Path] = []
    src_dir = root / "src"
    if src_dir.is_dir():
        spark_paths.extend(sorted([*src_dir.rglob("*.ads"), *src_dir.rglob("*.adb")]))
    qemu_src_dir = root / "target" / "qemu-virt-aarch64" / "src"
    if qemu_src_dir.is_dir():
        spark_paths.extend(
            sorted([*qemu_src_dir.rglob("*.ads"), *qemu_src_dir.rglob("*.adb")])
        )

    aunit_paths: list[Path] = []
    aunit_src_dir = root / "tests" / "aunit" / "src"
    if aunit_src_dir.is_dir():
        aunit_paths.extend(
            sorted([*aunit_src_dir.rglob("*.ads"), *aunit_src_dir.rglob("*.adb")])
        )

    return (
        [_load_split_unit(p, root) for p in spark_paths],
        [_load_split_unit(p, root) for p in aunit_paths],
    )


def check_ada_sources(root: Path) -> list[str]:
    """Inspect Ada units, escape hatches, and GPR/ADC files for SPARK & Ada 2022 compliance.

    Args:
        root: Repository root directory.

    Returns:
        List of violation messages.
    """
    src_dir = root / "src"
    if not src_dir.is_dir():
        return [f"Missing src/ directory at {src_dir}"]

    spark_units, aunit_units = _collect_scoped_ada_units(root)
    if not spark_units:
        return ["No Ada (.ads/.adb) source files found in src/"]

    all_units = [*spark_units, *aunit_units]
    code_by_path = {u.path.resolve(): u.clean_code for u in all_units}

    def _has_valid_in_pair(unit: SplitAdaUnit) -> bool:
        resolved = unit.path.resolve()
        if _VALID_ATTR_RE.search(code_by_path.get(resolved, "")) is not None:
            return True
        sibling = resolved.with_suffix(
            ".adb" if resolved.suffix.lower() == ".ads" else ".ads"
        )
        return _VALID_ATTR_RE.search(code_by_path.get(sibling, "")) is not None

    violations: list[str] = []
    for unit in spark_units:
        is_src_unit = unit.rel_path.startswith("src/")
        violations.extend(
            _check_pragmas_and_waivers(
                unit,
                unit_has_valid_attr=_has_valid_in_pair(unit),
                require_spark_mode=True,
                forbid_spec_off=is_src_unit,
            )
        )
        violations.extend(_check_escape_hatches(unit))

    for unit in aunit_units:
        violations.extend(
            _check_pragmas_and_waivers(
                unit,
                unit_has_valid_attr=_has_valid_in_pair(unit),
                require_spark_mode=False,
                forbid_spec_off=False,
            )
        )
        violations.extend(_check_escape_hatches(unit))

    violations.extend(check_gpr_and_adc_hygiene(root))
    return violations


def _discover_gnatprove_files(root: Path, filename: str) -> list[Path]:
    """Discover ``**/gnatprove/<filename>`` across ``obj/``, ``build/``, and QEMU target dirs.

    Args:
        root: Repository root directory.
        filename: Target report filename (``gnatprove.out`` or ``gnatprove.sarif``).

    Returns:
        Sorted deduplicated list of discovered report paths.
    """
    discovered: set[Path] = set()
    search_roots = [
        root / "obj",
        root / "target" / "qemu-virt-aarch64" / "obj",
    ]
    build_dir = root / "build"
    if build_dir.is_dir():
        search_roots.extend(build_dir.glob("*/spark/obj"))
        search_roots.extend(build_dir.glob("*/qemu/obj"))
        search_roots.extend(build_dir.glob("*/obj"))

    for cand_root in search_roots:
        if not cand_root.is_dir():
            continue
        for match in cand_root.rglob(f"gnatprove/{filename}"):
            if match.is_file():
                discovered.add(match.resolve())

    return sorted(discovered)


def _collect_warning_suppressions(root: Path) -> list[WarningSuppressionSpan]:
    """Collect justified ``pragma Warnings (GNATprove, Off, ...)`` spans in SPARK sources.

    Args:
        root: Repository root directory.

    Returns:
        List of justified warning suppression spans.
    """
    spark_units, _ = _collect_scoped_ada_units(root)
    spans: list[WarningSuppressionSpan] = []
    for unit in spark_units:
        total_lines = max(1, len(unit.code_lines))
        active_offs: dict[str, int] = {}
        for match in _PRAGMA_WARNINGS_START_RE.finditer(unit.clean_code):
            extracted = _extract_balanced_parens(unit.clean_code, match.end() - 1)
            if extracted is None:
                continue
            args = _split_top_level_args(extracted[0])
            if len(args) < _WARNINGS_MIN_ARGS or args[0].lower() != "gnatprove":
                continue
            mode = args[1].lower()
            pattern = _extract_ada_string_value(args[2])
            if not pattern:
                continue
            start_line = unit.clean_code.count("\n", 0, match.start()) + 1
            end_line = unit.clean_code.count("\n", 0, extracted[1]) + 1
            if mode == "off":
                reason_arg = (
                    _extract_ada_string_value(args[3])
                    if len(args) >= _ANNOTATE_REQUIRED_ARGS
                    else ""
                )
                comment = _find_justification(
                    start_line=start_line,
                    end_line=end_line,
                    code_lines=unit.code_lines,
                    comment_lines=unit.comment_lines,
                    require_safety_prefix=False,
                )
                if reason_arg or comment:
                    active_offs.setdefault(pattern, start_line)
            elif mode == "on" and pattern in active_offs:
                spans.append(
                    WarningSuppressionSpan(
                        file_name=unit.path.name,
                        rel_file=unit.rel_path,
                        start_line=active_offs.pop(pattern),
                        end_line=end_line,
                        pattern=pattern,
                    )
                )
        spans.extend(
            WarningSuppressionSpan(
                file_name=unit.path.name,
                rel_file=unit.rel_path,
                start_line=off_line,
                end_line=total_lines,
                pattern=pat,
            )
            for pat, off_line in active_offs.items()
        )
    return spans


def _format_sarif_msg(msg_obj: object, *, quote_args: bool = False) -> str:
    """Expand SARIF message text and positional ``{N}`` argument placeholders.

    Args:
        msg_obj: Raw ``result["message"]`` dictionary or string.
        quote_args: Quote positional arguments for GNATprove pattern matching.

    Returns:
        Formatted diagnostic message string.
    """
    if isinstance(msg_obj, str):
        return msg_obj.strip()
    if not isinstance(msg_obj, dict):
        return ""
    msg_dict = cast("dict[str, object]", msg_obj)
    raw_text = str(msg_dict.get("text", "")).strip()
    raw_args = msg_dict.get("arguments")
    if not isinstance(raw_args, list) or not raw_args:
        return raw_text
    arg_list = cast("list[object]", raw_args)

    def _sub(match: re.Match[str]) -> str:
        idx = int(match.group(1))
        if 0 <= idx < len(arg_list):
            val = str(arg_list[idx])
            return f'"{val}"' if quote_args else val
        return match.group(0)

    return _PLACEHOLDER_INDEX_RE.sub(_sub, raw_text)


def _extract_sarif_loc(res_dict: dict[str, object]) -> tuple[str, int]:
    """Extract ``(uri, start_line)`` from a SARIF result entry.

    Args:
        res_dict: Parsed SARIF result dictionary.

    Returns:
        Tuple ``(file_uri, start_line)``.
    """
    locs = res_dict.get("locations")
    if not isinstance(locs, list) or not locs:
        return ("", 0)
    first = cast("list[object]", locs)[0]
    if not isinstance(first, dict):
        return ("", 0)
    phys = cast("dict[str, object]", first).get("physicalLocation")
    if not isinstance(phys, dict):
        return ("", 0)
    phys_dict = cast("dict[str, object]", phys)
    art = phys_dict.get("artifactLocation")
    reg = phys_dict.get("region")
    uri = (
        str(cast("dict[str, object]", art).get("uri", "")).strip()
        if isinstance(art, dict)
        else ""
    )
    start_val = (
        cast("dict[str, object]", reg).get("startLine", 0)
        if isinstance(reg, dict)
        else 0
    )
    line = start_val if _is_exact_int(start_val) else 0
    return (uri, line)


def _is_sarif_result_suppressed(
    res_dict: dict[str, object],
    suppressions: Sequence[WarningSuppressionSpan] = (),
) -> bool:
    """Return True when a SARIF warning carries a valid SARIF or source suppression.

    Args:
        res_dict: Parsed SARIF result dictionary.
        suppressions: Justified source ``pragma Warnings (GNATprove, Off, ...)`` spans.

    Returns:
        True if suppressed without rejection.
    """
    suppressions_obj = res_dict.get("suppressions")
    if isinstance(suppressions_obj, list) and suppressions_obj:
        rejected = any(
            isinstance(item, dict)
            and str(cast("dict[str, object]", item).get("status", "")).lower()
            == "rejected"
            for item in cast("list[object]", suppressions_obj)
        )
        if not rejected:
            return True

    if not suppressions:
        return False
    file_uri, line_no = _extract_sarif_loc(res_dict)
    raw_msg = res_dict.get("message")
    msg_text = _format_sarif_msg(raw_msg)
    quoted_msg = _format_sarif_msg(raw_msg, quote_args=True)
    uri_name = Path(file_uri).name if file_uri else ""
    for span in suppressions:
        if (
            file_uri not in {span.rel_file, span.file_name}
            and uri_name != span.file_name
        ):
            continue
        if not (span.start_line <= line_no <= span.end_line):
            continue
        if fnmatch.fnmatchcase(msg_text, span.pattern) or fnmatch.fnmatchcase(
            quoted_msg,
            span.pattern,
        ):
            return True
    return False


def parse_sarif_unproved_checks(
    sarif_path: Path,
    root: Path,
    suppressions: Sequence[WarningSuppressionSpan] = (),
) -> list[str]:
    """Parse a GNATprove SARIF v2.1.0 report for unproved checks or errors.

    Args:
        sarif_path: Path to ``gnatprove.sarif``.
        root: Repository root directory for relative diagnostic formatting.
        suppressions: Justified source warning suppression spans.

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
        results_obj = cast("dict[str, object]", run_item).get("results", [])
        if not isinstance(results_obj, list):
            continue
        for res_item in cast("list[object]", results_obj):
            if not isinstance(res_item, dict):
                continue
            res_dict = cast("dict[str, object]", res_item)
            kind = str(res_dict.get("kind", "")).lower()
            level = str(res_dict.get("level", "")).lower()
            msg_text = _format_sarif_msg(res_dict.get("message"))
            rule_id = str(res_dict.get("ruleId", "check"))

            if (
                kind != "fail"
                and level != "error"
                and _is_sarif_result_suppressed(res_dict, suppressions)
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

    suppressions = _collect_warning_suppressions(root)
    sarif_reports = _discover_gnatprove_files(root, "gnatprove.sarif")
    for sarif in sarif_reports:
        violations.extend(parse_sarif_unproved_checks(sarif, root, suppressions))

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
    """Verify zero ``___ghost_*`` / ``____ghost_*`` symbols leak into compiled binaries.

    Args:
        root: Repository root directory.

    Returns:
        List of violation messages if any 3+ underscore ghost symbols appear in ``nm`` output.
    """
    archives: set[Path] = set()
    for direct_rel in (
        Path("lib") / "libaegis_spark.a",
        Path("bin") / "aegis_spark_qemu.elf",
    ):
        cand_direct = root / direct_rel
        if cand_direct.is_file():
            archives.add(cand_direct.resolve())

    build_dir = root / "build"
    if build_dir.is_dir():
        for pattern in (
            "*/lib/libaegis_spark.a",
            "*/spark/lib/libaegis_spark.a",
            "*/qemu/bin/aegis_spark_qemu.elf",
        ):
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


def _discover_su_and_rep_json_files(root: Path) -> tuple[list[Path], list[Path]]:
    """Discover compiled ``*.su`` and ``-gnatR2jms`` ``*.json`` files excluding ``rts/``.

    Args:
        root: Repository root directory.

    Returns:
        Tuple ``(su_files, rep_json_files)``.
    """
    obj_roots: list[Path] = [
        root / "obj",
        root / "target" / "qemu-virt-aarch64" / "obj",
    ]
    build_dir = root / "build"
    if build_dir.is_dir():
        obj_roots.extend(build_dir.glob("*/spark/obj"))
        obj_roots.extend(build_dir.glob("*/qemu/obj"))
        obj_roots.extend(build_dir.glob("*/obj"))

    su_files: set[Path] = set()
    json_files: set[Path] = set()
    skipped_parts = {"rts", "gnatprove", "stage", "CMakeFiles"}
    for obj_root in obj_roots:
        if not obj_root.is_dir():
            continue
        for item in sorted(obj_root.rglob("*")):
            if not item.is_file():
                continue
            rel_parts = item.relative_to(obj_root).parts
            if any(part in skipped_parts for part in rel_parts[:-1]):
                continue
            if item.suffix.lower() == ".su":
                su_files.add(item.resolve())
            elif item.suffix.lower() == ".json":
                json_files.add(item.resolve())

    return (sorted(su_files), sorted(json_files))


def _check_su_artifacts(su_files: Sequence[Path], root: Path) -> list[str]:
    """Audit GNAT ``*.su`` stack-usage artifacts for hot-path and AUnit stack bounds.

    Args:
        su_files: Discovered ``*.su`` artifact paths.
        root: Repository root directory.

    Returns:
        List of stack-usage violation messages.
    """
    violations: list[str] = []
    sanitizer_parts = {"asan_ubsan", "tsan", "coverage"}
    for su_path in su_files:
        rel_su = su_path.relative_to(root) if su_path.is_relative_to(root) else su_path
        is_aunit_dir = "aunit" in su_path.parts
        is_sanitized = any(part in sanitizer_parts for part in su_path.parts)
        for raw_line in su_path.read_text(encoding="utf-8").splitlines():
            stripped = raw_line.strip()
            if not stripped:
                continue
            parts = (
                [p.strip() for p in stripped.split("\t")]
                if "\t" in stripped
                else stripped.rsplit(None, 2)
            )
            if len(parts) != _SU_FIELD_COUNT:
                continue
            try:
                frame_bytes = int(parts[1])
            except ValueError:
                continue
            qualifier = parts[2].lower()
            loc_match = _SU_LOC_RE.match(parts[0])
            src_file = loc_match.group("file").strip() if loc_match else ""
            if src_file and not src_file.startswith("<"):
                src_path = Path(src_file)
                if src_path.is_absolute() and not src_path.resolve().is_relative_to(
                    root
                ):
                    continue
            is_aunit_frame = is_aunit_dir or "tests/aunit" in src_file.replace(
                "\\", "/"
            )
            if "unbounded" in {tok.strip() for tok in qualifier.split(",")}:
                violations.append(
                    f"{rel_su}: {parts[0]} has unbounded stack qualifier '{qualifier}'."
                )
            elif not is_aunit_frame and not is_sanitized and qualifier != "static":
                violations.append(
                    f"{rel_su}: {parts[0]} has non-static stack qualifier "
                    f"'{qualifier}' on SPARK hot path."
                )
            limit = (
                _AUNIT_STACK_LIMIT
                if (is_aunit_frame or is_sanitized)
                else _HOT_PATH_STACK_LIMIT
            )
            if frame_bytes > limit:
                violations.append(
                    f"{rel_su}: {parts[0]} stack frame {frame_bytes} B exceeds {limit} B limit."
                )
    return violations


def _collect_c_records(
    units: Sequence[SplitAdaUnit],
) -> tuple[list[CRecordSpec], list[str]]:
    """Collect ``Convention => C`` records and check for unjustified ``Convention => CPP``.

    Args:
        units: Pre-split Ada source units.

    Returns:
        Tuple ``(c_records, violations)``.
    """
    violations: list[str] = []
    c_records: list[CRecordSpec] = []
    for unit in units:
        for cpp_match in _CONVENTION_CPP_RE.finditer(unit.clean_code):
            line_no = unit.clean_code.count("\n", 0, cpp_match.start()) + 1
            end_no = unit.clean_code.count("\n", 0, cpp_match.end()) + 1
            if not _find_justification(
                start_line=line_no,
                end_line=end_no,
                code_lines=unit.code_lines,
                comment_lines=unit.comment_lines,
                require_safety_prefix=True,
            ):
                violations.append(
                    f"{unit.rel_path}:{line_no}: Unjustified Convention => CPP "
                    "(prefer Convention => C or add '--  SAFETY:')."
                )
        for rec_match in _ADA_RECORD_DECL_RE.finditer(unit.clean_code):
            rec_name = rec_match.group("name")
            aspects = rec_match.group("aspects") or ""
            escaped = re.escape(rec_name)
            is_c = (
                _ASPECT_CONVENTION_C_RE.search(aspects) is not None
                or re.search(
                    rf"\bfor\s+{escaped}\s*'Convention\s+use\s+C(?:_Pass_By_Copy)?\b",
                    unit.clean_code,
                    re.IGNORECASE,
                )
                is not None
            )
            if not is_c:
                continue
            has_size = (
                _ASPECT_EXPLICIT_SIZE_RE.search(aspects) is not None
                or re.search(
                    rf"\bfor\s+{escaped}\s*'(?:Object_)?Size\s+use\b",
                    unit.clean_code,
                    re.IGNORECASE,
                )
                is not None
            )
            line_no = unit.clean_code.count("\n", 0, rec_match.start()) + 1
            if not has_size:
                violations.append(
                    f"{unit.rel_path}:{line_no}: Convention => C record '{rec_name}' "
                    "must declare an explicit Size or Object_Size."
                )
            c_records.append(
                CRecordSpec(
                    name=rec_name,
                    rel_file=unit.rel_path,
                    line=line_no,
                    has_explicit_size=has_size,
                )
            )
    return (c_records, violations)


def _decode_rep_json(raw_text: str) -> list[dict[str, object]]:
    """Decode ``-gnatR2jms`` representation JSON entities from a ``*.json`` file.

    Args:
        raw_text: Raw UTF-8 text of a candidate JSON file.

    Returns:
        List of ``-gnatR2jms`` entity dictionaries.
    """
    decoder = json.JSONDecoder()
    entries: list[dict[str, object]] = []
    idx = 0
    length = len(raw_text)
    while idx < length:
        while idx < length and raw_text[idx].isspace():
            idx += 1
        if idx >= length:
            break
        try:
            parsed, next_idx = decoder.raw_decode(raw_text, idx)
        except json.JSONDecodeError:
            break
        idx = next_idx
        items = cast("list[object]", parsed) if isinstance(parsed, list) else [parsed]
        for item in items:
            if not isinstance(item, dict):
                continue
            item_dict = cast("dict[str, object]", item)
            if isinstance(item_dict.get("name"), str) and any(
                key in item_dict for key in _GNAT_JSON_MARKER_KEYS
            ):
                entries.append(item_dict)
    return entries


def _check_rep_entry_gaps(
    entry: dict[str, object],
    c_records_by_lower: dict[str, CRecordSpec],
    seen: set[tuple[str, str]],
) -> list[str]:
    """Verify zero unnamed bit-padding holes in a ``-gnatR2jms`` ``Convention => C`` record.

    Args:
        entry: Parsed ``-gnatR2jms`` entity dictionary.
        c_records_by_lower: Mapping from lowercased record name to ``CRecordSpec``.
        seen: Deduplication set of ``(record_name_lower, file_label)``.

    Returns:
        List of bit-layout ABI violation strings.
    """
    raw_fields = entry.get("record")
    if not isinstance(raw_fields, list):
        return []
    rec_name = str(entry.get("name", "")).strip()
    simple_lower = rec_name.rsplit(".", 1)[-1].lower()
    src_spec = c_records_by_lower.get(simple_lower)
    raw_conv = str(entry.get("Convention", entry.get("convention", ""))).strip().upper()
    if raw_conv not in {"C", "C_PASS_BY_COPY"} and src_spec is None:
        return []

    raw_loc = str(entry.get("location", ""))
    loc_parts = raw_loc.split(":")
    file_label = (
        src_spec.rel_file
        if src_spec is not None
        else (loc_parts[0] if len(loc_parts) >= _LOC_MIN_PARTS else rec_name)
    )
    dedup_key = (rec_name.lower(), file_label)
    if dedup_key in seen:
        return []
    seen.add(dedup_key)

    rec_bits: int | None = None
    for key in ("Object_Size", "Size", "Value_Size"):
        val = entry.get(key)
        if _is_exact_int(val) and val >= 0:
            rec_bits = val
            break

    intervals: list[tuple[int, int, str]] = []
    for comp_obj in cast("list[object]", raw_fields):
        if not isinstance(comp_obj, dict):
            continue
        comp = cast("dict[str, object]", comp_obj)
        fname = str(comp.get("name", "<field>"))
        pos, fbit, fsize = comp.get("Position"), comp.get("First_Bit"), comp.get("Size")
        if not (
            _is_exact_int(pos)
            and _is_exact_int(fbit)
            and _is_exact_int(fsize)
            and fsize >= 0
        ):
            return [
                f"{file_label}: Field '{fname}' in Convention => C record '{rec_name}' "
                "has non-static position or bit size."
            ]
        start_bit = pos * _BITS_PER_BYTE + fbit
        intervals.append((start_bit, start_bit + fsize, fname))

    if not intervals:
        return []
    intervals.sort()
    violations: list[str] = []
    covered_end = 0
    for start_bit, end_bit, fname in intervals:
        if start_bit > covered_end:
            violations.append(
                f"{file_label}: Convention => C record '{rec_name}' has an unnamed "
                f"{start_bit - covered_end}-bit padding hole before '{fname}'."
            )
        covered_end = max(covered_end, end_bit)
    if rec_bits is not None and rec_bits > 0 and covered_end < rec_bits:
        violations.append(
            f"{file_label}: Convention => C record '{rec_name}' has an unnamed "
            f"{rec_bits - covered_end}-bit trailing padding hole."
        )
    return violations


def check_stack_and_abi_artifacts(root: Path) -> list[str]:
    """Audit ``.su`` stack bounds and ``-gnatR2jms`` C ABI record bit completeness.

    Args:
        root: Repository root directory.

    Returns:
        List of stack-usage and C ABI layout violations.
    """
    spark_units, aunit_units = _collect_scoped_ada_units(root)
    c_records, violations = _collect_c_records([*spark_units, *aunit_units])
    su_files, json_files = _discover_su_and_rep_json_files(root)

    if su_files:
        violations.extend(_check_su_artifacts(su_files, root))

    if json_files and c_records:
        c_by_lower = {rec.name.lower(): rec for rec in c_records}
        seen_records: set[tuple[str, str]] = set()
        for json_path in json_files:
            try:
                raw_text = json_path.read_text(encoding="utf-8")
            except OSError, UnicodeDecodeError:
                continue
            for entry in _decode_rep_json(raw_text):
                violations.extend(
                    _check_rep_entry_gaps(entry, c_by_lower, seen_records)
                )

    return violations


def main(argv: list[str] | None = None) -> int:
    """CLI entrypoint for SPARK contract, SARIF proof, ABI, stack, and Ghost verification.

    Args:
        argv: Command-line arguments.

    Returns:
        Exit code (0 on success, 1 on violations).
    """
    parser = argparse.ArgumentParser(
        description=(
            "Verify SPARK Ada 2022 source contracts, SAFETY escape hatches, "
            "SARIF proofs, .su/-gnatR2jms artifacts, and Ghost symbol stripping."
        ),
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
        *check_stack_and_abi_artifacts(root),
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
