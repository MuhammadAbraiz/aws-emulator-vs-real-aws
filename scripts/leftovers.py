"""Exit 1 if any emu-vs-aws-docs stack, bucket, table or alarm exists, or if a check fails."""
import sys

from botocore.exceptions import BotoCoreError, ClientError

from app.target import make_clients

PREFIX = "emu-vs-aws-docs"


def find(c):
    stacks = c["cloudformation"].get_paginator("list_stacks").paginate()
    tables = c["dynamodb"].get_paginator("list_tables").paginate()
    alarms = c["cloudwatch"].get_paginator("describe_alarms").paginate(AlarmNamePrefix=PREFIX)
    buckets = c["s3"].get_paginator("list_buckets").paginate()
    yield "stacks", lambda: [s["StackName"] for p in stacks for s in p["StackSummaries"]
                             if s["StackStatus"] != "DELETE_COMPLETE"]
    yield "buckets", lambda: [b["Name"] for p in buckets for b in p.get("Buckets", [])]
    yield "tables", lambda: [t for p in tables for t in p["TableNames"]]
    yield "alarms", lambda: [a["AlarmName"] for p in alarms for a in p["MetricAlarms"]]


def main(c):
    ok = True
    for label, fetch in find(c):
        try:
            names = [n for n in fetch() if n.startswith(PREFIX)]
            print(f"{label}: {', '.join(names) or 'none'}")
            ok = ok and not names
        except (BotoCoreError, ClientError) as e:
            print(f"{label}: CHECK FAILED ({type(e).__name__})")
            ok = False
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main(make_clients()))
