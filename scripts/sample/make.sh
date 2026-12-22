#!/usr/bin/env bash
# Regenerate the pictures and melodies of the sample game. Only needed after changing them.
set -euo pipefail
cd "$(dirname "$0")/../.."
uv run --project backend python scripts/sample/make_sound.py
docker compose build e2e
docker compose run --rm --no-deps \
  -v "$PWD/scripts/sample:/sample:ro" -v "$PWD/backend/src/sparet/sample/media:/out" \
  e2e node /sample/render_art.mjs
