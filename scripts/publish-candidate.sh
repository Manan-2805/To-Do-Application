#!/usr/bin/env bash
set -euo pipefail

echo "$GH_TOKEN" | docker login ghcr.io --username "$GITHUB_ACTOR" --password-stdin
trap 'docker logout ghcr.io >/dev/null' EXIT

publish() {
  local tag=$1 expected pushed digest ref
  expected=$(docker image inspect --format '{{.Id}}' "$tag")
  pushed=$(docker push "$tag")
  digest=$(sed -nE 's/.*digest: (sha256:[0-9a-f]{64}) size:.*/\1/p' <<< "$pushed")
  [[ "$digest" =~ ^sha256:[0-9a-f]{64}$ ]] || return 1
  ref="${tag%:*}@$digest"
  docker pull "$ref" >&2
  [[ $(docker image inspect --format '{{.Id}}' "$ref") == "$expected" ]] || return 1
  printf '%s\n' "$ref"
}

backend=$(publish "$CANDIDATE_BACKEND")
frontend=$(publish "$CANDIDATE_FRONTEND")
jq -n --arg repo "$GITHUB_REPOSITORY" --arg sha "$GITHUB_SHA" \
  --arg run "$GITHUB_RUN_ID" --arg attempt "$GITHUB_RUN_ATTEMPT" \
  --arg backend "$backend" --arg frontend "$frontend" \
  '{schema:1,repository:$repo,source_sha:$sha,run_id:$run,run_attempt:$attempt,
    backend:$backend,frontend:$frontend,platform:"linux/amd64"}' > release.json
