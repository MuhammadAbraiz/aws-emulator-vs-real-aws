#!/usr/bin/env bash
# One REAL AWS run. Costs money. Read AWS-PLAN.md first.
# Needs CONFIRM_REAL_AWS=yes, EXPECTED_ACCOUNT_ID, OWNER_TAG, and AWS_PROFILE or credentials in the environment.
# HOLD_MINUTES=1 to 30 keeps the stack up after the tests. Usage: scripts/run-aws.sh RUN_NAME
set -uo pipefail
cd "$(dirname "$0")/.."
run="${1:?give the run a name}"; raw="$PWD/results/raw/$run"
: "${OWNER_TAG:?set OWNER_TAG}" "${EXPECTED_ACCOUNT_ID:?set EXPECTED_ACCOUNT_ID}"
if [ -z "${AWS_PROFILE:-}" ] && [ -z "${AWS_ACCESS_KEY_ID:-}" ]; then
  echo "set AWS_PROFILE, or pass credentials in the environment"; exit 2
fi
[ "${CONFIRM_REAL_AWS:-}" = yes ] || { echo "set CONFIRM_REAL_AWS=yes"; exit 2; }
hold="${HOLD_MINUTES:-0}"
[[ "$hold" =~ ^([0-9]|[12][0-9]|30)$ ]] || { echo "HOLD_MINUTES must be 0 to 30"; exit 2; }
[ -e "$raw" ] && { echo "$raw exists; raw results are never overwritten"; exit 2; }
unset AWS_ENDPOINT_URL AWS_CA_BUNDLE
if [ -n "${AWS_PROFILE:-}" ]; then
  unset AWS_CONFIG_FILE AWS_SHARED_CREDENTIALS_FILE
  unset AWS_ACCESS_KEY_ID AWS_SECRET_ACCESS_KEY AWS_SESSION_TOKEN
fi
export TARGET=aws AWS_REGION=us-west-2 AWS_DEFAULT_REGION=us-west-2 AWS_PAGER="" PYTHONDONTWRITEBYTECODE=1
export OWNER_TAG EXPECTED_ACCOUNT_ID CONFIRM_REAL_AWS
PY="${PY:-.venv/bin/python}"; STACK=emu-vs-aws-docs
RUN_ID=$(od -An -N6 -tx1 /dev/urandom | tr -d ' \n'); export RUN_ID
record() {  # what ran, without names or IDs
  { aws --version; $PY --version; $PY -m pip freeze | grep -E '^(boto3|botocore|pytest)=='; } >"$raw/versions.txt" 2>&1
  find app scripts tests infra -type f -not -path '*__pycache__*' | sort | xargs sha256sum >"$raw/code-hashes.txt"
  echo "$RUN_ID" >"$raw/run-id.txt"
  $PY -c "from app.target import make_clients as m; print('caller type:', m()['sts'].get_caller_identity()['Arn'].split(':')[5].split('/')[0])" >"$raw/caller-type.txt" 2>&1
}
$PY -m scripts.leftovers || { echo "leftovers found or the check failed; not starting"; exit 2; }
mkdir -p "$raw"; export OBSERVATIONS="$raw/observations.jsonl"
record

finish() {  # runs on every exit; a cleanup problem always makes the run fail
  rc=$?; trap - EXIT; trap '' INT TERM HUP
  $PY -m scripts.stack down 2>&1 | tee "$raw/stack-down.txt"; down=${PIPESTATUS[0]}
  $PY -m scripts.leftovers 2>&1 | tee "$raw/leftovers.txt"; left=${PIPESTATUS[0]}
  echo "run=$rc stack_down=$down leftovers=$left" | tee "$raw/final-exit-codes.txt"
  if [ "$down$left" != 00 ]; then echo "CLEANUP PROBLEM: check the AWS Console now"; rc=1; fi
  exit "$rc"
}
trap finish EXIT
trap 'exit 130' INT; trap 'exit 143' TERM; trap 'exit 129' HUP
$PY -m scripts.stack up 2>&1 | tee "$raw/stack-up.txt"; [ "${PIPESTATUS[0]}" = 0 ] || exit 1
$PY -m scripts.verify_stack "$STACK" DocumentsBucketPolicy=DocumentsBucket 2>&1 | tee "$raw/verify-stack.txt"; gate=${PIPESTATUS[0]}
$PY -m pytest -v --tb=short --junitxml="$raw/junit.xml" 2>&1 | tee "$raw/pytest.txt"; tests=${PIPESTATUS[0]}
echo "verify_stack=$gate pytest=$tests" | tee "$raw/exit-codes.txt"
if [ "$hold" -gt 0 ]; then
  echo "holding for up to $hold minutes" | tee "$raw/holding"
  end=$((SECONDS + hold * 60))
  while [ ! -e "$raw/release" ] && [ "$SECONDS" -lt "$end" ]; do sleep 5; done
fi
[ "$gate$tests" = 00 ]
