import json
import os
import boto3
from decimal import Decimal
from datetime import datetime
from boto3.dynamodb.conditions import Key, Attr

dynamodb = boto3.resource("dynamodb")
table = dynamodb.Table(os.environ["DYNAMODB_TABLE"])

def decimal_to_native(value):
    if isinstance(value, list):
        return [decimal_to_native(v) for v in value]
    if isinstance(value, dict):
        return {k: decimal_to_native(v) for k, v in value.items()}
    if isinstance(value, Decimal):
        if value % 1 == 0:
            return int(value)
        return float(value)
    return value

def response(status, body):
    return {
        "statusCode": status,
        "headers": {"Content-Type": "application/json"},
        "body": json.dumps(decimal_to_native(body))
    }

def valid_date(s):
    try:
        datetime.strptime(s, "%Y-%m-%d")
        return True
    except:
        return False

def lambda_handler(event, context):
    raw_path = event.get("rawPath", "")
    query_params = event.get("queryStringParameters") or {}
    path_params = event.get("pathParameters") or {}
    stage = event.get("requestContext", {}).get("stage", "")
    method = event.get("requestContext", {}).get("http", {}).get("method", "")

    path = raw_path
    if stage and path.startswith(f"/{stage}/"):
        path = path[len(stage) + 1:]
    elif stage and path == f"/{stage}":
        path = "/"

    print("raw_path =", raw_path)
    print("normalized_path =", path)
    print("stage =", stage)
    print("method =", method)
    print("path_params =", path_params)
    print("query_params =", query_params)

    try:
        if method == "GET" and path == "/earthquakes":
            start = query_params.get("start")
            end = query_params.get("end")

            if not start or not end or not valid_date(start) or not valid_date(end):
                return response(400, {"error": "start and end are required in YYYY-MM-DD format"})

            min_magnitude = float(query_params.get("min_magnitude", 0))
            limit = int(query_params.get("limit", 50))
            if limit > 500:
                limit = 500

            start_sk = start
            end_sk = end + "T23:59:59Z~"

            result = table.query(
                KeyConditionExpression=Key("PK").eq("EQ") & Key("SK").between(start_sk, end_sk),
                FilterExpression=Attr("magnitude").gte(Decimal(str(min_magnitude))),
                ScanIndexForward=False
            )

            items = result.get("Items", [])[:limit]

            earthquakes = []
            for item in items:
                earthquakes.append({
                    "earthquake_id": item["earthquake_id"],
                    "magnitude": item["magnitude"],
                    "place": item["place"],
                    "time": item["time_iso"],
                    "latitude": item["latitude"],
                    "longitude": item["longitude"],
                    "depth_km": item["depth_km"]
                })

            return response(200, {
                "parameters": {
                    "start": start,
                    "end": end,
                    "min_magnitude": min_magnitude,
                    "limit": limit
                },
                "earthquakes": earthquakes,
                "count": len(earthquakes)
            })

        if method == "GET" and path.startswith("/earthquakes/"):
            earthquake_id = path_params.get("earthquake_id")
            if not earthquake_id:
                earthquake_id = path.split("/")[-1]

            result = table.query(
                IndexName="earthquake_id-index",
                KeyConditionExpression=Key("earthquake_id").eq(earthquake_id)
            )

            items = result.get("Items", [])
            if not items:
                return response(404, {
                    "error": "Earthquake not found",
                    "earthquake_id": earthquake_id
                })

            item = items[0]
            return response(200, {
                "earthquake_id": item["earthquake_id"],
                "magnitude": item["magnitude"],
                "mag_type": item["mag_type"],
                "place": item["place"],
                "time": item["time_iso"],
                "latitude": item["latitude"],
                "longitude": item["longitude"],
                "depth_km": item["depth_km"],
                "tsunami": item["tsunami"],
                "significance": item["significance"],
                "status": item["status"],
                "url": item["url"]
            })

        return response(404, {
            "error": "Not found",
            "raw_path": raw_path,
            "normalized_path": path,
            "stage": stage,
            "method": method
        })

    except Exception as e:
        print(str(e))
        return response(500, {"error": "Internal server error", "details": str(e)})