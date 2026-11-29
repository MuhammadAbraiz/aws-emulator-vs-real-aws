"""Delete two stack resources behind CloudFormation's back. Emulator only."""
from app.target import make_clients, target
from scripts.stack import STACK

assert target() == "emulator"
c = make_clients()
out = {o["OutputKey"]: o["OutputValue"] for o in
       c["cloudformation"].describe_stacks(StackName=STACK)["Stacks"][0]["Outputs"]}
c["cloudwatch"].delete_alarms(AlarmNames=[out["AlarmName"]])
c["s3"].delete_bucket_policy(Bucket=out["BucketName"])
print("deleted the alarm and the bucket policy directly")
