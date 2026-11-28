# Development quality controls

## Intent
Use the same project-owned formatter, import rules, type checker and offline tests
from VS Code, agents, Git hooks and pull-request CI. The user approved starting
the improvements discussed in chat, including test isolation and frontend CI.

## Approach
Keep uv and the existing toolchain. Define Python rules in pyproject.toml and
versions in uv.lock. scripts/quality.py exposes check/fix/test commands using only uv and Python. Install local
pre-commit hooks and run equivalent checks in CI. Preserve the frontend's Oxc,
ESLint and EditorConfig choices and add read-only check scripts to CI.

Editor-only rules would omit agents and CI. A custom background filesystem watcher
would introduce a second execution system and race editor/agent writes. Project
commands, commit hooks and CI provide explicit, reproducible execution boundaries.

## Constraints
Python remains >=3.12,<3.13. Do not change API field names, database contracts,
business classification or LLM behavior. Do not read, log, rewrite or commit .env.
Tests must not connect to the development database or any live external API.
Retain real graph execution in API tests and replace infrastructure boundaries.
Shared reference documents are read-only and must be bootstrapped in clean CI.
Existing type errors may use the checker's supported baseline, clearly documented,
so new errors are rejected without suppressing whole categories indefinitely.
Initial formatting/import normalization must be mechanical and separately reviewed.
No production deployment or push is part of this change.

## Verification
Prove test isolation using sentinel .env values and blocked database/network calls.
Run the entire Python suite with no database available. Run lint, format and type
checks through the shared command, then execute Git hooks on representative files.
Frontend checks must leave source files unchanged and its production build must pass.
Verify editor settings against the same project tools and source rules.
