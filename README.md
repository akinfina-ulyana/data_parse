Good afternoon!

The project implements a pipeline: a Python script fetches data from a public API 
about people in orbit and stores it in ClickHouse in raw form. The data is normalized 
into a people table via a materialized view, and dbt creates analytical models: 
ship aggregates (agr) and the current state of people (latest_people view). 
The full workflow is shown: API → raw_table → people → dbt models


Data Flow
1) Python fetches data from API
2) Raw JSON is inserted into raw_table
3) Materialized View automatically processes new data
4) Parsed records are inserted into people


The API request implements:
up to 5 retries
exponential backoff
handling of HTTP 429 and network errors



Deduplication is handled by ClickHouse using:

ReplacingMergeTree
ORDER BY (name, craft)

FINAL OPTIMIZATION is an expensive operation and is usually not performed manually.
Deduplication occurs automatically during a merge.



![img_1.png](img_1.png)
![img.png](img.png)