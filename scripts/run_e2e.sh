#!/usr/bin/env bash
# Run the Playwright end-to-end suite against an isolated temp database.
set -euo pipefail
cd "$(dirname "$0")/.."

python3 -m pip install -r requirements.dev.txt
python3 -m playwright install --with-deps chromium
python3 -m pytest e2e "$@"
