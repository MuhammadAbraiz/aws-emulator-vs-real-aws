"""CI gate: ask each service whether the stack's resources really exist.

Usage: python -m scripts.verify_stack STACK_NAME [POLICY_LOGICAL_ID=BUCKET_LOGICAL_ID ...]
A bucket policy's physical ID may not be its bucket name, so name the bucket resource.
Exits 1 if a resource is missing or its type has no check. Checks existence, not settings.
"""
import sys

from botocore.exceptions import ClientError

from app.target import make_clients

CHECKS = {
    "AWS::S3::Bucket": lambda c, i: c["s3"].head_bucket(Bucket=i),
    "AWS::S3::BucketPolicy": lambda c, i: c["s3"].get_bucket_policy(Bucket=i),
    "AWS::DynamoDB::Table": lambda c, i: c["dynamodb"].describe_table(TableName=i),
    "AWS::CloudWatch::Alarm":
        lambda c, i: c["cloudwatch"].describe_alarms(AlarmNames=[i])["MetricAlarms"],
}
MISSING = {"404", "NoSuchBucket", "NoSuchBucketPolicy", "ResourceNotFoundException"}


def verify(clients, stack, owners):
    rows = []
    pages = clients["cloudformation"].get_paginator("list_stack_resources").paginate(StackName=stack)
    resources = [r for p in pages for r in p["StackResourceSummaries"]]
    ids = {r["LogicalResourceId"]: r.get("PhysicalResourceId") for r in resources}
    for r in resources:
        name = r["LogicalResourceId"]
        check = CHECKS.get(r["ResourceType"])
        if r["ResourceType"] == "AWS::S3::BucketPolicy" and name not in owners:
            check = None
        lookup = ids.get(owners.get(name, name))
        if not check or not lookup:
            result = "UNCHECKED"
        else:
            try:
                result = "FOUND" if check(clients, lookup) else "MISSING"
            except ClientError as e:
                if e.response["Error"]["Code"] not in MISSING:
                    raise  # access or service errors are not proof that it's missing
                result = "MISSING"
        rows.append((r["LogicalResourceId"], r["ResourceType"], r["ResourceStatus"], result))
    return rows


if __name__ == "__main__":
    rows = verify(make_clients(), sys.argv[1], dict(a.split("=", 1) for a in sys.argv[2:]))
    for row in rows:
        print("{:<23}{:<25}{:<17}{}".format(*row))
    sys.exit(0 if rows and all(r[3] == "FOUND" for r in rows) else 1)
