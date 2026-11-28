# TodoSphere final implementation report

The remediation branch is `audit/todosphere-final`. It preserves the audited feature commit `86141731495ff819a0e548932380343a13752586`. The original audit records the starting condition. This report records the changes and the evidence available on 2026-11-28.

## Implementation

| Milestones | Delivered |
| --- | --- |
| P1–P3 | Hosted, read-only PR checks. Independently generated JWT keys, secure cookie policy, mutation origin checks, private service defaults and sanitized diagnostics. Automatic issue-branch creation was removed. |
| P4–P7 | Isolated PostgreSQL/Redis tests with an enforced 90% gate. Trusted development release builds, digest-pair tests and scans, signed release records, manual promotion, a serialized migration Job and a journaled blue-green cutover. |
| P8–P10 | Session-family refresh and logout, browser refresh coordination, deadline-aware task transitions, optimistic edit versions, transactionally audited writes, and bounded scheduler claims. Mutable task and audit reads come directly from PostgreSQL. |
| P11–P12 | Owned attachments, opaque keys, deferred cleanup, idempotent LocalStack setup and bounded XLSX/PDF reports. |
| P13–P14 | Reviewed and locked dependency upgrades, patched production image bases, keyboard-friendly dialogs and sorting, mobile navigation, and accessible attachment controls. |
| P15–P16 | Docker Compose, Playwright, Lighthouse, Locust, Kubernetes and image-scan evidence, with reproducible commands and scope limits. |

PostgreSQL owns durable state and audit changes. Redis supports shared request limits. The API uses the same local/S3 storage contract and keeps a PostgreSQL record of pending object cleanup. Prometheus scrapes the internal API in the Compose overlay. KinD retains a single ingress switch and separate backend/frontend Services per color. The operator verifies a release record before executing cluster commands. See [dependency decisions](DEPENDENCY_CHANGES.md), [logic changes](CHANGELOG_AI.md) and [deployment instructions](../CI_CD.md).

## Finding dispositions

