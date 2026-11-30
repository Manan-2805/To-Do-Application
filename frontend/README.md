# TodoSphere web client

The React and TypeScript client provides task management, dashboards, audit history, and display settings. A same-origin proxy connects the browser to FastAPI in the Compose development and production layouts.

## Install and run

Use Node 24. From `frontend/`:

```sh
npm ci
```

Start the integrated app with `make up-build` from the repository root on a Compose host, then open [http://127.0.0.1:8080](http://127.0.0.1:8080). Vite proxies `/api` and `/health` to the Compose `backend` service. Nginx serves the production assets and forwards those paths in the production image. [Root setup](../README.md)

## Development commands

Run these from `frontend/`:

| Task                                   | Command                   |
| -------------------------------------- | ------------------------- |
| Lint                                   | `npm run lint`            |
| Check formatting                       | `npm run format:check`    |
| Apply formatting                       | `npm run format`          |
| Type-check and build production assets | `npm run build`           |
| Run unit and component tests           | `npm run test:unit`       |
| Run component tests with coverage      | `npm run test:coverage`   |
| Generate the bundle-size report        | `npm run build:visualize` |

The build writes `dist/`. The bundle report is `dist/stats.html`.

## Browser tests

Use a test instance with synthetic data. The Chromium suite signs up a user and exercises task, attachment, dashboard, audit, and session flows. From `frontend/`:

```sh
npx --no-install playwright install chromium
CI=1 PLAYWRIGHT_BASE_URL=http://127.0.0.1:8080 npx --no-install playwright test --retries=0
```

GitHub Actions runs the same suite against the exact candidate images in disposable KinD. To run Compose smoke, Lighthouse, or a load rehearsal on a dedicated test host, see the [CI and release guide](../CI_CD.md).
