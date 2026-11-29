# TodoSphere frontend

Use Node 24 and `npm ci`. The root development Compose stack serves the frontend at http://127.0.0.1:8080 and proxies API traffic to the backend service. Use the root setup to supply the same-origin backend. The production frontend builds static assets and serves them through nginx.

```sh
npm run lint
npm run format:check
npm run build
npm run test:coverage
PLAYWRIGHT_BASE_URL=http://127.0.0.1:8080 CI=1 npx --no-install playwright test
```

Playwright writes synthetic records. Run it against the isolated smoke stack described in [CI_CD.md](../CI_CD.md). The browser shares in-flight token refreshes and repeats eligible API requests once. Attachments and exports use the same authenticated request path.
