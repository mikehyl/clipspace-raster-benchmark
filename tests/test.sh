#!/bin/bash
set -euo pipefail
mkdir -p /logs/verifier
echo 0 > /logs/verifier/reward.txt
cd /app
timeout 110s python -I -B /tests/verify.py /app /logs/verifier
