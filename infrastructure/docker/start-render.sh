#!/bin/sh
set -eu

alembic upgrade head
exec uvicorn karma.main:app --host 0.0.0.0 --port "${PORT:-10000}"
