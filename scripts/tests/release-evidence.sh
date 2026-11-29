#!/usr/bin/env bash
# Contract tests using the real JSON parser and deterministic GitHub API fixtures.
set -euo pipefail
cd "$(dirname "$0")/../.."
source scripts/release-evidence.sh
scratch=$(mktemp -d)
trap 'rm -rf -- "$scratch"' EXIT

repo=demo/todosphere
sha=1111111111111111111111111111111111111111
other=2222222222222222222222222222222222222222
backend="ghcr.io/$repo/backend@sha256:$(printf '%064d' 1)"
frontend="ghcr.io/$repo/frontend@sha256:$(printf '%064d' 2)"
tip=$sha
build_status=success
test_status=success
signature=valid
expected_attempt=1

gh() {
  case "$*" in
    *git/ref/heads/development*) printf '%s\n' "$tip" ;;
    *runs/101/attempts/1*)
      jq -n --arg repo "$repo" --arg sha "$sha" --arg status "$build_status" '
        {head_repository:{full_name:$repo},head_sha:$sha,head_branch:"development",status:"completed",
         event:"push",conclusion:$status,path:".github/workflows/release-candidate.yml"}
      ' ;;
    *runs/201/attempts/1*)
      jq -n --arg repo "$repo" --arg sha "$sha" --arg status "$test_status" '
        {head_repository:{full_name:$repo},head_sha:$sha,head_branch:"development",status:"completed",
         event:"workflow_run",conclusion:$status,path:".github/workflows/local-release-test.yml"}
      ' ;;
    *workflows/release-candidate.yml/runs*)
      jq -n --argjson attempt "$expected_attempt" '{workflow_runs:[{id:101,run_attempt:$attempt}]}' ;;
    'attestation verify '*) [[ "$signature" == valid ]] && [[ " $* " == *' --deny-self-hosted-runners '* ]] ;;
    *) return 1 ;;
  esac
}

must_fail() {
  if "$@"; then
    printf 'Expected rejection: %s\n' "$*" >&2
    exit 1
  fi
}

jq -n --arg repo "$repo" --arg sha "$sha" --arg backend "$backend" --arg frontend "$frontend" '
  {schema:1,repository:$repo,source_sha:$sha,backend:$backend,frontend:$frontend,
   platform:"linux/amd64",run_id:"101",run_attempt:"1"}
' > "$scratch/release.json"
jq -n --slurpfile release "$scratch/release.json" '{
  schema:1,candidate:$release[0],result:"passed",environment:"workflow-restricted-kind",
  test_run_id:"201",test_run_attempt:"1",lab:{backend_ready_replica_peak:2}
}' > "$scratch/testing.json"

verify_candidate "$scratch/release.json" "$sha" 101 1
verify_testing "$scratch/release.json" "$scratch/testing.json" "$sha" 201 1
require_tip "$sha"
require_current_attempt release-candidate.yml push "$sha" 101 1

tip=$other
must_fail require_tip "$sha"
expected_attempt=2
must_fail require_current_attempt release-candidate.yml push "$sha" 101 1
must_fail verify_candidate "$scratch/release.json" "$other" 101 1
must_fail verify_candidate "$scratch/release.json" "$sha" 101 2
jq '.backend += "@untrusted"' "$scratch/release.json" > "$scratch/malformed.json"
must_fail verify_candidate "$scratch/malformed.json" "$sha" 101 1

test_status=failure
must_fail verify_testing "$scratch/release.json" "$scratch/testing.json" "$sha" 201 1
test_status=success
jq --arg other "$backend" '.candidate.frontend = $other' "$scratch/testing.json" > "$scratch/mismatch.json"
must_fail verify_testing "$scratch/release.json" "$scratch/mismatch.json" "$sha" 201 1

build_status=cancelled
must_fail verify_candidate "$scratch/release.json" "$sha" 101 1
build_status=success
signature=invalid
must_fail verify_candidate "$scratch/release.json" "$sha" 101 1
must_fail verify_testing "$scratch/release.json" "$scratch/testing.json" "$sha" 201 1
printf 'Release evidence checks passed (success and 9 rejection cases).\n'
