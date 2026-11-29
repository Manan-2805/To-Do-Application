# TodoSphere Git and CI/CD reference

This is the branch and workflow snapshot taken before the final pipeline changes. See the [current CI/CD guide](../CI_CD.md) for the replacement architecture.


GitHub snapshot taken 2026-11-29 for `Manan-2805/To-Do-Application`. The repository is public and defaults to `development`. GitHub showed 20 remote branches, 39 pull requests, and zero registered self-hosted runners. The open PRs target `development`. [Repository branches](https://github.com/Manan-2805/To-Do-Application/branches) · [Pull requests](https://github.com/Manan-2805/To-Do-Application/pulls) · [Actions](https://github.com/Manan-2805/To-Do-Application/actions)

The local branches are `audit/todosphere-final` and `development`. The published audit commit `f933ba0` was 14 commits ahead of `development` and 57 ahead of `main` in this snapshot. The UI follow-up was developed locally on `audit/todosphere-final`.

## Pipeline defined on the audit branch

| Event | Workflow | What happens |
| --- | --- | --- |
| Local file change or commit | None | Local Compose can reload files. GitHub Actions needs a matching GitHub event. |
| Push to `audit/todosphere-final` | PR Quality Gate and Heavy Testing | GitHub-hosted jobs verify ancestry, formatting, types, dependencies, frontend tests, branch secrets, and both built images. Heavy Testing runs isolated PostgreSQL/Redis integration tests with the 90% backend gate. The job title `Build, Scan and Push` matches existing branch protection. The audit branch push has read-only permissions and builds local runner images. |
| PR opened, reopened, or updated against `development` or `main` | PR Quality Gate and Heavy Testing | Run the same hosted gates for the PR. A newer run replaces an older run for that PR. |
| PR opened, reopened, or updated against `main` | Protect Main Branch | Also requires the source to be this repository's own `development` branch. |
| Push to `development` with the audit workflow present | Verified Release Images | Runs lint, types, audits and tests. Builds and publishes one candidate tag per component with the SHA, run and attempt. Scans the exact digests, then runs Compose readiness, Chromium, Lighthouse and Locust against that pair. After success it uploads an attested `release.json`. Only that attested record makes a candidate eligible for promotion. |
| Operator runs `scripts/deploy-release.sh` | Manual KinD promotion | Verifies the record signer, source SHA, successful hosted run and image digests. Takes the deployment lock, waits for one migration Job, checks standby, switches ingress and restores the previous route on failed checks. The journal supports recovery after an interrupted cutover. |
| Dependabot schedule | Dependabot Updates | The audit branch config groups weekly updates for uv, npm and GitHub Actions. GitHub uses the config on its default branch. |
| Push straight to `main`, or issue opened | No audit-branch release workflow | The audit branch defines the release trigger on `development` and removes issue-driven branch creation. |

The last published audit commit passed both branch workflows. Trusted GHCR publication and manual promotion require a later eligible `development` release. [Quality gate at f933ba0](https://github.com/Manan-2805/To-Do-Application/actions/runs/46141686643) · [PostgreSQL gate at f933ba0](https://github.com/Manan-2805/To-Do-Application/actions/runs/46141686627)

## Workflow versions on GitHub’s default branch

`development` still points to `a60ed06` and contains the older workflow files. Keep the persistent runner disconnected while these definitions remain in use.

| Legacy workflow | Trigger and behavior in the checked default branch |
| --- | --- |
| Auto Branch on Issue | An opened issue can create a branch through a hosted job with write permissions. |
| PR Quality Gate | A PR targeting `development` with matching paths runs the legacy hosted checks and image workflow. Its title-based conditions can skip jobs. |
| Heavy Testing | Approving a PR review or adding the `run-heavy-tests` label can queue jobs for a matching self-hosted Windows KinD runner. |
| Deploy to Development | A push to `development` can queue the legacy deployment on that self-hosted runner. |
| Protect Main Branch | A PR targeting `main` runs the legacy source-branch check. |
| Dependabot Updates | Updates pip, npm and GitHub Actions weekly according to the existing default-branch config. |

The live branch protection API showed one required approval for both `development` and `main`. It listed `Build, Scan and Push` and `Run Heavy Tests` for `development` and no required status-check contexts for `main`. No branch protection changes were made.

## All remote branches

| Branch | Commit |
| --- | --- |
| `audit/todosphere-final` | [`f933ba0`](https://github.com/Manan-2805/To-Do-Application/commit/f933ba05be7b1dd4c42132f7bcdeadef0aa63a7b) |
| `dependabot/github_actions/actions/checkout-7` | [`b3fe24d`](https://github.com/Manan-2805/To-Do-Application/commit/b3fe24def5ed1e78ffbc5ec763bd995915994ebc) |
| `dependabot/github_actions/aquasecurity/trivy-action-0.36.0` | [`7b71b7c`](https://github.com/Manan-2805/To-Do-Application/commit/7b71b7cb7478618d3b6200a2898af15b6d073107) |
| `dependabot/github_actions/docker/setup-buildx-action-4` | [`556ca00`](https://github.com/Manan-2805/To-Do-Application/commit/556ca007fe99c602a45638cd380d9ff4b64c89ea) |
| `dependabot/github_actions/peter-evans/create-or-update-comment-5` | [`d1193f1`](https://github.com/Manan-2805/To-Do-Application/commit/d1193f102616e9d04e51da3d28301cb1f83cd3df) |
| `dependabot/github_actions/trufflesecurity/trufflehog-3.95.6` | [`d4cd782`](https://github.com/Manan-2805/To-Do-Application/commit/d4cd78236fb17d2dc48422c2d3911a50c136cb4b) |
| `dependabot/npm_and_yarn/frontend/eslint-10.6.0` | [`2272d37`](https://github.com/Manan-2805/To-Do-Application/commit/2272d37f9850ecffecb919e50d15c5b0e90a0d2d) |
| `dependabot/npm_and_yarn/frontend/globals-17.7.0` | [`e2a164d`](https://github.com/Manan-2805/To-Do-Application/commit/e2a164d1f8a2608c7aeb601338f9775c60ac0e17) |
| `dependabot/npm_and_yarn/frontend/lighthouse-13.4.0` | [`fa6f59a`](https://github.com/Manan-2805/To-Do-Application/commit/fa6f59a6cb1b364162f2669b86be1912264e9c48) |
| `dependabot/npm_and_yarn/frontend/lucide-react-1.22.0` | [`7016634`](https://github.com/Manan-2805/To-Do-Application/commit/70166348979965edc1002f82b8bccb9dac4413f9) |
| `dependabot/npm_and_yarn/frontend/playwright/test-1.61.1` | [`4317f14`](https://github.com/Manan-2805/To-Do-Application/commit/4317f14f8fecba90bcb7192529eb48a184fd5a25) |
| `dependabot/npm_and_yarn/frontend/prettier-3.9.1` | [`7af168a`](https://github.com/Manan-2805/To-Do-Application/commit/7af168adadc77edc98fa7431a0f581c2abf56709) |
| `dependabot/npm_and_yarn/frontend/react-router-dom-7.18.0` | [`425bc0a`](https://github.com/Manan-2805/To-Do-Application/commit/425bc0a4dfbd0f6947881753974a18ddac8ace9d) |
| `dependabot/npm_and_yarn/frontend/types/node-26.0.1` | [`55c2ba5`](https://github.com/Manan-2805/To-Do-Application/commit/55c2ba5b7a5ba2b6717f867814a6f03a7f1ca631) |
| `dependabot/npm_and_yarn/frontend/typescript-eslint-8.62.0` | [`b6b3d2e`](https://github.com/Manan-2805/To-Do-Application/commit/b6b3d2e5a3c6d9172a337adfce62faa5cf7d491d) |
| `dependabot/npm_and_yarn/frontend/vitejs/plugin-react-6.0.3` | [`c4b073e`](https://github.com/Manan-2805/To-Do-Application/commit/c4b073e90a4be5ff112fe9e457d1e1301c7bce03) |
| `dependabot/pip/backend/fastapi-gte-0.111.0-and-lt-0.142.0` | [`0792a16`](https://github.com/Manan-2805/To-Do-Application/commit/0792a16be1d67beb2b6012c550d929389b363b29) |
| `development` | [`a60ed06`](https://github.com/Manan-2805/To-Do-Application/commit/a60ed06d024d5f54a35725d5e8f21d63e757c831) |
| `feature/issue-24` | [`8614173`](https://github.com/Manan-2805/To-Do-Application/commit/86141731495ff819a0e548932380343a13752586) |
| `main` | [`976db3a`](https://github.com/Manan-2805/To-Do-Application/commit/976db3aa3671f39780d1c624bac9ff695ff76c9a) |

## All pull requests

17 open, 11 merged and 11 closed without a merge.

| PR | State | Source → target | Title |
| --- | --- | --- | --- |
| [#44](https://github.com/Manan-2805/To-Do-Application/pull/44) | Open | `dependabot/pip/backend/fastapi-gte-0.111.0-and-lt-0.142.0` → `development` | chore(deps): update fastapi requirement from <0.137.0,>=0.111.0 to >=0.111.0,<0.142.0 in /backend |
| [#43](https://github.com/Manan-2805/To-Do-Application/pull/43) | Closed | `dependabot/pip/backend/fastapi-gte-0.111.0-and-lt-0.141.0` → `development` | chore(deps): update fastapi requirement from <0.137.0,>=0.111.0 to >=0.111.0,<0.141.0 in /backend |
| [#42](https://github.com/Manan-2805/To-Do-Application/pull/42) | Closed | `dependabot/pip/backend/fastapi-gte-0.111.0-and-lt-0.140.0` → `development` | chore(deps): update fastapi requirement from <0.137.0,>=0.111.0 to >=0.111.0,<0.140.0 in /backend |
| [#41](https://github.com/Manan-2805/To-Do-Application/pull/41) | Open | `dependabot/npm_and_yarn/frontend/prettier-3.9.1` → `development` | chore(deps-dev): bump prettier from 3.8.4 to 3.9.1 in /frontend |
| [#40](https://github.com/Manan-2805/To-Do-Application/pull/40) | Open | `dependabot/npm_and_yarn/frontend/playwright/test-1.61.1` → `development` | chore(deps-dev): bump @playwright/test from 1.60.0 to 1.61.1 in /frontend |
| [#39](https://github.com/Manan-2805/To-Do-Application/pull/39) | Open | `dependabot/npm_and_yarn/frontend/lighthouse-13.4.0` → `development` | chore(deps-dev): bump lighthouse from 12.8.2 to 13.4.0 in /frontend |
| [#38](https://github.com/Manan-2805/To-Do-Application/pull/38) | Open | `dependabot/npm_and_yarn/frontend/typescript-eslint-8.62.0` → `development` | chore(deps-dev): bump typescript-eslint from 8.61.1 to 8.62.0 in /frontend |
| [#37](https://github.com/Manan-2805/To-Do-Application/pull/37) | Open | `dependabot/npm_and_yarn/frontend/lucide-react-1.22.0` → `development` | chore(deps): bump lucide-react from 1.21.0 to 1.22.0 in /frontend |
| [#36](https://github.com/Manan-2805/To-Do-Application/pull/36) | Open | `dependabot/npm_and_yarn/frontend/eslint-10.6.0` → `development` | chore(deps-dev): bump eslint from 9.39.4 to 10.6.0 in /frontend |
| [#35](https://github.com/Manan-2805/To-Do-Application/pull/35) | Open | `dependabot/npm_and_yarn/frontend/globals-17.7.0` → `development` | chore(deps-dev): bump globals from 17.6.0 to 17.7.0 in /frontend |
| [#34](https://github.com/Manan-2805/To-Do-Application/pull/34) | Open | `dependabot/npm_and_yarn/frontend/types/node-26.0.1` → `development` | chore(deps-dev): bump @types/node from 26.0.0 to 26.0.1 in /frontend |
| [#33](https://github.com/Manan-2805/To-Do-Application/pull/33) | Closed | `dependabot/pip/backend/fastapi-gte-0.111.0-and-lt-0.139.0` → `development` | chore(deps): update fastapi requirement from <0.137.0,>=0.111.0 to >=0.111.0,<0.139.0 in /backend |
| [#32](https://github.com/Manan-2805/To-Do-Application/pull/32) | Open | `dependabot/npm_and_yarn/frontend/react-router-dom-7.18.0` → `development` | chore(deps): bump react-router-dom from 7.17.0 to 7.18.0 in /frontend |
| [#31](https://github.com/Manan-2805/To-Do-Application/pull/31) | Open | `dependabot/npm_and_yarn/frontend/vitejs/plugin-react-6.0.3` → `development` | chore(deps-dev): bump @vitejs/plugin-react from 5.2.0 to 6.0.3 in /frontend |
| [#30](https://github.com/Manan-2805/To-Do-Application/pull/30) | Open | `dependabot/github_actions/trufflesecurity/trufflehog-3.95.6` → `development` | chore(deps): bump trufflesecurity/trufflehog from 3.95.2 to 3.95.6 |
| [#29](https://github.com/Manan-2805/To-Do-Application/pull/29) | Open | `dependabot/github_actions/actions/checkout-7` → `development` | chore(deps): bump actions/checkout from 4 to 7 |
| [#28](https://github.com/Manan-2805/To-Do-Application/pull/28) | Open | `dependabot/github_actions/peter-evans/create-or-update-comment-5` → `development` | chore(deps): bump peter-evans/create-or-update-comment from 4 to 5 |
| [#27](https://github.com/Manan-2805/To-Do-Application/pull/27) | Open | `dependabot/github_actions/aquasecurity/trivy-action-0.36.0` → `development` | chore(deps): bump aquasecurity/trivy-action from 0.35.0 to 0.36.0 |
| [#26](https://github.com/Manan-2805/To-Do-Application/pull/26) | Open | `dependabot/github_actions/docker/setup-buildx-action-4` → `development` | chore(deps): bump docker/setup-buildx-action from 3 to 4 |
| [#25](https://github.com/Manan-2805/To-Do-Application/pull/25) | Open | `feature/issue-24` → `development` | Verify PR Quality Gate and CI/CD Pipeline |
| [#23](https://github.com/Manan-2805/To-Do-Application/pull/23) | Merged | `feature/issue-22` → `development` | feature/issue-22: Optimize workflow tagging and space cleanup |
| [#21](https://github.com/Manan-2805/To-Do-Application/pull/21) | Merged | `fix/kind-load-images` → `development` | fix: load Docker images into KinD cluster directly [skip pr-check] |
| [#20](https://github.com/Manan-2805/To-Do-Application/pull/20) | Merged | `fix/backend-cors-configmap` → `development` | fix: backend CORS_ORIGINS in ConfigMap and PERFORMANCE_TEST for cluster [skip pr-check] |
| [#19](https://github.com/Manan-2805/To-Do-Application/pull/19) | Merged | `fix/kind-ghcr-pull-secret` → `development` | ci: fix KinD GHCR image pull auth [skip pr-check] |
| [#18](https://github.com/Manan-2805/To-Do-Application/pull/18) | Merged | `fix/deploy-credential-fallback` → `development` | ci: fix deploy credential fallback [skip pr-check] |
| [#17](https://github.com/Manan-2805/To-Do-Application/pull/17) | Merged | `feature/issue-16` → `development` | test: validate CI/CD pipeline features [skip pr-check] |
| [#15](https://github.com/Manan-2805/To-Do-Application/pull/15) | Closed | `dependabot/npm_and_yarn/frontend/eslint/js-10.0.1` → `development` | chore(deps-dev): bump @eslint/js from 9.39.4 to 10.0.1 in /frontend |
| [#14](https://github.com/Manan-2805/To-Do-Application/pull/14) | Closed | `dependabot/npm_and_yarn/frontend/vite-8.0.16` → `development` | chore(deps-dev): bump vite from 7.3.5 to 8.0.16 in /frontend |
| [#13](https://github.com/Manan-2805/To-Do-Application/pull/13) | Closed | `dependabot/npm_and_yarn/frontend/vitest/coverage-v8-4.1.9` → `development` | chore(deps-dev): bump @vitest/coverage-v8 from 3.2.6 to 4.1.9 in /frontend |
| [#12](https://github.com/Manan-2805/To-Do-Application/pull/12) | Merged | `feature/issue-11` → `development` | test: pr quality gate validation |
| [#9](https://github.com/Manan-2805/To-Do-Application/pull/9) | Closed | `dependabot/npm_and_yarn/frontend/rollup-plugin-visualizer-7.0.1` → `development` | chore(deps-dev): bump rollup-plugin-visualizer from 5.14.0 to 7.0.1 in /frontend |
| [#8](https://github.com/Manan-2805/To-Do-Application/pull/8) | Merged | `dependabot/npm_and_yarn/frontend/types/node-26.0.0` → `development` | chore(deps-dev): bump @types/node from 24.13.1 to 26.0.0 in /frontend |
| [#7](https://github.com/Manan-2805/To-Do-Application/pull/7) | Merged | `dependabot/npm_and_yarn/frontend/prettier-3.8.4` → `development` | chore(deps-dev): bump prettier from 3.8.3 to 3.8.4 in /frontend |
| [#6](https://github.com/Manan-2805/To-Do-Application/pull/6) | Closed | `dependabot/npm_and_yarn/frontend/vitejs/plugin-react-6.0.2` → `development` | chore(deps-dev): bump @vitejs/plugin-react from 5.2.0 to 6.0.2 in /frontend |
| [#5](https://github.com/Manan-2805/To-Do-Application/pull/5) | Merged | `dependabot/npm_and_yarn/frontend/typescript-eslint-8.61.1` → `development` | chore(deps-dev): bump typescript-eslint from 8.61.0 to 8.61.1 in /frontend |
| [#4](https://github.com/Manan-2805/To-Do-Application/pull/4) | Merged | `dependabot/npm_and_yarn/frontend/lucide-react-1.21.0` → `development` | chore(deps): bump lucide-react from 1.17.0 to 1.21.0 in /frontend |
| [#3](https://github.com/Manan-2805/To-Do-Application/pull/3) | Closed | `dependabot/npm_and_yarn/frontend/vitest-4.1.9` → `development` | chore(deps-dev): bump vitest from 3.2.6 to 4.1.9 in /frontend |
| [#2](https://github.com/Manan-2805/To-Do-Application/pull/2) | Closed | `dependabot/npm_and_yarn/frontend/jsdom-29.1.1` → `development` | chore(deps-dev): bump jsdom from 26.1.0 to 29.1.1 in /frontend |
| [#1](https://github.com/Manan-2805/To-Do-Application/pull/1) | Closed | `dependabot/npm_and_yarn/frontend/cross-env-10.1.0` → `development` | chore(deps-dev): bump cross-env from 7.0.3 to 10.1.0 in /frontend |
