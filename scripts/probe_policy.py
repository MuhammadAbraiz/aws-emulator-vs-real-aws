"""Diagnose two odd results from run 1. Emulator only."""
import json

from botocore.exceptions import ClientError

from app.target import make_clients, target
from scripts.stack import STACK

assert target() == "emulator"
c = make_clients()
s3 = c["s3"]
res = {r["LogicalResourceId"]: r for r in
       c["cloudformation"].describe_stack_resources(StackName=STACK)["StackResources"]}
bucket = res["DocumentsBucket"]["PhysicalResourceId"]
pid = res["DocumentsBucketPolicy"]["PhysicalResourceId"]
print("1. policy physical ID == bucket name:", pid == bucket)
print("   policy physical ID:", pid)


def read(label, key):
    try:
        s3.get_object(Bucket=bucket, Key=key)["Body"].read()
        print(f"   {label:<42} OK")
    except ClientError as e:
        print(f"   {label:<42} {e.response['ResponseMetadata']['HTTPStatusCode']} "
              f"{e.response['Error']['Code']}: {e.response['Error']['Message']}")


print("2. is the bucket policy the cause of the 403?")
for k in ("denied/a", "allowed/a"):
    s3.put_object(Bucket=bucket, Key=k, Body=b"x")
policy = s3.get_bucket_policy(Bucket=bucket)["Policy"]
read("denied/a, stack policy", "denied/a")
read("allowed/a, stack policy", "allowed/a")
s3.delete_bucket_policy(Bucket=bucket)
read("denied/a, policy deleted", "denied/a")
p = json.loads(policy)
p["Statement"][0]["Resource"] = f"arn:aws:s3:::{bucket}/allowed/*"
s3.put_bucket_policy(Bucket=bucket, Policy=json.dumps(p))
read("denied/a, policy moved to allowed/*", "denied/a")
read("allowed/a, policy moved to allowed/*", "allowed/a")
s3.put_bucket_policy(Bucket=bucket, Policy=policy)
read("denied/a, original policy restored", "denied/a")
print("3. credentials type:", c["sts"].get_caller_identity()["Arn"].split(":")[-1])
