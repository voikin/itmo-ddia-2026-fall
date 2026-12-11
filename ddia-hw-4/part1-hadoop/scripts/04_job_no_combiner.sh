#!/bin/bash
# задача без combiner
set -e
cd "$(dirname "$0")/.."
mkdir -p results
docker compose --profile jobs run --rm mr-job \
  bash /opt/scripts/run_job.sh no_combiner no 2>&1 | tee results/03_job_no_combiner.txt
