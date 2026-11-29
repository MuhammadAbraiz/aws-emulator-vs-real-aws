from concurrent.futures import ThreadPoolExecutor

import pytest

from app.storage import DuplicateDocument

pytestmark = pytest.mark.baseline


def test_save_and_read_back(store, uid):
    store.save(uid, b"hello \x00\xff", "application/pdf")
    doc = store.get(uid)
    assert doc["body"] == b"hello \x00\xff"
    assert doc["content_type"] == "application/pdf"
    assert doc["item"]["state"]["S"] == "READY"


def test_duplicate_does_not_overwrite(store, uid):
    store.save(uid, b"first", "text/plain")
    with pytest.raises(DuplicateDocument):
        store.save(uid, b"second", "text/plain")
    assert store.get(uid)["body"] == b"first"


def test_only_one_parallel_save_wins(store, uid):
    def attempt(n):
        try:
            store.save(uid, str(n).encode(), "text/plain")
            return n
        except DuplicateDocument:
            return None
    with ThreadPoolExecutor(8) as pool:
        winners = [n for n in pool.map(attempt, range(8)) if n is not None]
    assert len(winners) == 1
    assert store.get(uid)["body"] == str(winners[0]).encode()


def test_s3_if_none_match_blocks_overwrite(aws, out, uid, error_of):
    args = dict(Bucket=out["BucketName"], Key=f"documents/{uid}", IfNoneMatch="*")
    aws["s3"].put_object(Body=b"first", **args)
    assert error_of(aws["s3"].put_object, Body=b"second", **args) == (412, "PreconditionFailed")


def test_scan_pagination_returns_every_item(aws, out, uid, observe):
    ids = {f"{uid}-{n}" for n in range(5)}
    for i in ids:
        aws["dynamodb"].put_item(TableName=out["TableName"], Item={"doc_id": {"S": i}})
    pages = list(aws["dynamodb"].get_paginator("scan").paginate(
        TableName=out["TableName"], ConsistentRead=True, PaginationConfig={"PageSize": 2}))
    seen = [i["doc_id"]["S"] for p in pages for i in p["Items"] if i["doc_id"]["S"] in ids]
    observe(found=len(seen), more_than_one_page=len(pages) > 1)
    assert len(pages) > 1 and sorted(seen) == sorted(ids)
