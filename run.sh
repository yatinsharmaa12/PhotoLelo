#!/bin/bash
set -euo pipefail
cd "$(dirname "$0")"
umask 077
export AWS_PROFILE="${AWS_PROFILE:-yatin}" AWS_DEFAULT_REGION=ap-southeast-2 AWS_REGION=ap-southeast-2 AWS_PAGER=""
export PHOTOLELO_ACCOUNT="${PHOTOLELO_ACCOUNT:-739883044852}"
export PREFIX=photolelo-demo
export BUCKET="${BUCKET:-photolelo-${PHOTOLELO_ACCOUNT}-ap-southeast-2}"
if [[ ! -x .venv/bin/python ]]; then python3.12 -m venv .venv; fi
if ! .venv/bin/python -c 'import qrcode, uvicorn, fastapi, boto3, awscrt, websockets, PIL.Image' 2>/dev/null; then
  .venv/bin/python -m pip install -r requirements.txt
fi
.venv/bin/python -m scripts.preflight
if [[ ${1:-} == check ]]; then shift; exec .venv/bin/python -m scripts.verify_aws "$@"; fi
echo "Open http://localhost:8000 after startup"
exec .venv/bin/python -m uvicorn backend.main:app --host 127.0.0.1 --port 8000 --no-access-log
