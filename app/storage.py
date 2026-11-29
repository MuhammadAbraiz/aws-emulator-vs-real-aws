"""Small document store: file bytes in S3, metadata in DynamoDB."""
import hashlib

from botocore.exceptions import ClientError


class DuplicateDocument(Exception):
    pass


class DocumentStore:
    def __init__(self, s3, dynamodb, bucket, table):
        self.s3, self.ddb, self.bucket, self.table = s3, dynamodb, bucket, table

    def save(self, doc_id: str, body: bytes, content_type: str) -> str:
        """Claim the ID, upload the file, then mark it READY.

        If the upload fails the item stays PENDING, so get() won't return it.
        """
        key, digest = f"documents/{doc_id}", hashlib.sha256(body).hexdigest()
        try:
            self.ddb.put_item(
                TableName=self.table,
                Item={"doc_id": {"S": doc_id}, "s3_key": {"S": key},
                      "sha256": {"S": digest}, "state": {"S": "PENDING"}},
                ConditionExpression="attribute_not_exists(doc_id)")
        except ClientError as e:
            if e.response["Error"]["Code"] == "ConditionalCheckFailedException":
                raise DuplicateDocument(doc_id) from e
            raise
        self.s3.put_object(Bucket=self.bucket, Key=key, Body=body,
                           ContentType=content_type, Metadata={"sha256": digest})
        self.ddb.update_item(
            TableName=self.table, Key={"doc_id": {"S": doc_id}},
            UpdateExpression="SET #s = :ready", ConditionExpression="#s = :pending",
            ExpressionAttributeNames={"#s": "state"},
            ExpressionAttributeValues={":ready": {"S": "READY"}, ":pending": {"S": "PENDING"}})
        return digest

    def get(self, doc_id: str):
        item = self.ddb.get_item(TableName=self.table, Key={"doc_id": {"S": doc_id}},
                                 ConsistentRead=True).get("Item")
        if not item or item["state"]["S"] != "READY":
            return None
        obj = self.s3.get_object(Bucket=self.bucket, Key=item["s3_key"]["S"])
        body = obj["Body"].read()
        if hashlib.sha256(body).hexdigest() != item["sha256"]["S"]:
            raise ValueError(f"checksum mismatch for {doc_id}")
        return {"body": body, "content_type": obj["ContentType"], "item": item}
