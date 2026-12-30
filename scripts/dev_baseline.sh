#!/bin/bash
# Development-slice baseline (before the seal): label, extract and score, analyze. Each step keeps a receipt.
set -e
P="$(cd "$(dirname "$0")/.." && pwd)"
V="$P/environment/.venv/bin/python"
D="$P/results/dev"
M="$(dirname "$(dirname "$P")")/cache/models/DeepSeek-R1-Distill-Qwen-1.5B-ad9f0ae/model.safetensors"
mkdir -p "$D/receipts"
"$V" "$P/scripts/receipt.py" "$D/receipts/label-dev.json.gz" -- "$V" "$P/scripts/label_traces.py" --split dev --out "$D"
until [ -f "$M" ] && [ "$(stat -f %z "$M")" = "3554214621" ]; do sleep 20; done
"$V" "$P/scripts/receipt.py" "$D/receipts/score-dev.json.gz" -- "$V" "$P/scripts/score_traces.py" --out "$D"
"$V" "$P/scripts/receipt.py" "$D/receipts/analyze-dev.json.gz" -- "$V" "$P/scripts/analyze.py" "$D/scores.jsonl" "$D/analysis.json" --boot 10000 --seeds 0 1 2
