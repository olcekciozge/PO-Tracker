#!/usr/bin/env bash
# Render build step: runs on every deploy before the new version goes live.
# The free plan has no separate pre-deploy step, so migrations run here.
set -o errexit

pip install -r requirements.txt
python manage.py collectstatic --no-input
python manage.py migrate --no-input

# Demo data (seed_demo is safe to run again). Turn off with DEMO_SEED=0.
if [ "${DEMO_SEED:-1}" = "1" ]; then
    python manage.py seed_showcase
fi
