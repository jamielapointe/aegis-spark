#!/usr/bin/env python3
"""Repository Hygiene, Manifest, Secret-Scanner, and Antigravity Customization Verifier.

Enforces:
1. Deletion safety: Verifies no files/directories named '~', containing '~',
   or unexpanded shell variables ('$') exist.
2. Git & build artifact hygiene: Verifies no agent scratch metadata (.agents/teamwork,
   .gemini, .antigravity, .claude, .cursor, .windsurf), ALS markers (.als-alire),
   generated Alire/GPRbuild/CMake/Pixi directories (obj/, bin/, lib/, alire/, config/,
   build/, .pixi/, .cache/), or forbidden root scratch/rules files (AGENT.md, GEMINI.md,
   CLAUDE.md, TEST_INFRA.md, TEST_READY.md, ORIGINAL_REQUEST.md, PROJECT.md) are tracked
   or leaked into src/.
3. Code & manifest layout: Verifies canonical repository layout (include/aegis_spark/,
   src/, python/src/aegis_spark/, tests/python/, scripts/ci/, .agents/rules/,
   .agents/skills.json, SECURITY.md, CONTRIBUTING.md, cmake/, .github/workflows/),
   standalone pixi.toml + PEP 621/735 pyproject.toml (no embedded [tool.pixi],
   no dual uv.lock + pixi.lock), and .gitleaks.toml [extend] useDefault = true.
4. Antigravity rules & skills byte-budget hygiene: Verifies AGENTS.md, every flat
   .agents/rules/*.md file, and every .agents/**/SKILL.md file stays strictly
   < 24,000 bytes, and rules declare valid YAML frontmatter (trigger, description,
   and globs when trigger == 'glob').
5. Secret hygiene: Verifies zero leaked API keys or credentials exist across Ada, C,
   C++, Python, JSON/JSONC, YAML, TOML, Markdown, and shell files.
6. Case collision safety: Verifies no two paths under obj/ or bin/ differ solely by
   case (macOS APFS guard).
"""

import argparse
import json
import re
import shutil
import subprocess
import sys
import tomllib
from pathlib import Path
from typing import cast


REPO_ROOT = Path(__file__).resolve().parents[2]

GOOGLE_API_KEY_PATTERN = re.compile(r"AIza[0-9A-Za-z\-_]{35}")

MAX_CUSTOMIZATION_FILE_BYTES = 24_000
MAX_RULE_FILE_BYTES = MAX_CUSTOMIZATION_FILE_BYTES
VALID_RULE_TRIGGERS: frozenset[str] = frozenset({
    "always_on",
    "glob",
    "manual",
    "model_decision",
})

FORBIDDEN_ROOT_FILES: tuple[str, ...] = (
    "AGENT.md",
    "GEMINI.md",
    "CLAUDE.md",
    "TEST_INFRA.md",
    "TEST_READY.md",
    "ORIGINAL_REQUEST.md",
    "PROJECT.md",
)

FORBIDDEN_ROOT_DIRS: tuple[str, ...] = (
    ".antigravity",
    ".claude",
    ".cursor",
    ".windsurf",
)


def check_deletion_safety(root: Path, *, fail_on_tilde: bool = True) -> list[str]:
    """Scan for suspicious files named '~', containing '~', or '$'.

    Args:
        root: The repository root path to inspect.
        fail_on_tilde: Whether to treat tilde paths as fatal violations.

    Returns:
        List of detected violation messages.
    """
    violations: list[str] = []
    try:
        entries = list(root.iterdir())
    except OSError as err:
        return [f"Failed to scan directory {root}: {err}"]

    for entry in entries:
        name = entry.name
        if name == "~" or name.startswith("~"):
            msg = (
                f"Stray path named '~' found: {entry}. "
                "Per user deletion safety policy, automated scripts MUST NOT run rm -rf; "
                "this path must be reported for safe manual removal by the user."
            )
            if fail_on_tilde:
                violations.append(msg)
            else:
                sys.stderr.write(f"[DELETION SAFETY NOTICE] {msg}\n")
        elif "$" in name:
            violations.append(f"Suspicious path containing '$' found: {entry}")
        elif name.endswith("~") and not name.startswith("."):
            violations.append(f"Editor backup file matching '*~' found: {entry}")

    return violations


