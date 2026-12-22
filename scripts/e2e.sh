#!/usr/bin/env bash
# Build the real image and play it in a browser, with fresh data every time.
set -euo pipefail
cd "$(dirname "$0")/.."
# A project of its own, so a game that is running isn't touched.
compose() { docker compose --project-name pa-sparet-e2e --profile e2e "$@"; }
trap 'compose down --volumes --remove-orphans >/dev/null 2>&1' EXIT
mkdir -p e2e/test-results e2e/playwright-report
docker compose build app
compose build e2e
compose run --rm e2e pnpm exec playwright test "$@"
