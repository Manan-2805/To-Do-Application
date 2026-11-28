#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
: "${BACKEND_IMAGE:?Set the backend image}" "${FRONTEND_IMAGE:?Set the frontend image}"
unset DATABASE_URL POSTGRES_PASSWORD JWT_ACCESS_SECRET JWT_REFRESH_SECRET
scratch=$(mktemp -d)
project="todosphere-check-$(python3 -c 'import secrets; print(secrets.token_hex(7))')"
python3 scripts/init-local-env.py "$scratch/.env" --database-host test-db
compose=(docker compose --project-name "$project" --env-file "$scratch/.env" -f docker-compose.test.yml)
chrome_pid=
cleanup() {
  if [[ -n "$chrome_pid" ]]; then
    kill "$chrome_pid" 2>/dev/null || true
    wait "$chrome_pid" 2>/dev/null || true
  fi
  "${compose[@]}" down --volumes --timeout 5
  rm -rf -- "$scratch"
}
trap cleanup EXIT
"${compose[@]}" up -d --wait --wait-timeout 150
export PLAYWRIGHT_BASE_URL="http://$("${compose[@]}" port test-frontend 8080)"
export LOCUST_HOST="http://$("${compose[@]}" port test-backend 8000)"
curl -fsS "$PLAYWRIGHT_BASE_URL/health/ready" | python3 -c '
import json, sys
status = json.load(sys.stdin)["data"]
if any(status.get(key) != "healthy" for key in ("postgres", "redis", "storage")):
    sys.exit("Release smoke requires all three services")
'
(cd frontend && env -u FORCE_COLOR -u NO_COLOR CI=1 npx --no-install playwright test --retries=0)
if [[ "${CHECK_PERFORMANCE:-0}" == 1 ]]; then
  chromium=$(cd frontend && node -p 'require("playwright").chromium.executablePath()')
  "$chromium" --headless --no-sandbox --remote-debugging-address=127.0.0.1 \
    --remote-debugging-port=0 --user-data-dir="$scratch/chromium" about:blank \
    >"$scratch/chromium.log" 2>&1 &
  chrome_pid=$!
  for ((attempt=0; attempt<50; attempt++)); do
    [[ ! -s "$scratch/chromium/DevToolsActivePort" ]] || break
    sleep 0.2
  done
  if [[ ! -s "$scratch/chromium/DevToolsActivePort" ]]; then
    cat "$scratch/chromium.log" >&2
    exit 1
  fi
  read -r lighthouse_port <"$scratch/chromium/DevToolsActivePort"
  (cd frontend && npx --no-install lighthouse "$PLAYWRIGHT_BASE_URL/login" \
    --port="$lighthouse_port" --output=json --output-path=../lighthouse-report.json --quiet)
  (cd backend && uv run --locked locust -f tests/performance/locustfile.py \
    --headless -u 4 -r 1 -t 45s --host "$LOCUST_HOST" --csv=../locust-report \
    --only-summary TodoSphereLoadTestUser)
  python3 - <<'PY'
import csv
import json

with open("locust-report_stats.csv", encoding="utf-8") as file:
    report = list(csv.DictReader(file))
aggregate = next(row for row in report if row["Name"] == "Aggregated")
if int(aggregate["Request Count"]) < 20 or int(aggregate["Failure Count"]):
    raise SystemExit("Load smoke did not complete the minimum workload without errors.")
with open("lighthouse-report.json", encoding="utf-8") as file:
    scores = {key: item["score"] for key, item in json.load(file)["categories"].items()}
if scores["accessibility"] < 0.85 or scores["performance"] < 0.65:
    raise SystemExit(f"Lighthouse smoke fell below the local baseline: {scores}")
PY
fi
if [[ "${CHECK_STRESS:-0}" == 1 ]]; then
  (cd backend && uv run --locked locust -f tests/performance/locustfile.py \
    --headless -u 16 -r 4 -t 30s --host "$PLAYWRIGHT_BASE_URL" \
    --csv=../locust-report_stress --only-summary TodoSphereReadStressUser)
fi
