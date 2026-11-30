# AWS Emulator vs real AWS

If your tests pass on AWS Emulator, what could still break on AWS? This project runs one small Python app and one
pytest suite against both.

| 31 tests, 3 runs on each side | Emulator 1.0.826 | AWS `us-west-2` |
|---|---|---|
| Passed | 27 each time | 31 each time |
| CORS rules from the template | Missing | Applied |
| Bad values for 3 `AllowedPattern` rules | Accepted | Rejected |

Both problems had already been reported ([#678](https://github.com/aws/aws-emulator/issues/678),
[#637](https://github.com/aws/aws-emulator/issues/637)). This project adds a comparison with real AWS and checks you
can reuse. See [RESULTS.md](RESULTS.md) for the details and limits.

## What's here
| Path | What it does |
|---|---|
| `app/storage.py` | Stores files in S3 and their metadata in DynamoDB |
| `app/target.py` | Stops the run if the target, endpoint or account is wrong |
| `infra/template.yaml` | The stack used on both sides |
| `tests/` | Normal use, errors, bucket policy and infrastructure settings |
| `.github/workflows/emulator-tests.yml` | Runs the suite on the pinned emulator |
| `scripts/verify_stack.py` | Checks that each resource in the stack exists |
| `scripts/leftovers.py` | Fails if test resources are left behind |
| `scripts/run-local.sh`, `scripts/run-aws.sh` | Run everything once, then clean up |
| `results/public/` | Saved results without hostnames, local paths, kernel details or account IDs |

## Setup
You need Linux, Python 3.12 with `venv`, AWS CLI v2, curl, `ss` and AWS Emulator
([install](https://docs.aws.amazon.com/emulator/latest/userguide/getting-started-linux.html),
[pin a version](https://docs.aws.amazon.com/emulator/latest/userguide/versioning.html)). The results use 1.0.826.

```bash
python3 -m venv .venv && .venv/bin/pip install -r requirements.txt
cp emulator-env.example.sh my-env.sh
```

In `my-env.sh`, set `EMU_BIN` to the emulator program and `EMU_HOME` to the full path of an empty folder that
already exists. The file also clears AWS credential and profile variables, and sends AWS calls to the emulator.

## Run on the emulator
```bash
EMULATOR_ENV="$PWD/my-env.sh" OWNER_TAG=me scripts/run-local.sh my-run
```

This starts a clean emulator, creates the stack, checks its resources, runs the tests, deletes the stack, checks for
leftovers and stops the emulator. Any failure gives a non-zero exit code. **On 1.0.826, 27 tests pass and 4 fail, so
the command exits with 1.**

- The emulator doesn't isolate the code it runs from your machine. Only run code you trust.
- Don't use the emulator to test security.
- `verify_stack.py` checks that resources exist, not that their settings are right. It would not catch the missing
  CORS rules, so test the settings your app needs too.

## Run in CI
`.github/workflows/emulator-tests.yml` runs on pull requests and pushes to `main`. It installs the pinned emulator
after checking its hash, signature and signing key, then uses `run-local.sh`. It doesn't use AWS credentials.
**It passed on GitHub Actions** ([run 46318592613](https://github.com/MuhammadAbraiz/aws-emulator-vs-real-aws/actions/runs/46318592613), Ubuntu runner, x86_64 package): 27 passed, 4 xfailed,
no leftovers. Separately, the same suite in CI mode on a local arm64 machine gave the same result and exited with 0
(`results/public/local-ci-mode-run`).

The workflow sets `EXPECT_KNOWN_FAILURES=1`. This marks the 4 tests in `tests/known_failures.py` as strict expected
failures, each linked to its issue. The setting only works with the emulator, and only for failed assertions. **If one
of these tests starts passing, CI fails.** Check the fix and remove its entry. Any other failure still fails the job.

## Run on AWS
This creates real resources and can cost money. Read [AWS.md](AWS.md) first.

## Compare the saved runs
```bash
.venv/bin/python -m scripts.compare results/public/emulator-run-{5,6,7} results/public/aws-run-{4,5,6}
```

## Licence
MIT. See [LICENSE](LICENSE).