| ID | Status | Resolution and evidence |
| --- | --- | --- |
| TS-001 | Fixed | Every committed job uses a GitHub-hosted runner. The repository API listed zero registered self-hosted runners. Local promotion needs an explicit command. |
| TS-002 | Fixed | Startup requires distinct sufficiently long signing keys and an explicit PostgreSQL URL. Tests validate the signing policy and strict JWT claims. |
| TS-003 | Implemented, hosted release pending | The release workflow scans and tests the exact GHCR digest pair before attesting its release record. Promotion checks its signer, source, run, image names and digests. A trusted development push is needed to observe GHCR publication and the attestation. |
| TS-004 | Verified in disposable KinD | The script verifies standby and all dependencies before changing one ingress route. Partial standby and post-switch failures preserved or restored the previous route. |
| TS-005 | Fixed | PostgreSQL serializes rotation per family. One successor wins, the overlap returns a retryable conflict, and confirmed reuse or logout revokes that family. |
| TS-006 | Fixed | Task row locks, edit versions and bounded skip-locked overdue claims prevent competing writers from overwriting or duplicating transitions. |
| TS-007 | Fixed | One named migration Job per release, with a PostgreSQL advisory lock. App replicas only check schema readiness. Local KinD ran migrations as Jobs. |
| TS-008 | Fixed | The service uses opaque attachment IDs and verifies task ownership before download or mutation. PostgreSQL integration verifies cross-user denial. |
| TS-009 | Fixed | Upload is staged, an existing reference survives failed replacement, deletion revokes access immediately and the scheduler retries physical cleanup. Pre-existing ambiguous file keys need owner review. |
| TS-010 | Fixed for the local mode | Public configuration requires HTTPS origins and secure cookies. Forwarded client identity is accepted only from explicitly trusted peers. Live Cloudflare and ingress trust are unverified. |
| TS-011 | Fixed for the local deployment | Development and demo HTTP ports bind to loopback. Internal Kubernetes Services and raw metrics stay off the external route. |
| TS-012 | Fixed for scanned production artifacts | Installed Python and npm audits report zero advisories. Both final production manifests have zero HIGH/CRITICAL Trivy findings at scan time. |
| TS-013 | Fixed | Creation and work start are separate. Deadlines, late completion and reopening use explicit lifecycle rules. Repeat completion preserves its first duration and timestamps. |
| TS-014 | Fixed | Removed the mutable-data Redis cache and its invalidation races. PostgreSQL serves owned task and audit queries. |
| TS-015 | Fixed | Validated sorting and pagination, literal search and stale edit rejection. |
| TS-016 | Fixed | The service handles uniqueness errors from the signup insert. |
| TS-017 | Fixed | Bounded reads, matching supported extensions and signatures, and nginx request limits. Objects are served as authorized downloads. |
| TS-018 | Fixed | Spreadsheet cells containing user text remain literal. Exports have an explicit row limit and preserve UTC timestamps. |
| TS-019 | Fixed | Shared browser refresh, terminal session handling, request cancellation and authenticated downloads. API and Playwright exercise the affected flows. |
| TS-020 | Fixed | Disposable loopback database identity is checked before migrations or resets. Coverage traces SQLAlchemy greenlets, includes the S3 adapter and fails below 90%. |
| TS-021 | Mitigated | SQL pools are bounded. Redis calls are asynchronous and have bounded timeouts. Local fallback and public failure behavior are intentional. |
| TS-022 | Fixed in workflows, hosted verification below | Read-only PR jobs run for every applicable event without result-skipping conditions. Development publication and operator promotion use separate trust paths. |
| TS-023 | Mitigated | Pinned production bases and locked application dependencies, non-root images, bounded connections and isolated runtime verification. Single-node KinD and auxiliary images remain local-demo scope. |
| TS-024 | Mitigated | Real PostgreSQL concurrency, owner isolation, Playwright, Lighthouse and bounded Locust scenarios. Frontend component coverage remains limited. |
| TS-025 | Fixed | Native dialog focus and Escape handling, keyboard sorting and clear status feedback. |
| TS-026 | Updated | Documentation describes setup, migration, scan gates, verified behavior and remaining limits. |
| TS-027 | Fixed for the local design | Bounded request identifiers, sanitized error responses and logs, and no API docs in public mode. |
| TS-028 | Accepted | The SDK targets S3-compatible APIs. LocalStack is verified locally. No real AWS account was used. |
| TS-029 | Accepted | Retained the intentional portfolio stack. Capacity observations are workload-specific and do not imply broader scalability. |
| TS-030 | Fixed | Executable, idempotent LocalStack initialization and readiness that checks the actual bucket. |
| TS-031 | Fixed | Playwright verifies signed-in access to mobile navigation at 390 px and checks for page-wide overflow. |

## Runtime verification

WSL2 Linux amd64, Docker Engine 29.10.0, Compose 5.8.0, Python 3.12.16, uv 0.13.9, Node 22.23.5 and npm 10.9.9 locally. Production frontend builds use Node 24. Local images are linux/amd64.

| Check | Result |
| --- | --- |
| `uv sync --locked --python 3.12`, `npm ci` | Locked installs completed. Production build stages also installed their dependencies from lockfiles. |
| `ruff check .`, `ruff format --check .`, `mypy src`, `bandit -c pyproject.toml -r src -q` | Exit 0. Mypy checked 48 source files. |
| `python scripts/test_backend.py -q --tb=short` from `backend` | Exit 0. 61 passed in 14.26s with 91.39% line coverage, using real PostgreSQL migrations and Redis. |
| `pip-audit` and `npm audit --audit-level=high` | Exit 0. Zero installed advisories across 129 Python distributions and zero reported npm vulnerabilities. |
| `npm run lint`, `npm run format:check`, `npm run build`, `npm run test:coverage` | Exit 0. Four component/client tests passed with 12.50% line coverage. TypeScript strict build passed. Main JavaScript was 275.24 kB, 85.61 kB gzip. |
| `actionlint`, Bash syntax, `git diff --check` | Exit 0 locally. |
| Trivy 0.76.2 with `--severity HIGH,CRITICAL --exit-code 1` | Zero findings on both production images. The production gate uses no ignore list and includes unfixed findings. |

