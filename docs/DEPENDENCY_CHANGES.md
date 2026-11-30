# Dependency changes

| Area | Change | Reason |
| --- | --- | --- |
| Backend signing | PyJWT 2.13.0 → 2.15.1 | Refresh the deployed signing library following image and Python advisory results. |
| Backend transitives | aiohttp 3.14.1 → 3.14.5, anyio 4.14.0 → 4.14.2 on Python 3.12, Pillow 12.2.0 → 13.0.0, urllib3 2.7.0 → 2.8.0 | Address reported runtime advisories within the SDK and reporting dependency constraints. |
| Backend rate limiting | Remove SlowAPI 0.1.10 and limits 5.8.0 | Use the existing async Redis client for bounded request accounting. |
| Backend tooling | Refresh Brotli 1.2.1, certifi 2026.11.20, filelock 4.3.2, msgpack 1.2.4, multidict 6.9.1, pip 26.3, virtualenv 21.15.14 and Werkzeug 3.1.9 | Apply audit fixes to the installed development graph. Exact resolutions and related transitive updates are recorded in the uv lock. |
| Frontend | React Router DOM 7.17.0 → 7.18.7, Vite 7.3.5 → 7.3.8 | Fix the reported runtime redirect issue and update the compatible Vite release line. |
| Browser tooling | Vitest and the V8 provider 3.2.6 → 5.1.2. Node types aligned to 24.19.4 | Remove the vulnerable Tinypool dependency path and align type checking with the supported Node runtime. |
| Lighthouse | 12.8.2 → 13.6.0 | Replace the vulnerable Puppeteer and transitive browser-tool paths. The supported Node 22.19+ requirement fits the Node 24 build and CI. |
| Container bases | Python 3.12.16 on Alpine 3.24 for release and Debian trixie for local development. Node 24 and nginx 1.30 on Alpine 3.23 | The Debian production candidate reported 13 distinct unfixed HIGH OS advisories. The pinned Alpine production candidate used compatible wheels, passed the browser stack, and reported zero HIGH/CRITICAL findings. |
| GitHub Actions | Checkout 4.2.2 → 7.0.0 and upload-artifact 4 → 7.0.0 | Use supported Node 24 action runtimes. Both actions are pinned by full commit SHA. |

External package references. [Official Python images](https://hub.docker.com/_/python) · [Lighthouse 13.6.0 release](https://github.com/GoogleChrome/lighthouse/releases/tag/v13.6.0).

## Repository cleanup

- Removed the development-only Faker requirement (locked version 40.23.0, previous constraint `>=25.0.0`). Its only consumer was the retired CI data generator. The development seed script uses its own sample data. Owner approved the removal.
- Removed the resulting orphaned Windows-only `tzdata` 2026.2 lock entry with owner approval. Linux containers supply timezone data via the OS.
- Updated Alembic's transitive Mako lock entry from 1.3.12 to 1.4.2 with owner approval. This addresses GitHub's moderate Windows advisory. [GHSA-5639-2j2p-m4mx](https://github.com/advisories/GHSA-5639-2j2p-m4mx)

Routine Dependabot PR review:

| PRs | Disposition |
| --- | --- |
| #27, #32, #38, #39 | Superseded by the current Trivy action, React Router, typescript-eslint, and Lighthouse versions. |
| #28, #30 | Superseded by the removal of the comment action and replacement of TruffleHog with Gitleaks. |
| #44 | Old FastAPI range-only change. The current lock passed dependency auditing. |
| #46 | Routine pinned-action upgrades. The current pins passed the hosted verification. |
| #47, #48, #52, #53 | Broad runtime and tooling version groups. Keep the current locked sets and take targeted security fixes through the security-only workflow. |
| #49, #50, #51 | Standalone major changes to ESLint, Node types, and the React Vite plugin. Keep the validated ESLint, Node 24, and Vite 7 configuration. |
