---
trigger: glob
description: Python 3.15 installable aegis_spark package, 128B ctypes FFI, Antigravity SDK v0.1.24 planner, 23-family Ruff, strict basedpyright/ty typing, and Hypothesis stateful fuzzing.
globs: "python/**/*.py, python/**/*.pyi, scripts/**/*.py, tests/python/**/*.py, .agents/plugins/**/*.py, pixi.toml, pyproject.toml, tombi.toml"
---

# Rule: Python 3.15 Packaging, FFI, Antigravity SDK & CI Tooling Standards

- **Applies to**: `python/src/aegis_spark/**`, `scripts/**/*.py`, `tests/python/*.py`, `.agents/plugins/**/*.py`,
  `pixi.toml`, `pyproject.toml`, `tombi.toml`
- **Skill Reference**: `/python-pro`, `/antigravity-guide`, `/agy-customizations`

---

## 1. Pixi Workspace & Installable PEP 621/735 Package (`python/src/aegis_spark/`)

1. **Manifest Separation**:
   - **`pixi.toml`** (`requires-pixi = ">=0.84.2"`, platforms `linux-64`, `linux-aarch64`, `osx-arm64`): Owns conda/PyPI
     lockfile dependencies (`aegis-spark = { path = ".", editable = true }`), safe
     `CCACHE_DIR = "$PIXI_PROJECT_ROOT/.cache/ccache"` (never `~`, no `PYTHONPATH` hacks), and `[tasks]`. `default` runs
     **Python `>=3.15.2,<3.16`**; isolated `cmake-fmt` runs **Python `>=3.14.10,<3.15`** solely for `gersemi` wheels.
   - **`pyproject.toml`**: Clean PEP 621 metadata (`requires-python = ">=3.15"`, runtime dependencies limited to
     `google-antigravity>=0.1.24` and `rich>=15.0.0`, `[project.scripts]`
     `aegis-planner-demo = "aegis_spark.planner.__main__:main"`), PEP 735 `[dependency-groups]` (`pypdf` isolated in
     `tools`, no `gersemi` in `lint`), and `uv_build` (`module-root = "python/src"`, `module-name = "aegis_spark"`, PEP
     561 `python/src/aegis_spark/py.typed`).
2. **Hermetic Execution & Wheel Verification**:
   - Execute all Python formatters, linters, typecheckers, and tests via `pixi run`. Never mix `uv.lock` with
     `pixi.lock`, never self-import from `tests.*` or uninstalled repo folders inside `python/src/aegis_spark/`, and
     verify wheel integrity via `uv build --no-sources`.
   - Format and lint TOML manifests with `tombi` (`pixi run format-toml` / `pixi run format-toml-check`).

---

## 2. `ctypes` 128B Alignment, Library Discovery & Antigravity SDK v0.1.24

1. **ABI Parity & 128-Byte Mailbox Allocation (`aegis_spark.ffi`)**:
   - Bind explicit `argtypes` and `restype` on every C23/SPARK FFI symbol. Keep explicit
     `("reserved_pad", ctypes.c_uint8 * 3)` on `HalosSafetyEnvelope` (`sizeof == 28`).
   - Allocate `AegisMailboxChannel` exclusively through `allocate_aligned_mailbox()` (`128`-byte aligned buffer pinned
     on `chan.backing_buffer` so GC preserves memory lifetime for `aegis_mailbox_init`).
   - `locate_shared_library()` must resolve strictly in order: (1) `AEGIS_SPARK_LIB_PATH`, (2) `AEGIS_BUILD_DIR` /
     `AEGIS_BUILD_PRESET`, (3) non-sanitizer host presets (`dev-debug`, `dev-release`, `sysroot-release`) then legacy
     `lib/`, rejecting any path matching `asan`, `tsan`, `ci-debug`, `ci-tsan`, `qnx`, `cross`, or `qemu`.
2. **Trajectory Planner Backends (`aegis_spark.planner`)**:
   - Default to deterministic zero-credential `--backend offline` synthesis without instantiating any dummy
     `127.0.0.1:0` `Agent`.
   - Support opt-in live `google-antigravity` SDK `v0.1.24` sessions (`async with Agent(config) as agent:`) across
     `--backend gemini` (`LocalAgentConfig`), `--backend litert` (`LiteRTAgentConfig`), and `--backend local-openai`
     (`LocalOpenAIAgentConfig(...).lightweight()`).

---

## 3. Style, Ruff (`py315`) & Dual Strict Type Checking (`basedpyright` + `ty`)

- **Python 3.15 & Domain Modeling**: Rely on native PEP 649 deferred annotations (`TID251` bans
  `from __future__ import annotations`), `@dataclass(slots=True, frozen=True, kw_only=True)` for domain value models,
  and `TypedDict` with `ReadOnly` instead of `Any`. Always pass `timeout=` to `subprocess.run` and quote shell strings
  with `shlex.quote()`.
- **Ruff 23 Families & `RUF201`**: `target-version = "py315"`, `line-length = 88`, `quote-style = "double"`, Google
  docstrings (`D` + `DOC`), `ban-relative-imports = "all"`, and full kebab-case rule names in all `ignore` /
  `per-file-ignores` lists across `python/`, `scripts/`, `tests/python/`, and `.agents/plugins/`.
- **Strict Typechecking**: Zero diagnostics across `pixi run basedpyright` (`strict`) and `pixi run ty check`.

---

## 4. Testing, Stateful Fuzzing, Audits & Customizations

- **Pytest 9.2+ & Hypothesis**: Decorate every test with `@pytest.mark.{unit,integration,regression,e2e}`, enforce
  `--cov=aegis_spark --cov-branch`, reset mock MMIO registers via an `autouse` fixture, and exercise
  `ComposedSafetyGate` HSM transitions and 16-slot `128B`-aligned mailbox wrap-around with Hypothesis
  `RuleBasedStateMachine`.
- **Audits & Antigravity Discovery**: Pass `deptry .` (zero global `DEP004` suppressions) + `pip-audit`
  (`pixi run audit`), keep `.agents/skills.json` registered for `/spark-tdd-coach`, and keep every `SKILL.md` (`< 14` KB
  target, `< 24,000` B hard cap) validated by `agy plugin validate --strict` and `agent_ci_hygiene.py`.
