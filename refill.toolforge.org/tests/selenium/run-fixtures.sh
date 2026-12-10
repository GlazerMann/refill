#!/usr/bin/env bash
set -euo pipefail

frontend_dir=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/../.." && pwd)
repo_dir=$(dirname -- "$frontend_dir")
compose=(
    docker compose
    --project-name "refill-selenium-fixtures-$$"
    -f "$repo_dir/docker-compose.yml"
    -f "$repo_dir/docker-compose.selenium.yml"
)

cleanup() {
    local status=$?
    trap - EXIT
    if (( status != 0 )); then
        "${compose[@]}" logs --no-color || true
    fi
    if ! "${compose[@]}" down; then
        if (( status == 0 )); then
            status=1
        fi
    fi
    exit "$status"
}
trap cleanup EXIT

"${compose[@]}" up --build --wait --wait-timeout 180
cd -- "$frontend_dir"
status=0
./node_modules/.bin/wdio run wdio.fixtures.conf.js || status=$?

worker_logs=$("${compose[@]}" logs --no-color worker)
if grep -F 'REFILL_SELENIUM_FIXTURE_MISS:' <<< "$worker_logs"; then
    status=1
fi
exit "$status"
