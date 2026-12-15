# DocuMind AI CI/CD audit

## Outcome

The local CI-equivalent backend suite passed **261 tests**, with no failures or skips, against an isolated PostgreSQL database. The frontend clean install, audit and production build passed. The current-file Gitleaks scan found zero issues. A new GitHub Actions run is still required to confirm the hosted environment.

The original GitHub run is [49478464817](https://github.com/nagarevenkatesh/DocuMind-AI/actions/runs/49478464817) for commit `aaafa42`. GitHub reported failure in the backend test step and frontend dependency audit, with containers passing. Job log download returned HTTP 403, so detailed causes below come from local reproduction and the workflow configuration.

| Area | Original issue | Fix applied | Validation |
| --- | --- | --- | --- |
| Backend | 23 failures in the initial PostgreSQL run, including async lazy loading, stale grounding fixtures and path handling | Avoid loading messages when creating an empty conversation, normalize Windows filenames, return the persisted upload version, align test fixtures with authorization and citation checks | 261 passed |
| Frontend | npm audit reported 6 vulnerabilities, 5 high and 1 moderate | Updated compatible transitive versions in the lockfile | npm audit found 0, build passed |
| Containers | Hosted job passed | Retained Compose services, aligned builds to constrained CPU PyTorch and Node 24 | All three images built, API and Nginx proxy smoke tests passed |
| Database | Running pytest without `TEST_DATABASE_URL` triggers the safety gate | Kept the gate and existing healthy PostgreSQL service and dedicated `documind_test` URL; tested against an isolated database | Fresh migrations and repeat upgrade passed |
| Security | Four historical Gitleaks findings, plus vulnerable setuptools in the original Python environment | Replaced truncated token examples and dummy test value, constrained setuptools, audited installed packages | Current scan 0, Python audit 0 |
| CI/CD | Node 20 and older action runtimes, floating Python dependencies | Pinned actions and Python dependency versions, isolated the CI environment, used CPU PyTorch and Node 24 | Clean environment validated locally |

## Database and backend

The existing workflow already supplied `TEST_DATABASE_URL` and `DATABASE_URL` to a PostgreSQL 16 service. The fixture intentionally refuses missing or non-test database URLs. The reported missing-variable error occurs outside that configured job when the variable is absent. No safety checks were relaxed.

`backend/app/conversation/store.py` accessed an unloaded relationship after an async flush, producing `MissingGreenlet`. Newly created conversations now return an empty message list without loading the relationship. `backend/app/ingestion/file_validator.py` handles both Windows and POSIX separators on Linux. `backend/app/api/v1/documents.py` returns the stored version number on upload.

Tests now supply authorized test document IDs where isolated RAG unit tests use fake chunks, provide valid citation markers in test LLM responses, start the application lifespan for readiness checks and exercise cache hits with actual uploaded evidence. The comparison test supplies deterministic test-only LLM output. Existing security assertions remain active. The previously edited logging test contained Markdown fences around Python, which were removed while preserving the test changes.

The initial run produced 23 failures and 238 passes. Intermediate runs reached 251 passes with 10 failures and 260 passes with one failure. The final clean Python 3.11 environment produced `261 passed in 36.16s`. The suite used real PostgreSQL and cached real embedding models. No SQLite fallback was used.

Alembic upgraded the disposable database through revisions `0001` and `0002`. Repeating `alembic upgrade head` and `alembic current` returned `0002_document_lifecycle (head)`. No application database or volume was reset.

## Security and dependencies

Gitleaks v8.30.1 scanned all six local commits and reported four historical `generic-api-key` findings in `docs/api-reference.md`, `docs/api-design.md` twice and `backend/tests/observability/test_logging_and_metrics.py`. The three documentation snippets were explicitly truncated and could not be decoded as complete JWTs. The historical test contained a Google-prefix-shaped string, but no complete standard-length Google API key was found. No live credential validity check was performed. If a real credential was ever committed, revoke it with its issuer. Historical findings remain in Git history and require explicit approval before any history rewrite.

The current scan covered tracked and nonignored untracked workspace files using a temporary copy. It returned zero findings. Ignored local secrets were deliberately excluded. Only `.env.example` was tracked among environment and key files. No API credentials were printed.

The Python audit identified three advisories for the original setuptools installation. The updated version passed the audit. CI audits the installed environment with the CPU PyTorch local version suffix normalized to its upstream PyPI version. `pip-audit` reported no known vulnerabilities. Its pinned-requirements mode recommends hashes, which are not yet provided.

The workflow pins action commits, disables checkout credential persistence and uses a Python 3.11 virtual environment. Linux Python constraints are shared with the backend image. CPU PyTorch avoids installing unused CUDA packages. The frontend Docker build and CI use Node 24 because [Node 20 is end of life](https://nodejs.org/en/about/eol). The action runtime changes follow the official [checkout](https://github.com/actions/checkout), [setup-python](https://github.com/actions/setup-python) and [setup-node](https://github.com/actions/setup-node) releases.

## Files changed

- `.github/workflows/ci.yml`
- `backend/Dockerfile`, `backend/requirements.txt`, `backend/requirements-ci.txt`, `backend/constraints-py311-linux.txt`
- `backend/app/api/v1/documents.py`, `backend/app/conversation/store.py`, `backend/app/ingestion/file_validator.py`
- `backend/tests/cache/test_chat_cache_flow.py`, `backend/tests/observability/test_health_probes.py`, `backend/tests/observability/test_logging_and_metrics.py`
- `backend/tests/rag/test_phase3_grounding.py`, `backend/tests/rag/test_rag_service.py`, `backend/tests/security/test_summarization_and_compare.py`
- `backend/tests/test_chat_api.py`, `backend/tests/test_e2e_phase4.py`, `backend/tests/test_e2e_phase5.py`, `backend/tests/test_e2e_phase7.py`
- `frontend/Dockerfile`, `frontend/package-lock.json`
- `docs/api-design.md`, `docs/api-reference.md`, `CI_CD_AUDIT_REPORT.md`

## Commands and results

The following commands show the checks run. The backend commands ran inside the disposable runner with `TEST_DATABASE_URL` and `DATABASE_URL` set to its isolated PostgreSQL database. The clean environment was `/tmp/ci-venv`.

```sh
python -m venv /tmp/ci-venv
/tmp/ci-venv/bin/python -m pip install --no-deps --index-url https://download.pytorch.org/whl/cpu 'torch==2.15.0+cpu'
/tmp/ci-venv/bin/python -m pip install -r requirements-ci.txt
export PATH=/tmp/ci-venv/bin:$PATH
PYTHONPYCACHEPREFIX=/tmp/ci-pycache python -m compileall -q app tests
python -m pip check
python -m pip freeze --all | sed -E 's/^(torch==[^+]+)\+cpu$/\1/' > /tmp/ci-clean-audit.txt
pip-audit --strict --no-deps --disable-pip --progress-spinner off -r /tmp/ci-clean-audit.txt
alembic upgrade head
alembic current
python -m pytest tests -q --tb=short --show-capture=no
```

Frontend commands from `frontend` were `npm ci`, `npm audit --audit-level=high` and `npm run build`. No lint or test scripts are configured. The build completed with Vite 6.4.6.

Compose commands were `docker compose config --quiet` and `docker compose build backend migrate frontend`. Gitleaks used `git /repo --redact --log-opts=--all` for history and `dir /scan --redact` for the temporary current-file copy. `git diff --check` passed.

The built migration image successfully ran `alembic upgrade head` against the disposable database. The backend image passed `python -m pip check` and its readiness endpoint. The frontend image served the SPA and proxied API readiness. `nginx -t` passed. The first proxy probe used `localhost`, which resolved to IPv6 while Nginx listens on IPv4. Repeating it with `127.0.0.1` passed. Both the real embedding model and cross-encoder also loaded from a fresh Hugging Face cache without credentials.

## Remaining limitations

The hosted workflow has not been rerun. Model downloads require network access on a fresh runner. Real Groq calls were not made and no Groq secret is required for CI. Configure `LLM_API_KEY` securely in the deployment environment when using Groq. The historical findings remain until explicitly approved remediation. Dependency pins are platform-specific and need periodic review. No code was pushed.

The existing password hash uses PBKDF2-HMAC-SHA256 with 100,000 iterations, below the [OWASP guidance](https://cheatsheetseries.owasp.org/cheatsheets/Password_Storage_Cheat_Sheet.html). Plan a versioned hash upgrade with legacy verification. The frontend also stores bearer tokens in local storage, which makes them accessible to injected JavaScript if an XSS flaw exists. A migration to secure, HttpOnly cookies would require coordinated CSRF and session changes. See [OWASP session guidance](https://cheatsheetseries.owasp.org/cheatsheets/Session_Management_Cheat_Sheet.html). No XSS exploit was established in this audit.
