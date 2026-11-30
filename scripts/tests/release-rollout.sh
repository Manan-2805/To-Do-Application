#!/usr/bin/env bash
# Exercise the actual rollout and journal logic without a cluster.
set -euo pipefail
cd "$(dirname "$0")/../.."
fixture=$(mktemp -d)
trap 'rm -rf -- "$fixture"' EXIT

simulate() (
  context=kind-fixture
  url=http://127.0.0.1:7001
  sha=1111111111111111111111111111111111111111
  old=2222222222222222222222222222222222222222
  backend=fixture/backend@sha256:backend
  frontend=fixture/frontend@sha256:frontend
  mode=$1
  kubectl() {
    if [[ "$1" == --context ]]; then shift 4; fi
    case "$1 $2" in
      'get ingress') cat "$fixture/route" ;;
      'patch ingress')
        [[ "$*" == *todosphere-frontend-green* ]] && echo todosphere-frontend-green > "$fixture/route"
        [[ "$*" == *todosphere-frontend-blue* ]] && echo todosphere-frontend-blue > "$fixture/route"
        return 0 ;;
      'create configmap')
        if [[ "$3" == todosphere-release-journal ]]; then
          printf '%s\n' "${4##*=}" > "$fixture/journal"
          echo "{}"
        fi ;;
      'get configmap') [[ ! -e "$fixture/journal" ]] || cat "$fixture/journal" ;;
      'get deploy')
        if [[ "$*" == *jsonpath* ]]; then
          [[ "$3" == *backend* ]] && echo "$backend" || echo "$frontend"
        else
          jq -n --arg old "$old" '{spec:{template:{spec:{containers:[{env:[{name:"RELEASE_ID",value:$old}]}]}}}}'
        fi ;;
      'get deployment') [[ "$3" == *backend* ]] && echo "$backend" || echo "$frontend" ;;
      'get job') [[ "$*" != *jsonpath* ]] || printf '%s\n' "$backend" ;;
      'wait --for=condition=complete') ;;
      'set image') echo "{}" ;;
      'set env') cat >/dev/null; echo "{}" ;;
      'apply -f') cat >/dev/null ;;
      'rollout status')
        [[ "$mode" != bad-standby ]] ;;
      'port-forward service/todosphere-frontend-green')
        echo 'Forwarding from 127.0.0.1:7002 -> 8080'
        exec sleep 30 ;;
      'delete configmap') ;;
      *) echo "Unexpected kubectl: $*" >&2; return 1 ;;
    esac
  }
  curl() {
    if [[ "$*" == *'/auth/me'* ]]; then
      printf 401
      return
    fi
    if [[ "$*" == *:7002/* || $(cat "$fixture/route") == todosphere-frontend-green ]]; then
      served=$sha
    else
      served=$old
    fi
    echo "X-TodoSphere-Frontend-Release: $served"
    echo "X-TodoSphere-Backend-Release: $served"
    printf '{"data":{"postgres":"healthy","redis":"healthy","storage":"healthy"}}' > "$scratch/readiness"
  }
  guard_release() {
    if [[ "$mode" == superseded && $(cat "$fixture/route") == todosphere-frontend-green ]]; then return 1; fi
  }
  verify_switched_release() {
    [[ "$mode" != failed-suite ]]
  }

  source scripts/apply-release.sh
)

run() {
  local mode=$1 expected=$2 result expected_route=todosphere-frontend-blue expected_phase=rolled-back
  echo todosphere-frontend-blue > "$fixture/route"
  printf '' > "$fixture/journal"
  set +e
  (set -e; simulate "$mode") > "$fixture/output" 2>&1
  result=$?
  set -e
  if [[ "$expected" == 0 ]]; then
    expected_route=todosphere-frontend-green
    expected_phase=active
  elif [[ "$mode" == bad-standby ]]; then
    expected_phase=
  fi
  if [[ "$result" != "$expected" || $(cat "$fixture/route") != "$expected_route" ||
        $(cat "$fixture/journal") != "$expected_phase" ]]; then
    printf 'Unexpected status, route or journal for %s\n' "$mode" >&2
    cat "$fixture/output" >&2
    exit 1
  fi
}

run success 0
run bad-standby 1
run failed-suite 1
run superseded 1
echo 'Rollout checks passed (healthy, failed standby, failed trial and superseded candidate).'
