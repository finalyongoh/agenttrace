# Environment hardening decisions

Runtime and tooling are pinned to Python 3.12.11 and uv 0.13.9. The committed lockfile
is used by local quality checks, CI, image builds and runtime startup.

## Security dependency update (2026-11-28)

The affected locked packages were updated to anyio 4.14.2, certifi 2026.11.20,
langgraph-sdk 0.4.6, langsmith 0.8.18 and urllib3 2.8.0. LangChain 1.3.11,
langgraph 1.2.5 and the application APIs remain unchanged. The SDK updates stay within
the existing minor versions to limit compatibility changes.

Primary references reviewed:

- [LangGraph SDK advisory GHSA-3fx2-cqw9-xr3c](https://github.com/langchain-ai/langgraph/security/advisories/GHSA-3fx2-cqw9-xr3c)
- [LangGraph SDK 0.4.6 release](https://github.com/langchain-ai/langgraph/releases/tag/sdk%3D%3D0.4.6)
- [LangSmith advisory GHSA-f4xh-w4cj-qxq8](https://github.com/langchain-ai/langsmith-sdk/security/advisories/GHSA-f4xh-w4cj-qxq8)
- [LangSmith 0.8.18 release](https://github.com/langchain-ai/langsmith-sdk/releases/tag/v0.8.18)
- [LangSmith API reference](https://reference.langchain.com/python/langsmith)
- [LangSmith tracing configuration](https://docs.langchain.com/langsmith/observability-quickstart)

The official tracing configuration is opt-in. `.env.example` disables tracing and
contains empty keys so copying it cannot initiate authenticated tracing.

Audit all locked runtime/dev/integration packages without suppressions:

```bash
rtk uv export --locked --all-extras --no-emit-project --format requirements-txt --output-file /tmp/agenttrace-requirements.txt --quiet
rtk uvx pip-audit -r /tmp/agenttrace-requirements.txt --disable-pip --no-deps
```

## Database integration

[Testcontainers PostgreSQL](https://testcontainers-python.readthedocs.io/en/latest/modules/postgres/README.html)
is used instead of a custom Docker lifecycle. Locked Testcontainers 4.15.0 exposes its
maintained PostgreSQL module at `testcontainers.community.postgres`. Its `driver=None`
URL works directly with the existing psycopg adapter. The versioned pgvector image
`pgvector/pgvector:0.8.1-pg16` supplies PostgreSQL 16 and vector support.

Tests use only a fresh container URL, clear provider/database environment variables,
disable dotenv loading, and do not run an application/LLM pipeline. The default
`tests/` suite retains its credential, network and PostgreSQL guards. The explicit
integration command overrides default socket addopts only for `integration_tests/`.

Backend Flyway owns the shared schema. `init_database` now validates it using only
catalog SELECT queries: required runtime columns, vector extension and 1536 dimensions,
JSONB analysis results, content-hash capacity, and the unique keys used by upserts.
Missing migrations stop API/worker/pipeline startup with a diagnostic. No startup path
creates tables, installs extensions or changes column widths. The legacy initializer is
retained only in `integration_tests/legacy_schema.py` for the disposable container.
A real integration test also validates the schema with a role whose transactions are read-only.

The original 311 type diagnostics have been resolved without weakening the check mode.
Retired nodes now use a separate `LegacyAnalysisState` type so the active LangGraph
schema and channels stay unchanged. Test fixtures use contextual state annotations,
assert output-key presence, and parse serialized Pydantic payloads with `model_validate`.
Configuration overloads, typed embedding options with Pydantic `SecretStr`, and the
psycopg dictionary-row connection describe the existing runtime contracts accurately.
SQL builders and adapters now retain the `LiteralString` trust contract end to end,
following the [psycopg query API](https://www.psycopg.org/psycopg3/docs/api/cursors.html#psycopg.Cursor.execute).
The [LangGraph graph-state API](https://docs.langchain.com/oss/python/langgraph/graph-api)
was checked against the installed builder to keep the active state channels unchanged.
[OpenAIEmbeddings reference](https://reference.langchain.com/python/langchain-openai/OpenAIEmbeddings).

The cleanup also found a duplicate execution path: repository API requests both queued
a PostgreSQL job and scheduled an in-process graph. PostgreSQL jobs are now executed
only by the durable worker; the in-memory API fallback retains its background execution.
A real PostgreSQL regression checks repeated requests leave one queued job and schedule
no API pipeline while preserving the response fields.

Fresh DBs are migrated automatically when the backend starts with `./gradlew bootRun`.
Existing schemas require verified `./gradlew schemaAdopt` before backend startup; the
root development kit exposes `python3 agenthub-backend/dev/manage.py migrate --adopt-existing`.
