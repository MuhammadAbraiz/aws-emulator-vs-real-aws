import json
import os
import re
import uuid
from pathlib import Path

import pytest
from botocore.exceptions import ClientError

from app.storage import DocumentStore
from app.target import make_clients, target
from scripts.stack import STACK
from tests.known_failures import KNOWN_FAILURES


def pytest_collection_modifyitems(items):
    """In emulator CI, expect the known failures. If one starts passing, CI fails."""
    if os.environ.get("EXPECT_KNOWN_FAILURES") != "1" or os.environ.get("TARGET") != "emulator":
        return
    for item in items:
        if item.name in KNOWN_FAILURES:
            item.add_marker(pytest.mark.xfail(
                strict=True, raises=AssertionError, reason=KNOWN_FAILURES[item.name]))


def clean(message):
    """Remove ARNs, resource names and IDs so messages can be compared and shared."""
    message = re.sub(r"arn:aws[^\s\"',)]*", "<arn>", message)
    message = re.sub(r"emu-vs-aws-docs[\w-]*", "<name>", message)
    message = re.sub(r"\b[0-9a-f]{32}\b|\b[0-9a-f]{8}(-[0-9a-f]{4}){3}-[0-9a-f]{12}\b", "<id>", message)
    return re.sub(r"\b\d{12}\b", "<account>", message)


@pytest.fixture(scope="session")
def aws():
    return make_clients()


@pytest.fixture(scope="session")
def out(aws):
    stack = aws["cloudformation"].describe_stacks(StackName=STACK)["Stacks"][0]
    return {o["OutputKey"]: o["OutputValue"] for o in stack["Outputs"]}


@pytest.fixture
def store(aws, out):
    return DocumentStore(aws["s3"], aws["dynamodb"], out["BucketName"], out["TableName"])


@pytest.fixture
def uid():
    return uuid.uuid4().hex


@pytest.fixture
def observe(request):
    """Save what came back (no names, IDs or ARNs) so the two targets can be compared."""
    def _observe(**data):
        path = os.environ.get("OBSERVATIONS")
        if path:
            row = {"target": target(), "test": request.node.name, **data}
            with Path(path).open("a") as f:
                f.write(json.dumps(row, sort_keys=True) + "\n")
    return _observe


@pytest.fixture
def error_of(observe):
    def _error_of(fn, **kwargs):
        try:
            fn(**kwargs)
        except ClientError as e:
            message = clean(e.response["Error"].get("Message", ""))
            got = (e.response["ResponseMetadata"]["HTTPStatusCode"], e.response["Error"]["Code"])
        else:
            got, message = (None, "NO_ERROR"), ""
        observe(status=got[0], code=got[1], message=message)
        return got
    return _error_of
