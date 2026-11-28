# Development Quality Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [x]`) syntax for tracking.

**Goal:** Reproduce Python and frontend code quality checks in editors, agent commands, Git hooks and CI, with offline Python tests.

**Architecture:** uv owns Python development tools and shared configuration. The shared Python runner, local pre-commit hooks and CI invoke the same checks. Existing frontend tools gain non-mutating check commands.

**Tech Stack:** Python 3.12, uv, Ruff, BasedPyright, pytest, pre-commit, Oxc, ESLint, GitHub Actions.

**Spec:** docs/superpowers/specs/2026-11-28-development-quality-design.md

## Global Constraints
- Python remains >=3.12,<3.13; manage Python dependencies through uv.
- Do not change API field names, database contracts or business behavior.
- Never read, log, rewrite or commit local secrets.
- Keep reference documents read-only. Keep tests independent of live DB/API access.
- Preserve existing frontend formatting tools and use non-mutating CI checks.

## Review Focus
- A developer has real keys or DATABASE_URL in shell/.env; tests must remain offline.
- API callback tests must still run the real graph, without real SQL/network access.
- A fresh CI checkout lacks docs/reference; spec tests must receive current documents.
- A new type error must fail quality checks even if older diagnostics are baselined.
- Editor/hook/CI invocations must agree and checks must not silently rewrite files.

### Task 1: Isolate the Python tests
**Files:** tests/conftest.py, tests/test_test_isolation.py, tests/test_api_analysis.py as needed.
**Interfaces:** Produces an offline pytest suite; tests can override individual mocks explicitly.
- [x] Reproduce live-config and SQL/network escape using controlled sentinel values.
- [x] Add tests that fail before isolation, without allowing real connections.
- [x] Remove local dotenv/secret influence for tests and block external sockets; use specific fake SQL boundaries for existing API graph tests.
- [x] Run the isolation tests, API tests and complete suite without a database.
Expected: all tests pass and the guard regression tests catch escaped connections.

### Task 2: Share quality commands and lock tools
**Files:** pyproject.toml, uv.lock, scripts/quality.py, .pre-commit-config.yaml, .editorconfig, .gitignore; mechanical Python normalization if needed.
**Interfaces:** Produces uv-driven check/fix/test commands, pinned tool versions and hook entries.
- [x] Add Ruff, BasedPyright and pre-commit to the existing dev optional dependency group using uv.
- [x] Measure initial lint/format/type diagnostics and record an explicit adoption choice.
- [x] Configure Python 3.12, import sorting, formatter and type checks centrally.
- [x] Resolve lint diagnostics and normalize formatting mechanically. Baseline existing type diagnostics only with the tool's supported feature.
- [x] Add shared non-mutating check commands and explicit fix commands; exercise exit codes with a temporary bad file.
- [x] Install and run hooks; run uv run --locked python scripts/quality.py check and the whole suite.
Expected: clean lint/format/type gates; new errors fail; no live test dependencies.

### Task 3: Connect editors, agents and Python CI
**Files:** .github/workflows/ci.yml, AGENTS.md, docs/development.md, local .vscode settings and root workspace configuration.
**Interfaces:** Consumes the commands from Task 2, produces clean-checkout CI and editor settings.
- [x] Add minimal-permission CI using locked uv dependencies, current docs checkout and the same quality command.
- [x] Bootstrap legacy spec reference paths in the CI checkout without modifying the docs repository.
- [x] Document the runner fix/check actions in agent guidance and developer instructions.
- [x] Enable project-tool formatting and import sorting on explicit editor saves.
- [x] Verify a clean-checkout-equivalent quality run and hook behavior.
Expected: shared checks pass locally with no secret credentials or running services.

### Task 4: Enforce existing frontend rules in CI
**Files:** ../agenthub-frontend/package.json, ../agenthub-frontend/.github/workflows/ci.yml, frontend local editor configuration.
**Interfaces:** Uses existing node_modules/lockfile tools; produces npm run check.
- [x] Add non-mutating lint and formatter check scripts; leave fix scripts explicit.
- [x] Measure and normalize existing frontend formatting with its existing formatter if needed.
- [x] Run check in CI before build; connect save formatting to existing Oxc tooling.
- [x] Run npm run check and npm run build, verify checks do not mutate files.
Expected: checks and build pass with the unchanged dependency lockfile.
