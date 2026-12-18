#!/bin/sh
set -eu
cd "$(dirname "$0")/.."
if [ ! -x .venv/bin/python ]; then
    python3 -m venv --system-site-packages .venv
fi

check_dependencies() {
    .venv/bin/python -c 'import fastapi, uvicorn, requests, prometheus_client, loguru, mysql.connector, dotenv, httpx, sentry_sdk.integrations.fastapi'
}

if ! check_dependencies 2>/dev/null; then
    .venv/bin/python -m pip install --no-build-isolation -e . mysql-connector-python python-dotenv httpx
    check_dependencies
fi
