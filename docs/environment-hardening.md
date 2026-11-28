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

The current startup schema initializer remains legacy behavior pending the shared
backend migration ownership change. These tests currently initialize only the disposable
test container, never an existing developer or production database.