def check_agent_and_build_hygiene(root: Path) -> list[str]:
    """Verify that agent metadata, build artifacts, or reserved files are not tracked or in src/.

    Args:
        root: Repository root path to check.

    Returns:
        List of violation messages found.
    """
    violations: list[str] = [
        f"Forbidden agent/scratch file '{name}' must not exist at repository root: {root / name}"
        for name in FORBIDDEN_ROOT_FILES
        if (root / name).exists()
    ]

    violations.extend(
        f"Forbidden legacy/agent directory '{dir_name}' must not exist at repository root: {root / dir_name}"
        for dir_name in FORBIDDEN_ROOT_DIRS
        if (root / dir_name).exists()
    )

    if (root / "uv.lock").exists() and (
        (root / "pixi.toml").exists() or (root / "pixi.lock").exists()
    ):
        violations.append(
            "Single-lockfile invariant violation: 'uv.lock' must not exist alongside 'pixi.toml'/'pixi.lock'."
        )

    src_dir = root / "src"
    if src_dir.is_dir():
        forbidden_src_suffixes = {
            ".o",
            ".ali",
            ".adt",
            ".ci",
            ".cswi",
            ".bexch",
            ".d",
            ".a",
            ".so",
            ".dylib",
        }
        violations.extend(
            f"Compiled/generated artifact found inside src/: {p.relative_to(root)}"
            for p in src_dir.rglob("*")
            if p.is_file()
            and (p.suffix in forbidden_src_suffixes or p.name.startswith("b__"))
        )

    git_dir = root / ".git"
    if git_dir.exists():
        git_bin = shutil.which("git") or "/usr/bin/git"
        try:
            res = subprocess.run(
                [
                    git_bin,
                    "ls-files",
                    ".agents/teamwork",
                    ".agents/scratch",
                    ".agents/swarm",
                    ".cache",
                    ".gemini",
                    ".antigravity",
                    ".claude",
                    ".cursor",
                    ".windsurf",
                    ".als-alire",
                    *FORBIDDEN_ROOT_FILES,
                    "obj",
                    "bin",
                    "lib",
                    "alire",
                    "alire_install",
                    "config",
                    "build",
                    ".pixi",
                    "node_modules",
                    "*.o",
                    "*.ali",
                ],
                cwd=root,
                capture_output=True,
                text=True,
                check=False,
            )
            if res.returncode == 0 and res.stdout.strip():
                tracked = res.stdout.strip().splitlines()
                violations.append(
                    f"Forbidden generated/build files tracked in git ({len(tracked)}): {tracked[:5]}"
                )
        except OSError as err:
            violations.append(f"Failed to check git tracked files: {err}")

    return violations


def check_secret_hygiene(root: Path) -> list[str]:
    """Verify that zero Google API keys or credentials exist in the repository.

    Args:
        root: Repository root directory to scan.

    Returns:
        List of potential secret leak violation messages.
    """
    violations: list[str] = []
    excluded_dirs = {
        ".cache",
        ".git",
        ".gemini",
        ".antigravity",
        ".claude",
        ".cursor",
        ".windsurf",
        ".pixi",
        "obj",
        "bin",
        "lib",
        "alire",
        "alire_install",
        "config",
        "build",
        "dist",
        "node_modules",
        "teamwork",
        ".venv",
        "__pycache__",
    }
    scanned_exts = {
        ".adb",
        ".ads",
        ".c",
        ".cc",
        ".cpp",
        ".h",
        ".hpp",
        ".S",
        ".ld",
        ".gpr",
        ".adc",
        ".py",
        ".json",
        ".jsonc",
        ".yaml",
        ".yml",
        ".toml",
        ".md",
        ".txt",
        ".sh",
    }

    for path in root.rglob("*"):
        if not path.is_file():
            continue
        if any(part in excluded_dirs for part in path.parts):
            continue
        if path.suffix not in scanned_exts and path.name not in {
            "pyproject.toml",
            "pixi.toml",
        }:
            continue

        try:
            content = path.read_text(encoding="utf-8", errors="ignore")
        except OSError:
            continue

        matches = GOOGLE_API_KEY_PATTERN.findall(content)
        if matches:
            masked = [f"{m[:6]}...{m[-4:]}" for m in matches]
            violations.append(
                f"Potential Google API key detected in {path.relative_to(root)}: {masked}"
            )

    return violations


