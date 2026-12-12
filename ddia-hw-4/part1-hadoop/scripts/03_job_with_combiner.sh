#!/bin/bash
# задача с combiner
set -e
cd "$(dirname "$0")/.."
mkdir -p results
docker compose --profile jobs run --rm mr-job \
  bash /opt/scripts/run_job.sh with_combiner yes 2>&1 | tee results/02_job_with_combiner.txt
