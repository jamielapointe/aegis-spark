---
trigger: glob
description: Python 3.15 simulation and CI tooling standards, standalone Pixi manifest, 23-family Ruff rules, basedpyright/ty typing, and pytest gates.
globs: "simulation/**/*.py, simulation/**/*.pyi, scripts/**/*.py, tests/python/**/*.py, pixi.toml, pyproject.toml, tombi.toml"
---

# Rule: Python 3.15 Simulation, Packaging & CI Tooling Standards

- **Applies to**: `simulation/**`, `scripts/ci/*.py`, `tests/python/*.py`, `pixi.toml`, `pyproject.toml`, `tombi.toml`
- **Skill Reference**: `/python-pro`

---

## 1. Pixi Workspace & PEP 621/735 Packaging

1. **Manifest Separation**:
   - **`pixi.toml`** (`requires-pixi = ">=0.84.2"`, platforms `linux-64`, `linux-aarch64`, `osx-arm64`): Owns conda/PyPI
     lockfile dependencies, `[activation.env]` (`CC`, `CXX`, `CCACHE_DIR = "$PIXI_PROJECT_ROOT/.cache/ccache"` — never
     use `~`), and `[tasks]`.
   - **Environment Split**: The `default` Pixi environment runs **Python `>=3.15.2,<3.16`**; the isolated `cmake-fmt`
     feature environment (`no-default-feature = true`) runs **Python `>=3.14.10,<3.15`** solely so `gersemi >=0.29.2`
     uses prebuilt `cp314` wheels without requiring a Rust compiler.
   - **`pyproject.toml`**: Clean PEP 621 metadata (`requires-python = ">=3.15"`), PEP 735 `[dependency-groups]`,
     `uv_build` backend (`module-root = "simulation"`, `module-name = "agent_planner_demo"`, with PEP 561 marker
     `simulation/agent_planner_demo/py.typed`), and tool tables.
2. **Hermetic Execution**:
   - Run all Python commands, formatters, linters, and tests exclusively through `pixi run`. Never invoke bare `pip`,
     `uv pip`, or system `python3`, and never hand-edit `pixi.lock`.
   - Format and lint TOML files with `tombi` (`pixi run format-toml` / `pixi run format-toml-check`).

---

## 2. Language Modernisms, Style & Ruff (`py315`)

1. **Python 3.15 Idioms**:
   - Rely on native **PEP 649** deferred annotations; `from __future__ import annotations` is banned by `TID251`.
   - Use `pathlib.Path`, structural pattern matching, `type` aliases, and standard `import subprocess` (configured via
     explicit `per-file-ignores` for `scripts/**` and `tests/**` — never disguise imports with
     `importlib.import_module`).
2. **Ruff Formatting & 23-Family Linting (`[tool.ruff]`)**:
   - `target-version = "py315"`, `line-length = 88`, `quote-style = "double"`, `docstring-code-format = true`,
     `preview = true`.
   - Enforces the 23 `/python-pro` rule families:
     `E, F, W, I, N, D, DOC, UP, B, SIM, C4, DTZ, PT, RUF, PERF, FURB, S, ANN, ASYNC, PTH, TID, TC, PL`, with
     `ban-relative-imports = "all"`, `lines-after-imports = 2`, and Google-style docstrings (`convention = "google"`).
   - **`RUF201` Full Rule Names**: Every rule in `ignore`, `per-file-ignores`, or inline suppression comments must use
     its full descriptive kebab-case name (for example, `"suspicious-subprocess-import"` — never raw codes like `"S404"`
     or `"TC"`).

---

## 3. Dual Strict Type Checking (`basedpyright` + `ty`)

- Every function, method, and module across `simulation/`, `scripts/`, and `tests/python/` must carry complete type
  annotations and pass **both** type checkers with zero errors (`pixi run typecheck`):
  - `pixi run basedpyright` (`typeCheckingMode = "strict"`, `pythonVersion = "3.15"`)
  - `pixi run ty check`
- Avoid `Any` (`any-type`) and untyped `ctypes` return values; bind explicit `argtypes` and `restype` on every C23 FFI
  symbol in `tests/python/aegis_ffi.py` and `simulation/agent_planner_demo/safety_bridge.py`.

---

## 4. Testing, Coverage, Dependency & Security Gates

- **Pytest 9.2+ (`[tool.pytest]`)**: Native TOML configuration (`strict = true`, `filterwarnings = ["error"]`),
  `pytest-randomly` test-order randomization, `pytest-cov` branch coverage across `simulation` and `scripts`, and
  `hypothesis` property-based fuzzing (`tests/python/test_hypothesis_fuzz.py`) of the compiled SPARK/C23 shared library.
- **Audits & Pre-Commit**:
  - `pixi run audit` runs `deptry .` (zero unused/missing/transitive-misplaced deps) and `pip-audit` (zero known CVEs).
  - `pixi run prek` runs all SHA-pinned and local hooks (`ruff`, `basedpyright`, `ty`, `deptry`, `tombi`, `rumdl`,
    `actionlint`, `zizmor`, `gitleaks`).
