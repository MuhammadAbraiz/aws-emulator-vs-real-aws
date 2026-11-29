#!/usr/bin/env bash
# One clean emulator run. Usage: scripts/run-local.sh RUN_NAME
# EMULATOR_ENV points at a file that sets EMU_HOME, EMU_BIN, EMU_FILES and the AWS_* variables.
set -uo pipefail
cd "$(dirname "$0")/.."
run="${1:?give the run a name}"
raw="$PWD/results/raw/$run"
[ -e "$raw" ] && { echo "$raw exists; raw results are never overwritten"; exit 2; }
source "${EMULATOR_ENV:?set EMULATOR_ENV}"
export TARGET=emulator PYTHONDONTWRITEBYTECODE=1
RUN_ID=$(od -An -N6 -tx1 /dev/urandom | tr -d ' \n'); export RUN_ID
unset CONFIRM_REAL_AWS
if ss -ltn | grep -q "127.0.0.1:$EMU_PORT "; then echo "port $EMU_PORT is in use"; exit 2; fi
mkdir -p "$raw"; export OBSERVATIONS="$raw/observations.jsonl"
PY=.venv/bin/python
record() {  # what ran, without names or IDs
  { aws --version; $PY --version; $PY -m pip freeze | grep -E '^(boto3|botocore|pytest)=='; } >"$raw/versions.txt" 2>&1
  find app scripts tests infra -type f -not -path '*__pycache__*' | sort | xargs sha256sum >"$raw/code-hashes.txt"
  echo "$RUN_ID" >"$raw/run-id.txt"
  $PY -c "from app.target import make_clients as m; print('caller type:', m()['sts'].get_caller_identity()['Arn'].split(':')[5].split('/')[0])" >"$raw/caller-type.txt" 2>&1
}

HOME="$EMU_HOME" EMULATOR_TELEMETRY=off "$EMU_BIN" >"$raw/emulator.log" 2>&1 &
pid=$!
stop() { kill "$pid" 2>/dev/null; wait "$pid" 2>/dev/null; }
trap stop EXIT
ready=no
for _ in $(seq 60); do
  kill -0 "$pid" 2>/dev/null || break
  if [ -f "$EMU_FILES/ca.pem" ] && curl -sf --cacert "$EMU_FILES/ca.pem" \
      "$AWS_ENDPOINT_URL/__admin/health" >/dev/null; then ready=yes; break; fi
  sleep 1
done
[ "$ready" = yes ] || { echo "emulator did not start"; tail -5 "$raw/emulator.log"; exit 2; }
export AWS_CA_BUNDLE="$EMU_FILES/ca.pem"

record
HOME="$EMU_HOME" "$EMU_BIN" --version >"$raw/emulator-version.txt" 2>&1

$PY -m scripts.stack up 2>&1 | tee "$raw/stack-up.txt"; up=${PIPESTATUS[0]}
tests=99; gate=99
if [ "$up" = 0 ]; then
  $PY -m scripts.verify_stack emu-vs-aws-docs DocumentsBucketPolicy=DocumentsBucket 2>&1 | tee "$raw/verify-stack.txt"; gate=${PIPESTATUS[0]}
  $PY -m pytest -v --tb=short --junitxml="$raw/junit.xml" 2>&1 | tee "$raw/pytest.txt"; tests=${PIPESTATUS[0]}
fi
$PY -m scripts.stack down 2>&1 | tee "$raw/stack-down.txt"; down=${PIPESTATUS[0]}
$PY -m scripts.leftovers 2>&1 | tee "$raw/leftovers.txt"; left=${PIPESTATUS[0]}
echo "stack_up=$up verify_stack=$gate pytest=$tests stack_down=$down leftovers=$left" | tee "$raw/exit-codes.txt"
[ "$up$gate$tests$down$left" = 00000 ]
