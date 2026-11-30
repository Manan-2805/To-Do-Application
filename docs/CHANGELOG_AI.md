# AI implementation changelog

## Runner and configuration hardening

- Removed the automatic self-hosted deployment workflow and moved PR heavy verification to hosted runners. Main branch source validation now checks the head repository as well as the branch.
- Require distinct JWT keys and explicit PostgreSQL configuration, select test behavior through an explicit application mode, and bound per-worker database connections.
- Enforce 90% backend coverage and use PostgreSQL fixtures provisioned from a disposable, independently verified test database.

## Session integrity

- Serialize refresh and logout per session family, enforce one successor per token, and revoke only the affected family after reuse outside the overlap window.
- Apply cookie expiry and security attributes to the response browsers receive. Map duplicate signup conflicts at the insert and cap login input.

## Task lifecycle and read consistency

- Separate creation from work start, preserve original deadlines and completion data, and handle late completion and missed-task reopening under row locks.
- Claim bounded overdue tasks without blocking competing scheduler replicas, add edit versions, constrain sorting and search, and read mutable task and audit state directly from PostgreSQL.

## Attachments and exports

- Track staged uploads and deferred object cleanup in PostgreSQL, use opaque attachment keys, and preserve the prior reference on storage failures.
- Bound multipart reads, enforce supported image signatures and authorize attachment download and removal through the owning task.
- Export explicit spreadsheet text, enforce row limits and generate reports off the request event loop.
- Limit mutation origins, redact diagnostics, and keep core readiness available during optional storage outages.

## Container startup

- Generate private, per-stack local credentials, bind development ports to loopback, and run migrations as one-shot Compose services.
- Default to one Granian worker per pod with signal forwarding and align frontend images with a supported Node line.

## Hosted image verification

- Run PR verification without registry writes and publish only per-run candidate tags after trusted development pushes.
- Scan and smoke-test the exact published digest pair, then attest a release record only after the required checks succeed.
- Disable issue-triggered branch creation and keep persistent runners outside the checked-in workflow path.
- Pin the hosted uv version and disable shared uv caching to avoid contention between the two hosted gates. Use the supported Node 24 checkout and artifact actions.

## Manual deployment

- Resolve only attested release records from the protected hosted workflow, migrate in one serialized Job, and switch a single ingress route between paired blue/green Services.
- Journal cutovers, verify release identity through standby and ingress, and restore the prior route on verification failures.
- Treat a missing standby port-forward as a failed verification and wait for the LocalStack bucket in Kubernetes readiness.
- Require PostgreSQL, Redis, and attachment readiness when verifying either the standby or the switched ingress.
- Trace SQLAlchemy greenlets in coverage, include the S3 adapter in accounting, remove the unused tracing stub, and redact scheduler exceptions.
- Exercise attachment preview, download, and removal in Playwright and connect Lighthouse to an isolated Chromium instance over a random loopback port.
- Pace mixed-workload writes within the shared loopback rate limit and add a separate read-only readiness stress run.
- Allow per-run local Compose ports and volume names, align PostgreSQL and Redis versions, lower the database connection budget, and let Prometheus and LocalStack share the application's Compose network through the infrastructure overlay.

## Application controls and accessibility

- Replace synchronous SlowAPI calls with bounded async Redis checks, constrain trusted client-address headers, and reserve the in-memory fallback for local mode.
- Share browser refresh requests, preserve session errors, and use the authenticated request path for downloads.
- Restore mobile navigation and native keyboard dialog behavior, add keyboard sorting and status feedback, and expose owned attachment viewing and removal.

## Local UI and reporting

- Use warm frosted surfaces and responsive navigation across both color modes.
- Add password visibility controls and form hints for native autofill. Offer supported browsers a password save after successful sign-in.
- Reject past selections in the task editor and allow metadata edits that preserve historical deadlines.
- Open owned task images in a dedicated tab through the existing authenticated attachment route. Keep file replacement and removal in Edit Task.
- Save display preferences per browser and use them on task and audit timestamps and both export types. Wrap report cells and keep stored deadlines in UTC.
- Seed a dedicated local development account with 96 tasks in four statuses. A repeat run preserves an existing account.
- Remove the solid secondary fills from cards and tables. Use native browser POST forms for sign-in and sign-up, with successful sign-up opening the dashboard in a new session.

## Final CI/CD workflow

- Consolidated PR quality and PostgreSQL/Redis tests into the hosted PR workflow. The trusted release workflow reuses these checks on the final merge SHA and scans both images before publishing their digests.
- Added a workflow-restricted KinD test stage and a hosted signature of successful lab evidence. The main PR gate checks the protected development tip, workflow attempts, signatures and exact image pair.
- Extended the rollout journal to cover post-switch browser, load and readiness failures and stale candidates. Added startup probes, pre-migration PostgreSQL restore testing, and read-only obsolete-candidate reporting.
- Added a staged secret scan, issue template, and setup and troubleshooting guidance. Application code and dependency manifests are unchanged.

- Switched the release lab to GitHub-hosted KinD with the owner's approval. The lab provisions a new cluster with synthetic credentials, scoped registry access and the locked test tools. No self-hosted workflow can run on the development laptop.
- Corrected the lab's Node setup action pin to match the passing PR workflow after the first hosted candidate published both images and the lab failed during action resolution.

## Repository cleanup

- Removed the retired CI seed, unused starter visuals and unused Lighthouse CI configuration. The development seed and the CLI Lighthouse smoke remain available.
- Removed the unreferenced synchronous password verifier and unused application exception. Sign-in still uses the asynchronous verifier.
- Removed the temporary audit branch trigger. The hosted PR gate and exact-candidate checks continue to run on their active entry points.
- Configured Dependabot for security updates and made release tooling independent of the old repository slug. Updated the local scan defaults to match the TodoSphere Compose project.
- Fixed an intermittent rollout fixture failure by having its fake kubectl consumer read stdin as the real command does. Added diagnostics when a simulated route or journal differs from expectations.
- Replaced the temporary audit and planning artifacts with setup, architecture, and operations guides for the project and both applications.
