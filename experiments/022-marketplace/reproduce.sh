#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")"
output=$(mktemp -d)
echo "New evidence in $output"
for round in 1 2 3; do
    python3 run.py starter control > "$output/controls-$round.jsonl"
    for arm in A B C D E; do
        python3 run.py "$arm" > "$output/$arm-$round.jsonl"
    done
done
for arm in A B C D E; do
    python3 mutations.py "$arm" > "$output/$arm-mutations.jsonl"
done
python3 summarize.py "$output"
python3 bundles.py "$output" > "$output/bundles.json"
python3 scale.py > "$output/scale.jsonl"
python3 run.py indexed > "$output/indexed.jsonl"
python3 compare.py > "$output/compare.jsonl"
