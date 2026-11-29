import base64
import hashlib

import pytest

pytestmark = pytest.mark.baseline


def test_get_missing_object(aws, out, uid, error_of):
    # On AWS this needs s3:ListBucket. Without it, S3 returns 403 instead of 404.
    assert error_of(aws["s3"].get_object, Bucket=out["BucketName"], Key=uid) == (404, "NoSuchKey")


def test_head_missing_object(aws, out, uid, error_of):
    assert error_of(aws["s3"].head_object, Bucket=out["BucketName"], Key=uid) == (404, "404")


def test_range_past_end_of_object(aws, out, uid, error_of):
    key = f"documents/{uid}"
    aws["s3"].put_object(Bucket=out["BucketName"], Key=key, Body=b"abc")
    got = error_of(aws["s3"].get_object, Bucket=out["BucketName"], Key=key, Range="bytes=10-20")
    assert got == (416, "InvalidRange")


def test_wrong_content_md5(aws, out, uid, error_of):
    md5 = base64.b64encode(hashlib.md5(b"different").digest()).decode()
    got = error_of(aws["s3"].put_object, Bucket=out["BucketName"], Key=f"documents/{uid}",
                   Body=b"abc", ContentMD5=md5)
    assert got == (400, "BadDigest")


def test_empty_partition_key(aws, out, error_of):
    got = error_of(aws["dynamodb"].put_item, TableName=out["TableName"],
                   Item={"doc_id": {"S": ""}})
    assert got == (400, "ValidationException")


def test_item_over_400_kb(aws, out, uid, error_of):
    got = error_of(aws["dynamodb"].put_item, TableName=out["TableName"],
                   Item={"doc_id": {"S": uid}, "data": {"S": "x" * 410_000}})
    assert got == (400, "ValidationException")


def test_reserved_word_in_expression(aws, out, uid, error_of):
    got = error_of(aws["dynamodb"].update_item, TableName=out["TableName"],
                   Key={"doc_id": {"S": uid}}, UpdateExpression="SET state = :s",
                   ExpressionAttributeValues={":s": {"S": "READY"}})
    assert got == (400, "ValidationException")


def test_missing_table(aws, error_of):
    # The name prefix must be covered by the role, or AWS returns AccessDenied instead.
    got = error_of(aws["dynamodb"].get_item, TableName="emu-vs-aws-docs-does-not-exist",
                   Key={"doc_id": {"S": "x"}})
    assert got == (400, "ResourceNotFoundException")
