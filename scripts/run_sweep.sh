#!/bin/bash
# Extract Natural Stories surprisal from Pythia checkpoints spanning training
# data amount, using the paper authors' own get_llm_surprisal.py.
PY="$(cd "$(dirname "$0")" && pwd)/../surprisal-rt/.venv/bin/python"
MODEL=${MODEL:-EleutherAI/pythia-70m}
TAG=$(basename $MODEL)
STEPS=${STEPS:-"1 2 4 8 16 32 64 128 256 512 1000 2000 4000 8000 16000 32000 64000 143000"}
cd "$(dirname "$0")/../paper-code/llm_surprisal"
for s in $STEPS; do
  OUT=../surp/ns.$TAG-step$s.surprisal
  if [ -s "$OUT" ] && [ "$(wc -l < "$OUT")" -eq 10257 ]; then
    echo "skip step$s (already complete)"; continue
  fi
  echo "=== $TAG step$s ==="
  $PY get_llm_surprisal.py ../natural_stories.sentitems $MODEL step$s word \
      > "$OUT" 2>"../logs/$TAG-step$s.err"
  if [ "$(wc -l < "$OUT")" -ne 10257 ]; then
    echo "FAILED step$s -> $(wc -l < "$OUT") lines"; tail -3 "../logs/$TAG-step$s.err"
  else
    echo "ok step$s"
  fi
done
echo "SWEEP DONE"
