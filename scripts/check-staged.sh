#!/usr/bin/env bash
set -euo pipefail
git diff --cached --check
if command -v gitleaks >/dev/null; then
  gitleaks git --staged --pre-commit --redact=100 .
else
  docker run --rm -v "$PWD:/repo:ro" ghcr.io/gitleaks/gitleaks:v8.30.1 \
    git /repo --staged --pre-commit --redact=100
fi
