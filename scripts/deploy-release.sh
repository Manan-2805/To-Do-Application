#!/usr/bin/env bash
# Invoked manually from a reviewed checkout. All cluster operations use an explicit context.
set -euo pipefail
cd "$(dirname "$0")/.."
context=${1:?Usage: deploy-release.sh kind-context release.json ingress-url}
record=${2:?Supply the downloaded release.json}
url=${3:?Supply the loopback ingress URL}
[[ "$context" =~ ^kind-[a-z0-9-]+$ && "$url" =~ ^http://127\.0\.0\.1:[0-9]+$ ]] ||
  { echo "Require an explicit KinD context and a loopback ingress URL." >&2; exit 1; }
repo=Manan-2805/To-Do-Application
sha=$(jq -er '.source_sha | select(test("^[a-f0-9]{40}$"))' "$record")
run=$(jq -er '.run_id | select(test("^[0-9]+$"))' "$record")
attempt=$(jq -er '.run_attempt | select(test("^[0-9]+$"))' "$record")
gh attestation verify "$record" -R "$repo" \
  --signer-workflow "$repo/.github/workflows/release-candidate.yml" \
  --source-ref refs/heads/development --source-digest "$sha" --deny-self-hosted-runners >/dev/null
gh api "repos/$repo/actions/runs/$run/attempts/$attempt" |
  jq -e --arg sha "$sha" '.head_sha == $sha and .head_branch == "development" and .event == "push" and .conclusion == "success" and (.path | split("@")[0]) == ".github/workflows/release-candidate.yml"' >/dev/null

image_ref() {
  jq -er --arg field "$1" --arg prefix "ghcr.io/${repo,,}/$1@" '
    .[$field] | select(startswith($prefix)) | select(split("@")[1] | test("^sha256:[0-9a-f]{64}$"))
  ' "$record"
}
backend=$(image_ref backend)
frontend=$(image_ref frontend)
jq -e --arg repo "$repo" '.repository == $repo and .platform == "linux/amd64"' "$record" >/dev/null

# The cluster operations are shared with the isolated rehearsal.
source scripts/apply-release.sh