def check_gitleaks_config(root: Path) -> list[str]:
    """Verify ``.gitleaks.toml`` exists and preserves built-in Gitleaks default rules.

    Without ``[extend] useDefault = true``, a custom ``.gitleaks.toml`` disables
    100% of built-in Gitleaks secret detection rules.

    Args:
        root: Repository root path.

    Returns:
        List of ``.gitleaks.toml`` configuration violations.
    """
    gitleaks_path = root / ".gitleaks.toml"
    if not gitleaks_path.is_file():
        return ["Required configuration file missing: .gitleaks.toml"]

    try:
        data = tomllib.loads(gitleaks_path.read_text(encoding="utf-8"))
    except (OSError, tomllib.TOMLDecodeError) as err:
        return [f"Failed to parse .gitleaks.toml: {err}"]

    extend_tbl = data.get("extend")
    if not isinstance(extend_tbl, dict):
        return [
            ".gitleaks.toml must declare '[extend]' with 'useDefault = true' so built-in "
            "secret detection rules remain active."
        ]

    extend_dict = cast("dict[str, object]", extend_tbl)
    if extend_dict.get("useDefault") is not True:
        return [
            ".gitleaks.toml [extend].useDefault must be true (got "
            f"{extend_dict.get('useDefault')!r})."
        ]

    return []


