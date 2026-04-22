import json
import os
import boto3
from decimal import Decimal
from datetime import datetime, timezone
from urllib.parse import unquote_plus

s3 = boto3.client("s3")
dynamodb = boto3.resource("dynamodb")
table = dynamodb.Table(os.environ["DYNAMODB_TABLE"])

def lambda_handler(event, context):
    record = event["Records"][0]
    bucket = record["s3"]["bucket"]["name"]
    key = unquote_plus(record["s3"]["object"]["key"])

    obj = s3.get_object(Bucket=bucket, Key=key)
    raw_text = obj["Body"].read().decode("utf-8")
    data = json.loads(raw_text)

    features = data.get("features", [])
    written = 0
    skipped = 0

    for feature in features:
        try:
            props = feature.get("properties", {})
            geom = feature.get("geometry", {})
            coords = geom.get("coordinates", [])

            mag = props.get("mag")
            eq_type = props.get("type")

            if mag is None:
                skipped += 1
                continue

            if eq_type != "earthquake":
                skipped += 1
                continue

            if not coords or len(coords) < 3:
                skipped += 1
                continue

            longitude = coords[0]
            latitude = coords[1]
            depth_km = coords[2]

            if latitude < -90 or latitude > 90:
                skipped += 1
                continue

            if longitude < -180 or longitude > 180:
                skipped += 1
                continue

            earthquake_id = feature["id"]
            time_ms = props["time"]
            time_iso = datetime.fromtimestamp(
                time_ms / 1000,
                tz=timezone.utc
            ).strftime("%Y-%m-%dT%H:%M:%SZ")

            item = {
                "PK": "EQ",
                "SK": f"{time_iso}#{earthquake_id}",
                "earthquake_id": earthquake_id,
                "magnitude": Decimal(str(mag)),
                "mag_type": props.get("magType", ""),
                "place": props.get("place", ""),
                "time": int(time_ms),
                "time_iso": time_iso,
                "latitude": Decimal(str(latitude)),
                "longitude": Decimal(str(longitude)),
                "depth_km": Decimal(str(depth_km)),
                "tsunami": int(props.get("tsunami", 0)),
                "significance": int(props.get("sig", 0)),
                "status": props.get("status", ""),
                "url": props.get("url", "")
            }

            table.put_item(Item=item)
            written += 1

        except Exception as e:
            print(f"skipped feature because: {str(e)}")
            skipped += 1

    print(f"file={key} total={len(features)} written={written} skipped={skipped}")

    return {
        "statusCode": 200,
        "headers": {"Content-Type": "application/json"},
        "body": json.dumps({
            "file": key,
            "total_features": len(features),
            "written": written,
            "skipped": skipped
        })
    }