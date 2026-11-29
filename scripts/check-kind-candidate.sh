#!/usr/bin/env bash
set -euo pipefail
umask 077
cd "$(dirname "$0")/.."
source scripts/release-evidence.sh

record=${1:?Supply the verified candidate record}
repo=${GITHUB_REPOSITORY:?}
sha=$(jq -er '.source_sha' "$record")
build_run=$(jq -er '.run_id' "$record")
build_attempt=$(jq -er '.run_attempt' "$record")
verify_candidate "$record" "$sha" "$build_run" "$build_attempt"
context=${TODOSPHERE_LAB_CONTEXT:-kind-todosphere-ci}
url=${TODOSPHERE_LAB_URL:-http://127.0.0.1:8080}
[[ "$context" =~ ^kind-todosphere-ci(-[a-z0-9-]+)?$ && "$url" =~ ^http://127\.0\.0\.1:[0-9]+$ ]]
k=(kubectl --context "$context" -n todosphere)

# Protect other contexts and require an explicit marker installed by the VM operator.
[[ $("${k[@]}" get configmap todosphere-release-lab -o jsonpath='{.data.purpose}') == isolated-test-only ]]
backups=${TODOSPHERE_LAB_BACKUP_DIR:?Configure a private backup directory on the lab VM}
[[ "$backups" == /* && -d "$backups" && ! -L "$backups" ]]
mkdir -p lab-results
backend=$(jq -er '.backend' "$record")
frontend=$(jq -er '.frontend' "$record")
export PLAYWRIGHT_BASE_URL="$url"

guard_release() {
  require_tip "$sha" &&
    require_current_attempt release-candidate.yml push "$sha" "$build_run" "$build_attempt"
}

database_tables() {
  "${k[@]}" exec statefulset/postgres -- psql -U postgres -d "$1" -v ON_ERROR_STOP=1 -At -c \
    "SELECT tablename FROM pg_tables WHERE schemaname='public' ORDER BY tablename;"
}

backup_and_restore() (
  local backup db original restored
  backup=$(mktemp "$backups/pre-migration-${sha:0:12}.XXXXXXXX.dump") || exit 1
  db="restore_$(openssl rand -hex 12)" || exit 1
  [[ "$db" =~ ^restore_[a-f0-9]{24}$ ]] || exit 1
  "${k[@]}" exec statefulset/postgres -- pg_dump -U postgres -Fc --no-owner todosphere > "$backup" || exit 1
  "${k[@]}" exec statefulset/postgres -- createdb -U postgres "$db" || exit 1
  trap '"${k[@]}" exec statefulset/postgres -- dropdb -U postgres "$db" >/dev/null' EXIT
  "${k[@]}" exec -i statefulset/postgres -- pg_restore -U postgres --exit-on-error --no-owner -d "$db" < "$backup" || exit 1
  original=$(database_tables todosphere) || exit 1
  restored=$(database_tables "$db") || exit 1
  [[ "$original" == "$restored" ]] || exit 1
  local row_count original_count
  if grep -Fxq tasks <<< "$original"; then
    original_count=$("${k[@]}" exec statefulset/postgres -- psql -U postgres -d todosphere -Atc 'SELECT count(*) FROM tasks') || exit 1
    row_count=$("${k[@]}" exec statefulset/postgres -- psql -U postgres -d "$db" -Atc 'SELECT count(*) FROM tasks') || exit 1
    [[ "$row_count" == "$original_count" ]] || exit 1
  fi
  printf 'PostgreSQL snapshot restored into a temporary database and checked.\n'
)

prepare_rollout() {
  if [[ -n "$active" ]]; then
    (
      while true; do
        if curl -fsS --max-time 3 "$url/" -o /dev/null &&
            curl -fsS --max-time 3 "$url/health/live" -o /dev/null; then
          echo ok
        else
          echo failed
        fi
        sleep 1
      done
    ) > lab-results/availability.txt 2>/dev/null &
    availability_pid=$!
  fi
  backup_and_restore
}

verify_previous_schema() {
  # The currently deployed app must still read and write through its stable API
  # after migration. The account and all report data belong to the synthetic lab.
  local user pass payload
  user="compat_$(openssl rand -hex 8)" || return 1
  pass="$(openssl rand -hex 18)A1!" || return 1
  payload=$(jq -nc --arg user "$user" --arg pass "$pass" \
    '{username:$user,password:$pass,confirm_password:$pass}') || return 1
  curl -fsS --max-time 8 -o /dev/null -H 'Content-Type: application/json' -d "$payload" \
    "$url/api/v1/auth/signup" &&
    curl -fsS --max-time 8 -o /dev/null -c "$scratch/cookies" -H 'Content-Type: application/json' \
      -d "$payload" "$url/api/v1/auth/login" &&
    curl -fsS --max-time 8 -o /dev/null -b "$scratch/cookies" "$url/api/v1/tasks/?limit=1"
}

stop_availability() {
  if [[ -n ${availability_pid:-} ]]; then
    kill "$availability_pid" 2>/dev/null || true
    wait "$availability_pid" 2>/dev/null || true
    availability_pid=
  fi
}

# Only status/counts and aggregate timings go into public GitHub artifacts.
locust_trial() {
  local name=$1 users=$2 duration=$3 scenario=$4
  (cd backend && CI=1 uv run --locked locust -f tests/performance/locustfile.py \
    --headless -u "$users" -r 4 -t "$duration" --host "$url" --exit-code-on-error 0 \
    --csv="../lab-results/$name" --only-summary "$scenario") >/dev/null 2>&1
}

verify_metrics() (
  local port process
  "${k[@]}" port-forward "service/todosphere-backend-$1" :8000 > "$scratch/metrics-port" 2>&1 &
  process=$!
  trap 'kill "$process" 2>/dev/null || true; wait "$process" 2>/dev/null || true' EXIT
  for ((i=0; i<20; i++)); do
    port=$(sed -nE 's/^Forwarding from 127\.0\.0\.1:([0-9]+).*/\1/p' "$scratch/metrics-port" | head -n1)
    [[ -z "$port" ]] || break
    sleep 0.5
  done
  [[ -n "$port" ]] &&
    curl -fsS --max-time 5 "http://127.0.0.1:$port/health/live" >/dev/null &&
    curl -fsS --max-time 5 "http://127.0.0.1:$port/metrics" > "$scratch/metrics" &&
    grep -q '^http_requests_total{' "$scratch/metrics" &&
    grep -q '^http_request_duration_seconds_bucket{' "$scratch/metrics"
)

verify_switched_release() {
  local slot=$1 hpa before peak now count stress_pid
  stop_availability
  if [[ -f lab-results/availability.txt ]]; then
    grep -Fxq ok lab-results/availability.txt || return 1
    if grep -Fxq failed lab-results/availability.txt; then return 1; fi
  fi
  printf 'Running Chromium suite on the candidate ingress.\n'
  (cd frontend && CI=1 npx --no-install playwright test --retries=0) || return 1

  # All signups share one lab IP. Allow the mutation/auth buckets to refill.
  sleep 60
  printf 'Running the four-user task workload.\n'
  locust_trial load 4 45s TodoSphereLoadTestUser || return 1
  hpa="todosphere-backend-$slot-hpa"
  before=$("${k[@]}" get hpa "$hpa" -o jsonpath='{.status.currentReplicas}') || return 1
  [[ "$before" == 1 ]] || return 1
  peak=$before
  printf 'Running readiness stress while sampling backend HPA.\n'
  locust_trial stress 16 90s TodoSphereReadStressUser &
  stress_pid=$!
  while kill -0 "$stress_pid" 2>/dev/null; do
    now=$("${k[@]}" get deploy "todosphere-backend-$slot" -o jsonpath='{.status.readyReplicas}') || now=0
    if [[ "$now" =~ ^[0-9]+$ ]] && (( now > peak )); then peak=$now; fi
    sleep 3
  done
  wait "$stress_pid" || return 1
  (( peak > before )) || { printf 'Backend HPA did not add a ready replica.\n' >&2; return 1; }
  "${k[@]}" get pods -l "slot=$slot" -o json | jq -e '
    [.items[].status.containerStatuses[]?] |
    length >= 2 and all(.[]; .restartCount == 0)
  ' >/dev/null || return 1
  verify_metrics "$slot" || return 1
  "${k[@]}" top pods -l "slot=$slot" --no-headers > lab-results/resources.txt || return 1
  [[ -s lab-results/resources.txt ]] || return 1
  count=0
  if [[ -f lab-results/availability.txt ]]; then count=$(grep -c '^ok$' lab-results/availability.txt); fi
  python3 scripts/check-lab-results.py "$peak" "$count" || return 1
  backup_and_restore || return 1
  wait_release "$url" "$sha"
}

finish_rollout() {
  stop_availability
  # CSV exception/failure details can contain response text. Keep aggregates only.
  for name in load stress; do
    rm -f -- "lab-results/${name}_exceptions.csv" "lab-results/${name}_failures.csv" \
      "lab-results/${name}_stats_history.csv"
  done
}

verify_existing_release() {
  # A full rerun must reproduce the evidence even when the exact pair is active.
  backup_and_restore && verify_switched_release "$1" && guard_release
}

record_success() {
  jq -n --slurpfile candidate "$record" --slurpfile lab lab-results/measurements.json \
    '{candidate:$candidate[0],lab:$lab[0],result:"passed"}' > lab-results/result.json
}

source scripts/apply-release.sh