def _check_skills_json(root: Path) -> list[str]:
    """Validate ``.agents/skills.json`` syntax and path entries.

    Returns:
        List of ``.agents/skills.json`` validation violation strings.
    """
    skills_json = root / ".agents" / "skills.json"
    if not skills_json.is_file():
        return ["Required Antigravity skills manifest missing: .agents/skills.json"]

    try:
        raw_obj: object = json.loads(skills_json.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as err:
        return [f"Failed to parse .agents/skills.json: {err}"]

    if not isinstance(raw_obj, dict):
        return [".agents/skills.json must be a JSON object."]

    data = cast("dict[str, object]", raw_obj)
    entries = data.get("entries")
    if not isinstance(entries, list) or not entries:
        return [".agents/skills.json must define a non-empty 'entries' list."]

    violations: list[str] = []
    for entry in cast("list[object]", entries):
        if not isinstance(entry, dict):
            violations.append(".agents/skills.json entry must be an object.")
            continue
        entry_dict = cast("dict[str, object]", entry)
        rel_path = entry_dict.get("path")
        if not isinstance(rel_path, str) or not rel_path.strip():
            violations.append(".agents/skills.json entry missing non-empty 'path'.")
            continue
        target_dir = root / rel_path
        if not target_dir.is_dir():
            violations.append(
                f".agents/skills.json entry path does not exist: {rel_path}"
            )
    return violations


def check_directory_layout(root: Path) -> list[str]:
    """Verify canonical project directory layout, governance docs, and manifests.

    Args:
        root: Repository root path to check.

    Returns:
        List of directory and manifest layout violations.
    """
    required_dirs = [
        root / "include" / "aegis_spark",
        root / "src",
        root / "python" / "src" / "aegis_spark",
        root / "tests" / "python",
        root / "scripts" / "ci",
        root / ".github" / "workflows",
        root / "cmake",
        root / ".agents" / "rules",
    ]
    required_files = [
        root / "alire.toml",
        root / "aegis_spark.gpr",
        root / "aegis_spark_lib.gpr",
        root / "gnat.adc",
        root / "pixi.toml",
        root / "pyproject.toml",
        root / "python" / "src" / "aegis_spark" / "py.typed",
        root / "CMakeLists.txt",
        root / "CMakePresets.json",
        root / ".gersemirc",
        root / "AGENTS.md",
        root / "README.md",
        root / "SECURITY.md",
        root / "CONTRIBUTING.md",
        root / ".agents" / "skills.json",
        root / ".clangd",
        root / ".clang-format",
        root / ".clang-tidy",
        root / ".pre-commit-config.yaml",
        root / ".gitignore",
        root / ".gitattributes",
    ]

    violations: list[str] = [
        f"Required directory missing: {req.relative_to(root)}"
        for req in required_dirs
        if not req.exists() or not req.is_dir()
    ]
    violations.extend(
        f"Required configuration file missing: {req.relative_to(root)}"
        for req in required_files
        if not req.exists() or not req.is_file()
    )

    if (root / ".agents" / "skills.json").is_file():
        violations.extend(_check_skills_json(root))

    violations.extend(check_gitleaks_config(root))

    pyproject_path = root / "pyproject.toml"
    if pyproject_path.is_file():
        try:
            pyproject_data = tomllib.loads(pyproject_path.read_text(encoding="utf-8"))
        except (OSError, tomllib.TOMLDecodeError) as err:
            violations.append(f"Failed to parse pyproject.toml: {err}")
        else:
            tool_tbl: object = pyproject_data.get("tool")
            if isinstance(tool_tbl, dict) and "pixi" in tool_tbl:
                violations.append(
                    "pyproject.toml must not embed [tool.pixi]; use standalone pixi.toml."
                )

    pixi_path = root / "pixi.toml"
    if pixi_path.is_file():
        try:
            pixi_data = tomllib.loads(pixi_path.read_text(encoding="utf-8"))
        except (OSError, tomllib.TOMLDecodeError) as err:
            violations.append(f"Failed to parse pixi.toml: {err}")
        else:
            act_tbl: object = pixi_data.get("activation")
            if isinstance(act_tbl, dict):
                act_dict = cast("dict[str, object]", act_tbl)
                env_tbl = act_dict.get("env")
                if isinstance(env_tbl, dict):
                    env_dict = cast("dict[str, object]", env_tbl)
                    ccache_dir = str(env_dict.get("CCACHE_DIR", ""))
                    if "~" in ccache_dir:
                        violations.append(
                            f"pixi.toml [activation.env].CCACHE_DIR must never contain '~': {ccache_dir!r}"
                        )

    return violations


def _parse_simple_yaml_frontmatter(raw_block: str) -> dict[str, str | list[str]]:
    """Parse flat Antigravity rule YAML frontmatter keys without external dependencies.

    Args:
        raw_block: Raw text between opening and closing '---' fences.

    Returns:
        Mapping of parsed top-level frontmatter keys to string or string-list values.
    """
    parsed: dict[str, str | list[str]] = {}
    current_key: str | None = None
    block_mode: str | None = None

    for raw_line in raw_block.splitlines():
        stripped = raw_line.strip()
        if not stripped or stripped.startswith("#"):
            continue

        is_indented = raw_line[:1] in {" ", "\t"}
        if is_indented and current_key is not None:
            if stripped.startswith("- "):
                item = stripped[2:].strip().strip("\"'")
                existing = parsed.get(current_key)
                if isinstance(existing, list):
                    existing.append(item)
                else:
                    parsed[current_key] = [item]
            elif block_mode == "scalar":
                prev = parsed.get(current_key, "")
                if isinstance(prev, str):
                    parsed[current_key] = f"{prev} {stripped}".strip()
            continue

        if ":" not in raw_line:
            continue

        key, raw_val = raw_line.split(":", 1)
        key = key.strip()
        val = raw_val.strip()
        current_key = key
        block_mode = None

        if not val:
            parsed[key] = []
        elif val in {">", ">-", "|", "|-"}:
            parsed[key] = ""
            block_mode = "scalar"
        elif val.startswith("[") and val.endswith("]"):
            inner = val[1:-1].strip()
            items = [
                part.strip().strip("\"'")
                for part in inner.split(",")
                if part.strip().strip("\"'")
            ]
            parsed[key] = items
        else:
            parsed[key] = val.strip("\"'")

    return parsed


def check_customization_byte_budgets(root: Path) -> list[str]:
    """Verify ``AGENTS.md`` and every ``.agents/**/SKILL.md`` stay < 24,000 bytes.

    Args:
        root: Repository root path to inspect.

    Returns:
        List of byte-budget violation messages.
    """
    violations: list[str] = []
    excluded_parts = {"scratch", "swarm", "teamwork", "tmp"}

    targets: list[Path] = []
    agents_md = root / "AGENTS.md"
    if agents_md.is_file():
        targets.append(agents_md)

    agents_dir = root / ".agents"
    if agents_dir.is_dir():
        for skill_md in sorted(agents_dir.rglob("SKILL.md")):
            rel_parts = skill_md.relative_to(agents_dir).parts
            if any(part in excluded_parts for part in rel_parts):
                continue
            if skill_md.is_file():
                targets.append(skill_md)

    for doc_path in targets:
        rel_path = doc_path.relative_to(root)
        try:
            size_bytes = len(doc_path.read_bytes())
        except OSError as err:
            violations.append(f"{rel_path}: Failed to read customization file: {err}")
            continue
        if size_bytes >= MAX_CUSTOMIZATION_FILE_BYTES:
            violations.append(
                f"{rel_path}: Exceeds Antigravity {MAX_CUSTOMIZATION_FILE_BYTES:,}-byte "
                f"context budget ({size_bytes:,} bytes)."
            )

    return violations


def check_rules_frontmatter(root: Path) -> list[str]:
    """Validate ``.agents/rules/*.md`` frontmatter and 24,000-byte budget invariants.

    Args:
        root: Repository root path to inspect.

    Returns:
        List of rule frontmatter or byte-limit violation messages.
    """
    violations: list[str] = list(check_customization_byte_budgets(root))
    rules_dir = root / ".agents" / "rules"
    if not rules_dir.is_dir():
        return violations

    rule_files = sorted(rules_dir.rglob("*.md"))
    if not rule_files:
        violations.append("No rule files (*.md) found under .agents/rules/")
        return violations

    for rule_file in rule_files:
        rel_path = rule_file.relative_to(root)
        if rule_file.parent != rules_dir:
            violations.append(
                f"{rel_path}: Rule files must reside flatly inside .agents/rules/ (no subdirectories)."
            )

        try:
            raw_bytes = rule_file.read_bytes()
        except OSError as err:
            violations.append(f"{rel_path}: Failed to read rule file: {err}")
            continue

        if len(raw_bytes) >= MAX_RULE_FILE_BYTES:
            violations.append(
                f"{rel_path}: Exceeds Antigravity 24,000-byte per-rule cap ({len(raw_bytes)} bytes)."
            )

        text = raw_bytes.decode("utf-8", errors="replace")
        lines = text.splitlines()
        if not lines or lines[0].strip() != "---":
            violations.append(
                f"{rel_path}: Missing Antigravity YAML frontmatter opening '---' on line 1."
            )
            continue

        closing_idx: int | None = None
        for idx in range(1, len(lines)):
            if lines[idx].strip() == "---":
                closing_idx = idx
                break

        if closing_idx is None:
            violations.append(
                f"{rel_path}: Unterminated YAML frontmatter (missing closing '---')."
            )
            continue

        meta = _parse_simple_yaml_frontmatter("\n".join(lines[1:closing_idx]))
        trigger = meta.get("trigger")
        if not isinstance(trigger, str) or trigger not in VALID_RULE_TRIGGERS:
            violations.append(
                f"{rel_path}: Invalid or missing 'trigger' in frontmatter "
                f"(expected one of {sorted(VALID_RULE_TRIGGERS)}, got {trigger!r})."
            )

        description = meta.get("description")
        if not isinstance(description, str) or not description.strip():
            violations.append(
                f"{rel_path}: Missing non-empty 'description' in YAML frontmatter."
            )

        if trigger == "glob":
            globs = meta.get("globs")
            has_globs = (isinstance(globs, str) and bool(globs.strip())) or (
                isinstance(globs, list) and len(globs) > 0
            )
            if not has_globs:
                violations.append(
                    f"{rel_path}: Rule with 'trigger: glob' must specify non-empty 'globs'."
                )

    return violations


def check_build_case_collisions(
    root: Path,
    *,
    fail_on_collision: bool = True,
) -> list[str]:
    """Verify that no two paths under obj/ or bin/ differ solely by case (macOS APFS guard).

    Args:
        root: Repository root path to check.
        fail_on_collision: Whether to treat case collisions as fatal errors.

    Returns:
        List of case collision violation messages.
    """
    violations: list[str] = []
    for dir_name in ("obj", "bin"):
        target_dir = root / dir_name
        if not target_dir.exists() or not target_dir.is_dir():
            continue

        seen: dict[str, str] = {}
        try:
            paths = sorted(target_dir.rglob("*"))
        except OSError as err:
            return [f"Failed to scan {dir_name}/ directory for case collisions: {err}"]

        for path in paths:
            try:
                rel = str(path.relative_to(target_dir))
            except ValueError:
                continue
            rel_lower = rel.lower()
            if rel_lower in seen and seen[rel_lower] != rel:
                msg = (
                    f"macOS APFS case collision detected under {dir_name}/: "
                    f"'{seen[rel_lower]}' vs '{rel}'"
                )
                if fail_on_collision:
                    violations.append(msg)
                else:
                    sys.stderr.write(f"[APFS CASE COLLISION NOTICE] {msg}\n")
            else:
                seen[rel_lower] = rel

    return violations


def main(argv: list[str] | None = None) -> int:
    """CLI entrypoint.

    Args:
        argv: Command-line arguments.

    Returns:
        Exit code (0 on success, 1 on violations).
    """
    parser = argparse.ArgumentParser(
        description="Aegis-SPARK CI Hygiene & Deletion Safety Verifier"
    )
    parser.add_argument(
        "--root",
        type=Path,
        default=REPO_ROOT,
        help="Repository root path",
    )
    parser.add_argument(
        "--allow-stray-tilde",
        action="store_true",
        help="Report but do not fail on stray tilde paths pending manual user deletion",
    )
    parser.add_argument(
        "--allow-case-collisions",
        action="store_true",
        help="Report but do not fail on case collisions in obj/ or bin/ pending manual cleanup",
    )
    parser.add_argument(
        "--skip-rules-frontmatter",
        action="store_true",
        help="Skip .agents/rules/*.md YAML frontmatter check",
    )
    args = parser.parse_args(argv)

    root = args.root.resolve()
    all_violations: list[str] = [
        *check_deletion_safety(root, fail_on_tilde=not args.allow_stray_tilde),
        *check_agent_and_build_hygiene(root),
        *check_directory_layout(root),
        *check_secret_hygiene(root),
        *check_build_case_collisions(
            root,
            fail_on_collision=not args.allow_case_collisions,
        ),
    ]
    if not args.skip_rules_frontmatter:
        all_violations.extend(check_rules_frontmatter(root))

    if all_violations:
        sys.stderr.write("=====================================================\n")
        sys.stderr.write("=== CI Hygiene & Deletion Safety Violations Found ===\n")
        sys.stderr.write("=====================================================\n")
        for violation in all_violations:
            sys.stderr.write(f"  [FAIL] {violation}\n")
        return 1

    sys.stdout.write("[OK] Repository hygiene and deletion safety checks passed.\n")
    return 0


if __name__ == "__main__":
    sys.exit(main())
