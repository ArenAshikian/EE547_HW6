# Q2 README

## API Gateway base URL

Base URL:

`https://isa90ra91i.execute-api.us-east-2.amazonaws.com/default`

Example endpoints:

- `GET /earthquakes?start=2026-04-21&end=2026-04-22`
- `GET /earthquakes/{earthquake_id}`

Example full URLs:

- `https://isa90ra91i.execute-api.us-east-2.amazonaws.com/default/earthquakes?start=2026-04-21&end=2026-04-22`
- `https://isa90ra91i.execute-api.us-east-2.amazonaws.com/default/earthquakes/nn00915978`

---

## DynamoDB table design

**Table name:** `earthquakes`

### Primary key
- **Partition key:** `PK` (String)
- **Sort key:** `SK` (String)

### Values used in the table
- `PK = "EQ"`
- `SK = <earthquake timestamp in ISO format>`

Example:
- `PK = "EQ"`
- `SK = "2026-04-21T23:10:58Z"`

### Global Secondary Index
- **GSI name:** `earthquake_id-index`
- **Partition key:** `earthquake_id`

---

## Why I chose this key design

I used a single partition value, `PK = "EQ"`, so all earthquake records are grouped under the same logical category. Then I used the earthquake event time as the sort key. This lets me query the table by date range efficiently, which is what the main API endpoint needs.

For example, the route below needs records between two dates:

`GET /earthquakes?start=YYYY-MM-DD&end=YYYY-MM-DD`

Using the timestamp as the sort key makes that range query straightforward.

I also created a GSI called `earthquake_id-index` so I can look up one earthquake directly by its USGS earthquake ID. That supports this endpoint:

`GET /earthquakes/{earthquake_id}`

So the table design supports both of the main access patterns:

1. query earthquakes by time range
2. retrieve a single earthquake by its ID

---

## How data flows through the three Lambdas

This system uses three Lambda functions:

### 1. Fetch Lambda
The Fetch Lambda runs every 10 minutes using an EventBridge schedule.

What it does:
- calls the USGS earthquake feed
- downloads the raw GeoJSON response
- writes the raw file into S3 under the `raw/` prefix

This Lambda only collects raw data and stores it.

### 2. Process Lambda
The Process Lambda is triggered automatically when a new file is created in the S3 bucket under `raw/`.

What it does:
- reads the uploaded GeoJSON file from S3
- loops through the earthquake features
- extracts the fields needed for the homework
- converts numeric values into DynamoDB-friendly types
- writes structured earthquake records into DynamoDB

So this Lambda is the transformation step between raw S3 data and structured database records.

### 3. Query Lambda
The Query Lambda is connected to API Gateway.

It handles the API requests:
- `GET /earthquakes?start=...&end=...`
- `GET /earthquakes/{earthquake_id}`

What it does:
- reads query string or path parameters from the HTTP request
- queries DynamoDB
- returns JSON back through API Gateway

So this Lambda is the read/query layer for the API.

---

## End-to-end data flow

The complete flow is:

1. EventBridge triggers the Fetch Lambda every 10 minutes
2. Fetch Lambda downloads the latest USGS earthquake feed
3. Fetch Lambda stores the raw JSON file in S3
4. S3 triggers the Process Lambda when that new object is created
5. Process Lambda parses the file and writes earthquake items into DynamoDB
6. API Gateway sends incoming HTTP requests to the Query Lambda
7. Query Lambda reads from DynamoDB and returns the API response

---

## Why the 10-minute fetch does not create duplicate records

The USGS feed returns the past hour of earthquake data, so the same earthquake can appear again in multiple fetches.

This does not create duplicate records in my DynamoDB table because each earthquake is written using the same logical item identity every time it is processed. In my table, the item key is based on the earthquake category and event timestamp (`PK = "EQ"` and `SK = event time`). If the same earthquake appears again in a later fetch, DynamoDB writes to the same key instead of creating a new item. That means the write is effectively an overwrite, not a duplicate insert.

Also, each earthquake keeps its USGS `earthquake_id`, which is indexed through `earthquake_id-index` for direct lookup.

Because of that, repeatedly seeing the same earthquake in overlapping hourly feeds does not keep adding extra copies of the same event.

---

## Summary

This Q2 pipeline uses AWS serverless components to collect, store, process, and query earthquake data.

- EventBridge schedules the Fetch Lambda
- S3 stores the raw feed
- the Process Lambda loads records into DynamoDB
- API Gateway and the Query Lambda expose the data through HTTP endpoints

The DynamoDB key design supports both time-range queries and single-record lookup by earthquake ID.
