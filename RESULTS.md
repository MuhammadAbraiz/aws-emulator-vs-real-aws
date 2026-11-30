# Results and limits

Tested on 2026-11-29 with AWS Emulator 1.0.826 (commit `fe1d7240`, Linux arm64), AWS CLI 2.42.5, Python 3.12.3,
boto3 and botocore 1.44.13, and pytest 9.2.0. All tests used `us-west-2`. The emulator restarted with empty state for
each run.

## Final suite: 31 tests
| Runs | Result | Cleanup |
|---|---|---|
| `emulator-run-5`, `6`, `7` | 27 passed, 4 failed each | no leftovers |
| `aws-run-4`, `5`, `6` | 31 passed each | no leftovers |

The tests, app, scripts and template had the same hashes in all 6 runs. Only the draft IAM policy changed, and the
tests don't use it. The recorded observations matched across the 3 runs on each side. See
`results/comparison-final.txt`. A separate check after the last AWS run is in `results/final-leftover-check.txt`.

| Check | Emulator | AWS |
|---|---|---|
| CORS rules from the template ([#678](https://github.com/aws/aws-emulator/issues/678)) | missing | applied |
| Bad value for 3 patterns ([#637](https://github.com/aws/aws-emulator/issues/637)) | accepted | `Parameter 'Name' must match pattern ...` |
| Bucket policy physical ID (observation, not a test failure) | not the bucket name | the bucket name |

- **CORS:** setting the same rules through the S3 API worked on both sides.
- **Patterns:** each pattern also has a valid-value test, which passed on both sides.
- **Errors:** the other saved error messages matched once names and IDs were removed. The error tests check status and
  error codes. The suite doesn't compare full API responses.

**Code changes since these runs:** the CI workflow, `tests/known_failures.py` and a hook in `tests/conftest.py` that
does nothing unless `EXPECT_KNOWN_FAILURES=1`. `compare.py` now shows expected failures and skipped tests separately.
The test checks, app and template haven't changed.

## CI mode
A local run of commit `9b9ba95` on arm64 with `EXPECT_KNOWN_FAILURES=1` gave 27 passed and 4 xfailed, and exited with 0.
There were no leftovers. See `results/public/local-ci-mode-run`. The GitHub Actions workflow then passed on an Ubuntu x86_64 runner
([run 46318592613](https://github.com/MuhammadAbraiz/aws-emulator-vs-real-aws/actions/runs/46318592613)): 27 passed, 4 xfailed, no leftovers.

## Physical IDs
[A report in the emulator repo](https://github.com/aws/aws-emulator/blob/v1.0.826/issues/things-that-do-not-work/20261111T003921Z-cloudformation-s3-sts-a-replaced-aws-s3-bucketpolicy.md)
says AWS also uses `<stack>-<logical ID>-<suffix>` for bucket policies. All 6 AWS runs returned the bucket name instead.
The reason isn't known, `Ref` wasn't tested, and this may not be an emulator bug. An early version of
`verify_stack.py` used this ID as the bucket name, so it reported an existing policy as missing. Now you tell it which
bucket resource to use.

## Bucket policies
The [security page](https://docs.aws.amazon.com/emulator/latest/userguide/security.html), read on 2026-11-29, says the
emulator doesn't check S3 bucket policies and never denies a request signed with its own key. On 1.0.826, my requests
got `403 AccessDenied` in the two Deny scenarios I tested, including requests signed with that key. This is an
observation from two scenarios on one version, not evidence that the emulator evaluates bucket policies correctly. `probe-1` tested only the read rule: deleting,
moving and restoring the policy changed the result each time. It used an earlier template, before the second rule was
added. [An earlier report](https://github.com/aws/aws-emulator/blob/v1.0.826/issues/things-that-do-not-work/20261103T040901Z-s3-10-net-new-root-causes-bucket-policy.md)
already says the emulator reaches Deny rules but doesn't enforce some prefix conditions. **None of this makes the
emulator safe for security testing.**

## Alarm
[A DEV post](https://dev.to/aws-builders/aws-how-far-can-cdkterraform-stacks-run-on-aws-emulator-awsemulator-56dm) about
1.0.322 found an alarm marked `CREATE_COMPLETE` that was missing from `describe-alarms`. This project's alarm was found
on 1.0.826. The post doesn't include its alarm definition, so this doesn't prove the problem is fixed.

## Resource check
In `probe-2`, the alarm and bucket policy were deleted without using CloudFormation. CloudFormation still showed
`CREATE_COMPLETE`. `verify_stack.py` found both missing and exited with 1. It exited with 0 before the deletion.

## Earlier runs
| Runs | Result |
|---|---|
| `emulator-run-1` (27 tests) | 23 passed, 4 failed; the resource check failed because of the physical ID mistake |
| `emulator-run-2`, `3`, `4` (29 tests) | 25 passed, 4 failed each |
| `aws-run-1`, `2`, `3` (29 tests) | 29 passed each |

Don't mix these with the final results. A code review then found two mistakes, both fixed before the final AWS runs:
- The pattern test accepted any `ValidationError` containing "pattern", which was also in the test stack's name. It now
  checks for the exact problem and saves the message.
- The AWS script could exit with 0 after a failed cleanup. A cleanup problem now makes the run fail.

The earlier runs have no code hashes. Between `aws-run-1` and `aws-run-2`, an optional pause was added to
`run-aws.sh`. The saved leftover checks for AWS runs 1 to 3 cover only stacks and alarms.

## Differences between the two setups
The emulator used generated credentials and config, its own CA certificate and `127.0.0.1`, with host-prefix injection
turned off. AWS used an IAM user key with no AWS config files. Nothing in the results points to these as the cause of
the failures.

## Limits
- This covers one emulator version, one Region, one small app and 31 tests.
- It isn't a speed test. Local calls and AWS calls use different network paths.
- The draft IAM policy hasn't been tested, and the AWS bill hasn't been checked.
- `results/public/` contains cleaned copies. Hostnames, local paths, kernel details and IDs were replaced, and
  emulator logs were left out. Paths in those files may still say `results/raw`.
- The console screenshots are from `aws-run-6` and are cropped. The bucket policy image is an excerpt.