The discarded Debian backend candidate had 53 findings covering 13 distinct HIGH OS advisories without fixes in the scanner database. The replacement is the pinned Python Alpine 3.24 base.

| Production image | Local OCI manifest digest | Docker-reported size | Runtime user |
| --- | --- | ---: | --- |
| Backend | `sha256:0d1065163665cc43ab3bb8f3173fb243d07e921fe197946484c1b681d6472e68` | 294,344,665 bytes | `appuser` |
| Frontend | `sha256:eec53f9c44c14ad9d48228ea90d96f5a84e8a5d64f7185a97416ebcab9b0c650` | 122,860,299 bytes | `nginx` |

### Application and performance

The final image pair started against isolated PostgreSQL, Redis and LocalStack. A one-shot Alembic migration completed. Playwright passed one Chromium scenario in 11.2 seconds, including auth, task status, audit records, LocalStack attachment upload/preview/download/removal, mobile navigation, keyboard focus and logout.

The default dev profile and production with the infrastructure overlay both passed `docker compose config --quiet`, `up --build --wait`, HTTP login-page smoke and PostgreSQL/Redis/storage readiness on unique loopback ports and named volumes. The production overlay also reported a successful Prometheus scrape with `up{job="todosphere-backend"} == 1`.

| Command or workload | Measured result |
| --- | --- |
| `CHECK_PERFORMANCE=1 CHECK_STRESS=1 bash scripts/check-stack.sh` with final images | Exit 0. Lighthouse 13.6.0 login performance 85, accessibility 90, best practices 96 and SEO 91. |
| Locust 2.44.4 mixed workload, four users, 45 s | 150 requests, zero failures, 3.44 requests/s and p95 150 ms. The earlier unconstrained mix received four 429s against the shared loopback write budget. |
| Locust Compose readiness stress, 16 users, 30 s | 1,222 requests, zero failures, 41.48 requests/s and p95 760 ms. Locust's console summary records the final totals. |
| Locust KinD green-slot readiness stress, 24 users, 95 s | 4,033 requests, 55 degraded dependency checks (1.36%), 42.54 requests/s and p95 1,600 ms. Green backend scaled from one to four replicas. Readiness includes calls to PostgreSQL, Redis and LocalStack, so this workload measures the whole stack rather than general user capacity. |

### Kubernetes and delivery

