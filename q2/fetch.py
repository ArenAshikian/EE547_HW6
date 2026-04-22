import json
import os
import urllib.request
from datetime import datetime, timezone

import boto3

s3 = boto3.client("s3")

S3_BUCKET = os.environ["S3_BUCKET"]
FEED_URL = os.environ.get(
    "FEED_URL",
    "https://earthquake.usgs.gov/earthquakes/feed/v1.0/summary/all_hour.geojson"
)

def lambda_handler(event, context):
    try:
        with urllib.request.urlopen(FEED_URL, timeout=10) as response:
            status = response.getcode()
            if status != 200:
                print(f"fetch failed: status={status}")
                return {
                    "statusCode": 200,
                    "body": json.dumps({"message": "fetch failed, no write"})
                }

            raw_data = response.read().decode("utf-8")
            payload = json.loads(raw_data)

    except Exception as e:
        print(f"fetch exception: {str(e)}")
        return {
            "statusCode": 200,
            "body": json.dumps({"message": "fetch exception, no write"})
        }

    ts = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H-%M-%S")
    key = f"raw/{ts}.json"

    s3.put_object(
        Bucket=S3_BUCKET,
        Key=key,
        Body=raw_data.encode("utf-8"),
        ContentType="application/json"
    )

    feature_count = len(payload.get("features", []))
    print(f"wrote s3://{S3_BUCKET}/{key} status={status} features={feature_count}")

    return {
        "statusCode": 200,
        "headers": {"Content-Type": "application/json"},
        "body": json.dumps({
            "message": "ok",
            "bucket": S3_BUCKET,
            "key": key,
            "feature_count": feature_count
        })
    }