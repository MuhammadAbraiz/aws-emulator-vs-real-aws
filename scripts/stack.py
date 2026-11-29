"""Create or delete this run's resources: RUN_ID=<12 hex characters> python -m scripts.stack up|down"""
import os
import re
import sys
from pathlib import Path

from botocore.exceptions import ClientError

from app.target import make_clients, target

STACK = "emu-vs-aws-docs"
PROJECT = "aws-emulator-vs-real-aws"
RUN_ID = os.environ.get("RUN_ID", "")
if not re.fullmatch(r"[0-9a-f]{12}", RUN_ID):
    raise RuntimeError("Set RUN_ID to 12 hex characters")
TAGS = [{"Key": "project", "Value": PROJECT}, {"Key": "run-id", "Value": RUN_ID},
        {"Key": "owner", "Value": os.environ.get("OWNER_TAG", "not-set")}]
# Short-lived resources made by the tests. The run ID in the name keeps cleanup to this run.
REGEX_PREFIX = f"{STACK}-regex-{RUN_ID}-"
CONTROL_PREFIX = f"{STACK}-control-{RUN_ID}-"
TEMPLATE = Path(__file__).resolve().parent.parent / "infra" / "template.yaml"
WAIT = {"Delay": 3, "MaxAttempts": 100}


def up(c):
    cfn = c["cloudformation"]
    cfn.create_stack(StackName=STACK, TemplateBody=TEMPLATE.read_text(), Tags=TAGS)
    cfn.get_waiter("stack_create_complete").wait(StackName=STACK, WaiterConfig=WAIT)
    print(f"{target()}: {STACK} CREATE_COMPLETE")


def sweep(c):
    """Delete test stacks and control alarms left behind by this run."""
    cfn, cw = c["cloudformation"], c["cloudwatch"]
    for page in cfn.get_paginator("list_stacks").paginate():
        for s in page["StackSummaries"]:
            if s["StackName"].startswith(REGEX_PREFIX) and s["StackStatus"] != "DELETE_COMPLETE":
                cfn.delete_stack(StackName=s["StackName"])
                cfn.get_waiter("stack_delete_complete").wait(StackName=s["StackName"], WaiterConfig=WAIT)
    names = [a["AlarmName"] for page in cw.get_paginator("describe_alarms").paginate(
        AlarmNamePrefix=CONTROL_PREFIX) for a in page["MetricAlarms"]]
    for name in names:
        cw.delete_alarms(AlarmNames=[name])


def down(c):
    try:
        delete_main_stack(c)
    finally:
        sweep(c)


def delete_main_stack(c):
    cfn, s3 = c["cloudformation"], c["s3"]
    try:
        stack = cfn.describe_stacks(StackName=STACK)["Stacks"][0]
    except ClientError as e:
        if "does not exist" in str(e):
            print("no stack to delete")
            return
        raise
    tags = {t["Key"]: t["Value"] for t in stack.get("Tags", [])}
    if tags.get("project") != PROJECT or tags.get("run-id") != RUN_ID:
        raise RuntimeError("This stack is from another run. Not deleting it.")
    for r in cfn.describe_stack_resources(StackName=STACK)["StackResources"]:
        if r["ResourceType"] == "AWS::S3::Bucket" and r.get("PhysicalResourceId") \
                and r["ResourceStatus"] != "DELETE_COMPLETE":
            for page in s3.get_paginator("list_objects_v2").paginate(Bucket=r["PhysicalResourceId"]):
                for o in page.get("Contents", []):
                    s3.delete_object(Bucket=r["PhysicalResourceId"], Key=o["Key"])
    cfn.delete_stack(StackName=STACK)
    cfn.get_waiter("stack_delete_complete").wait(StackName=STACK, WaiterConfig=WAIT)
    print(f"{target()}: {STACK} deleted")


if __name__ == "__main__":
    {"up": up, "down": down}[sys.argv[1]](make_clients())
