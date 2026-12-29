#!/bin/bash
set -euo pipefail
cp /solution/src/raster.py /solution/src/test_regressions.py /app/
cd /app
python -B -m unittest -v test_public test_regressions
