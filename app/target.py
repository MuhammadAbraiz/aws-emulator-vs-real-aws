"""Pick the test target, and refuse to run if it isn't clearly the one asked for."""
import os
import re
from urllib.parse import urlparse

import boto3
from botocore.config import Config

REGION = "us-west-2"
EMULATOR_ACCOUNT = "000000000000"
SERVICES = ("sts", "s3", "dynamodb", "cloudformation", "cloudwatch")


def target() -> str:
    name = os.environ.get("TARGET", "")
    if name not in ("emulator", "aws"):
        raise RuntimeError("Set TARGET=emulator or TARGET=aws")
    return name


def make_clients() -> dict:
    name = target()
    endpoint = os.environ.get("AWS_ENDPOINT_URL", "")
    overrides = [k for k in os.environ if k.startswith("AWS_ENDPOINT_URL_")]
    if overrides:
        raise RuntimeError(f"Per-service endpoints are set: {overrides}")
    if name == "emulator":
        if urlparse(endpoint).hostname != "127.0.0.1":
            raise RuntimeError("TARGET=emulator needs AWS_ENDPOINT_URL on 127.0.0.1")
    else:
        if endpoint:
            raise RuntimeError("TARGET=aws but AWS_ENDPOINT_URL is set")
        if os.environ.get("CONFIRM_REAL_AWS") != "yes":
            raise RuntimeError("Real AWS costs money. Set CONFIRM_REAL_AWS=yes to continue")
        if not re.fullmatch(r"\d{12}", os.environ.get("EXPECTED_ACCOUNT_ID", "")):
            raise RuntimeError("Set EXPECTED_ACCOUNT_ID to the 12-digit sandbox account ID")

    session = boto3.Session(region_name=REGION)
    cfg = Config(retries={"mode": "standard", "total_max_attempts": 3})
    # Pass the endpoint explicitly so a profile setting can't redirect a local run.
    kwargs = {"endpoint_url": endpoint} if name == "emulator" else {}
    clients = {s: session.client(s, config=cfg, **kwargs) for s in SERVICES}
    for svc, client in clients.items():
        host = urlparse(client.meta.endpoint_url).hostname
        is_aws = host.endswith(".amazonaws.com")
        if (name == "emulator" and host != "127.0.0.1") or (name == "aws" and not is_aws):
            raise RuntimeError(f"{svc} resolved to an unexpected endpoint")

    account = clients["sts"].get_caller_identity()["Account"]
    if (name == "emulator") != (account == EMULATOR_ACCOUNT):
        raise RuntimeError(f"TARGET={name} does not match the account that answered")
    if name == "aws" and account != os.environ["EXPECTED_ACCOUNT_ID"]:
        raise RuntimeError("These credentials are for a different AWS account")
    return clients
