#!/usr/bin/env bash
# Shared by the hosted gate, the lab workflow and the manual deployment entrypoint.
# shellcheck shell=bash

evidence_error() {
  printf '%s\n' "$*" >&2
  return 1
}

valid_source() {
  [[ "$1" =~ ^[a-f0-9]{40}$ ]]
}

development_tip() {
  gh api "repos/$repo/git/ref/heads/development" --jq '.object.sha'
}

require_tip() {
  if [[ $(development_tip) != "$1" ]]; then
    evidence_error "Candidate is stale or the development tip could not be checked."
  fi
}

latest_run() {
  local workflow=$1 event=$2 sha=$3
  gh api "repos/$repo/actions/workflows/$workflow/runs?branch=development&event=$event&head_sha=$sha&per_page=1" |
    jq -ec '.workflow_runs[0] | select(.id and .run_attempt)'
}

verify_attempt() {
  local workflow=$1 event=$2 sha=$3 run=$4 attempt=$5
  [[ "$run" =~ ^[1-9][0-9]*$ && "$attempt" =~ ^[1-9][0-9]*$ ]] || return 1
  gh api "repos/$repo/actions/runs/$run/attempts/$attempt" |
    jq -e --arg repo "$repo" --arg sha "$sha" --arg event "$event" \
      --arg file ".github/workflows/$workflow" '
      .head_repository.full_name == $repo and .head_branch == "development" and
      .head_sha == $sha and .event == $event and .status == "completed" and
      .conclusion == "success" and (.path | split("@")[0]) == $file
    ' >/dev/null
}

require_current_attempt() {
  local latest
  latest=$(latest_run "$1" "$2" "$3") || return 1
  jq -e --arg run "$4" --arg attempt "$5" '
    (.id | tostring) == $run and (.run_attempt | tostring) == $attempt
  ' <<< "$latest" >/dev/null
}

verify_signature() {
  gh attestation verify "$1" -R "$repo" --signer-workflow "$repo/.github/workflows/$2" \
    --source-ref refs/heads/development --source-digest "$3" --deny-self-hosted-runners >/dev/null
}

verify_candidate() {
  local record=$1 sha=$2 run=$3 attempt=$4
  valid_source "$sha" || return 1
  jq -e --arg repo "$repo" --arg prefix "ghcr.io/${repo,,}/" --arg sha "$sha" \
    --arg run "$run" --arg attempt "$attempt" '
    def image($component):
      .[$component] | strings | split("@") |
      length == 2 and .[0] == ($prefix + $component) and (.[1] | test("^sha256:[a-f0-9]{64}$"));
    .schema == 1 and .repository == $repo and .platform == "linux/amd64" and
    .source_sha == $sha and .run_id == $run and .run_attempt == $attempt and
    image("backend") and image("frontend")
  ' "$record" >/dev/null || return 1
  verify_attempt release-candidate.yml push "$sha" "$run" "$attempt" || return 1
  verify_signature "$record" release-candidate.yml "$sha"
}

verify_testing() {
  local record=$1 testing=$2 sha=$3 run=$4 attempt=$5
  jq -e --slurpfile candidate "$record" --arg run "$run" --arg attempt "$attempt" '
    .schema == 1 and .candidate == $candidate[0] and .test_run_id == $run and
    .test_run_attempt == $attempt and .result == "passed" and
    .environment == "workflow-restricted-kind" and (.lab | type == "object")
  ' "$testing" >/dev/null || return 1
  verify_attempt local-release-test.yml workflow_run "$sha" "$run" "$attempt" || return 1
  verify_signature "$testing" local-release-test.yml "$sha"
}

latest_ids() {
  local latest
  latest=$(latest_run "$@") || return 1
  jq -er '[.id, .run_attempt] | @tsv' <<< "$latest"
}

download_evidence() {
  gh run download "$1" -R "$repo" -n "$2" -D "$3"
}
