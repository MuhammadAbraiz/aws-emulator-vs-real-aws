import re

import pytest
from botocore.exceptions import ClientError

from scripts.stack import CONTROL_PREFIX, REGEX_PREFIX, STACK, TAGS
from tests.conftest import clean

RULES = {"AllowedMethods": ["GET", "PUT"], "AllowedOrigins": ["http://localhost:3000"],
         "AllowedHeaders": ["*"]}


def cors_of(s3, bucket):
    try:
        return s3.get_bucket_cors(Bucket=bucket)["CORSRules"]
    except ClientError as e:
        if e.response["Error"]["Code"] != "NoSuchCORSConfiguration":
            raise
        return "NoSuchCORSConfiguration"


@pytest.mark.baseline
def test_stack_says_everything_is_complete(aws, observe):
    rs = aws["cloudformation"].describe_stack_resources(StackName=STACK)["StackResources"]
    status = {r["LogicalResourceId"]: r["ResourceStatus"] for r in rs}
    ids = {r["LogicalResourceId"]: r["PhysicalResourceId"] for r in rs}
    observe(resources=status,
            policy_id_is_bucket_name=ids["DocumentsBucketPolicy"] == ids["DocumentsBucket"])
    assert len(status) == 5 and set(status.values()) == {"CREATE_COMPLETE"}


@pytest.mark.baseline
def test_table_is_active_and_on_demand(aws, out):
    t = aws["dynamodb"].describe_table(TableName=out["TableName"])["Table"]
    assert t["TableStatus"] == "ACTIVE"
    assert t["BillingModeSummary"]["BillingMode"] == "PAY_PER_REQUEST"


@pytest.mark.reported  # https://github.com/aws/aws-emulator/issues/678
def test_cors_from_template_is_applied(aws, out, observe):
    got = cors_of(aws["s3"], out["BucketName"])
    observe(cors=got)
    assert isinstance(got, list) and {k: got[0].get(k) for k in RULES} == RULES


@pytest.mark.baseline
def test_control_cors_set_through_s3_api(aws, out):
    bucket = out["ControlBucketName"]
    aws["s3"].put_bucket_cors(Bucket=bucket, CORSConfiguration={"CORSRules": [RULES]})
    got = cors_of(aws["s3"], bucket)
    assert isinstance(got, list) and {k: got[0].get(k) for k in RULES} == RULES


@pytest.mark.reported  # seen on 1.0.322 in a DEV post; its template wasn't published
def test_alarm_from_template_exists(aws, out, observe):
    alarms = aws["cloudwatch"].describe_alarms(AlarmNames=[out["AlarmName"]])["MetricAlarms"]
    observe(alarms_found=len(alarms))
    assert len(alarms) == 1 and alarms[0]["MetricName"] == "WriteThrottleEvents"


@pytest.mark.baseline
def test_control_alarm_set_through_cloudwatch_api(aws, uid):
    name, cw = CONTROL_PREFIX + uid, aws["cloudwatch"]
    try:
        cw.put_metric_alarm(AlarmName=name, Namespace="AWS/DynamoDB", Statistic="Sum",
                            MetricName="WriteThrottleEvents", Period=60, EvaluationPeriods=1,
                            Threshold=1, ComparisonOperator="GreaterThanOrEqualToThreshold",
                            Tags=TAGS)
        assert len(cw.describe_alarms(AlarmNames=[name])["MetricAlarms"]) == 1
    finally:
        cw.delete_alarms(AlarmNames=[name])


def try_pattern(aws, uid, pattern, value):
    """Return (REJECTED, message), or (ACCEPTED, "") if CloudFormation takes the value.

    Only an error saying this parameter must match its pattern counts as a rejection.
    """
    cfn, name = aws["cloudformation"], REGEX_PREFIX + uid
    body = ('AWSTemplateFormatVersion: "2010-09-09"\n'
            f"Parameters:\n  Name: {{Type: String, AllowedPattern: '{pattern}'}}\n"
            "Resources:\n  Handle: {Type: 'AWS::CloudFormation::WaitConditionHandle'}\n")
    try:
        cfn.create_stack(StackName=name, TemplateBody=body, Tags=TAGS,
                         Parameters=[{"ParameterKey": "Name", "ParameterValue": value}])
    except ClientError as e:
        message = e.response["Error"].get("Message", "")
        if (e.response["Error"]["Code"] != "ValidationError"
                or not re.search(r"Parameter '?Name'? must match pattern", message)):
            raise
        return "REJECTED", clean(message)
    wait = {"Delay": 2, "MaxAttempts": 60}
    try:
        cfn.get_waiter("stack_create_complete").wait(StackName=name, WaiterConfig=wait)
    finally:
        cfn.delete_stack(StackName=name)
        cfn.get_waiter("stack_delete_complete").wait(StackName=name, WaiterConfig=wait)
    return "ACCEPTED", ""


@pytest.mark.reported  # https://github.com/aws/aws-emulator/issues/637
@pytest.mark.parametrize("pattern", [r"^\w{1,64}$", r"^\w\w$", "^[a-z]{1,1000}$"],
                         ids=["w64", "ww", "az1000"])
def test_allowed_pattern_rejects_bad_value(aws, uid, observe, pattern):
    got, message = try_pattern(aws, uid, pattern, "has space!")
    observe(pattern=pattern, result=got, message=message)
    assert got == "REJECTED"


@pytest.mark.baseline
@pytest.mark.parametrize("pattern,value,expected", [
    ("^[a-z]{1,64}$", "has space!", "REJECTED"),
    (r"^\w{1,64}$", "valid_name1", "ACCEPTED"),
    (r"^\w\w$", "ab", "ACCEPTED"),
    ("^[a-z]{1,1000}$", "abc", "ACCEPTED"),
], ids=["small-bad", "w64-valid", "ww-valid", "az1000-valid"])
def test_control_allowed_pattern(aws, uid, observe, pattern, value, expected):
    got, message = try_pattern(aws, uid, pattern, value)
    observe(pattern=pattern, result=got, message=message)
    assert got == expected