KinD 0.33.0 with Kubernetes 1.37.0, Traefik chart 43.0.0 and Metrics Server 0.8.1. Synthetic credentials and a unique cluster context were used. Initial blue activation and blue-to-green cutover succeeded. Each used a separate completed migration Job. The application pods exposed distinct release headers on the matching slot. The idle blue backend used about 148 MiB and 5 millicores. Under the readiness stress, green CPU utilization crossed the 70% request target and HPA observed four replicas. [Metrics Server 0.8.1](https://github.com/kubernetes-sigs/metrics-server/releases/tag/v0.8.1)

An unavailable standby frontend image left the green ingress unchanged and exited 1. For an otherwise healthy standby, forcing the post-switch health probe to fail returned exit 1 and restored the previous green route and full release identity. Simulating an interrupted journal restored green. Repeating promotion of the active release exited 0 with the same completed migration Job UID. Green HPA later returned to one replica at 3% CPU utilization. These failures were injected only in the disposable cluster.

The public promotion entry point verifies the signed release record, requires a successful hosted run for its exact source SHA, and only accepts the expected backend and frontend GHCR digest paths. The cluster rehearsal invoked the shared local operations with locally built images and synthetic release IDs. GitHub registry publication, the real release attestation and a persistent deployment require later owner-approved release activity.

The feature branch enables hosted quality and PostgreSQL jobs with read-only permissions. Its push trigger cannot enter the trusted development release job. The repository API confirmed both required development checks, one approval, admin enforcement and zero registered repository runners. Keep the persistent runner disconnected while old branches and PRs carry their historical workflow files. [GitHub Actions branch runs](https://github.com/Manan-2805/To-Do-Application/actions?query=branch%3Aaudit%2Ftodosphere-final)

Both hosted jobs passed on `fe1340a`, including the build, dependency and image scans, secret scan and isolated PostgreSQL gate. That run identified a deprecated checkout runtime and two jobs writing the same uv cache key. The follow-up uses Checkout 7, pins uv and disables the contested cache. [Hosted quality run](https://github.com/Manan-2805/To-Do-Application/actions/runs/46141360853) · [Hosted PostgreSQL run](https://github.com/Manan-2805/To-Do-Application/actions/runs/46141360847)

## Existing pull requests

The 2026-11-28 GitHub inventory showed 17 open PRs, all blocked and targeting `development`. PR #25 remains open as the historical feature baseline. The replacement PR needs owner approval. After it lands and passes its checks, review #26, #27, #28, #29, #30, #32, #34 and #39 for closure because the rewritten delivery or dependency choices supersede their patches. Defer standalone coordinated-major changes in #31 and #36. Re-evaluate #35, #37, #38, #40 and #41 against the replacement lockfiles before closing them. #44 needs a supported FastAPI/Starlette update with an actual lock change. [Open PR inventory](https://github.com/Manan-2805/To-Do-Application/pulls?q=is%3Apr+is%3Aopen)

## Updated ratings

| Category | /10 | Rationale |
| --- | ---: | --- |
| Architecture and maintainability | 8.0 | Clear application boundaries and one deployment path. The release operator script still needs familiarity with the journal. |
| Backend and business logic | 8.0 | Explicit lifecycle, server-side ownership and focused concurrency checks. |
| Frontend and user experience | 7.5 | Common browser workflows pass on desktop and mobile widths. Component and browser breadth remain modest. |
| Database and data integrity | 8.5 | Real migrations, task row locks, edit versions and transactional audit evidence. |
| Authentication and security | 8.0 | Strict signing configuration, session-family rotation, isolation and locked scans. Public proxy behavior remains outside observed evidence. |
| Storage and background processing | 8.0 | Local and LocalStack lifecycle checks and bounded scheduler claims. Cleanup may lag on storage errors. |
| Testing and code quality | 8.0 | Enforced backend coverage, strict types, lint, coverage of real SQL races and Chromium smoke. |
| Performance and reliability | 7.0 | Mixed load passed. The heavier single-node dependency check measured a degradation threshold. |
| Docker and containerization | 8.5 | Both production images build, run without root and pass the image gate. The Compose profiles start from new volumes. |
| Kubernetes and CI/CD | 8.0 | Local migration, rollback and HPA have runtime evidence. Hosted release publication and attestation remain pending. |
| Documentation | 8.5 | Commands and capability claims include scope and observed limits. |
| Portfolio and interview value | 9.0 | Demonstrable application flows, database races, storage safety, scans and single-node release recovery. |
| Production readiness | 5.0 | Public routing, persistent delivery and capacity beyond the rehearsal still need evidence. |
| Overall project quality | 8.0 | Credible local portfolio release pending the hosted checks and owner review. |

## Portfolio and interview demonstration

1. Start from the [clean checkout instructions](../README.md). Create a task with an image, begin work, complete it twice and compare its timestamps. Show the dashboard and audit trail.
2. Run the PostgreSQL suite and point to the tests for concurrent refresh, repeated completion, and attachment ownership. Explain the difference between locking a session family and limiting unrelated users.
3. Run the image-pair smoke, then query Prometheus in the Compose overlay. Show how the branch checks, SHA-pinned actions and OCI digests belong to the release process.
4. Walk through the disposable KinD rehearsal: one migration Job, standby dependency checks, one ingress route and rollback before accepting a failed release.

Portfolio wording supported by the local evidence: **Built a FastAPI and React task manager with PostgreSQL-backed session rotation, concurrency-safe task transitions, owned LocalStack attachments and a verified backend coverage gate.** Include blue-green rehearsal results with their local scope.

Local demonstration is the default. Explicitly scoped limits include single-node KinD, limited measured load, LocalStack-only storage verification, manual promotion, 5 MiB attachments, 10,000-row exports, basic Prometheus monitoring and a short access-token expiry window after logout. Live Cloudflare, commercial availability, capacity, and AWS deployment require separate evidence.
