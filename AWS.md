# Running the tests on AWS

Use a separate test account with no production resources. Use temporary credentials. All resources go in `us-west-2`.

## Resources per run
| Resource | Count |
|---|---|
| CloudFormation stacks | 1, plus up to 7 short-lived stacks for the `AllowedPattern` tests |
| S3 buckets | 2 private buckets with very small test files |
| S3 bucket policy | 1 |
| DynamoDB table | 1, on-demand |
| CloudWatch alarms | 2: one from the stack and one made and deleted by a test |

The stacks and the test alarm are tagged with the project, owner and run ID. The tests don't create Lambda functions,
EC2 instances, VPCs, KMS keys or IAM resources.

## Permissions
`infra/test-role-policy.json` is a **draft that hasn't been tested**. The published AWS runs used an IAM user key, not
this policy. Replace `ACCOUNT_ID` in your own copy and don't commit it. CloudFormation may need more S3 read actions,
such as `s3:GetReplicationConfiguration`. Add only what a test run shows is missing.

## Cost
The estimate for 3 runs was under $1. **It isn't a measured bill.** It includes $0.60 for 6 alarms at $0.10 each, as if
each were billed for a full month at the US East price. Check current prices for your Region. A budget alert doesn't
stop charges.

## Run
```bash
AWS_PROFILE=<profile> EXPECTED_ACCOUNT_ID=<test account ID> OWNER_TAG=<you> CONFIRM_REAL_AWS=yes \
  scripts/run-aws.sh my-aws-run
```

The run won't start if the account is wrong or if there are already `emu-vs-aws-docs` resources. Set `HOLD_MINUTES`
to a number from 1 to 30 to keep the stack up for a while after the tests.

## Cleanup
The script deletes only this run's resources, even if tests fail or it receives a stop signal it can handle. It then
checks for leftovers. **Any cleanup problem makes the run fail.** If the process is killed or the machine stops,
cleanup may not run. Use the ID in `results/raw/<run>/run-id.txt`:

```bash
export AWS_PROFILE=<profile> EXPECTED_ACCOUNT_ID=<test account ID> RUN_ID=<run ID>
export TARGET=aws CONFIRM_REAL_AWS=yes AWS_REGION=us-west-2
.venv/bin/python -m scripts.stack down
.venv/bin/python -m scripts.leftovers
```

Then check the AWS console for `emu-vs-aws-docs*` stacks, buckets, tables and alarms.
