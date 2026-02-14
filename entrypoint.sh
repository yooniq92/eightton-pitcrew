#!/bin/bash
set -e

# Activate venv
source /app/.venv/bin/activate

# Configure git for token auth
if [ -n "$GITHUB_TOKEN" ]; then
    git config --global url."https://x-access-token:${GITHUB_TOKEN}@github.com/".insteadOf "https://github.com/"
fi

# Start server
exec uvicorn eightton_pitcrew.main:app --host 0.0.0.0 --port 8080
