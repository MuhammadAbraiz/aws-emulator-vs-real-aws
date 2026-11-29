"""AWS says the emulator doesn't check S3 bucket policies and shouldn't be used to test security.

These tests record what happens for two policies. A pass on the emulator isn't a security check.
"""
import json

import pytest


@pytest.mark.baseline
def test_deny_policy_is_attached(aws, out, observe):
    policy = json.loads(aws["s3"].get_bucket_policy(Bucket=out["BucketName"])["Policy"])
    s = {x["Sid"]: x for x in policy["Statement"]}["DenyReadsUnderDeniedPrefix"]
    observe(effect=s["Effect"], action=s["Action"])
    assert (s["Effect"], s["Action"]) == ("Deny", "s3:GetObject")


@pytest.mark.baseline
def test_read_outside_denied_prefix_works(aws, out, uid):
    key = f"allowed/{uid}"
    aws["s3"].put_object(Bucket=out["BucketName"], Key=key, Body=b"ok")
    assert aws["s3"].get_object(Bucket=out["BucketName"], Key=key)["Body"].read() == b"ok"


@pytest.mark.documented
def test_bucket_policy_blocks_read(aws, out, uid, error_of):
    key = f"denied/{uid}"
    aws["s3"].put_object(Bucket=out["BucketName"], Key=key, Body=b"secret")
    assert error_of(aws["s3"].get_object, Bucket=out["BucketName"], Key=key) == (403, "AccessDenied")


@pytest.mark.documented
def test_policy_blocks_upload_without_encryption_header(aws, out, uid, error_of):
    got = error_of(aws["s3"].put_object, Bucket=out["BucketName"], Key=f"encrypted/{uid}", Body=b"x")
    assert got == (403, "AccessDenied")


@pytest.mark.documented
def test_policy_allows_upload_with_encryption_header(aws, out, uid, error_of):
    got = error_of(aws["s3"].put_object, Bucket=out["BucketName"], Key=f"encrypted/{uid}",
                   Body=b"x", ServerSideEncryption="AES256")
    assert got == (None, "NO_ERROR")
